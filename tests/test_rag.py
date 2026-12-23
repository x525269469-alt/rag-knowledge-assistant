import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import pymupdf
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

import config
from modules.document_loader import load_document, DocumentError
from modules.embedding import get_embedding
from modules.llm_client import ModelError, make_model, request
from modules.rag_chain import answer
from modules.text_splitter import split_documents
from modules.vector_store import KnowledgeBase


class MockAPI(BaseHTTPRequestHandler):
    """只返回预设响应，检查请求结构，不模拟语言推理。"""
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, data))
        if data["model"] == "bad":
            code = 401
            reply = {"error": {"message": "invalid api key"}}
        else:
            code = 200
            msg = {"role": "assistant", "content": '{"answer":"日志同步队列已满。","citations":[1]}'}
            reply = {"id": "test", "object": "chat.completion", "created": 1, "model": "mock",
                     "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}]}
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = KnowledgeBase(config.CACHE / ("验收 " + uuid4().hex))
        cls.files = [(p.name, p.read_bytes()) for p in (config.ROOT / "examples").iterdir()
                     if p.suffix in (".pdf", ".txt", ".docx")]
        cls.kb.add(cls.files)
        cls.api = HTTPServer(("127.0.0.1", 0), MockAPI)
        cls.api.calls = []
        cls.url = f"http://127.0.0.1:{cls.api.server_port}/v1"
        threading.Thread(target=cls.api.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.api.shutdown()
        cls.api.server_close()
        cls.kb.clear()

    def test_parsing(self):
        for name, raw in [("空.txt", b"  "), ("假.pdf", b"broken"), ("坏.docx", b"broken"),
                          ("程序.exe", b"hello"), ("二进制.txt", b"\x00test")]:
            with self.assertRaises(DocumentError):
                load_document(name, raw)
        pdf = pymupdf.open()
        pdf.new_page()
        with self.assertRaisesRegex(DocumentError, "OCR"):
            load_document("无文字.pdf", pdf.tobytes())
        docs = load_document("中文.txt", ("标题\n\n温度 25.5°C。" * 150).encode("gb18030"))
        chunks = split_documents(docs)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(d.page_content) <= config.CHUNK_SIZE for d in chunks))
        self.assertIn("25.5°C", chunks[0].page_content)

    def test_retrieval(self):
        self.assertEqual(len(get_embedding().embed_query("查询")), 512)
        for question, expected, page in [
                ("原始飞控日志保留多久？", "90 天", 1), ("故障码 E17 表示什么？", "队列已满", 2),
                ("技术文档发布前需要谁审批？", "质量负责人", None),
                ("新人岗前培训在哪儿举行？", "星河会议室", None),
                ("打印机更换了什么部件？", "进纸滚轮", None)]:
            doc, score = answer(self.kb, question, [])["hits"][0]
            self.assertIn(expected, doc.page_content)
            self.assertEqual(doc.metadata.get("page"), page)

    def test_refusal(self):
        calls = len(self.api.calls)
        for q in ["明天北京天气怎么样？", "员工年终奖金是多少？", "公司的股票代码是多少？"]:
            turn = answer(self.kb, q, [], make_model("dummy", self.url, "mock"))
            self.assertEqual(turn["answer"], config.NO_ANSWER)
        self.assertEqual(calls, len(self.api.calls))

    def test_api(self):
        llm = make_model("dummy", self.url, "mock")
        turn = answer(self.kb, "故障码 E17 表示什么？", [], llm)
        self.assertEqual(turn["cited"], [1])
        self.assertEqual(turn["hits"][0][0].metadata["page"], 2)
        self.assertEqual(self.api.calls[-1][0], "/v1/chat/completions")
        self.assertIn("日志同步队列已满", self.api.calls[-1][1]["messages"][-1]["content"])
        answer(self.kb, "那应该交给哪个组？", [turn] * 6, llm)
        payload = json.loads(self.api.calls[-1][1]["messages"][-1]["content"])
        self.assertEqual(len(payload["history"]), 2)
        self.assertIn("数据平台组", payload["evidence"][0]["text"])

    def test_api_errors(self):
        with self.assertRaisesRegex(ModelError, "无效"):
            request(make_model("dummy", self.url, "bad"), "ok")
        with self.assertRaises(ModelError):
            make_model("", self.url, "mock")
        with self.assertRaises(ModelError):
            make_model("dummy", "http://external.invalid", "mock")
        with self.assertRaises(ModelError):
            answer(self.kb, "故障码 E17 表示什么？", [],
                   RunnableLambda(lambda _: AIMessage(content='{"answer":"错误引用","citations":[99]}')))

    def test_management(self):
        before = self.kb.state()
        self.assertEqual(len(before["docs"]), 3)
        self.assertEqual(sum(d["count"] for d in before["docs"]), 4)
        self.assertTrue(all(s == "info" for s, _ in self.kb.add(self.files)))
        self.assertEqual(self.kb.state(), before)
        original = get_embedding().signature
        try:
            get_embedding().signature = "changed"
            with self.assertRaisesRegex(ValueError, "重建"):
                self.kb.search("文档")
        finally:
            get_embedding().signature = original
        self.kb.rebuild()
        self.assertNotEqual(self.kb.state()["collection"], before["collection"])
        self.kb.rebuild(before["docs"][0]["id"])
        self.assertEqual(len(self.kb.state()["docs"]), 2)
        self.assertTrue(all(d.metadata["source"] != before["docs"][0]["name"]
                            for d, _ in self.kb.search("文档")))
        self.kb.clear()
        self.assertFalse(self.kb.search("文档"))
        self.assertFalse(list(self.kb.uploads.iterdir()))
        self.assertEqual(self.kb.client.count_collections(), 0)
        self.kb.add(self.files)
