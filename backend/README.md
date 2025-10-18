@"
# RAG Chat (Nuxt 3 + FastAPI + WebSocket + OpenAI)

## Requisitos
- Python 3.11+ (Windows: activa venv)
- Node 18+ / 20+
- Cuenta de OpenAI con billing

## Backend (FastAPI)
```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate   # (Windows)
pip install -r requirements.txt  # si no existe: pip install fastapi "uvicorn[standard]" python-dotenv pypdf chromadb openai
copy .env.example .env
# edita .env y coloca tu OPENAI_API_KEY
python -m uvicorn app.main:app --reload --port 8000


## Frontend
cd frontend
npm install
copy .env.example .env
npm run dev
