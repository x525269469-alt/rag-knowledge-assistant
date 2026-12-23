"""可选 Edge 端到端测试。启动独立测试服务，只使用模拟资料。"""
import os
import socket
import subprocess
import time
import threading
from http.server import HTTPServer
from tests.test_rag import MockAPI
from urllib.request import urlopen

import psutil
from playwright.sync_api import sync_playwright, expect
from config import CACHE, LOGS, ROOT, NO_ANSWER


def exercise(page):
    page.set_default_timeout(30000)
    page.get_by_text("想从资料里了解什么？").wait_for()
    button = lambda name: page.get_by_role("button", name=name, exact=True)
    if button("清空").is_enabled():
        button("清空").click()
        button("确认清空").click()
        expect(button("清空")).to_be_disabled(timeout=20000)
    page.wait_for_timeout(500)
    page.screenshot(path=str(CACHE / "home.png"))
    paths = [str(p) for p in (ROOT / "examples").iterdir() if p.suffix in (".docx", ".txt", ".pdf")]
    page.locator('input[type="file"]').first.set_input_files(paths)
    button("构建知识库").click()
    page.get_by_text("已入库　3 份", exact=True).wait_for()
    page.get_by_text("故障码 E17 表示什么？").first.click()
    page.get_by_text("仅检索原文", exact=False).first.wait_for()
    page.get_by_text("第 2 页", exact=False).first.click()
    page.get_by_text("日志同步队列已满", exact=False).first.wait_for()
    page.wait_for_timeout(500)
    page.screenshot(path=str(CACHE / "retrieval.png"), full_page=True)
    print("上传、构建、原文与页码通过", flush=True)
    box = page.locator("textarea").last
    box.fill("明天北京天气怎么样？")
    box.press("Enter")
    page.get_by_text(NO_ANSWER).wait_for()
    button("清空对话").click()
    expect(button("清空对话")).to_be_disabled(timeout=10000)
    button("重建").click()
    button("确认重建").click()
    page.get_by_text("已重建", exact=True).wait_for()
    button("清空").click()
    page.get_by_role("dialog").get_by_role("button", name="取消", exact=True).click()
    page.get_by_role("dialog").wait_for(state="hidden")
    expect(button("清空")).to_be_enabled()
    button("清空").click()
    button("确认清空").click()
    expect(button("清空")).to_be_disabled(timeout=20000)
    button("导入 3 份模拟资料").click()
    page.get_by_text("已入库　3 份", exact=True).wait_for()
    page.get_by_text("模型与 API 设置", exact=True).click()
    page.locator('input[type="password"]').fill("dummy")
    page.locator('input[type="password"]').press("Enter")
    page.get_by_text("在线问答", exact=False).first.wait_for()
    button("测试连接").click()
    page.get_by_text("连接成功", exact=True).wait_for()
    page.get_by_text("故障码 E17 表示什么？").first.click()
    page.get_by_text("引用 1", exact=False).first.wait_for()
    page.get_by_text("日志同步队列已满。", exact=True).wait_for()
    print("模拟接口连接、问答与引用通过")
    button("清空").click()
    button("确认清空").click()
    expect(button("清空")).to_be_disabled(timeout=20000)
    print("拒答、清对话、重建、取消、清库和模拟资料导入通过")


def main():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = str(s.getsockname()[1])
    url = "http://127.0.0.1:" + port
    api = HTTPServer(("127.0.0.1", 0), MockAPI)
    api.calls = []
    threading.Thread(target=api.serve_forever, daemon=True).start()
    env = dict(os.environ, RAG_UI_TEST="1", STREAMLIT_SERVER_PORT=port,
               DEEPSEEK_BASE_URL=f"http://127.0.0.1:{api.server_port}/v1",
               DEEPSEEK_MODEL="mock",
               STREAMLIT_SERVER_HEADLESS="true", DEEPSEEK_API_KEY="")
    with (LOGS / "browser.log").open("w", encoding="utf8") as log:
        server = subprocess.Popen(["cmd.exe", "/d", "/c", "启动知识库.bat"], cwd=ROOT,
                                  env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    if urlopen(url + "/_stcore/health", timeout=1).status == 200:
                        break
                except OSError:
                    time.sleep(0.5)
                if server.poll() is not None:
                    raise RuntimeError("启动失败，查看 logs/browser.log")
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="msedge", headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 960})
                page.goto(url)
                try:
                    exercise(page)
                except Exception:
                    print(page.locator("body").inner_text()[:1500])
                    page.screenshot(path=str(CACHE / "error.png"))
                    raise
                finally:
                    browser.close()
        finally:
            api.shutdown()
            api.server_close()
            if server.poll() is None:
                for child in reversed(psutil.Process(server.pid).children(recursive=True)):
                    try:
                        child.terminate()
                    except psutil.NoSuchProcess:
                        pass
                server.terminate()


if __name__ == "__main__":
    main()
