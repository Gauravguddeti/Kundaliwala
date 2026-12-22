@echo off
chcp 65001 >nul
title Kundaliwala — Janam Kundali Web App
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found.
    echo Please run setup first.
    pause
    exit /b 1
)

REM Auto-ensure APP_PIN exists in .env so Wi-Fi phone access is PIN-protected
".venv\Scripts\python.exe" -c "
import pathlib, random, re
env = pathlib.Path('.env')
txt = env.read_text(encoding='utf-8') if env.exists() else ''
if not re.search(r'^APP_PIN=.+', txt, flags=re.M):
    pin = str(random.randint(1000, 9999))
    sep = '\n' if (txt and not txt.endswith('\n')) else ''
    env.write_text(txt + sep + f'APP_PIN={pin}\n', encoding='utf-8')
    print(f'Generated new Wi-Fi access PIN: {pin}')
else:
    m = re.search(r'^APP_PIN=(.+)$', txt, flags=re.M)
    print(f'Active Wi-Fi access PIN: {m.group(1).strip()}')
"

echo.
echo Starting Kundaliwala server on your laptop and local Wi-Fi...
echo Laptop URL : http://127.0.0.1:8000
".venv\Scripts\python.exe" -c "from app.web.auth import detect_lan_ip; print(f'Phone URL  : http://{detect_lan_ip()}:8000  (scan QR at http://127.0.0.1:8000/connect)')"
echo.
echo Note: If Windows Firewall asks for access, allow Private Networks only.
echo Press Ctrl+C in this window to stop the server.
echo.

start "" "http://127.0.0.1:8000/connect"
".venv\Scripts\python.exe" -m uvicorn app.web.app:app --host 0.0.0.0 --port 8000
pause
