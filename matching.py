ROLE_KEYWORDS = [
    "mis analyst",
    "mis executive",
    "mis",
    "data analyst",
    "business analyst",
    "financial analyst",
    "finance analyst",
    "financial data analyst",
    "accounts executive",
    "accounting executive",
    "junior accountant",
    "accounts assistant",
    "finance executive",
    "finance associate",
    "accounting associate",
    "operations analyst",
    "data operations",
    "ai operations",
    "ai operations associate",
    "reporting analyst",
    "reporting executive",
    "business operations analyst"
]

SKILL_KEYWORDS = [
    "excel",
    "advanced excel",
    "google sheets",
    "power bi",
    "sql",
    "data analysis",
    "data cleaning",
    "dashboard",
    "reporting",
    "accounting",
    "bookkeeping",
    "gst",
    "tds",
    "invoice",
    "financial reporting",
    "crm",
    "automation",
    "artificial intelligence",
    "ai tools"
]

SENIOR_TITLE_WORDS = [
    "senior",
    "director",
    "principal",
    "staff engineer",
    "head of",
    "vice president",
    "vp ",
    "chief ",
    "lead engineer",
    "engineering manager"
]

def calculate_match(title, description, category=""):
    title_text = (title or "").lower()
    category_text = (category or "").lower()
    description_text = (description or "").lower()

    # Reject clearly senior roles based on the job title
    if any(word in title_text for word in SENIOR_TITLE_WORDS):
        return 0, []

    # Require a relevant job title or category
    role_text = title_text + " " + category_text

    matched_roles = [
        role for role in ROLE_KEYWORDS
        if role in role_text
    ]

    if not matched_roles:
        return 0, []

    # Match skills against the job description and title
    full_text = title_text + " " + description_text

    matched_skills = [
        skill for skill in SKILL_KEYWORDS
        if skill in full_text
    ]

    # Scoring: role relevance + evidence of matching skills
    score = 50 + min(45, len(matched_skills) * 7)

    junior_terms = [
        "junior",
        "entry level",
        "entry-level",
        "graduate",
        "associate",
        "assistant",
        "0-2 years",
        "1-2 years"
    ]

    if any(term in title_text or term in description_text
           for term in junior_terms):
        score += 5

    return min(score, 100), matched_skills
