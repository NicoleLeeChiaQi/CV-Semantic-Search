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

    # Check if metadata already exists
    cursor.execute("SELECT 1 FROM cv_metadata WHERE cv_title = ?", (cv_title,))
    exists = cursor.fetchone()
    if exists:
        print(f"♻️ CV titled '{cv_title}' already exists. Will overwrite only after successful Qdrant upload.")

        # Try to delete existing collection from Qdrant (optional, for full replace)
        try:
            qdrant.delete_collection(collection_name=collection_name)
            print(f"🗑️ Deleted existing Qdrant collection '{collection_name}'.")
        except Exception as e:
            print(f"⚠️ Failed to delete existing Qdrant collection '{collection_name}': {e}")

    # Recreate the Qdrant collection
    existing_collections = qdrant.get_collections().collections
    collection_names = [c.name for c in existing_collections]

    # Delete and recreate the collection regardless
    try:
        qdrant.delete_collection(collection_name=collection_name)
        print(f"🗑️ Deleted existing Qdrant collection '{collection_name}'.")
    except Exception as e:
        print(f"⚠️ Failed to delete collection '{collection_name}' (may not exist): {e}")

    qdrant.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=768, distance=Distance.COSINE)
    )
    print(f"📦 Recreated collection '{collection_name}'.")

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
            "job_title": structured_data.get("job_title", ""),
            "email": structured_data.get("email", ""),
            "linkedin": structured_data.get("linkedin", ""),
            "phone_number": structured_data.get("phone_number", ""),
            "photo_base64": structured_data.get("photo_base64"),
            "profile_summary": structured_data.get("profile_summary", "")
        }

        # Optional metadata enrichment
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

        # Now safely delete and insert fresh metadata in SQLite
        cursor.execute("DELETE FROM cv_metadata WHERE cv_title = ?", (cv_title,))
        cursor.execute("""
            INSERT INTO cv_metadata (
                cv_title, cv_id, name, job_title, email, phone_number, linkedin, profile_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            cv_title,
            cv_id,
            structured_data.get("name", ""),
            structured_data.get("job_title", ""),
            structured_data.get("email", ""),
            structured_data.get("phone_number", ""),
            structured_data.get("linkedin", ""),
            structured_data.get("profile_summary", "")
        ))
        conn.commit()
        print("💾 Metadata saved to SQLite.")

    except Exception as e:
        print(f"❌ Failed to upload to Qdrant or save metadata. Error: {e}")
        raise e