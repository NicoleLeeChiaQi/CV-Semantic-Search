# backend/embedding.py
import os
from uuid import uuid4
from typing import List, Dict
from datetime import datetime
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from dotenv import load_dotenv
from db import conn  # ✅ Import SQLite connection

# Load environment variables
load_dotenv()
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

# Initialize model and client
embedding_model = SentenceTransformer("all-mpnet-base-v2")
qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

def embed_and_upload_chunks(cv_chunks: List[Dict], cv_id: str, cv_title: str, structured_data: Dict):
    cursor = conn.cursor()
    collection_name = f"cv_chunks_{cv_title}"

    # ❗️Check if CV already exists in SQLite
    cursor.execute("SELECT 1 FROM cv_metadata WHERE cv_title = ?", (cv_title,))
    exists = cursor.fetchone()

    if exists:
        print(f"♻️ CV titled '{cv_title}' already exists. Overwriting...")

        # ✅ Delete metadata
        cursor.execute("DELETE FROM cv_metadata WHERE cv_title = ?", (cv_title,))
        conn.commit()

        # ✅ Delete existing collection from Qdrant (if it exists)
        try:
            qdrant.delete_collection(collection_name=collection_name)
            print(f"🗑️ Deleted existing Qdrant collection '{collection_name}'.")
        except Exception as e:
            print(f"⚠️ Failed to delete existing Qdrant collection '{collection_name}': {e}")

    # (Re)create collection
    existing_collections = qdrant.get_collections().collections
    collection_names = [c.name for c in existing_collections]

    if collection_name not in collection_names:
        qdrant.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=768, distance=Distance.COSINE)
        )

    texts = []
    metadata = []
    ids = []

    timestamp = datetime.utcnow().isoformat()

    for chunk in cv_chunks:
        if "text" in chunk:
            text = chunk["text"]
        elif "responsibilities" in chunk:
            text = " ".join(chunk["responsibilities"])
        else:
            continue

        if not text.strip():
            continue

        meta = {
            "cv_id": cv_id,
            "cv_title": cv_title,
            "timestamp": timestamp,
            "section": chunk.get("section"),
            "text": text,
            "name": structured_data.get("name", ""),
            "job_title": structured_data.get("title", ""),
            "email": structured_data.get("email", ""),
            "linkedin": structured_data.get("linkedin", ""),
            "phone_number": structured_data.get("phone_number", ""),
            "summary": structured_data.get("summary", "")
        }

        for field in ["role", "company", "start_date", "end_date", "degree", "school", "date"]:
            if field in chunk:
                meta[field] = chunk[field]

        texts.append(text)
        metadata.append(meta)
        ids.append(str(uuid4()))

    if not texts:
        print("⚠️ No valid text chunks found to embed.")
        return

    print(f"🔢 Embedding {len(texts)} chunks...")
    embeddings = embedding_model.encode(texts, show_progress_bar=True)
    print(f"✅ Done embedding.")

    points = [
        PointStruct(id=id_, vector=vector, payload=meta)
        for id_, vector, meta in zip(ids, embeddings, metadata)
    ]

    try:
        qdrant.upsert(collection_name=collection_name, points=points)
        print(f"🚀 Uploaded {len(points)} chunks to Qdrant collection '{collection_name}'.")
    except Exception as e:
        print(f"❌ Failed to upload chunks. Error: {e}")
        raise e
