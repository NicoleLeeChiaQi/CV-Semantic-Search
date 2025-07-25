import re

PHONE_LABELS = ["phone", "mobile", "cell", "contact", "tel", "telephone"]

PHONE_REGEX = re.compile(
    r"\+?\(?\d{1,4}\)?[\d\s\-]{6,}"
)

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
LINKEDIN_REGEX = re.compile(r"https?://(www\.)?linkedin\.com/in/[a-zA-Z0-9\-_/]+")

def clean_phone(phone: str) -> str:
    return re.sub(r"[^\d+]", "", phone.strip())

def extract_phone_number(text: str) -> str | None:
    lines = text.splitlines()
    for line in lines:
        if any(label in line.lower() for label in PHONE_LABELS):
            match = PHONE_REGEX.search(line)
            if match:
                return clean_phone(match.group())
    match = PHONE_REGEX.search(text)
    return clean_phone(match.group()) if match else None

def extract_email(text: str) -> str | None:
    match = EMAIL_REGEX.search(text)
    return match.group() if match else None

def extract_linkedin(text: str) -> str | None:
    match = LINKEDIN_REGEX.search(text)
    return match.group() if match else None

def extract_name(text: str) -> str | None:
    lines = text.strip().splitlines()
    # Assume name is in the first 1-2 lines and doesn't contain labels
    for line in lines[:5]:
        if (
            not any(label in line.lower() for label in ["email", "phone", "mobile", "linkedin"])
            and 3 <= len(line.strip()) <= 60
        ):
            return line.strip()
    return None

def extract_job_title(text: str) -> str | None:
    titles = ["software engineer", "developer", "programmer", "data analyst", "backend", "full stack", "tech lead", "application analyst"]
    lines = text.lower().splitlines()
    for line in lines[:20]:
        for title in titles:
            if title in line:
                return line.strip().title()
    return None

def extract_fields(text: str) -> dict:
    return {
        "name": extract_name(text),
        "email": extract_email(text),
        "phone_number": extract_phone_number(text),
        "linkedin": extract_linkedin(text),
        "job_title": extract_job_title(text)
    }
