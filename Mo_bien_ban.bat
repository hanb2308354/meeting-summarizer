@echo off
rem Nhap dup file nay de mo giao dien Bien ban hop (khong can go lenh).
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist "venv\Scripts\activate.bat" (
  echo Khong tim thay thu muc venv. Cai dat theo muc "Cai dat" trong README truoc.
  pause
  exit /b 1
)
call "venv\Scripts\activate.bat"
echo Dang mo giao dien Bien ban hop, trinh duyet se tu mo sau vai giay.
echo Giu cua so nay mo trong luc dung. Dong cua so nay la tat giao dien.
streamlit run src\giao_dien.py
pause
