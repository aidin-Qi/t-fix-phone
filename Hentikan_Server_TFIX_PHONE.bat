@echo off
setlocal
echo Menghentikan server lokal T-FIX PHONE (Port 5000 & 5001)...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 5000,5001 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
echo Server T-FIX PHONE telah dihentikan.
timeout /t 2 >nul
exit /b 0
