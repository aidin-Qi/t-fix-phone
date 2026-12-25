@echo off
setlocal
cd /d "%~dp0"
echo Menyiapkan Halaman Pelanggan T-FIX PHONE...

powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue; if ($c) { exit 0 } else { exit 1 }"
if %errorlevel% equ 0 goto :open_browser

set "PY_CMD="
python -c "import flask" >nul 2>&1
if %errorlevel% equ 0 set "PY_CMD=python"
if defined PY_CMD goto :start_server

py -3 -c "import flask" >nul 2>&1
if %errorlevel% equ 0 set "PY_CMD=py -3"
if defined PY_CMD goto :start_server

if not exist "%LOCALAPPDATA%\Python\bin\python.exe" goto :python_missing
"%LOCALAPPDATA%\Python\bin\python.exe" -c "import flask" >nul 2>&1
if %errorlevel% equ 0 set "PY_CMD="%LOCALAPPDATA%\Python\bin\python.exe""
if defined PY_CMD goto :start_server

:python_missing

echo [ERROR] Python atau paket Flask tidak ditemukan.
echo Jalankan: py -3 -m pip install -r requirements.txt
pause
exit /b 1

:start_server
start "T-FIX PHONE Pelanggan (Port 5000)" /min %PY_CMD% run_public.py
powershell -NoProfile -Command "$ok = $false; for ($i=0; $i -lt 30; $i++) { if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) { $ok = $true; break }; Start-Sleep -Milliseconds 300 }; if (-not $ok) { exit 1 }"
if not %errorlevel% equ 0 (
    echo [ERROR] Server Pelanggan gagal dijalankan di port 5000.
    echo Coba jalankan manual: %PY_CMD% run_public.py
    pause
    exit /b 1
)

:open_browser
start "" "http://127.0.0.1:5000/"
echo Halaman Pelanggan T-FIX PHONE dibuka di browser.
exit /b 0
