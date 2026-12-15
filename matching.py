ROLE_KEYWORDS = [
    # AI, Python and automation roles
    "junior ai engineer",
    "ai engineer",
    "ai automation",
    "ai automation developer",
    "automation developer",
    "automation engineer",
    "python developer",
    "python engineer",
    "junior python developer",
    "llm engineer",
    "generative ai",
    "ai agent",
    "backend developer",
    "junior software developer",
    "software developer",
    # Data, MIS and business roles
    "mis analyst",
    "mis executive",
    "mis",
    "data analyst",
    "junior data analyst",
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
    "business operations analyst",
]

SKILL_KEYWORDS = [
    "python",
    "fastapi",
    "rest api",
    "api integration",
    "ollama",
    "llm",
    "generative ai",
    "prompt engineering",
    "workflow automation",
    "process automation",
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
    "ai tools",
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
    "engineering manager",
    "team lead",
]


def calculate_match(title, description, category=""):
    title_text = (title or "").lower()
    category_text = (category or "").lower()
    description_text = (description or "").lower()

    # Avoid clearly senior opportunities for an early-career applicant.
    if any(word in title_text for word in SENIOR_TITLE_WORDS):
        return 0, []

    role_text = f"{title_text} {category_text}"
    matched_roles = [
        role for role in ROLE_KEYWORDS
        if role in role_text
    ]
    if not matched_roles:
        return 0, []

    full_text = f"{title_text} {description_text}"
    matched_skills = [
        skill for skill in SKILL_KEYWORDS
        if skill in full_text
    ]

    # This is a transparent keyword-fit estimate, not an AI or ATS score.
    score = 45 + min(45, len(matched_skills) * 5)

    junior_terms = [
        "junior",
        "entry level",
        "entry-level",
        "graduate",
        "associate",
        "assistant",
        "intern",
        "internship",
        "0-2 years",
        "1-2 years",
        "0 to 2 years",
    ]
    if any(term in title_text or term in description_text
           for term in junior_terms):
        score += 10

    return min(score, 100), matched_skills
