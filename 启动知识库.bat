@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto missing
"%PY%" -c "from modules.vector_store import KnowledgeBase; from modules.llm_client import make_model; import streamlit; from modules.embedding import get_embedding; get_embedding()"
if errorlevel 1 goto missing
echo 正在启动企业智能知识库助手，关闭此窗口将停止服务。
"%PY%" -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0
:missing
echo 环境、依赖或本地向量模型缺失，请先运行「初始化环境.bat」。
goto error
:failed
echo 启动失败，请检查上方提示和端口占用情况。
:error
pause
exit /b 1
