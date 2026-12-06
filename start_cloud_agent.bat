@echo off
cd /d "%~dp0"
echo Configure CLOUD_RELAY_URL and CLOUD_DEVICE_TOKEN in Windows Environment Variables first.
python remote_agent.py
pause
