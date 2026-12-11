import os
import duckdb

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

GOLD_PATH = "data/delta/gold_kpis"
QDRANT_PATH = "data/qdrant_db"
COLLECTION_NAME = "texi_kpis"
EMBED_MODEL = "all-MiniLM-L6-v2"

con = duckdb.connect()
con.execute("INSTALL delta; LOAD delta;")

df = con.execute(f"""
        SELECT
            PULocationID,
            SUM(total_trips) AS total_trips,
            ROUND(AVG(avg_fare_amount), 2) AS overall_avg_fare,
            ROUND(AVG(avg_trip_distance), 2) AS overall_avg_distance,
            ROUND(SUM(total_revenue), 2) AS total_revenue
        FROM delta_scan('{os.path.abspath(GOLD_PATH)}')
        GROUP BY PULocationID
        ORDER BY total_trips DESC
""").fetchdf()

records = []
for idx, row in df.iterrows():
    zone_id =  int(row["PULocationID"])
    trips = int(row["total_trips"])
    avg_fare = float(row["overall_avg_fare"])
    avg_dist = float(row["overall_avg_distance"])
    total_rev = float(row["total_revenue"])

    summary_text =(
        f"Location {zone_id} has {trips} total trips, with an average fare of ${avg_fare:.2f}, "
        f"an average distance of {avg_dist:.2f} miles, and a total revenue of ${total_rev:,.2f}."
    )

    records.append({
        "id": idx + 1,
        "text": summary_text,
        "payload": {
            "PULocationID": zone_id,
            "total_trips": trips,
            "overall_avg_fare": avg_fare,
            "overall_avg_distance": avg_dist,
            "total_revenue": total_rev,
            "text": summary_text,
        },
    })

print("Total zone summaries loaded:", len(records))

model = SentenceTransformer(EMBED_MODEL)
texts = [r["text"] for r in records]
vectors = model.encode(texts, show_progress_bar=False)
vector_size =len(vectors[0])
print("Vector size:", vector_size)

os.makedirs(QDRANT_PATH, exist_ok=True)
client = QdrantClient(path=QDRANT_PATH)

if client.collection_exists(COLLECTION_NAME):
    client.delete_collection(COLLECTION_NAME)

client.create_collection(
    collection_name=COLLECTION_NAME,
    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
)

points = [
    PointStruct(id=rec["id"], vector=vec.tolist(), payload=rec["payload"])
    for rec, vec in zip(records, vectors)
]

client.upsert(collection_name=COLLECTION_NAME, points=points)
print("Saved into Qdrant Successfully:", len(points))