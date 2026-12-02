@echo off
REM ===================================================================
REM  jalankan-lokal.bat  --  klik dua kali berkas ini untuk mencoba app.
REM
REM  Kenapa perlu server: browser hanya mengizinkan kamera pada
REM  https:// atau http://localhost. Membuka index.html lewat klik dua
REM  kali (file://) akan gagal karena modul ES tidak dimuat dari file://
REM  dan kamera diblokir.
REM ===================================================================
setlocal
cd /d "%~dp0"

set PORT=8765

echo.
echo  ============================================
echo   Pelacakan Napas dari Gerak Bahu
echo  ============================================
echo.

REM --- cari Python ---
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (
  where python >nul 2>nul && set PY=python
)
if not defined PY (
  echo  [GAGAL] Python tidak ditemukan di PATH.
  echo.
  echo  Aplikasi ini butuh Python hanya untuk menyalakan server lokal.
  echo  Kalau Python belum ada, pasang dari https://python.org
  echo  ^(centang "Add Python to PATH" saat memasang^).
  echo.
  pause
  exit /b 1
)

echo  Server lokal: http://localhost:%PORT%/
echo  Folder       : %CD%
echo.
echo  Membuka browser... (tunggu 2 detik)
echo  Untuk menghentikan: tutup jendela ini atau tekan Ctrl+C
echo.

REM --- buka browser setelah server sempat hidup ---
start "" cmd /c "timeout /t 2 >nul & start http://localhost:%PORT%/"

REM --- nyalakan server (foreground, biar Ctrl+C bekerja) ---
%PY% -m http.server %PORT% --bind 127.0.0.1

REM Kalau server langsung mati, biasanya port sedang dipakai.
if errorlevel 1 (
  echo.
  echo  [GAGAL] Server berhenti. Kemungkinan port %PORT% sedang dipakai.
  echo  Tutup aplikasi lain yang memakai port itu, lalu jalankan lagi.
  echo.
  pause
)
endlocal
