# CV-Semantic-Search
## .env
GEMINI_API_KEY=AIzaSyCAJxiVgFue0h6dmsunMxBG5zVUOkPKomY
QDRANT_API_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIn0.I4SEj6W2TQQtz8zeutt-bmgt9MPQtFXp-pe2UKIq4J4
QDRANT_URL=https://6ccc2097-fa8c-41d1-8e36-b8e4f1b09c59.europe-west3-0.gcp.cloud.qdrant.io

## Accessing SQLite DB
## Run these command one by one
sqlite3 cv_metadata.db # -- get into the sql prompt
SELECT COUNT(*) FROM cv_metadata; # -- see how many rows of data stored
SELECT * FROM cv_metadata LIMIT 5; # -- see all the data rows stored
