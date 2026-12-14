@echo off
rem Chay thu truoc demo: keo tha file ghi am DEMO vao file nay. Ket qua duoc nho lai: luc demo, bam Tom tat tren giao dien voi DUNG file do se ra ngay.
cd /d "%~dp0"
set PYTHONUTF8=1
if "%~1"=="" (
  echo Keo tha file ghi am demo vao file nay, hoac go: Chay_thu_truoc_demo.bat duong_dan_file
  pause
  exit /b 1
)
if not exist "venv\Scripts\activate.bat" (
  echo Khong tim thay thu muc venv. Cai dat theo muc "Cai dat" trong README truoc.
  pause
  exit /b 1
)
call "venv\Scripts\activate.bat"
python src\chay_he_thong.py "%~1"
pause
