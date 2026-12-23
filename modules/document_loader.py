"""从内存提取纯文本。DOCX 不执行宏，不访问外部链接。"""
import re
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pymupdf
from docx import Document as WordFile
from docx.table import Table
from langchain_core.documents import Document

from config import MAX_MB


class DocumentError(ValueError):
    pass


def decode_txt(data):
    codecs = ("utf-16",) if data.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-8-sig", "gb18030")
    for codec in codecs:
        try:
            text = data.decode(codec)
            if not re.search(r"[\x00-\x08\x0e-\x1f]", text):
                return text
        except UnicodeError:
            continue
    raise DocumentError("无法识别文本，请另存为 UTF-8 的 TXT 文件。")


def clean(text):
    lines = [re.sub(r"[ \t\u3000]+", " ", line).strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def load_document(name, data):
    if not data or len(data) > MAX_MB * 1024**2:
        raise DocumentError(f"文件为空或超过 {MAX_MB} MB。")
    suffix = Path(name).suffix.lower()
    docs = []

    def append(text, **metadata):
        if content := clean(text):
            docs.append(Document(page_content=content, metadata={"source": name, **metadata}))

    try:
        if suffix == ".txt":
            append(decode_txt(data))
        elif suffix == ".pdf":
            if b"%PDF-" not in data[:1024]:
                raise DocumentError("PDF 文件头无效。")
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise DocumentError("请先解除 PDF 密码保护。")
                for page in pdf:
                    append(page.get_text(sort=True), page=page.number + 1)
            if not docs:
                raise DocumentError("PDF 无可提取文字，暂不支持扫描件，请先进行 OCR。")
        elif suffix == ".docx":
            with ZipFile(BytesIO(data)) as archive:
                if sum(i.file_size for i in archive.infolist()) > 100 * 1024**2:
                    raise DocumentError("Word 解压后超过 100 MB，请拆分文件。")
            lines = []
            for item in WordFile(BytesIO(data)).iter_inner_content():
                if isinstance(item, Table):
                    lines.extend(" | ".join(c.text for c in row.cells) for row in item.rows)
                else:
                    lines.append(item.text)
            append("\n".join(lines))
        else:
            raise DocumentError("只支持 PDF、TXT 和 DOCX。")
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError("文件解析失败，请检查格式、密码或文件是否损坏。") from exc
    if not docs:
        raise DocumentError("文档未包含有效文字。")
    return docs
