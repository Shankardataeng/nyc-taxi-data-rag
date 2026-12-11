End-to-end mini data-to-insight pipeline built on the public **NYC Yellow Taxi** dataset, combining PySpark/Delta Lake data cleaning, KPI aggregation, DuckDB SQL validation, and a local FastAPI RAG service.
## Project Structure

- `scripts/` — PySpark ETL, data cleaning, Gold KPI creation, DuckDB verification, and Qdrant ingestion scripts.
- `api/main.py` — FastAPI service exposing `/health` and `/ask` endpoints.
- `requirements.txt` — Python dependencies.

## My Work & Transparency Note

- **Core Implementation (Independent):** Data ingestion, data cleaning/filtering, zone-level KPI calculations (`total_trips`, `overall_avg_fare`, `overall_avg_distance`, `total_revenue`), and DuckDB SQL query validation.
- **AI-Assisted Implementation:** The Qdrant vector indexing and FastAPI + local Ollama (`/ask`) RAG integration were built with AI tool assistance to explore end-to-end natural-language querying.

## `/ask` Endpoint Screenshot
<img width="1322" height="897" alt="image" src="https://github.com/user-attachments/assets/8b58a633-a8be-4ffd-87b1-698ca0dd1390" />

## Architecture Diagram

```mermaid
flowchart LR
    A[NYC Yellow Taxi Dataset<br/>Parquet] --> B[PySpark ETL Pipeline<br/>Clean, Transform & Aggregate]
    B --> C[(Delta Lake<br/>gold_zone_kpis)]
    C --> D[DuckDB<br/>SQL KPI Validation]
    C --> E[Sentence-Transformers<br/>all-MiniLM-L6-v2 Embeddings]
    E --> F[(Qdrant Vector DB<br/>Zone KPI Vectors + Metadata)]
    U[User Query<br/>POST /ask] --> G[FastAPI RAG Service<br/>/health & /ask]
    G <--> F
    G <--> H[Ollama Local LLM<br/>qwen2.5:1.5b]
    G --> R[Structured JSON Response<br/>Answer + Sources]
```

## Setup & Execution

### 1. Create Virtual Environment & Install Dependencies
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Run ETL & KPI generation script (update filename if named differently in scripts/)
python scripts/etl_delta.py
ollama pull qwen2.5:1.5b
python scripts/ingest_qdrant.py
uvicorn api.main:app --host 0.0.0.0 --port 8000
curl -s [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) | python -m json.tool
curl -s -X POST "[http://127.0.0.1:8000/ask](http://127.0.0.1:8000/ask)" \
  -H "Content-Type: application/json" \
  -d '{"question": "Which pickup location had the highest total trips and average fare?", "top_k": 5}' | python -m json.tool
{
  "question": "Which pickup location had the highest total trips and average fare?",
  "answer": "Location 265 had the highest total trips with 454 trips, and it also had the highest average fare with $82.04.",
  "sources": [
    {
      "id": 206,
      "score": 0.6385,
      "PULocationID": 1,
      "total_trips": 49,
      "overall_avg_fare": 93.25,
      "overall_avg_distance": 5.17,  
      "total_revenue": 4860.04
    }
  ]
}
