"""检索、组织上下文及校验引用。"""
import json
import re

from langchain_core.runnables import RunnableLambda
import config
from .llm_client import ModelError, request
from .prompt import PROMPT


def retrieve(kb, question, history):
    # 只在简短追问中补入上次问题，避免新话题被旧上下文干扰。
    query = question
    if history and re.search(r"^(那|它|该|此|还有|上面|这个)|呢[？?]?$", question):
        query = history[-1]["question"][:200] + " " + question
    hits = kb.search(query)
    return [(doc, score) for doc, score in hits if score >= config.MIN_SCORE]


def context(data):
    evidence = [{"id": i, "text": doc.page_content}
                for i, (doc, _) in enumerate(data["hits"], 1)]
    recent = [{"question": t["question"][:300], "answer": t["answer"][:500]}
              for t in data["history"][-config.HISTORY_TURNS:] if t["cited"]]
    return {"payload": json.dumps({"history": recent, "evidence": evidence,
                                   "question": data["question"]}, ensure_ascii=False)}


def answer(kb, question, history, model=None):
    hits = RunnableLambda(lambda q: retrieve(kb, q, history)).invoke(question)
    turn = dict(question=question, hits=hits, cited=[], answer=config.NO_ANSWER)
    if not hits:
        return turn
    if model is None:
        turn["answer"] = "仅检索原文。配置 API Key 后重新提问，即可生成回答。"
        return turn
    chain = RunnableLambda(context) | PROMPT | model
    output = request(chain, dict(question=question, hits=hits, history=history))
    try:
        obj = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", output.strip()))
        text, ids = obj["answer"].strip(), obj["citations"]
        if not isinstance(ids, list) or any(type(i) is not int or not 1 <= i <= len(hits) for i in ids):
            raise ValueError
    except (ValueError, KeyError, AttributeError, TypeError):
        raise ModelError("模型未按约定返回有效引用，请重试或更换模型。") from None
    if ids and text and config.NO_ANSWER not in text:
        turn.update(answer=text, cited=sorted(set(ids)))
    return turn
