"""Streamlit 入口，使用 streamlit run app.py 启动。"""
import os

import config as cfg
import streamlit as st

from modules.embedding import get_embedding
from modules.llm_client import make_model, request, ModelError
from modules.rag_chain import answer
from modules.vector_store import KnowledgeBase

st.set_page_config(page_title="企业智能知识库助手", page_icon=":material/auto_stories:",
                   layout="wide", initial_sidebar_state="expanded")
st.html("<style>" + (cfg.ROOT / "style.css").read_text(encoding="utf-8") + "</style>")


@st.cache_resource
def library():
    # 浏览器自动化只操作独立的演示库。
    return KnowledgeBase(cfg.CACHE / "浏览器测试库" if os.getenv("RAG_UI_TEST") == "1" else cfg.DATA)


def show_error(exc):
    cfg.logger.warning("ui error %s", type(exc).__name__)
    if isinstance(exc, ModelError):
        st.error(str(exc))
    elif isinstance(exc, FileNotFoundError):
        st.error("模型或文档原件缺失，请检查 models 和 data/uploads。")
    elif isinstance(exc, ValueError) and str(exc).startswith(("向量模型", "模型与", "原件", "分块")):
        st.error(str(exc))
    elif isinstance(exc, RuntimeError) and str(exc).startswith("索引已更新"):
        st.warning(str(exc))
    else:
        st.error("处理失败，请检查磁盘空间、索引和环境配置。错误类型为 " + type(exc).__name__)


def refresh(messages):
    st.session_state.messages = messages
    st.session_state.turns = []
    st.session_state.upload_id += 1
    st.rerun()


@st.dialog("确认操作")
def confirm(action, doc=None):
    if action == "清空":
        st.warning("将删除库中所有原件、向量和当前对话，无法撤销。")
    elif doc:
        st.text(f"将移除 {doc['name']} 及其索引，并重建剩余资料。")
    else:
        st.write("将从现有原件重新解析和向量化，并清除当前对话。")
    left, right = st.columns(2)
    if left.button("取消", width="stretch"):
        st.rerun()
    if right.button("确认" + action, type="primary", width="stretch"):
        try:
            with st.spinner("正在更新知识库…"):
                if action == "清空":
                    kb.clear()
                else:
                    kb.rebuild(doc["id"] if doc else None)
            refresh([("success", f"已{action}")])
        except Exception as exc:
            show_error(exc)


def render_turn(turn):
    with st.chat_message("user"):
        st.text(turn["question"])
    with st.chat_message("assistant", avatar=":material/auto_stories:"):
        st.text(turn["answer"])
        for i, (doc, score) in enumerate(turn["hits"], 1):
            m = doc.metadata
            page = f" · 第 {m['page']} 页" if "page" in m else ""
            tag = "引用" if i in turn["cited"] else "检索"
            title = f"{tag} {i}　{m['source']}{page} · 片段 {m['chunk']}"
            # 避免文件名、原文或模型输出在浏览器中被当作外部图片链接。
            with st.expander(title.replace("[", "［").replace("]", "］")):
                st.text(doc.page_content)
                st.caption(f"余弦相似度 {score:.3f} · 相似度仅用于检索排序")


st.session_state.setdefault("turns", [])
st.session_state.setdefault("upload_id", 0)
try:
    kb = library()
    state = kb.state()
    docs = state["docs"]
    mismatch = bool(docs) and state["model"] != get_embedding().signature
except Exception as exc:
    show_error(exc)
    st.stop()

