# Building

PyInstaller cannot cross-compile: build Windows on Windows, Linux on Linux. Python 3.12 is required.
Versions are pinned in requirements.txt and requirements-build.txt. Internet is needed to build, not to run.

- Linux: `sudo apt install python3.12-venv`, then `./build_linux.sh`.
- Windows: `build_windows.bat` (see BUILD_HANDOFF.md).
- GitHub: push the folder, Actions > build > Run workflow (Ubuntu 22.04 and Windows). Not yet run.

A Linux build needs the glibc of the build machine or newer. A build made on Ubuntu 22.04 covers more systems
than one made on 24.04. Building also needs the usual Qt libraries on the build machine (see the list in
.github/workflows/build.yml) so they get bundled.

The result is a folder, not a single file: it starts faster than a single self-extracting file would.
UPX is not used.
