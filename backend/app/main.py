import os, json, re, traceback
from fastapi import FastAPI, WebSocket, UploadFile, File, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from openai import OpenAI

from .utils import ensure_dir
from .parser import pdf_to_text, chunk_text, build_doc_profile
from .rag import add_document_chunks, add_doc_profile, retrieve

load_dotenv()

UPLOAD_DIR  = os.getenv("UPLOAD_DIR", "./uploads")
CHUNKS_DIR  = os.getenv("CHUNKS_DIR", "./storage/chunks")
SIM_THRESHOLD = float(os.getenv("SIM_THRESHOLD", "0.60"))
CHAT_MODEL  = os.getenv("CHAT_MODEL", "gpt-4o-mini")
FALLBACK    = "No poseo información sobre ese tema en el documento cargado."

ensure_dir(UPLOAD_DIR)
ensure_dir(CHUNKS_DIR)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"]
)

def _is_title_or_topic(q: str) -> bool:
    ql = (q or "").lower()
    pats = [
        r"c[uú]al es el t[ií]tulo",
        r"t[ií]tulo del (pdf|archivo|documento)",
        r"de qu[eé] trata",
        r"cu[aá]l es el tema",
        r"tema principal",
        r"resumen general",
    ]
    return any(re.search(p, ql) for p in pats)

@app.get("/health")
def health():
    return {"ok": True, "service": "ws-rag-stream", "threshold": SIM_THRESHOLD}

@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        return {"ok": False, "error": "Solo se permiten archivos PDF."}

    dest_path = os.path.join(UPLOAD_DIR, file.filename)
    content = await file.read()
    with open(dest_path, "wb") as f:
        f.write(content)

    try:
        text = pdf_to_text(content)  # acepta bytes/ruta/stream
        chunks = chunk_text(text, chunk_chars=800, overlap=200)

        json_path = os.path.join(CHUNKS_DIR, f"{file.filename}.json")
        with open(json_path, "w", encoding="utf-8") as jf:
            json.dump({"filename": file.filename, "num_chunks": len(chunks), "chunks": chunks},
                      jf, ensure_ascii=False, indent=2)

        indexed = add_document_chunks(file.filename, chunks)

        profile = build_doc_profile(content, file.filename)  # acepta bytes/ruta/stream
        meta_path = os.path.join(CHUNKS_DIR, f"{file.filename}.meta.json")
        with open(meta_path, "w", encoding="utf-8") as mf:
            json.dump(profile, mf, ensure_ascii=False, indent=2)
        add_doc_profile(file.filename, profile)

        return {
            "ok": True,
            "filename": file.filename,
            "bytes": len(content),
            "chunks": len(chunks),
            "indexed": indexed,
            "profile": profile,
        }

    except Exception as e:
        print("UPLOAD ERROR:", traceback.format_exc())
        return JSONResponse(status_code=400, content={
            "ok": False,
            "error": f"Error procesando PDF: {str(e)}"
        })

@app.websocket("/ws")
async def chat_ws(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            data = await ws.receive_json()
            question = (data.get("question") or "").strip()
            if not question:
                await ws.send_json({"type": "error", "message": "Pregunta vacía"})
                continue

            try:
                hits = retrieve(question, top_k=4)
            except Exception as e:
                await ws.send_json({"type":"error","message":f"RAG error: {e}"})
                continue

            best_sim = max([s for _, s, _, _ in hits], default=0.0)
            dyn_threshold = min(SIM_THRESHOLD, 0.55) if _is_title_or_topic(question) else SIM_THRESHOLD

            if best_sim < dyn_threshold:
                await ws.send_json({"type":"start"})
                await ws.send_json({"type":"token","delta":FALLBACK})
                await ws.send_json({"type":"end"})
                continue

            context = "\n\n".join([doc for doc, _, _, _ in hits])
            sources = []
            for _, sim, meta, _id in hits:
                item = {"sim": sim}
                if isinstance(meta, dict):
                    item["source"] = meta.get("source")
                    item["chunk"] = meta.get("chunk")
                else:
                    item["meta"] = meta
                sources.append(item)

            system = (
                "Eres un asistente que responde EXCLUSIVAMENTE usando el documento cargado. "
                f"Si la respuesta no está en el documento, di exactamente: {FALLBACK}"
            )
            user = (
                f"Contexto del documento (fragmentos relevantes):\n{context}\n\n"
                f"Pregunta: {question}\n"
                "Responde de forma clara, breve y fiel al texto."
            )

            stream = client.chat.completions.create(
                model=CHAT_MODEL,
                messages=[{"role":"system","content":system},
                          {"role":"user","content":user}],
                stream=True,
            )
            await ws.send_json({"type":"start", "sources": sources})
            for ev in stream:
                delta = ev.choices[0].delta.content or ""
                if delta:
                    await ws.send_json({"type":"token","delta":delta})
            await ws.send_json({"type":"end"})
    finally:
        await ws.close()