with st.sidebar:
    st.html('<div class="brand"><b>知</b><div>企业智能知识库助手<small>RAG Knowledge Assistant</small></div></div>')
    with st.expander("模型与 API 设置", icon=":material/tune:"):
        key = st.text_input("API Key", type="password", placeholder="留空可本地检索",
                            help="会话输入优先，留空读取 .env 或环境变量。") or cfg.API_KEY
        url = st.text_input("Base URL", cfg.BASE_URL)
        model = st.text_input("模型名称", cfg.MODEL)
        st.caption("测试将发送简短请求，可能产生费用。仅使用可信的接口。")
        if key == cfg.API_KEY and key and url.strip() != cfg.BASE_URL:
            st.warning("地址已更改，请手动填写对应密钥。")
            key = ""
        if st.button("测试连接", icon=":material/link:", width="stretch"):
            try:
                with st.spinner("正在连接…"):
                    request(make_model(key, url, model), "只回答 OK")
                st.success("连接成功")
            except Exception as exc:
                show_error(exc)
    st.subheader("文档管理")
    files = st.file_uploader("上传文档", ["pdf", "txt", "docx"], accept_multiple_files=True,
                             label_visibility="collapsed", key=f"files{st.session_state.upload_id}")
    st.caption("PDF、TXT、DOCX　·　单个文件最多 20 MB")
    build = st.button("构建知识库", icon=":material/add_circle:", type="primary",
                      width="stretch", disabled=not files or mismatch)
    demo = not docs and st.button("导入 3 份模拟资料", width="stretch", icon=":material/science:")
    if build or demo:
        try:
            with st.spinner("解析文档并建立本地向量索引…"):
                items = ([(p.name, p.read_bytes()) for p in sorted((cfg.ROOT / "examples").glob("*"))
                          if p.suffix.lower() in {".pdf", ".docx", ".txt"}] if demo else
                         [(f.name, f.getvalue()) for f in files])
                results = kb.add(items)
            refresh(results)
        except Exception as exc:
            show_error(exc)
    for level, msg in st.session_state.pop("messages", []):
        getattr(st, level)(msg.replace("[", "［").replace("]", "］"))
    st.divider()
    count = sum(d["count"] for d in docs)
    st.markdown(f"**已入库　{len(docs)} 份**　 ·　 {count} 个片段")
    if docs:
        with st.container(height="content" if len(docs) < 5 else 255):
            for d in docs:
                label, remove = st.columns([5, 1], vertical_alignment="center")
                label.text(d["name"])
                label.caption(f"已索引 · {d['count']} 个片段")
                if remove.button(":material/close:", key=d["id"], help="删除此文档"):
                    confirm("移除", d)
    else:
        st.caption("尚未添加文档")
    l, r = st.columns(2)
    if l.button("重建", icon=":material/refresh:", width="stretch", disabled=not docs):
        confirm("重建")
    if r.button("清空", icon=":material/delete:", width="stretch", disabled=not docs):
        confirm("清空")

head, reset = st.columns([4, 1], vertical_alignment="center")
head.title("知识问答")
if reset.button("清空对话", icon=":material/delete_sweep:", disabled=not st.session_state.turns):
    st.session_state.turns = []
    st.rerun()
status = "需重建" if mismatch else ("可检索" if docs else "等待导入")
mode = "在线问答" if key else "仅本地检索"
st.caption(f"●  {status}　 /　 {len(docs)} 份文档　 /　 {count} 个片段　 /　 {mode}")
st.divider()
if mismatch:
    st.warning("向量模型已变更。请在左侧重建知识库后再提问。")
suggestion = None
if not st.session_state.turns:
    st.html('<div class="welcome"><span>✦</span><h2>想从资料里了解什么？</h2></div>')
    if not docs:
        st.markdown("上传企业文档，或从左侧导入模拟资料，体验从提问到核对原文的过程。")
        cols = st.columns(3)
        for col, icon, title, subtitle in zip(cols, ["upload_file", "search", "fact_check"],
                ["添加资料", "提出问题", "核对依据"],
                ["拖入手册、规范或记录", "用自然语言搜索相关段落", "展开来源查看页码和原文"]):
            with col.container(border=True):
                st.markdown(f":blue[:material/{icon}:]　**{title}**")
                st.caption(subtitle)
    elif not mismatch:
        st.caption("可以试试这些问题" if any((cfg.ROOT / "examples" / d["name"]).is_file() for d in docs)
                   else "输入问题，查找文档中的具体信息。")
        for name, q in [("云梭 X7 数据手册.pdf", "故障码 E17 表示什么？"),
                        ("技术文件管理规范.docx", "技术文档发布前需要谁审批？"),
                        ("培训与报修记录.txt", "新员工培训在哪里举行？")]:
            if any(d["name"] == name for d in docs) and st.button(q, icon=":material/arrow_outward:"):
                suggestion = q
for turn in st.session_state.turns:
    render_turn(turn)
st.caption("在线问答会向所选接口发送问题、检索片段及最近两轮相关对话。请先确认资料可外发。"
           if key else "当前仅在本机检索原文。可在左侧「模型与 API 设置」填写密钥，开启在线问答。")
question = st.chat_input("输入与文档相关的问题…" if docs else "请先在左侧添加文档",
                         max_chars=1000, disabled=not docs or mismatch) or suggestion
if question and question.strip():
    try:
        with st.spinner("检索资料并生成回答…" if key else "正在检索本地资料…"):
            llm = make_model(key, url, model) if key else None
            result = answer(kb, question.strip(), st.session_state.turns, llm)
        st.session_state.turns.append(result)
        st.rerun()
    except Exception as exc:
        show_error(exc)
