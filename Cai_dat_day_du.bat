@echo off
rem Cai dat DAY DU mot lan: thu vien nghe, tach nguoi noi (torch, pyannote), giao dien, kaggle, roi chuyen model PhoWhisper.
rem Nhap dup file nay (hoac chay trong PowerShell: .\Cai_dat_day_du.bat). Can Python 3.11 va Internet. Mat khoang 10-30 phut.
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist "venv\Scripts\python.exe" (
  echo Tao moi truong venv bang Python 3.11...
  py -3.11 -m venv venv
  if errorlevel 1 (
    echo KHONG tao duoc venv. Cai Python 3.11 truoc: https://www.python.org/downloads/release/python-3119/
    pause
    exit /b 1
  )
)
set PY=venv\Scripts\python.exe
echo [1/4] Nang cap pip...
%PY% -m pip install --upgrade pip
echo [2/4] Cai torch ban CPU...
%PY% -m pip install torch --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 (
  echo Khong cai duoc torch tu kho CPU, thu ban mac dinh tren PyPI...
  %PY% -m pip install torch
  if errorlevel 1 goto loi
)
echo [3/4] Cai cac thu vien con lai...
%PY% -m pip install -r requirements_day_du.txt
if errorlevel 1 goto loi
echo [4/4] Kiem tra va chuyen model PhoWhisper (lan dau tai ~3 GB)...
%PY% src\kiem_tra_cai_dat.py --sua
pause
exit /b 0
:loi
echo.
echo CAI DAT LOI. Chup man hinh dong loi do tren cung va gui lai.
pause
exit /b 1
