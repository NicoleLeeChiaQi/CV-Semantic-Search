# scripts/clean_orphan_metadata.py
import sqlite3
from qdrant_client import QdrantClient

# Connect to SQLite DB
conn = sqlite3.connect("cv_metadata.db")
cursor = conn.cursor()

# Connect to Qdrant
qdrant = QdrantClient(
    url="https://6ccc2097-fa8c-41d1-8e36-b8e4f1b09c59.europe-west3-0.gcp.cloud.qdrant.io",
    api_key="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIn0.I4SEj6W2TQQtz8zeutt-bmgt9MPQtFXp-pe2UKIq4J4"  
)
collections = [c.name for c in qdrant.get_collections().collections]

# Get all cv_id and title pairs from SQLite
cursor.execute("SELECT cv_id, title FROM cv_metadata")
all_cv_entries = cursor.fetchall()

# Delete any cv_id whose corresponding Qdrant collection is missing
deleted = 0
for cv_id, title in all_cv_entries:
    expected_collection = f"cv_chunks_{title}"
    if expected_collection not in collections:
        cursor.execute("DELETE FROM cv_metadata WHERE cv_id = ?", (cv_id,))
        deleted += 1

conn.commit()
print(f"✅ Cleaned {deleted} orphan CV entries from SQLite.")
