# Case Studio

Design and export a 3-part rugged phone case for 3D printing:

- **Back shell** (PETG) with a print-in-place kickstand door
- **Front frame** (PETG)
- **Outer sleeve** (TPU)

Set the sizes with sliders on the left and see the result in a live 3D view on the right. The app works offline.

## Download

Get the latest version from **[Releases](https://github.com/N3rdB01-1/casebuilder/releases/latest)**.

| System | File | How to start |
|---|---|---|
| Windows 10/11 (64-bit) | `CaseStudio-windows.zip` | Unzip it, keep the `CaseStudio` folder together, and double-click `CaseStudio.exe`. |
| Linux x86-64 | `CaseStudio-linux-x86_64.tar.gz` | Unpack it in your home folder and run `CaseStudio/CaseStudio`. After the first start it also appears in your applications menu. Needs glibc 2.39 or newer. |

The Windows exe is not code-signed, so Windows may show "Windows protected your PC". Click **More info → Run anyway**.

## Using it

- Drag to rotate. Right-drag or shift-drag to pan. Use the mouse wheel to zoom.
- After you change a number, the model takes a few seconds to rebuild. The door is built as exact CAD solids.
- If a combination isn't safe to print (for example, the door is too close to the camera window or a wall), the view shows **Parameter check failed** and keeps the last good model.
- **Export STEP files** writes these files, in print orientation, to a time-stamped folder under `case_studio_exports` in your home folder:
  - back shell (with door)
  - front frame
  - sleeve
  - a small hinge test coupon
  - `params.json` with the settings used
- Presets are saved in `.case_studio/presets` in your home folder.
- Print the hinge test coupon before printing a full back shell.

## Door settings

With every other setting at its default, the safety checks allow these ranges:

| Setting | Range |
|---|---|
| Door gap | 0.15 to 0.60 mm |
| Position along the phone | -53.5 to -7.5 |
| Position across the phone | -30 to 0 (to move toward +X, narrow the door first) |
| Door width | 12 to 35 mm |
| Door length | 36 to 55 mm |

The hinge gaps are set separately, in the Kickstand hinge group.

## Command line

```
CaseStudio --export my_phone.json --out /some/folder   # export STEP files for a saved preset, no window
CaseStudio --selftest result.txt                       # quick build check (exit code 0 = OK)
CaseStudio --browser                                   # open the interface in your web browser instead
```

## If the window doesn't show the model

On a computer without a working 3D graphics driver (for example, a virtual machine), the app opens its interface in your web browser instead. Keep the app's window open while you use it, and close it to quit.

## Build from source

Python 3.12 is required. Versions are pinned in `requirements.txt` and `requirements-build.txt`.
PyInstaller cannot cross-compile: build Windows on Windows and Linux on Linux. See [BUILDING.md](BUILDING.md).

- Linux: `sudo apt install python3.12-venv`, then `./build_linux.sh`. Result: `dist/CaseStudio/CaseStudio`
- Windows: run `build_windows.bat`. Result: `dist\CaseStudio\CaseStudio.exe`
- Both scripts must end with `SELFTEST PASSED`.
- To run from source without building: `./run.sh` (Linux) or `run.bat` (Windows) opens the app in your browser.

## Files

- `case_cq.py`: the CadQuery geometry
- `engine_door.py`: maps the sliders to the geometry
- `app.py`: the local server
- `ui.py`: the page
- `desktop.py`: the app window
- `engine.py`: the earlier engine without the door, kept but not used
- `make_notices.py`: writes the licence files into the build (run by `casestudio.spec.py`)

## Credits

Developed by N3rdB01 with AI assistance (Claude).

## License

Case Studio is free software: you can redistribute it and/or modify it under the terms of the
GNU General Public License as published by the Free Software Foundation, either version 3 of the License,
or (at your option) any later version (GPL-3.0-or-later). See [LICENSE](LICENSE).

Case Studio uses [Open CASCADE Technology](https://dev.opencascade.org/) (through CadQuery and OCP) for its
geometry, and Qt for its window. The downloads include `LICENSE.txt` and `THIRD_PARTY_LICENSES.txt`, which
list every bundled component and its licence. The texts used for them are in [licenses/](licenses/).
