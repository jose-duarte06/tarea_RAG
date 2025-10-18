import re, io, os
from typing import List, Dict, Union, IO
from pypdf import PdfReader
from collections import Counter

_STOP_ES = {
    "el","la","los","las","un","una","unos","unas","y","o","u","de","del","al","a","que","en","es","son","para",
    "por","con","como","se","su","sus","lo","le","les","más","menos","muy","ya","no","sí","si",
    "este","esta","estos","estas","ese","esa","esos","esas","aquel","aquella","aquellos","aquellas","sobre",
    "entre","cuando","donde","qué","cual","cuales","cuál","cuáles","quién","quienes","quiénes","cuanto","cuánta",
    "cuántos","cuantas","cuántas","debe","deben","ser","estar","haber","hay","tiene","tienen"
}

def _clean_spaces(s: str) -> str:
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n\n", s)
    return s.strip()

def _as_readable_stream(data: Union[bytes, str, IO[bytes]]):
    """
    Acepta bytes, path (str) o file-like -> retorna un stream binario listo para PdfReader.
    """
    if hasattr(data, "read"):
        return data  # file-like
    if isinstance(data, (bytes, bytearray)):
        return io.BytesIO(data)
    if isinstance(data, str):
        # si es ruta de archivo, ábrela en binario
        if os.path.exists(data):
            return open(data, "rb")
        # como último recurso: interpreta string como bytes utf-8 (evita crash)
        return io.BytesIO(data.encode("utf-8", "ignore"))
    # fallback
    raise TypeError(f"Unsupported data type for PDF input: {type(data)}")

def pdf_to_text(file_input: Union[bytes, str, IO[bytes]]) -> str:
    stream = _as_readable_stream(file_input)
    reader = PdfReader(stream)
    pages = []
    for p in reader.pages:
        txt = p.extract_text() or ""
        pages.append(txt)
    if hasattr(stream, "close"):
        try: stream.close()
        except: pass
    return _clean_spaces("\n".join(pages))

def chunk_text(text: str, chunk_chars: int = 800, overlap: int = 200) -> List[str]:
    if not text:
        return []
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_chars, n)
        chunks.append(text[start:end])
        if end == n:
            break
        start = max(0, end - overlap)
    return chunks

def _guess_title_from_first_page(first_page_text: str) -> str | None:
    lines = [l.strip() for l in first_page_text.splitlines() if l.strip()]
    lines = lines[:20]
    candidates = []
    for l in lines:
        if 5 <= len(l) <= 120:
            caps = sum(1 for w in l.split() if w[:1].isupper())
            allcaps = sum(1 for ch in l if ch.isalpha() and ch.isupper())
            punct = sum(1 for ch in l if ch in ",.;:!?")
            score = caps + allcaps * 0.2 - punct * 0.5
            candidates.append((score, l))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]

def _top_keywords(text: str, k: int = 12):
    words = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,}", text.lower())
    words = [w for w in words if w not in _STOP_ES]
    freq = Counter(words)
    return [w for w, _ in freq.most_common(k)]

def build_doc_profile(file_input: Union[bytes, str, IO[bytes]], filename: str) -> Dict:
    stream = _as_readable_stream(file_input)
    reader = PdfReader(stream)

    meta_title = ""
    try:
        meta = reader.metadata or {}
        mt = getattr(meta, "title", None)
        if isinstance(mt, str):
            meta_title = mt.strip()
    except Exception:
        pass

    first_page_text = ""
    try:
        first_page_text = (reader.pages[0].extract_text() or "").strip()
    except Exception:
        pass

    title_guess = _guess_title_from_first_page(first_page_text) or meta_title or os.path.splitext(filename)[0]

    # texto completo (limpio) para keywords
    full_text = []
    for p in reader.pages:
        t = p.extract_text() or ""
        full_text.append(t)
    full_text = _clean_spaces("\n".join(full_text))
    keywords = _top_keywords(full_text, k=12)

    if hasattr(stream, "close"):
        try: stream.close()
        except: pass

    return {
        "filename": filename,
        "title_meta": meta_title or None,
        "title_guess": title_guess,
        "keywords": keywords,
        "first_page_preview": (first_page_text[:600] + ("..." if len(first_page_text) > 600 else "")),
    }
