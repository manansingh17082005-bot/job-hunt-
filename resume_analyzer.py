import re
from pypdf import PdfReader

SKILLS = [
    "excel",
    "advanced excel",
    "google sheets",
    "power bi",
    "tableau",
    "sql",
    "python",
    "data analysis",
    "data cleaning",
    "data visualization",
    "dashboard",
    "reporting",
    "accounting",
    "bookkeeping",
    "gst",
    "tds",
    "tally",
    "financial reporting",
    "crm",
    "communication",
    "problem solving",
    "automation",
    "artificial intelligence",
    "machine learning"
]

SECTIONS = [
    "summary",
    "objective",
    "experience",
    "work experience",
    "education",
    "skills",
    "projects",
    "certifications"
]

def extract_resume_text(file_path):
    """Extract readable text from a PDF resume."""

    reader = PdfReader(file_path)

    if reader.is_encrypted:
        raise ValueError("This PDF is password-protected.")

    text = ""

    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"

    if not text.strip():
        raise ValueError(
            "No readable text found. This may be a scanned PDF."
        )

    return text.strip()

def analyze_resume(text):
    """Analyze resume content and return improvement suggestions."""

    clean_text = re.sub(r"\s+", " ", text).strip()
    lower_text = clean_text.lower()

    found_skills = [
        skill for skill in SKILLS
        if re.search(
            r"(?<!\w)" + re.escape(skill) + r"(?!\w)",
            lower_text
        )
    ]

    found_sections = [
        section for section in SECTIONS
        if re.search(
            r"\b" + re.escape(section) + r"\b",
            lower_text
        )
    ]

    word_count = len(clean_text.split())

    suggestions = []

    if word_count < 150:
        suggestions.append(
            "Your resume appears short. Add relevant experience and projects."
        )

    if word_count > 1000:
        suggestions.append(
            "Consider making your resume more concise."
        )

    if not any(s in found_sections for s in ["summary", "objective"]):
        suggestions.append(
            "Add a professional summary or career objective."
        )

    if not any(s in found_sections for s in ["experience", "work experience"]):
        suggestions.append(
            "Add a work experience section if you have relevant experience."
        )

    if "education" not in found_sections:
        suggestions.append(
            "Add your education details."
        )

    if "skills" not in found_sections:
        suggestions.append(
            "Add a clearly labelled skills section."
        )

    if not found_skills:
        suggestions.append(
            "Include relevant technical and professional skills."
        )

    # Preliminary content score, not a real ATS score.
    score = 0

    score += min(len(found_skills) * 5, 40)
    score += min(len(found_sections) * 8, 40)

    if 150 <= word_count <= 1000:
        score += 20

    score = min(score, 100)

    return {
        "resume_score": score,
        "word_count": word_count,
        "skills_found": found_skills,
        "sections_found": found_sections,
        "suggestions": suggestions
    }
