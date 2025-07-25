import uuid
from chunker import keyword_chunk
from embedding import embed_and_upload_chunks

# Simulated parsed Gemini output
test_data = {
    "name": "Alice Johnson",
    "email": "alice.johnson@example.com",
    "phone_number": "+1234567890",
    "linkedin": "https://linkedin.com/in/alicejohnson",
    "job_title": "Full Stack Developer",
    "profile_summary": "Experienced developer skilled in both frontend and backend technologies with a focus on modern web applications.",
    "education": [
        {
            "degree": "BSc in Computer Science",
            "school": "University of Example",
            "date": "2014–2018"
        }
    ],
    "experience": [
        {
            "role": "Software Engineer",
            "company": "TechCorp",
            "start_date": "Jan 2019",
            "end_date": "Present",
            "responsibilities": [
                "Developed scalable web apps using React and Node.js.",
                "Led a team of 4 engineers."
            ]
        }
    ],
    "skills": [
        "JavaScript", "React", "Node.js", "SQL", "Project Management"
    ],
    "projects": [
        {
            "name": "Inventory Management System",
            "description": "Built a full-stack application to track inventory and generate real-time reports for a retail chain.",
            "tech_stack": "React, Node.js, MongoDB, Docker"
        },
        {
            "name": "Customer Support Chatbot",
            "description": "Designed and developed an AI chatbot integrated into the company's website to assist with common support queries.",
            "tech_stack": "Python, TensorFlow, Flask"
        }
    ]
}

def main():
    cv_id = str(uuid.uuid4())
    cv_title = "test_alice_johnson"

    chunks = keyword_chunk(test_data, cv_id)
    print(f"🧱 Generated {len(chunks)} total chunks.")
    project_chunks = [c for c in chunks if c["section"] == "projects"]
    print(f"📦 Project Chunks: {len(project_chunks)}")
    for c in project_chunks:
        print("🔹", c["text"])

    embed_and_upload_chunks(chunks, cv_id, cv_title, structured_data=test_data)
    print("✅ Uploaded test CV to Qdrant.")

if __name__ == "__main__":
    main()
