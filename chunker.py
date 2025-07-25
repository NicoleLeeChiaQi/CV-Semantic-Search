import re
from typing import List, Dict, Optional

# --- 1. Keyword-based Chunking ---
def keyword_chunk(cv_json: Dict, cv_id: str) -> List[Dict]:
    chunks = []

    # Job Title
    job_title = cv_json.get("job_title")
    if isinstance(job_title, str) and job_title.strip():
        chunks.append({
            "cv_id": cv_id,
            "section": "job_title",
            "text": job_title.strip()
        })

    # Projects
    projects = cv_json.get("projects", [])
    if isinstance(projects, list):
        for proj in projects:
            try:
                chunks.append({
                    "cv_id": cv_id,
                    "section": "projects",
                    "name": proj.get("name", ""),
                    "description": proj.get("description", ""),
                    "tech_stack": proj.get("tech_stack", ""),
                    "text": f"{proj.get('name', '')} - {proj.get('description', '')} using {proj.get('tech_stack', '')}"
                })
            except Exception as e:
                print("⚠️ Projects parsing error:", e)

    # Profile Summary
    profile = cv_json.get("profile_summary")
    if isinstance(profile, str) and profile.strip():
        chunks.append({
            "cv_id": cv_id,
            "section": "profile_summary",
            "text": profile.strip()
        })

    # Education
    education_list = cv_json.get("education", [])
    if isinstance(education_list, list):
        for edu in education_list:
            try:
                chunks.append({
                    "cv_id": cv_id,
                    "section": "education",
                    "degree": edu.get("degree", ""),
                    "school": edu.get("school", ""),
                    "date": edu.get("date", ""),
                    "text": f"{edu.get('degree', '')} at {edu.get('school', '')}, {edu.get('date', '')}"
                })
            except Exception as e:
                print("⚠️ Education parsing error:", e)

    # Experience
    experience_list = cv_json.get("experience", [])
    if isinstance(experience_list, list):
        for job in experience_list:
            try:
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
            except Exception as e:
                print("⚠️ Experience parsing error:", e)

    # Skills
    skills = cv_json.get("skills", [])
    if isinstance(skills, list):
        for skill in skills:
            try:
                chunks.append({
                    "cv_id": cv_id,
                    "section": "skills",
                    "text": skill
                })
            except Exception as e:
                print("⚠️ Skills parsing error:", e)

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