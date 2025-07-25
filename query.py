from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict
from chunker import keyword_chunk
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from dotenv import load_dotenv
from sklearn.metrics.pairwise import cosine_similarity
import os
import numpy as np

load_dotenv()

# === Config ===
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
EMBED_MODEL = SentenceTransformer("all-mpnet-base-v2")

# === Init Qdrant ===
qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
router = APIRouter()

# === Scoring Weights & Thresholds ===
SECTION_WEIGHTS = {
    "experience": 0.25,
    "skills": 0.4,
    "education": 0.1,
    "projects": 0.25
}
SECTION_THRESHOLDS = {
    "experience": 0.7,
    "skills": 0.85,
    "education": 0.2,
    "projects": 0.7
}
P = 0.4
B = 0.1

# === Input Schema ===
class JDRequest(BaseModel):
    job_description: str
    required_skills: List[str] = []

# === Cosine Similarity Helper ===
#def cosine_similarity(a, b):
#    a = np.array(a)
#    b = np.array(b)
#    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

# === Main Query Endpoint ===
@router.post("/query_match")
def match_job_description(request: JDRequest):
    print("🚀 STARTED /query_match")
    print("Job description:", request.job_description)
    print("Required skills:", request.required_skills)

    # Step 1: Chunk + Embed the JD
    jd_chunks = keyword_chunk({"profile_summary": request.job_description}, cv_id="query")
    jd_embeddings = [(chunk["section"], EMBED_MODEL.encode(chunk["text"])) for chunk in jd_chunks]

    # Step 2: Loop over all CV collections
    collections = qdrant.get_collections().collections
    cv_collections = [c.name for c in collections if c.name.startswith("cv_chunks_")]
    if not cv_collections:
        raise HTTPException(status_code=404, detail="No CV collections found.")

    matches_by_cv = {}

    # Step 3: Query each CV collection
    for collection_name in cv_collections:
        for section, jd_vector in jd_embeddings:
            search_results = qdrant.search(
                collection_name=collection_name,
                query_vector=jd_vector,
                limit=50,
                with_payload=True
            )
            for result in search_results:
                payload = result.payload
                sim = result.score
                cv_id = payload.get("cv_id", collection_name.replace("cv_chunks_", "unknown"))
                cv_title = payload.get("cv_title", collection_name.replace("cv_chunks_", "unknown"))

                key = (cv_id, cv_title)
                if key not in matches_by_cv:
                    matches_by_cv[key] = []

                matches_by_cv[key].append({
                    "similarity": sim,
                    "section": payload.get("section", ""),
                    "text": payload.get("text", ""),
                    "role": payload.get("role"),
                    "company": payload.get("company"),
                    "payload": payload
                })

    print(f"✅ Total CVs matched: {len(matches_by_cv)}")

 # Step 4: Score each CV
    results = []
    for (cv_id, cv_title), matches in matches_by_cv.items():
        section_scores = {}
        section_counts = {}
        section_coverage = {}
        matched_skills = set()

        for m in matches:
            section = m["section"]
            sim = m["similarity"]

            section_scores.setdefault(section, 0)
            section_counts.setdefault(section, 0)
            section_scores[section] += sim
            section_counts[section] += 1

            if sim >= SECTION_THRESHOLDS.get(section, 0.7):
                section_coverage[section] = section_coverage.get(section, 0) + 1

            if section == "skills" and sim >= SECTION_THRESHOLDS["skills"]:
                matched_skills.add(m["text"].lower())

        weighted_score = 0
        for section, total_sim in section_scores.items():
            avg = total_sim / section_counts[section]
            weight = SECTION_WEIGHTS.get(section, 0)
            weighted_score += avg * weight

        total_jd_chunks = len(jd_chunks)
        good_matches = sum(1 for s in section_coverage.values() if s > 0)
        coverage_score = good_matches / total_jd_chunks if total_jd_chunks else 0

        required = set(s.lower() for s in request.required_skills)
        extra_skills = matched_skills - required
        extra_skill_score = len(extra_skills)

        final_score = weighted_score * (1 + P * coverage_score) + B * extra_skill_score

        # 👇 DEBUG PRINT
        print(f"\n🧠 CV: {cv_title} ({cv_id})")
        for section in SECTION_WEIGHTS:
            score = section_scores.get(section, 0)
            threshold = SECTION_THRESHOLDS.get(section, 0)
            status = "✅" if score >= threshold else "❌"
            print(f"  {section}_score: {score:.2f} ({status} ≥ {threshold})")
        print(f"  coverage_score: {coverage_score:.2f}")
        print(f"  extra_skill_score: {extra_skill_score}")
        print(f"  final_score: {final_score:.4f}")

        results.append({
            "cv_id": cv_id,
            "cv_title": cv_title,
            "weighted_score": round(weighted_score, 4),
            "coverage_score": round(coverage_score, 4),
            "extra_skill_score": extra_skill_score,
            "final_score": round(final_score, 4)
        })

    # Sort matches
    results.sort(key=lambda r: r["final_score"], reverse=True)

    # Collect top N detailed payloads
    top_results = []
    for (cv_id, cv_title), matches in matches_by_cv.items():
        if len(top_results) >= 10:
            break

        # Get a representative chunk (with metadata)
        for m in matches:
            payload = m.get("payload", {})
            if payload:
                # Try getting summary, fallback to text, or default message
                full_summary = payload.get("summary") or payload.get("text") or "No content available"

                # Embed job description once
                jd_embedding = EMBED_MODEL.encode(request.job_description)

                # Sentence tokenization
                import nltk
                nltk.download("punkt", quiet=True)
                from nltk.tokenize import sent_tokenize
                try:
                    nltk.data.find("tokenizers/punkt")
                except LookupError:
                    nltk.download("punkt")

                summary_sentences = sent_tokenize(full_summary)

                # Fallback: if tokenization fails (e.g. no punctuation), use full_summary as one sentence
                if not summary_sentences:
                    summary_sentences = [full_summary]

                # Embed and compute similarity
                sentence_embeddings = EMBED_MODEL.encode(summary_sentences)
                if len(sentence_embeddings) == 0:
                    return {"match_result": [], "reason": "Could not generate sentence embeddings."}

                sentence_embeddings = EMBED_MODEL.encode(summary_sentences)
                if len(sentence_embeddings) == 0:
                    return {"match_result": [], "reason": "Could not generate sentence embeddings."}
                # Compute similarity
                similarities = cosine_similarity([jd_embedding], sentence_embeddings)[0]  # Shape: [n_sentences]

                # Select top 3 most relevant sentences
                top_indices = similarities.argsort()[-3:][::-1]
                matched_sentences = [summary_sentences[i] for i in top_indices]
                refined_summary = " ".join(matched_sentences)

                top_results.append({
                    "cv_id": cv_id,
                    "name": payload.get("name", "Unnamed"),
                    "email": payload.get("email", ""),
                    "title": payload.get("title", ""),
                    "phone_number": payload.get("phone_number", "Not Provided"),
                    "linkedin": payload.get("linkedin", "Not Provided"),
                    "location": payload.get("location", ""),
                    "summary": refined_summary,
                    "skills": payload.get("skills", []),
                    "photo_base64": payload.get("photo_base64"),
                    "matchScore": next((r["final_score"] for r in results if r["cv_id"] == cv_id), 0),
                })
                break

    return top_results
