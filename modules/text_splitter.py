from langchain_text_splitters import RecursiveCharacterTextSplitter

import config


def split_documents(docs):
    if not 0 <= config.OVERLAP < config.CHUNK_SIZE:
        raise ValueError("分块重叠需非负且小于分块大小。")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE, chunk_overlap=config.OVERLAP,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        keep_separator="end",
    )
    chunks = splitter.split_documents(docs)
    for index, chunk in enumerate(chunks, 1):
        chunk.metadata["chunk"] = index
    return chunks
