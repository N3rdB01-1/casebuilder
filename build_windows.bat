@echo off
rem Build CaseStudio for Windows. Run this ON Windows. Needs Python 3.12 (python.org) and internet.
cd /d "%~dp0"
if exist buildenv rmdir /s /q buildenv
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
py -3.12 -m venv buildenv || goto :err
buildenv\Scripts\python -m pip install --upgrade pip || goto :err
buildenv\Scripts\python -m pip install -r requirements.txt -r requirements-build.txt || goto :err
buildenv\Scripts\python casestudio.spec.py || goto :err
echo Running self-test...
start /wait "" dist\CaseStudio\CaseStudio.exe --selftest selftest.txt
if errorlevel 1 (type selftest.txt & goto :err)
type selftest.txt
echo.
echo Built: dist\CaseStudio\CaseStudio.exe   (keep the whole dist\CaseStudio folder together)
pause
exit /b 0
:err
echo BUILD FAILED - copy the messages above.
pause
exit /b 1
