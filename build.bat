@echo off
REM Build Micpassthrough.exe with PyInstaller
REM Wymaga Python 3.10+ w PATH

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

REM jednoplikowy exe, bez konsoli, ikona opcjonalna
pyinstaller --noconfirm --clean ^
  --name Micpassthrough ^
  --onefile ^
  --windowed ^
  --collect-all sounddevice ^
  --collect-all customtkinter ^
  --icon assets\app.ico ^
  main.py

echo.
echo Gotowe. Plik: dist\Micpassthrough.exe
pause
