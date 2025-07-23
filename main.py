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
from embedding import embed_and_upload_chunks  # Ensure it supports cv_id tagging!
from query import router as query_router

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # or ["*"] to allow all
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(query_router)

# === Text cleaning utility ===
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

# === Robust JSON fixing utility ===
def fix_common_json_issues(json_str: str) -> dict:
    json_str = re.sub(r"^```json|```$", "", json_str.strip(), flags=re.IGNORECASE).strip()
    json_str = json_str.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return demjson3.decode(json_str)

# === Main endpoint ===
@app.post("/parse_cv_with_chunks")
async def parse_cv(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    try:
        # Step 1: Read and extract text from PDF
        pdf_bytes = await file.read()
        pdf_stream = io.BytesIO(pdf_bytes)
        doc = fitz.open(stream=pdf_stream, filetype="pdf")
        raw_text = "".join([page.get_text() for page in doc])
        cleaned_text = clean_extracted_text(raw_text)

        # Step 2: Create prompt and call Gemini
        prompt = f"""
You are an expert resume parser. Parse the following resume text into JSON with these fields:

- name (string)
- email (string)
- phone (string)
- linkedin (string or null)
- profile_summary (string)
- education (list of objects with: degree, school, date)
- experience (list of objects with: company, role, start_date, end_date, responsibilities)
- skills (list of strings)

If a field is not found, return null or an empty list.
Return only the JSON. No commentary.

Resume:
---
{cleaned_text}
"""
        model = genai.GenerativeModel("models/gemini-1.5-flash")
        response = model.generate_content(prompt)
        raw_response = response.text.strip()

        # Step 3: Clean and parse JSON
        try:
            structured_data = fix_common_json_issues(raw_response)
        except Exception:
            raise HTTPException(
                status_code=500,
                detail=f"Gemini returned invalid JSON format. Response: {raw_response[:300]}"
            )

        # Step 4: Validate required fields
        if not structured_data.get("name") or not structured_data.get("email"):
            raise HTTPException(status_code=500, detail="Missing required fields like name/email.")

        # Step 5: Prepare metadata
        cv_id = str(uuid.uuid4())
        cv_title = os.path.splitext(file.filename)[0]

        # Step 6: Chunking and upload
        chunks = keyword_chunk(structured_data, cv_id=cv_id)
        embed_and_upload_chunks(chunks, cv_id=cv_id, cv_title=cv_title)

        # Optional: Save parsed JSON locally
        with open(f"parsed_{cv_id}.json", "w", encoding="utf-8") as f:
            json.dump(structured_data, f, indent=2, ensure_ascii=False)

        # Step 7: Return response
        return {
            "cv_id": cv_id,
            "structured_data": structured_data,
            "num_chunks": len(chunks)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing CV: {str(e)}")