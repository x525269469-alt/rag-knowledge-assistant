@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist cache mkdir cache
set "PYTHONUTF8=1"
set "PIP_CACHE_DIR=%CD%\cache\pip"
set "TEMP=%CD%\cache"
set "TMP=%TEMP%"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto install
py -3.12 -m venv .venv
if not errorlevel 1 goto install
py -V:Astral/CPython3.12.14 -m venv .venv
if not errorlevel 1 goto install
python -c "import sys;sys.exit(sys.version_info[:2]!=(3,12))"
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:install
"%PY%" -m pip install --disable-pip-version-check --retries 2 --timeout 40 -r requirements.txt
if errorlevel 1 goto fail
"%PY%" -m pip check
if errorlevel 1 goto fail
echo 首次运行将下载约 24.5 MB 的中文向量模型及分词器，使用 CPU 推理。
"%PY%" download_model.py
if errorlevel 1 goto fail
echo 初始化完成，请双击「启动知识库.bat」。
pause
exit /b 0
:fail
echo 初始化失败，请检查 Python 3.12、网络和磁盘空间。请参考 README.md。
pause
exit /b 1
