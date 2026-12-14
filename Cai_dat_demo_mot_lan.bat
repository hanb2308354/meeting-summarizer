@echo off
rem Chay MOT LAN truoc demo: day ma NLP len Kaggle va bat che do tu dong.
rem Can: Python (venv neu co, neu khong thi dung Python cua may) va file kaggle.json trong thu muc .kaggle.
cd /d "%~dp0"
set PYTHONUTF8=1
set PY=
if exist "venv\Scripts\python.exe" set PY=venv\Scripts\python.exe
if not defined PY where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Khong tim thay Python. Cai Python 3.11 truoc.
  pause
  exit /b 1
)
echo Dung Python: %PY%
%PY% -m pip install -q "kaggle>=1.6"
%PY% src\cai_dat_demo.py
pause