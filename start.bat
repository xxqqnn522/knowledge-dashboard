@echo off
chcp 65001 >nul
cd /d %~dp0
set PYTHONIOENCODING=utf-8
echo 正在启动知识付费大数据平台服务...
echo 关闭此窗口即停止服务
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 server.py
  pause
  goto :eof
)
if exist "%APPDATA%\uv\python\cpython-3.12.14-windows-x86_64-none\python.exe" (
  "%APPDATA%\uv\python\cpython-3.12.14-windows-x86_64-none\python.exe" server.py
  pause
  goto :eof
)
python server.py
pause
