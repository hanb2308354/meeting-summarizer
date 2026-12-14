@echo off
rem Nhap dup file nay de mo giao dien Tom tat cuoc hop (khong can go lenh).
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist "venv\Scripts\activate.bat" (
  echo Khong tim thay thu muc venv. Cai dat theo muc "Cai dat" trong README truoc.
  pause
  exit /b 1
)
call "venv\Scripts\activate.bat"
rem Lan dau chay, Streamlit hoi email va dung cho nhap: tao san file tra loi trong de no khong hoi
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
  mkdir "%USERPROFILE%\.streamlit" 2>nul
  > "%USERPROFILE%\.streamlit\credentials.toml" (echo [general]& echo email = "")
)
rem Kiem tra nhanh Kaggle da san sang chua (chi in ket qua, khong chan viec mo giao dien)
python src\cai_dat_demo.py --kiem-tra
echo Dang mo giao dien Tom tat cuoc hop, trinh duyet se tu mo sau vai giay.
echo Giu cua so nay mo trong luc dung. Dong cua so nay la tat giao dien.
streamlit run src\giao_dien.py
pause
