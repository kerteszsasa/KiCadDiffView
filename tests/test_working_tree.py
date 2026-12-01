"""Saved working tree comparisons must never modify or reread source files."""
from pathlib import Path
import os
import threading
import unittest
from unittest.mock import patch

import test_repositories
import test_engine
import test_remote_engine


class WorkingTreeRepositoryTests(unittest.TestCase):
    setUp = test_repositories.RepositoryTests.setUp
    git = test_repositories.RepositoryTests.git

    def capture(self, name='capture'):
        target = self.root/'data'/name
        details = self.service.snapshot_working_tree(self.repo, target)
        return target, details

    def test_disk_contents_include_staged_unstaged_new_and_deleted_files(self):
        source = self.repo/'board/board.kicad_sch'
        source.write_text('staged')
        self.git('add', '.')
        source.write_text('saved after staging')
        (self.repo/'board/board.kicad_pro').unlink()
        (self.repo/'board/new sheet.kicad_sch').write_text('new unstaged sheet')
        (self.repo/'.gitignore').write_text('ignored/\n')
        (self.repo/'ignored').mkdir()
        (self.repo/'ignored/cache').write_text('ignored')
        status = self.git('status', '--porcelain', '-uall')
        index = (self.repo/'.git/index').read_bytes()
        head = self.git('rev-parse', 'HEAD')
        target, details = self.capture()
        self.assertEqual((target/'board/board.kicad_sch').read_text(), 'saved after staging')
        self.assertEqual((target/'board/new sheet.kicad_sch').read_text(), 'new unstaged sheet')
        self.assertFalse((target/'board/board.kicad_pro').exists())
        self.assertFalse((target/'ignored').exists())
        self.assertFalse((target/'.git').exists())
        self.assertEqual(details['parent'], self.head)
        self.assertEqual(len(details['digest']), 64)
        self.assertTrue(details['captured'])
        self.assertEqual(self.git('status', '--porcelain', '-uall'), status)
        self.assertEqual((self.repo/'.git/index').read_bytes(), index)
        self.assertEqual(self.git('rev-parse', 'HEAD'), head)

    def test_digest_tracks_copied_content_and_executable_bits(self):
        _, first = self.capture('first')
        source = self.repo/'board/board.kicad_sch'
        os.utime(source, None)
        _, identical = self.capture('identical')
        self.assertEqual(first['digest'], identical['digest'])
        source.write_text('new content')
        _, changed = self.capture('changed')
        self.assertNotEqual(first['digest'], changed['digest'])
        source.chmod(0o755)
        target, executable = self.capture('executable')
        self.assertNotEqual(changed['digest'], executable['digest'])
        self.assertTrue((target/'board/board.kicad_sch').stat().st_mode & 0o111)

    def test_new_projects_and_working_tree_row_are_independent_of_commit_pages(self):
        (self.repo/'new.kicad_pro').write_text('{}')
        self.assertIn('new.kicad_pro', [p['path'] for p in self.service.projects(self.repo)])
        result = self.service.commits(self.repo, 'board/board.kicad_pro', limit=1)
        self.assertEqual(result['working_tree']['sha'], 'WORKTREE')
        self.assertEqual(len(result['commits']), 1)
        self.assertTrue(result['more'])
        next_page = self.service.commits(self.repo, 'board/board.kicad_pro', offset=1, limit=1)
        self.assertEqual(next_page['commits'][0]['sha'], self.base)
        searched = self.service.commits(self.repo, 'board/board.kicad_pro', query='no match')
        self.assertEqual(searched['commits'], [])
        self.assertEqual(searched['working_tree']['sha'], 'WORKTREE')

    def test_external_file_symlink_is_rejected(self):
        outside = self.root/'outside.kicad_sch'
        outside.write_text('private')
        (self.repo/'external.kicad_sch').symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'outside|escape'):
            self.capture()

    def test_replaced_tracked_parent_directory_cannot_escape(self):
        board = self.repo/'board'
        board.rename(self.root/'outside')
        board.symlink_to(self.root/'outside', target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symbolic|symlink'):
            self.capture()

    def test_directory_replaced_by_regular_file_captures_deletions_and_replacement(self):
        board = self.repo/'board'
        (board/'board.kicad_pro').unlink()
        (board/'board.kicad_sch').unlink()
        board.rmdir()
        board.write_text('replacement file')
        target, _ = self.capture()
        self.assertEqual((target/'board').read_text(), 'replacement file')

    def test_internal_symlink_is_rebased_into_snapshot(self):
        (self.repo/'link.kicad_sch').symlink_to(self.repo/'board/board.kicad_sch')
        target, _ = self.capture()
        self.assertTrue((target/'link.kicad_sch').is_symlink())
        self.assertEqual((target/'link.kicad_sch').resolve(), target/'board/board.kicad_sch')
        (self.repo/'board/board.kicad_sch').write_text('later')
        self.assertNotEqual((target/'link.kicad_sch').read_text(), 'later')

    def test_git_metadata_link_is_rejected(self):
        (self.repo/'leak').symlink_to(self.repo/'.git/config')
        with self.assertRaisesRegex(ValueError, 'metadata'):
            self.capture()

    def test_special_file_is_rejected_without_blocking(self):
        # Track first: Git ignores untracked FIFOs in ls-files enumeration.
        source = self.repo/'board/board.kicad_sch'
        source.unlink()
        os.mkfifo(source)
        with self.assertRaisesRegex(ValueError, 'regular file'):
            self.capture()

    def test_capture_destination_must_be_inside_data(self):
        with self.assertRaisesRegex(ValueError, 'data directory'):
            self.service.snapshot_working_tree(self.repo, self.root/'outside')

    def test_tracked_files_are_included_even_if_a_new_ignore_rule_matches(self):
        (self.repo/'.gitignore').write_text('*.kicad_sch\n')
        (self.repo/'board/new.kicad_sch').write_text('ignored untracked')
        target, _ = self.capture()
        self.assertTrue((target/'board/board.kicad_sch').is_file())
        self.assertFalse((target/'board/new.kicad_sch').exists())

    def test_submodule_directories_are_not_copied(self):
        (self.repo/'vendor').mkdir()
        (self.repo/'vendor/private.kicad_sch').write_text('submodule contents')
        self.git('update-index', '--add', '--cacheinfo', f'160000,{self.head},vendor')
        target, _ = self.capture()
        self.assertFalse((target/'vendor').exists())

    def test_concurrent_file_change_reports_retry_instead_of_mixed_snapshot(self):
        original_git = self.service.git
        enumerations = 0
        def git(repo, *args):
            nonlocal enumerations
            if args[0] == 'ls-files':
                enumerations += 1
                if enumerations == 2:
                    (self.repo/'board/board.kicad_sch').write_text('saved during capture')
            return original_git(repo, *args)
        with patch.object(self.service, 'git', side_effect=git):
            with self.assertRaisesRegex(ValueError, 'changed.*try again'):
                self.capture()


class WorkingTreeEngineTests(unittest.TestCase):
    setUp = test_engine.EngineTests.setUp
    wait = test_engine.EngineTests.wait

    def test_capture_precedes_queue_and_persists_provenance(self):
        repo = Path(self.payload['repo'])
        saved = '(kicad_sch (uuid "root") (version 42))'
        (repo/'board.kicad_sch').write_text(saved)
        (repo/'new.kicad_pcb').write_text('(kicad_pcb)')
        gate = threading.Event()
        self.application.worker.submit(gate.wait, 5)
        observed = {}
        def export(snapshots, project, output):
            observed['source'] = (snapshots['after']/'board.kicad_sch').read_text()
            observed['new'] = (snapshots['after']/'new.kicad_pcb').read_text()
            return []
        payload = {**self.payload, 'head': 'WORKTREE'}
        with patch('app.engine.Exporter') as factory:
            factory.return_value.export.side_effect = export
            try:
                job = self.application.create(payload)
                (repo/'board.kicad_sch').write_text('(kicad_sch (uuid "root") (version 99))')
                (repo/'new.kicad_pcb').unlink()
            finally:
                gate.set()
            result = self.wait(job['id'])
        self.assertEqual(result['status'], 'ready', result['error'])
        self.assertEqual(observed, {'source': saved, 'new': '(kicad_pcb)'})
        self.assertEqual(result['result']['head'], 'WORKTREE')
        details = result['result']['revisions']['head']
        self.assertIn('Working tree', details['subject'])
        self.assertIn(job['input']['working_tree']['digest'], details['message'])
        self.assertIn(job['input']['working_tree']['parent'], details['message'])
        self.assertFalse((self.application.data/'work'/job['id']).exists())
        with patch.object(self.application.repositories, 'commit', side_effect=ValueError('Gone')):
            self.assertEqual(self.application.job(job['id'])['result']['revisions']['head'], details)

    def test_cache_identity_changes_with_contents_but_not_capture_time(self):
        payload = {**self.payload, 'head': 'WORKTREE'}
        with patch('app.engine.Exporter') as factory:
            factory.return_value.export.return_value = []
            first = self.application.create(payload)
            self.assertEqual(self.wait(first['id'])['status'], 'ready')
            self.assertEqual(self.application.create(payload)['id'], first['id'])
            (Path(self.payload['repo'])/'new.kicad_pcb').write_text('(kicad_pcb)')
            second = self.application.create(payload)
            self.assertNotEqual(second['id'], first['id'])
            self.assertEqual(self.wait(second['id'])['status'], 'ready')
            self.assertEqual(factory.return_value.export.call_count, 2)
        self.assertEqual(list((self.application.data/'tmp').glob('worktree-*')), [])

    def test_working_tree_can_be_selected_on_either_or_both_sides(self):
        with patch('app.engine.Exporter') as factory:
            factory.return_value.export.return_value = []
            for head in ('HEAD', 'WORKTREE'):
                with self.subTest(head=head):
                    job = self.application.create({**self.payload, 'base': 'WORKTREE', 'head': head})
                    result = self.wait(job['id'])
                    self.assertEqual(result['status'], 'ready', result['error'])
                    self.assertEqual(result['result']['revisions']['base']['sha'], 'WORKTREE')

    def test_capture_errors_leave_no_job_or_temporary_files(self):
        (Path(self.payload['repo'])/'escape').symlink_to('/etc/passwd')
        with self.assertRaises(ValueError):
            self.application.create({**self.payload, 'head': 'WORKTREE'})
        self.assertEqual(self.application.store.jobs(), [])
        self.assertEqual(list((self.application.data/'tmp').glob('worktree-*')), [])

    def test_failed_working_tree_comparison_can_be_deleted_or_retried(self):
        payload = {**self.payload, 'head': 'WORKTREE'}
        with patch('app.engine.Exporter') as factory:
            factory.return_value.export.side_effect = ValueError('Bad export')
            failed = self.application.create(payload)
            self.assertEqual(self.wait(failed['id'])['status'], 'error')
            factory.return_value.export.side_effect = None
            factory.return_value.export.return_value = []
            retry = self.application.create(failed['input'])
            self.assertEqual(retry['id'], failed['id'])
            self.assertEqual(self.wait(retry['id'])['status'], 'ready')
        self.application.delete(retry['id'])
        self.assertFalse((self.application.data/'work'/retry['id']).exists())
        self.assertIsNone(self.application.store.job(retry['id']))

    def test_untracked_hierarchical_sheet_is_used_in_component_diff(self):
        repo = Path(self.payload['repo'])
        (repo/'board.kicad_sch').write_text('(kicad_sch (uuid "root") (sheet (uuid "child") (property "Sheetname" "Added") (property "Sheetfile" "new.kicad_sch")))')
        (repo/'new.kicad_sch').write_text('(kicad_sch (uuid "child-root") (symbol (uuid "resistor") (lib_id "Device:R") (property "Reference" "R1") (property "Value" "10k")))')
        with patch('app.engine.Exporter') as factory:
            factory.return_value.export.return_value = []
            job = self.application.create({**self.payload, 'head': 'WORKTREE'})
            result = self.wait(job['id'])
        self.assertEqual(result['status'], 'ready', result['error'])
        components = result['result']['components']['sch']
        self.assertEqual(len(components), 1)
        self.assertEqual(components[0]['status'], 'added')
        self.assertEqual(components[0]['reference'], 'R1')
        self.assertEqual(components[0]['after']['sheet'], '/Added')


class WorkingTreeRemoteTests(unittest.TestCase):
    setUp = test_engine.EngineTests.setUp
    import_fixture = test_remote_engine.RemoteEngineTests.import_fixture

    def test_managed_repository_has_no_working_tree_option_and_rejects_it(self):
        remote = self.import_fixture()
        commits = self.application.dispatch('GET', '/api/commits',
                                            {'repo': [remote['path']], 'project': ['board.kicad_pro']})
        self.assertIsNone(commits.get('working_tree'))
        with self.assertRaisesRegex(ValueError, 'local'):
            self.application.create({**self.payload, 'repo': remote['path'], 'head': 'WORKTREE'})


if __name__ == '__main__':
    unittest.main()
