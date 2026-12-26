# 企业智能知识库助手

在 Windows 本地检索中文 PDF、Word 和 TXT 文档。输入故障码或业务问题，可以展开命中段落，核对文件名、原文和 PDF 页码。配置 DeepSeek 或兼容接口后，可基于这些段落生成带引用的回答。

**Python 3.12 · LangChain · Chroma · BGE · ONNX Runtime · Streamlit**

[下载 v1.0.0 源码](https://github.com/x525269469-alt/rag-knowledge-assistant/releases/tag/v1.0.0) · [模拟资料](examples/) · [测试记录](docs/测试结果.md) · [源码导读](docs/项目源码阅读指南.md)

**体验引用溯源**　先问「故障码 E17 表示什么？」，展开来源并核对手册第 2 页。再问「员工年终奖金是多少？」，观察系统在缺少依据时如何处理。两次检索均可离线完成，首次初始化需要联网。

![在飞控手册第 2 页查到 E17 故障原因和工单处理信息](docs/retrieval.png)

## 用示例资料试一次

1. 下载源码并解压，在 Windows x64 上安装 Python 3.12，建议勾选 Python Launcher。
2. 双击 **初始化环境.bat**。脚本在项目内创建 `.venv`，安装依赖，下载并校验约 24.5 MB 的中文向量模型和分词器。只需 CPU。
3. 双击 **启动知识库.bat**，保留终端窗口。如果浏览器未打开，访问终端中的地址，默认是 [127.0.0.1:8501](http://127.0.0.1:8501)。
4. 点击 **导入 3 份模拟资料**，或拖入自己的文件并点击 **构建知识库**。选择问题，展开来源核对原文。

示例资料中的设备与流程均为虚构。无需 API Key 即可完成本地检索。

| 示例问题 | 可核对的原文信息 | 来源 |
| --- | --- | --- |
| 故障码 E17 表示什么？ | 日志同步队列已满 | 云梭 X7 数据手册，第 2 页 |
| 那应该交给哪个组？ | 数据平台组，附上批次号和错误截图 | 同一手册，第 2 页 |
| 技术文档发布前需要谁审批？ | 研发负责人和质量负责人共同审批 | 技术文件管理规范 |
| 新人岗前培训在哪儿举行？ | 星河会议室 | 培训与报修记录 |
| 员工年终奖金是多少？ | 示例库没有相关依据，系统提示无法回答 | 无 |

## 开启生成式问答

在侧边栏 **模型与 API 设置** 中填写密钥、接口地址和模型名，点击 **测试连接**。也可把 `.env.example` 复制为 `.env`，填写 `DEEPSEEK_API_KEY` 并重启。使用其他服务时需兼容 OpenAI Chat Completions，支持按提示返回 JSON。测试连接可能产生费用。

**数据边界**　解析、分块、向量化和检索均在本地完成。在线问答会将问题、命中原文及最近两轮内有引用的历史问答发送至所选服务。请先确认资料可外发。原件与索引以明文保存在 `data/`，请勿分享该目录或私有配置。

## 工作原理

```mermaid
flowchart LR
  A[PDF / DOCX / TXT] --> B[提取文本和来源]
  B --> C[递归分块]
  C --> D[BGE 文档向量]
  D --> E[(本地 Chroma)]
  F[问题与追问] --> G[BGE 查询向量]
  G --> E
  E --> H[Top-K 与相似度过滤]
  H -->|证据不足| I[提示无法回答]
  H -->|本地检索| J[展示原文]
  H -->|开启在线问答| K[LangChain 组织上下文]
  K --> L[模型返回回答与引用编号]
  L --> M[校验编号并关联本地来源]
```

- **来源追溯**　PDF 按物理页提取，DOCX 与 TXT 使用片段编号。模型只返回引用编号，界面从检索结果读取文件名与页码。编号有效仍需核对内容是否支持结论。
- **索引维护**　按文件内容哈希去重。更新时先构建新集合，再切换清单并清理旧集合。模型指纹变化时提示重建。
- **检索配置**　默认块长 440 字、重叠 80 字、Top-K 为 4、最低余弦相似度 0.49。可在 `config.py` 中调整。阈值来自示例资料，实际使用前建议用业务问题集重新评估。

## 开发与测试

在项目根目录打开 PowerShell。下列测试使用独立测试库和本地模拟 HTTP 服务，无需真实密钥。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m tests.probe build
.\.venv\Scripts\python.exe -m tests.probe
```

[测试结果与浏览器复测步骤](docs/测试结果.md) · [技术原理](docs/项目技术原理说明.md) · [源码导航](docs/项目源码阅读指南.md) · [模拟资料](examples/)

| 位置 | 负责的功能 |
| --- | --- |
| `app.py`、`style.css` | 文档管理、会话、引用展示 |
| `modules/document_loader.py`、`text_splitter.py` | 解析、清洗、分块和元数据 |
| `modules/embedding.py`、`vector_store.py` | 本地推理、持久化、检索和索引更新 |
| `modules/rag_chain.py`、`prompt.py`、`llm_client.py` | 上下文、模型调用与引用校验 |
| `download_model.py`、`config.py` | 模型校验、路径与运行参数 |

## 使用限制与排查

- 面向单机单用户和小型资料库。更新会重新向量化全库，请避免多个实例同时操作。停服后可整体备份 `data/`。
- 单文件上限 20 MB，扫描件请先 OCR，加密 PDF 需先解密。TXT 推荐 UTF-8，DOCX 支持正文和基础表格。
- 初始化失败时检查 Python 3.12、PyPI 与 Hugging Face 的网络连接。分块规则或向量模型变化后需重启并点击 **重建**。
- 连接失败时核对密钥、余额、接口地址及模型名。当前自动化测试使用模拟响应，真实在线回答质量需单独评估。

## 依赖与模型来源

[LangChain 递归分块](https://docs.langchain.com/oss/python/integrations/splitters/recursive_text_splitter) · [Chroma 集成](https://docs.langchain.com/oss/python/integrations/vectorstores/chroma) · [ChatOpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai) · [DeepSeek API](https://api-docs.deepseek.com/zh-cn/)

中文模型采用 [BAAI/bge-small-zh-v1.5](https://huggingface.co/BAAI/bge-small-zh-v1.5) 的 [Xenova ONNX 量化版](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/main/onnx)。仓库不分发模型权重。使用及分发时请核对模型和依赖各自的许可证，包括 PyMuPDF。
