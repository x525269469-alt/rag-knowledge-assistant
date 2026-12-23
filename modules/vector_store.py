"""单机知识库。先写新集合，成功后原子切换清单，避免重建中断损坏旧库。"""
import json
import threading
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import config
import chromadb
from langchain_chroma import Chroma

from .document_loader import DocumentError, load_document
from .embedding import get_embedding
from .text_splitter import split_documents


class KnowledgeBase:
    def __init__(self, root=config.DATA):
        self.uploads = root / "uploads"
        self.manifest = root / "metadata" / "index.json"
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.manifest.parent.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(root / "chroma_db"))
        self.lock = threading.RLock()

    def state(self):
        if not self.manifest.exists():
            return {"docs": [], "collection": None, "model": None}
        return json.loads(self.manifest.read_text(encoding="utf-8"))

    def _store(self, name, create=False):
        return Chroma(client=self.client, collection_name=name,
                      collection_metadata={"hnsw:space": "cosine"},
                      embedding_function=get_embedding(), create_collection_if_not_exists=create)

    def _path(self, doc):
        return self.uploads / (doc["id"] + Path(doc["name"]).suffix.lower())

    def _publish(self, old, docs, collection):
        state = {"docs": docs, "collection": collection,
                 "model": get_embedding().signature if docs else None}
        tmp = self.manifest.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.manifest)
        config.logger.info("index docs=%d chunks=%d", len(docs), sum(d["count"] for d in docs))
        try:
            if old["collection"]:
                self.client.delete_collection(old["collection"])
            for doc in old["docs"]:
                if doc not in docs:
                    self._path(doc).unlink(missing_ok=True)
        except Exception as exc:
            config.logger.warning("cleanup %s", type(exc).__name__)
            raise RuntimeError("索引已更新，但旧数据清理失败，请检查磁盘权限。") from exc

    def _replace(self, old, docs, new_chunks):
        if not docs:
            self._publish(old, [], None)
            return
        name = "kb_" + uuid4().hex
        store = self._store(name, create=True)
        try:
            for doc in docs:
                chunks = new_chunks.get(doc["id"])
                if chunks is None:
                    raw = self._path(doc).read_bytes()
                    if sha256(raw).hexdigest() != doc["id"]:
                        raise ValueError("原件校验失败，请检查 data/uploads。")
                    chunks = split_documents(load_document(doc["name"], raw))
                doc["count"] = len(chunks)
                for start in range(0, len(chunks), 64):
                    store.add_documents(chunks[start:start + 64])
        except Exception:
            self.client.delete_collection(name)
            raise
        self._publish(old, docs, name)

    def add(self, files):
        with self.lock:
            old = self.state()
            if old["docs"] and old["model"] != get_embedding().signature:
                raise ValueError("向量模型已变更，请先重建知识库。")
            docs = old["docs"].copy()
            seen = {d["id"] for d in docs}
            results, prepared = [], {}
            for filename, raw in files:
                name = Path(filename).name
                key = sha256(raw).hexdigest()
                if key in seen:
                    results.append(("info", f"{name} 内容重复，已跳过"))
                    continue
                if any(d["name"].casefold() == name.casefold() for d in docs):
                    results.append(("warning", f"{name} 已有同名版本，请重命名或先移除旧版"))
                    continue
                try:
                    chunks = split_documents(load_document(name, raw))
                except DocumentError as exc:
                    results.append(("warning", f"{name} · {exc}"))
                    continue
                doc = {"id": key, "name": name, "count": len(chunks)}
                self._path(doc).write_bytes(raw)
                prepared[key] = chunks
                seen.add(key)
                docs.append(doc)
                results.append(("success", f"{name} 已入库 · {len(chunks)} 个片段"))
            if prepared:
                self._replace(old, docs, prepared)
            return results

    def rebuild(self, remove_id=None):
        with self.lock:
            old = self.state()
            self._replace(old, [d for d in old["docs"] if d["id"] != remove_id], {})

    def clear(self):
        with self.lock:
            self._publish(self.state(), [], None)

    def search(self, question, k=config.TOP_K):
        with self.lock:
            state = self.state()
            if not state["docs"]:
                return []
            if state["model"] != get_embedding().signature:
                raise ValueError("模型与当前索引不匹配，请重建知识库。")
            store = self._store(state["collection"])
            matches = store.similarity_search_with_score(question, k=k)
            return [(doc, 1 - distance) for doc, distance in matches]
