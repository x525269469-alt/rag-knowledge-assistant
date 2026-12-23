"""仅初始化时运行。固定版本和文件摘要，支持已下载文件复用。"""
import hashlib
from pathlib import Path
from urllib.request import urlopen

DEST = Path(__file__).resolve().parent / "models" / "bge-small-zh-v1.5"
REV = "75c43b069aac4d136ba6bc1122f995fedcfd2781"
FILES = {
    "tokenizer.json": "cdb3043fc938fc918c06e66cf704c2ba58f88747",
    "onnx/model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
}


def digest(data, expected):
    if len(expected) == 40:  # Git blob ID
        return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    return hashlib.sha256(data).hexdigest()


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = DEST / Path(name).name
        if path.exists() and digest(path.read_bytes(), expected) == expected:
            continue
        print("下载", name, flush=True)
        url = f"https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/{REV}/{name}"
        with urlopen(url, timeout=90) as response:
            data = response.read(26_000_000)
        if digest(data, expected) != expected:
            raise ValueError(f"{name} 校验失败，请重新初始化")
        path.write_bytes(data)
        print(path.name, len(data))


if __name__ == "__main__":
    main()
