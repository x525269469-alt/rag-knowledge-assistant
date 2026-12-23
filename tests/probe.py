"""跨进程检查，仅操作 cache 中独立的测试库。"""
import sys
from config import ROOT, CACHE
from modules.vector_store import KnowledgeBase
from modules.embedding import get_embedding

kb = KnowledgeBase(CACHE / "重启 测试库")
print("embedding", len(get_embedding().embed_query("文档")))
if "build" in sys.argv:
    print(kb.add((p.name, p.read_bytes()) for p in (ROOT / "examples").iterdir()))
for question in ["原始飞控日志保留多久？", "故障码 E17 表示什么？", "技术文档发布前需要谁审批？",
                 "新人岗前培训在哪儿举行？", "打印机更换了什么部件？", "明天北京天气怎么样？",
                 "员工年终奖金是多少？", "公司的股票代码是多少？", "飞控的最高海拔是多少？"]:
    print(question, [(d.metadata["source"], d.metadata.get("page"), round(s, 3))
                    for d, s in kb.search(question)])
