"""项目路径与默认参数。仅影响当前进程。"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", interpolate=False)
DATA = ROOT / "data"
MODEL_DIR = ROOT / "models" / os.getenv("EMBEDDING_DIR", "bge-small-zh-v1.5")
CACHE = ROOT / "cache"
LOGS = ROOT / "logs"
for directory in (CACHE, LOGS):
    directory.mkdir(exist_ok=True)
os.environ["HF_HOME"] = str(CACHE / "huggingface")
os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"
logger = logging.getLogger("knowledge")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.FileHandler(LOGS / "app.log", encoding="utf-8"))
    logger.propagate = False

API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")
CHUNK_SIZE = 440
OVERLAP = 80
TOP_K = 4
MIN_SCORE = 0.49
HISTORY_TURNS = 2
MAX_MB = 20
NO_ANSWER = "当前知识库中未找到足够的相关资料，无法依据现有文档进行回答。"
