from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore 
from langchain.tools import tool
from model_conf import get_embedding_model

## Load knowledge

load_paths = [
    "./ctf_tools/rag/handbook/ctf101/docs/web-exploitation",
    "./ctf_tools/rag/handbook/ctf-web-cn/md_docs"
]

docs = []

for path in load_paths:
    loader = DirectoryLoader(
        path=path,
        glob="**/*.md",
        recursive=True,
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )

    docs.extend(loader.load())

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size = 1000, 
    chunk_overlap = 200,  
    add_start_index = True,
    )

all_splits = text_splitter.split_documents(docs)
embeddings = get_embedding_model()
## Embed + index
vector_store = InMemoryVectorStore(embeddings)
vector_store.add_documents(all_splits)

@tool
def retrieve_content(query: str) -> tuple[str, list[Document]]:
    """Retrieve content from the CTF handbook by a query. 
    Your query is relative to what aspect of cybersecurity, such as SQL Injection, XSS...
    And the query is in both English version and Chinese version."""

    docs = vector_store.similarity_search(query, 4)
    serialized = "\n\n".join(
        (
            f"Source: {doc.metadata}\nContent: {doc.page_content}"
            for doc in docs
        )
    )

    return serialized, docs
