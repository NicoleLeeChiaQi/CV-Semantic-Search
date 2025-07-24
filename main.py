from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import fitz  # PyMuPDF
import io
import re
import os
import json
import uuid
from dotenv import load_dotenv
import google.generativeai as genai
import demjson3  # For robust JSON parsing
from chunker import keyword_chunk
from embedding import embed_and_upload_chunks
from query import router as query_router
from db import conn  # ← new import for SQLite

# === Load environment ===
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(query_router)

# === Text cleaner ===
def clean_extracted_text(text: str) -> str:
    lines = text.splitlines()
    merged = []
    buffer = ""
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if buffer and not buffer.endswith(('.', ':', '?', '•')):
            buffer += ' ' + stripped
        else:
            if buffer:
                merged.append(buffer)
            buffer = stripped
    if buffer:
        merged.append(buffer)
    return re.sub(r'\s{2,}', ' ', '\n'.join(merged)).strip()

# === JSON Fixer ===
def fix_common_json_issues(json_str: str) -> dict:
    json_str = re.sub(r"^```json|```$", "", json_str.strip(), flags=re.IGNORECASE).strip()
    json_str = json_str.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return demjson3.decode(json_str)

# === Parse + Chunk + Store Endpoint ===
@app.post("/parse_cv_with_chunks")
async def parse_cv(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    try:
        pdf_bytes = await file.read()
        pdf_stream = io.BytesIO(pdf_bytes)
        doc = fitz.open(stream=pdf_stream, filetype="pdf")
        raw_text = "".join([page.get_text() for page in doc])
        cleaned_text = clean_extracted_text(raw_text)

        # === Prompt Gemini ===
        prompt = f"""
You are an expert CV parser. Given the following CV text, extract the following fields in structured JSON format:

- name: full name (string)
- email: contact email (string)
- phone: contact number (string)
- linkedin: LinkedIn profile URL (string or null if not found)
- job_title: current or most recent job title (string)
- profile_summary: a 2–3 sentence professional summary (string)

- education: a list of objects, each with:
  - degree (string)
  - school (string)
  - date (string: year or range)

- experience: a list of objects, each with:
  - role (string)
  - company (string)
  - start_date (string)
  - end_date (string or "Present")
  - responsibilities: a list of short bullet points or sentences (list of strings)

- skills: a flat list of strings only (e.g., ["Python", "Teamwork", "Excel"]). 
  Do not return dictionaries, objects, or nested lists.

Respond **only** in valid JSON format. Do not include any extra commentary or explanation. 
The structure **must exactly match** this format:

{{
  "name": "John Doe",
  "email": "john@example.com",
  "phone": "+1234567890",
  "linkedin": "https://linkedin.com/in/johndoe",
  "job_title": "Senior Software Engineer",
  "profile_summary": "John is a highly skilled engineer with 8 years of experience...",
  "education": [
    {{
      "degree": "BSc Computer Science",
      "school": "MIT",
      "date": "2015–2019"
    }}
  ],
  "experience": [
    {{
      "role": "Senior Software Engineer",
      "company": "Google",
      "start_date": "Jan 2020",
      "end_date": "Present",
      "responsibilities": [
        "Led development of scalable APIs.",
        "Managed a team of 5 engineers."
      ]
    }}
  ],
  "skills": [
    "Python", "Django", "React", "Leadership"
  ]
}}

Resume:
\"\"\"
{cleaned_text}
\"\"\"
"""

        model = genai.GenerativeModel("models/gemini-1.5-flash")
        response = model.generate_content(prompt)
        raw_response = response.text.strip()

        structured_data = fix_common_json_issues(raw_response)

        if not structured_data.get("name") or not structured_data.get("email"):
            raise HTTPException(status_code=500, detail="Missing required fields like name/email.")

        # === Generate CV ID and Store Metadata ===
        cv_id = str(uuid.uuid4())
        cv_title = os.path.splitext(file.filename)[0]

        # Save metadata into SQLite
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO cv_metadata (cv_title, cv_id, name, title, email, phone, linkedin, summary)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            cv_title,
            cv_id,
            structured_data.get("name"),
            structured_data.get("title"),
            structured_data.get("email"),
            structured_data.get("phone_number"),
            structured_data.get("linkedin"),
            structured_data.get("summary") or structured_data.get("profile_summary")
        ))
        conn.commit()

        # === Chunking + Qdrant ===
        chunks = keyword_chunk(structured_data, cv_id=cv_id)
        embed_and_upload_chunks(chunks, cv_id=cv_id, cv_title=cv_title, structured_data=structured_data)

        # === Optional local save
        with open(f"parsed_{cv_id}.json", "w", encoding="utf-8") as f:
            json.dump(structured_data, f, indent=2, ensure_ascii=False)

        return {
            "cv_id": cv_id,
            "structured_data": structured_data,
            "num_chunks": len(chunks)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing CV: {str(e)}")

# === Get all parsed CVs ===
@app.get("/get_all_cvs")
async def get_all_cvs():
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cv_metadata")
        rows = cursor.fetchall()

        keys = ["cv_title", "cv_id", "name", "title", "email", "phone", "linkedin", "summary"]
        result = [dict(zip(keys, row)) for row in rows]
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

