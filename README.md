
# KiCadDiffView

KiCadDiffView is a web app for comparing a KiCad project between Git commits or against your saved local working tree. Review schematic and PCB changes in **Overlay**, **Side by Side**, **Swipe**, or **Colored** views, and inspect component changes in a searchable table. Choose projects and revisions in your browser using a local Git repository or an imported public HTTPS repository.

Local repositories are mounted **read-only**. Downloaded repositories, generated comparisons, and temporary files are stored separately in the `data` directory.

<img src="images/colered_diff.png" alt="Colored comparison" width="600">

<img src="images/side_by_sike_diff.png" alt="Side by Side comparison" width="600">


## Quick start

You need Docker and Bash on Linux or WSL. Clone this repository, open its directory, then run:

```bash
./build_docker_image.sh
./run.sh /path/to/repositories
```

Replace `/path/to/repositories` with an existing Git repository or a directory containing several repositories. The Docker image includes KiCad 9 and the other runtime dependencies; the first build requires internet access.

Open **http://localhost:8080**, select a repository, a KiCad project, and two revisions, then generate a comparison. To import a public repository, use **Browse repositories → Public Git URL**. The directory argument is still required for this workflow and can point to an existing empty directory.

For uncommitted local changes, save your files in KiCad and select **Working tree (uncommitted changes)** at the top of the revision list, usually on the **New** side with **HEAD** on the **Old** side. This includes staged and unstaged changes, deletions, and new files without `git add`; Git-ignored untracked files are excluded. New, non-ignored `.kicad_pro` files also appear in the project selector when you open the repository again. Each comparison captures the saved files before joining the processing queue. Saved results keep that captured version, and generating again after an edit creates a fresh result. No commit, staging, or write to the source repository is needed. Imported public repositories offer committed revisions only.

After updating the application, stop it, rebuild with `./build_docker_image.sh`, and start it again with `./run.sh /path/to/repositories`.

Stop the container with **Ctrl+C**. Data is preserved between runs. To change the port or data directory:

```bash
PORT=9090 DATA_DIR=/path/to/data ./run.sh /path/to/repositories
```

Keep the data directory separate from the source repository tree. The service is also available at `http://<server-ip>:8080` on your local network or VPN; it has no built-in authentication.

## Supported projects

Modern KiCad projects using `.kicad_pro`, `.kicad_sch`, and `.kicad_pcb` files are supported. Local comparisons can use committed revisions or the saved working tree. Public repository imports support anonymous HTTPS; private remote repositories, automatic submodule checkout, and Git LFS downloads are not currently supported. Working tree capture does not traverse submodules and rejects symlinks outside the repository or to Git metadata.

## License

[MIT](LICENSE).
