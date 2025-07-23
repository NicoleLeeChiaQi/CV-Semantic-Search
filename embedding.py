import os
from uuid import uuid4
from typing import List, Dict
from datetime import datetime
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

# Initialize model and client
embedding_model = SentenceTransformer("all-mpnet-base-v2")
qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

def embed_and_upload_chunks(cv_chunks: List[Dict], cv_id: str, cv_title: str):
    collection_name = f"cv_chunks_{cv_title}"  # or use sanitized cv_title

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

    # Current upload timestamp
    timestamp = datetime.utcnow().isoformat()

    for chunk in cv_chunks:
        # Extract text for embedding
        if "text" in chunk:
            text = chunk["text"]
        elif "responsibilities" in chunk:
            text = " ".join(chunk["responsibilities"])
        else:
            continue  # Skip chunks with no text

        # Build metadata per chunk
        meta = {
            "cv_id": cv_id,
            "cv_title": cv_title,
            "timestamp": timestamp,
            "section": chunk.get("section"),
            "text": text
        }

        # Add optional metadata fields if present
        for field in ["role", "company", "start_date", "end_date", "degree", "school", "date"]:
            if field in chunk:
                meta[field] = chunk[field]

        texts.append(text)
        metadata.append(meta)

    # Encode all chunk texts
    vectors = embedding_model.encode(texts).tolist()

    # Upload chunks with vector embeddings and metadata
    qdrant.upsert(
        collection_name=collection_name,
        points=[
            {
                "id": str(uuid4()),
                "vector": vec,
                "payload": meta
            }
            for vec, meta in zip(vectors, metadata)
        ]
    )
