import os
from uuid import uuid4
from typing import List, Dict
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

# Initialize embedding model and Qdrant client
embedding_model = SentenceTransformer("all-mpnet-base-v2")
qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

COLLECTION_NAME = "cv_chunks"

# Create or reset the collection (adjust or disable for production use)
qdrant.recreate_collection(
    collection_name=COLLECTION_NAME,
    vectors_config=VectorParams(size=768, distance=Distance.COSINE)
)

# Upload function
def embed_and_upload_chunks(cv_chunks: List[Dict], cv_id: str):
    texts = []
    metadata = []

    for chunk in cv_chunks:
        # Extract embedding text
        if "text" in chunk:
            text = chunk["text"]
        elif "responsibilities" in chunk:
            text = " ".join(chunk["responsibilities"])
        else:
            continue  # Skip chunks with no text

        # Build metadata
        meta = {
            "cv_id": cv_id,
            "section": chunk.get("section"),
            "text": text  # ✅ Include text in the payload explicitly
        }

        # Add any optional fields for filtering or metadata inspection
        for field in ["role", "company", "start_date", "end_date", "degree", "school", "date"]:
            if field in chunk:
                meta[field] = chunk[field]

        texts.append(text)
        metadata.append(meta)


    # Generate embeddings
    vectors = embedding_model.encode(texts).tolist()

    # Upload to Qdrant
    qdrant.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            {
                "id": str(uuid4()),
                "vector": vec,
                "payload": meta
            }
            for vec, meta in zip(vectors, metadata)
        ]
    )
