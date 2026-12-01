"""Read-only capture of saved files, independent of the Git index's contents."""
from contextlib import contextmanager, ExitStack
import errno
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat

WORKTREE = 'WORKTREE'
WORKTREE_SUBJECT = 'Working tree (uncommitted changes)'
RETRY_MESSAGE = 'Files changed while capturing the working tree. Save your files and try again.'


def working_tree_revision(details=None):
    message = ('Saved files on disk, including staged and unstaged changes and '
               'untracked files that Git does not ignore. Save in KiCad before generating a comparison.')
    if details:
        message += (f"\n\nCaptured: {details['captured']}\nHEAD: {details['parent']}"
                    f"\nSnapshot SHA-256: {details['digest']}")
    return {'sha': WORKTREE, 'subject': WORKTREE_SUBJECT, 'message': message,
            'author': 'Local files', 'date': details['captured'] if details else ''}


@contextmanager
def _parent(root_fd, relative):
    # Open every directory without following links, including parents replaced
    # after Git listed the files. A path.resolve() check alone would race writes.
    with ExitStack() as stack:
        parent = root_fd
        for part in relative.parts[:-1]:
            try:
                parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            except OSError as error:
                if error.errno in (errno.ELOOP, errno.ENOTDIR):
                    info = os.stat(part, dir_fd=parent, follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode):
                        # Replacing a tracked directory with a regular file
                        # deletes its old descendants without needing git add.
                        raise FileNotFoundError(errno.ENOENT, 'Parent is now a file', str(relative)) from error
                    raise ValueError(f'Working tree path has a symbolic link parent: {relative}') from error
                raise
            stack.callback(os.close, parent)
        yield parent


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def capture_working_tree(repo, destination, git):
    """Copy tracked and non-ignored untracked paths; return a content digest.

    `git` is the repository service's read-only Git runner. Caller owns cleanup
    of the initially empty destination if capture fails.
    """
    def paths():
        raw = git(repo, 'ls-files', '--cached', '--others', '--exclude-standard', '-z')
        result = sorted({os.fsdecode(name) for name in raw.split(b'\0') if name})
        for name in result:
            relative = PurePosixPath(name)
            if relative.is_absolute() or '..' in relative.parts or any(p.lower() == '.git' for p in relative.parts):
                raise ValueError(f'Working tree path contains Git metadata or escapes the repository: {name}')
        return result

    names = paths()
    digest = hashlib.sha256()
    signatures = {}
    destination.mkdir(parents=True, exist_ok=False)
    with ExitStack() as stack:
        root_fd = os.open(repo, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        stack.callback(os.close, root_fd)
        for name in names:
            relative = PurePosixPath(name)
            target = destination/name
            try:
                with _parent(root_fd, relative) as parent:
                    info = os.stat(relative.name, dir_fd=parent, follow_symlinks=False)
                    signatures[name] = _signature(info)
                    if stat.S_ISDIR(info.st_mode):
                        # Gitlinks/nested repositories are not traversed.
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if stat.S_ISLNK(info.st_mode):
                        link = os.readlink(relative.name, dir_fd=parent)
                        resolved = (repo/relative.parent/link).resolve()
                        if not resolved.is_relative_to(repo):
                            raise ValueError(f'Working tree symlink points outside the repository: {name}')
                        if any(p.lower() == '.git' for p in resolved.relative_to(repo).parts):
                            raise ValueError(f'Working tree symlink points to Git metadata: {name}')
                        link = os.path.relpath(resolved, repo/relative.parent)
                        target.symlink_to(link)
                        kind, content = 'symlink', hashlib.sha256(os.fsencode(link)).hexdigest()
                    elif stat.S_ISREG(info.st_mode):
                        fd = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
                        with os.fdopen(fd, 'rb') as source, target.open('xb') as output:
                            if _signature(os.fstat(source.fileno())) != signatures[name]:
                                raise ValueError(RETRY_MESSAGE)
                            file_digest = hashlib.sha256()
                            while chunk := source.read(1024 * 1024):
                                output.write(chunk)
                                file_digest.update(chunk)
                            if _signature(os.fstat(source.fileno())) != signatures[name]:
                                raise ValueError(RETRY_MESSAGE)
                        executable = bool(info.st_mode & 0o111)
                        target.chmod(0o755 if executable else 0o644)
                        kind, content = 'executable' if executable else 'file', file_digest.hexdigest()
                    else:
                        raise ValueError(f'Working tree path is not a regular file or symlink: {name}')
                    digest.update(json.dumps([name, kind, content], ensure_ascii=True).encode() + b'\0')
            except FileNotFoundError:
                # Deleted tracked files remain listed by ls-files.
                if name in signatures:
                    raise ValueError(RETRY_MESSAGE)
                signatures[name] = None
            except OSError as error:
                raise ValueError(f'Cannot capture working tree file {name}: {error.strerror}. Save your files and try again.') from error

        if paths() != names:
            raise ValueError(RETRY_MESSAGE)
        for name, signature in signatures.items():
            try:
                with _parent(root_fd, PurePosixPath(name)) as parent:
                    current = _signature(os.stat(PurePosixPath(name).name, dir_fd=parent, follow_symlinks=False))
            except FileNotFoundError:
                current = None
            if current != signature:
                raise ValueError(RETRY_MESSAGE)
    return digest.hexdigest()
