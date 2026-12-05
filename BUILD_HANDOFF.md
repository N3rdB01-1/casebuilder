# Windows and Linux builds: instructions for Claude in VS Code

Goal: build and test the app from this folder, on the OS you are running on (PyInstaller cannot cross-compile).
Nothing has been run on Windows. On Linux, a PyInstaller build was tested on Ubuntu 24.04 in a cloud container,
but build_linux.sh itself has not been run end to end.

Rules: do not change the geometry or default values in case_cq.py / engine_door.py. Keep fixes small and list them.
Do not disable the browser engine's sandbox or change antivirus settings. Report only what you actually ran.

1. Check Python 3.12 (`py -3.12 --version`).
2. Run `build_windows.bat`. It must end with `SELFTEST PASSED`.
3. Double-click the .exe: no console window, title "Case Studio", icon shown, 3D model appears.
4. Move Door gap, Door position and Camera window sliders; rotate, pan, zoom; part toggles, exploded, cutaway.
5. Save and load a preset, Changed values, Reset.
6. Export STEP files, then Open folder (Explorer must open it). Output must be under the user's home folder.
7. `CaseStudio.exe --export preset.json --out C:\Temp\cs` (preset.json containing `{}`) writes 4 STEP files.
   Expected solids / volume cm3 / size mm:
   back shell 2 / 34.00 / 79.8 x 168.0 x 10.0; front frame 1 / 4.48 / 79.8 x 168.0 x 5.5;
   sleeve 1 / 22.62 / 86.5 x 173.1 x 16.2; coupon 2 / 2.22 / 20 x 40 x 3.
8. Close the window and confirm no CaseStudio or QtWebEngineProcess remains in Task Manager.
9. Start two copies at once; neither should crash.
10. Report start time, memory use, folder size, and any antivirus or SmartScreen warning.

## Linux differences
1. Install `python3.12-venv`, plus the Qt libraries listed in .github/workflows/build.yml.
2. Run `./build_linux.sh`. It must show `SELFTEST PASSED`. Result: `dist/CaseStudio/CaseStudio`.
3. Do steps 3 to 10 with that file. Open folder must open the file manager.
4. Check the window on the real desktop (Wayland and graphics card were not tested). If no window appears, record
   the terminal output; `--browser` is the fallback. `QT_QPA_PLATFORM=xcb` is worth trying on Wayland.
