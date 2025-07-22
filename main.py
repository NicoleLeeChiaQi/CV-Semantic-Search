from fastapi import FastAPI, UploadFile, File, HTTPException
import fitz  # PyMuPDF
import io
import re
import os
import json
import uuid
from dotenv import load_dotenv
import google.generativeai as genai
from chunker import keyword_chunk
from embedding import embed_and_upload_chunks  # Embeds + stores chunks in Qdrant
from query import router as query_router

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

app = FastAPI()
app.include_router(query_router)


# --- Text Cleaner ---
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

# --- Main Endpoint: Upload PDF → Parse → Chunk → Embed ---
@app.post("/parse_cv_with_chunks")
async def parse_cv(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    try:
        # 1. Extract text from PDF
        pdf_bytes = await file.read()
        pdf_stream = io.BytesIO(pdf_bytes)
        doc = fitz.open(stream=pdf_stream, filetype="pdf")
        raw_text = "".join([page.get_text() for page in doc])
        cleaned_text = clean_extracted_text(raw_text)

        # 2. Prompt Gemini to parse CV
        prompt = f"""
You are a resume parsing assistant. Your job is to convert unstructured resume text into clean, well-formatted JSON.

Extract the following fields:
- name (string)
- email (string)
- phone (string)
- linkedin (string or null)
- profile_summary (string)
- education (list of objects with: degree, school, date)
- experience (list of objects with: company, role, start_date, end_date, responsibilities)
- skills (list of strings)

Return in this JSON format:
{{"name": "...", "email": "...", ...}}

Resume text:
---
{cleaned_text}
"""
        model = genai.GenerativeModel("models/gemini-1.5-flash")
        response = model.generate_content(prompt)
        raw_response = response.text.strip()

        if raw_response.startswith("```json"):
            raw_response = raw_response.replace("```json", "").replace("```", "").strip()

        structured_data = json.loads(raw_response)

        # 3. Assign UUID & chunk by section
        cv_id = str(uuid.uuid4())
        chunks = keyword_chunk(structured_data, cv_id=cv_id)

        # 4. Embed + store chunks in Qdrant
        embed_and_upload_chunks(chunks, cv_id)

        # Optional: save for debugging
        with open(f"parsed_{cv_id}.json", "w", encoding="utf-8") as f:
            json.dump(structured_data, f, indent=2, ensure_ascii=False)

        return {
            "cv_id": cv_id,
            "structured_data": structured_data,
            "num_chunks": len(chunks)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
