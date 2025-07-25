from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import fitz  # PyMuPDF
import io
import re
import os
import json
import uuid
import base64
from dotenv import load_dotenv
import google.generativeai as genai
import demjson3  # For robust JSON parsing
from chunker import keyword_chunk
from embedding import embed_and_upload_chunks
from query import router as query_router
from db import conn  # ← new import for SQLite
import nltk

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

def extract_first_image_base64(doc):
    try:
        first_page = doc[0]  # Usually, the photo is on the first page
        img_list = first_page.get_images(full=True)
        print(f"Found {len(img_list)} images on first page")  # Debug line


        if img_list:
            xref = img_list[0][0]
            pix = fitz.Pixmap(doc, xref)
            if pix.n < 5:  # this is GRAY or RGB
                img_data = pix.tobytes("png")
                print("Successfully extracted image")  # Debug line
                return base64.b64encode(img_data).decode("utf-8")
            else:  # CMYK: convert to RGB first
                pix = fitz.Pixmap(fitz.csRGB, pix)
                img_data = pix.tobytes("png")
        else:
            print("No images found in PDF")  # Debug line
            return None
    except Exception as e:
        print(f"Image extraction error: {str(e)}")  # Debug line
        return None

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
        profile_image_base64 = extract_first_image_base64(doc)
        print(f"Extracted image: {profile_image_base64[:30]}..." if profile_image_base64 else "No image found")
        raw_text = "".join([page.get_text() for page in doc])
        cleaned_text = clean_extracted_text(raw_text)

        nltk.download("punkt", quiet=True)
        from nltk.tokenize import sent_tokenize

        try:
            nltk.data.find("tokenizers/punkt")
        except LookupError:
            nltk.download("punkt")

        sentences = sent_tokenize(cleaned_text)
        if not sentences:
            sentences = [cleaned_text]
        summary = " ".join(sentences[:3])

        # Define keywords that recruiters may care about (you can update this list)
        RECRUITER_KEYWORDS = ["Python", "Java", "COBOL", "SQL", "JCL", "Mainframe", "Leadership", "Project", "Developer", "Engineer"]

        # Extract relevant lines from the cleaned text based on keyword matches
        relevant_lines = [
            line for line in cleaned_text.split("\n")
            if any(kw.lower() in line.lower() for kw in RECRUITER_KEYWORDS)
        ]

        # Join the top N relevant lines (you can limit to ~400 characters if needed)
        filtered_summary = "\n".join(relevant_lines[:5])  # just the first 5 matching lines


        # === Prompt Gemini ===
        prompt = f"""
You are an expert CV parser. Given the following CV text, extract the following fields in structured JSON format:

- name: full name (string)
- email: contact email (string)
- phone_number: contact number (string)
- linkedin: LinkedIn profile URL (string or null if not found)
- job_title: current or most recent job title (string)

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
Return all fields, using `null` if data is not found. 
The structure **must exactly match** this format:

{{
  "name": "John Doe",
  "email": "john@example.com",
  "phone_number": "+1234567890",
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

        # Fix Gemini output
        structured_data = fix_common_json_issues(raw_response)
        structured_data["profile_summary"] = filtered_summary or "No relevant summary found."
        structured_data["photo_base64"] = profile_image_base64

        # === Fallback extraction from raw text (if any required fields are missing) ===
        if not structured_data.get("email"):
            email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', cleaned_text)
            if email_match:
                structured_data["email"] = email_match.group(0)

        if not structured_data.get("phone_number"):
            phone_match = re.search(r'(\+?\d[\d\s\-]{7,}\d)', cleaned_text)
            if phone_match:
                structured_data["phone_number"] = phone_match.group(0)

        if not structured_data.get("name"):
            # Heuristic fallback: top 3 lines from the CV
            top_lines = cleaned_text.strip().split("\n")[:3]
            possible_name = next((line.strip() for line in top_lines if len(line.strip().split()) in [2, 3]), None)
            if possible_name:
                structured_data["name"] = possible_name

        # === Final strict check ===
        missing_fields = [field for field in ["name", "email", "phone_number"] if not structured_data.get(field)]
        if missing_fields:
            raise HTTPException(
                status_code=500,
                detail=f"Missing required fields: {', '.join(missing_fields)}"
            )
        # === Generate CV ID and Store Metadata ===
        cv_id = str(uuid.uuid4())
        cv_title = os.path.splitext(file.filename)[0]

        # === Chunking + Qdrant ===
        chunks = keyword_chunk(structured_data, cv_id=cv_id)
        embed_and_upload_chunks(chunks, cv_id=cv_id, cv_title=cv_title, structured_data=structured_data)

        # === Optional local save
        with open(f"parsed_{cv_id}.json", "w", encoding="utf-8") as f:
            json.dump(structured_data, f, indent=2, ensure_ascii=False)

        return {
            "cv_id": cv_id,
            "structured_data": structured_data,
            "num_chunks": len(chunks),
            "summary": summary,
            "photo_base64": profile_image_base64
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

        keys = ["cv_title", "cv_id", "name", "job_title", "email", "phone_number", "linkedin", "profile_summary"]
        result = [dict(zip(keys, row)) for row in rows]
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")