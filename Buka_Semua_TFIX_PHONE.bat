@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Buka_Halaman_Pelanggan.bat"
call "%~dp0Buka_Dashboard_Admin.bat"
exit /b 0
