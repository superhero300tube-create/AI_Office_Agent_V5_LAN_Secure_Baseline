@echo off
cd /d "%~dp0"
echo Installing Secure Remote Desktop dependencies...
python -m pip install -r requirements-remote-desktop.txt
if errorlevel 1 pause & exit /b 1
echo Set CLOUD_RELAY_URL and CLOUD_DEVICE_TOKEN in Windows Environment Variables first.
python remote_desktop_agent.py
pause
