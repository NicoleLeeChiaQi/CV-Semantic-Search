import re
from typing import List, Dict, Optional

# --- 1. Keyword-based Chunking ---
def keyword_chunk(cv_json: Dict, cv_id: str) -> List[Dict]:
    chunks = []

    # Profile Summary
    profile = cv_json.get("profile_summary")
    if profile:
        chunks.append({
            "cv_id": cv_id,
            "section": "profile_summary",
            "text": profile
        })

    # Education
    for edu in cv_json.get("education", []):
        chunks.append({
            "cv_id": cv_id,
            "section": "education",
            "degree": edu.get("degree", ""),
            "school": edu.get("school", ""),
            "date": edu.get("date", ""),
            "text": f"{edu.get('degree', '')} at {edu.get('school', '')}, {edu.get('date', '')}"
        })

    # Experience (grouped by job)
    for job in cv_json.get("experience", []):
        chunks.append({
            "cv_id": cv_id,
            "section": "experience",
            "role": job.get("role", ""),
            "company": job.get("company", ""),
            "start_date": job.get("start_date", ""),
            "end_date": job.get("end_date", ""),
            "responsibilities": job.get("responsibilities", []),
            "text": " ".join(job.get("responsibilities", []))
        })

    # Skills (1 chunk per skill)
    for skill in cv_json.get("skills", []):
        chunks.append({
            "cv_id": cv_id,
            "section": "skills",
            "text": skill
        })

    return chunks

# --- 2. Semantic Chunking (Optional Per Text Block) ---
def sentence_chunk(text: str, section: str = "general", cv_id: Optional[str] = None) -> List[Dict]:
    sentences = re.split(r'(?<=[.!?]) +', text.strip())
    return [
        {
            "cv_id": cv_id,
            "section": section,
            "text": s.strip()
        }
        for s in sentences if s.strip()
    ]
