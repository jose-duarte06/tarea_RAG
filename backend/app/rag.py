import os
import chromadb
from openai import OpenAI

CHROMA_DIR = os.getenv("CHROMA_DIR", "./storage/chroma")
EMBED_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

# Chroma persistente
chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = chroma_client.get_or_create_collection(
    name="docs",
    metadata={"hnsw:space": "cosine"}
)

def get_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        raise RuntimeError("Falta OPENAI_API_KEY en .env para recuperar/embeder.")
    return OpenAI(api_key=api_key)

def embed_texts(texts: list[str]) -> list[list[float]]:
    client = get_client()
    resp = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]

def add_document_chunks(filename: str, chunks: list[str]) -> int:
    if not chunks:
        return 0
    ids = [f"{filename}-{i}" for i in range(len(chunks))]
    embs = embed_texts(chunks)
    metas = [{"source": filename, "chunk": i} for i in range(len(chunks))]
    collection.add(documents=chunks, embeddings=embs, metadatas=metas, ids=ids)
    return len(chunks)

def add_doc_profile(filename: str, profile: dict):
    """Indexa un 'chunk' especial con metainfo del documento (título/tema/keywords)."""
    doc = (
        f"[PROFILE]\n"
        f"FILENAME: {filename}\n"
        f"TITLE: {profile.get('title_guess')}\n"
        f"KEYWORDS: {', '.join(profile.get('keywords', []))}\n"
        f"FIRST_PAGE_PREVIEW:\n{profile.get('first_page_preview','')}\n"
    )
    ids = [f"{filename}::profile"]
    embs = embed_texts([doc])
    metas = [{"source": filename, "chunk": "profile"}]
    collection.add(documents=[doc], embeddings=[embs[0]], metadatas=metas, ids=ids)

def retrieve(query: str, top_k: int = 4):
    client = get_client()
    q_emb = client.embeddings.create(model=EMBED_MODEL, input=[query]).data[0].embedding
    res = collection.query(
        query_embeddings=[q_emb],
        n_results=top_k,
        include=["documents", "distances", "metadatas"],  # 'ids' no va en include
    )
    docs  = res.get("documents", [[]])[0]
    dists = res.get("distances", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    ids   = res.get("ids", [[]])[0]  # algunas versiones lo devuelven igual

    sims = [1 - d for d in dists]
    items = list(zip(docs, sims, metas, ids))
    items.sort(key=lambda x: x[1], reverse=True)
    return items
