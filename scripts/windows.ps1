$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
python -c "import platform, struct; assert platform.machine().lower() in ('amd64','x86_64') and struct.calcsize('P') == 8"
if ($LASTEXITCODE) { throw 'Use x64 Python on Windows x64.' }
python scripts/freeze.py
if ($LASTEXITCODE) { throw 'PyInstaller failed.' }
ISCC.exe scripts/installer.iss
if ($LASTEXITCODE) { throw 'Inno Setup failed.' }
python scripts/clean.py
