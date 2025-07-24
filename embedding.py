import os
from uuid import uuid4
from typing import List, Dict
from datetime import datetime
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct  # ✅ Include PointStruct
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

# Initialize model and client
embedding_model = SentenceTransformer("all-mpnet-base-v2")
qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

def embed_and_upload_chunks(cv_chunks: List[Dict], cv_id: str, cv_title: str, structured_data: Dict):
    collection_name = f"cv_chunks_{cv_title}"

    # Check if collection already exists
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
        # Extract text
        if "text" in chunk:
            text = chunk["text"]
        elif "responsibilities" in chunk:
            text = " ".join(chunk["responsibilities"])
        else:
            continue

        # Skip empty or whitespace-only chunks
        if not text.strip():
            continue

        # 🔁 Build enriched metadata for this chunk
        meta = {
            "cv_id": cv_id,
            "cv_title": cv_title,
            "timestamp": timestamp,
            "section": chunk.get("section"),
            "text": text,

            # Profile data (grab from structured_data)
            "name": structured_data.get("name", ""),
            "job_title": structured_data.get("title", ""),
            "email": structured_data.get("email", ""),
            "linkedin": structured_data.get("linkedin", ""),
            "phone_number": structured_data.get("phone_number", ""),
            "summary": structured_data.get("summary", "")
        }

        # Optional section-specific fields
        for field in ["role", "company", "start_date", "end_date", "degree", "school", "date"]:
            if field in chunk:
                meta[field] = chunk[field]

        texts.append(text)
        metadata.append(meta)
        ids.append(str(uuid4()))  # ✅ Generate unique ID for each chunk

    if not texts:
        print("⚠️ No valid text chunks found to embed.")
        return

    # ✅ Generate embeddings
    print(f"🔢 Embedding {len(texts)} chunks...")
    embeddings = embedding_model.encode(texts, show_progress_bar=True)
    print(f"✅ Done embedding.")

    # ✅ Upload to Qdrant
    points = [
        PointStruct(id=id_, vector=vector, payload=meta)
        for id_, vector, meta in zip(ids, embeddings, metadata)
    ]

    if points:
        qdrant.upsert(collection_name=collection_name, points=points)
        print(f"🚀 Uploaded {len(points)} chunks to Qdrant collection '{collection_name}'.")
    else:
        print("⚠️ No points to upload to Qdrant.")

