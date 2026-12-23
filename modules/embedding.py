"""用 ONNX Runtime 实现 LangChain Embeddings 接口。"""
import hashlib
from functools import lru_cache

import numpy as np
import onnxruntime as ort
from langchain_core.embeddings import Embeddings
from tokenizers import Tokenizer

from config import MODEL_DIR


class ChineseEmbedding(Embeddings):
    def __init__(self, folder=MODEL_DIR):
        weights = (folder / "model_quantized.onnx").read_bytes()
        vocab = (folder / "tokenizer.json").read_bytes()
        self.signature = hashlib.sha256(weights + vocab + b"cls-v1").hexdigest()
        self.tokenizer = Tokenizer.from_str(vocab.decode("utf-8"))
        self.tokenizer.enable_truncation(max_length=512, stride=48)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        # 以字节加载，避免 Windows 原生库处理中文路径时出错。
        self.session = ort.InferenceSession(weights, options, providers=["CPUExecutionProvider"])

    def embed_documents(self, texts):
        vectors = []
        for text in texts:
            encoded = self.tokenizer.encode(text)
            parts = []
            # 超长片段分窗口求均值，避免直接丢掉尾部参数。
            for window in [encoded, *encoded.overflowing]:
                arrays = {"input_ids": window.ids, "attention_mask": window.attention_mask,
                          "token_type_ids": window.type_ids}
                inputs = {i.name: np.array([arrays[i.name]], dtype=np.int64)
                          for i in self.session.get_inputs()}
                parts.append(self.session.run(None, inputs)[0][0, 0])
            vector = np.mean(parts, axis=0)
            vectors.append((vector / max(np.linalg.norm(vector), 1e-12)).tolist())
        return vectors

    def embed_query(self, text):
        return self.embed_documents(["为这个句子生成表示以用于检索相关文章：" + text])[0]


@lru_cache(maxsize=1)
def get_embedding():
    return ChineseEmbedding()
