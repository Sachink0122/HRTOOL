@echo off
setlocal
REM Create venv & install deps if missing
if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
) else (
  py -3 -m venv .venv || python -m venv .venv
  call ".venv\Scripts\activate.bat"
  python -m pip install --upgrade pip
  pip install -r requirements.txt
)
python app.py
endlocal