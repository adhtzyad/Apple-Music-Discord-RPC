@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Menginstall dependency Python...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Gagal menginstall dependency!
    pause
    exit /b 1
)

echo [2/3] Menyiapkan file .env...
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo File .env dibuat dari .env.example.
    echo PENTING: Silakan isi CLIENT_ID Discord Anda di file .env!
) else (
    echo File .env sudah ada.
)

echo [3/3] Memasang auto-start di shell:startup...
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_PATH=%STARTUP_DIR%\AppleMusicRPC.vbs"

(
    echo Set WshShell = CreateObject^("WScript.Shell"^)
    echo WshShell.Run "pythonw.exe ""%~dp0apple_music_rpc.pyw""", 0, False
) > "%VBS_PATH%"

echo.
echo Selesai! Auto-start terpasang di:
echo %VBS_PATH%
echo.
echo Langkah selanjutnya:
echo 1. Buka file .env dan masukkan CLIENT_ID Discord Anda.
echo 2. Jalankan apple_music_rpc.pyw (klik dua kali) atau restart PC.
pause
