import os
import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer

QDRANT_PATH = "data/qdrant_db"
COLLECTION_NAME = "texi_kpis"
EMBED_MODEL = "all-MiniLM-L6-v2"
OLLAMA_URL = "http://localhost:11434/api/generate"
LLM_MODEL = "qwen2.5:1.5b"

app = FastAPI(title="NYC Taxi KPI RAG API")
embedder = SentenceTransformer(EMBED_MODEL)
qdrant = QdrantClient(path=QDRANT_PATH)


class AskRequest(BaseModel):
    question: str
    top_k: int = 5


def retrieve_context(question: str, top_k: int):
    if not os.path.exists(QDRANT_PATH) or not qdrant.collection_exists(COLLECTION_NAME):
        raise HTTPException(
            status_code=404,
            detail="Qdrant collection not found. Run initialization script first.",
        )

    q_vec = embedder.encode(question, show_progress_bar=False).tolist()
    results = qdrant.query_points(
        collection_name=COLLECTION_NAME,
        query=q_vec,
        limit=top_k,
        with_payload=True,
    )

    context = []
    sources = []
    for pt in results.points:
        payload = pt.payload or {}
        if "text" in payload:
            context.append(payload["text"])
        sources.append({
            "id": pt.id,
            "score": round(float(pt.score), 4),
            "PULocationID": payload.get("PULocationID"),
            "total_trips": payload.get("total_trips"),
            "overall_avg_fare": payload.get("overall_avg_fare"),
            "overall_avg_distance": payload.get("overall_avg_distance"),
            "total_revenue": payload.get("total_revenue"),
        })

    return context, sources


@app.get("/health")
def health():
    return {"status": "ok", "model": LLM_MODEL, "collection": COLLECTION_NAME}


@app.post("/ask")
def ask_question(req: AskRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    context, sources = retrieve_context(req.question, req.top_k)
    context_block = "\n".join(f"- {c}" for c in context)

    prompt = (
        "Answer the user's question accurately using ONLY the context below.\n"
        "If the answer is not in the context, say you do not know.\n\n"
        f"Context:\n{context_block}\n\n"
        f"Question: {req.question}\n"
        "Answer:"
    )

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": LLM_MODEL,
                "prompt": prompt,
                "stream": False,
            },
            timeout=120,
        )
        resp.raise_for_status()
        answer_text = resp.json().get("response", "").strip()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Ollama request failed: {exc}")

    return {
        "question": req.question,
        "answer": answer_text,
        "sources": sources,
    }