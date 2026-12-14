"""Profile-aware job matching for JOBHUNT AI.

Match job titles/categories to the user's target role families, then use skills
from the description to rank relevant listings. Description keywords alone
never make an unrelated job qualify.
"""
import re

ROLE_KEYWORDS = [
    "mis analyst", "mis executive", "mis", "data analyst", "business analyst",
    "financial analyst", "finance analyst", "financial data analyst",
    "accounts executive", "accounting executive", "junior accountant",
    "accounts assistant", "finance executive", "finance associate",
    "accounting associate", "operations analyst", "data operations",
    "ai operations", "ai operations associate", "reporting analyst", "ai automation developer", "ai developer", "python developer", "junior software developer", "software developer", "web developer", "frontend developer", "full stack developer", "backend developer", "automation engineer", "ai agent developer",
    "reporting executive", "business operations analyst"
]

SKILL_KEYWORDS = [
    "excel", "advanced excel", "google sheets", "power bi", "sql", "python", "fastapi", "javascript", "html", "css", "react", "ollama", "llm", "api integration", "rest api", "workflow automation", "git", "github",
    "data analysis", "data cleaning", "dashboard", "reporting",
    "accounting", "bookkeeping", "gst", "tds", "invoice",
    "financial reporting", "crm", "automation", "artificial intelligence", "ai tools"
]

SENIOR_TITLE_WORDS = [
    "senior", "director", "principal", "staff", "head of",
    "vice president", "vp", "chief", "lead", "engineering manager"
]

# Broader title equivalents for the exact roles selected in the dashboard.
# These are intentionally title/category patterns, not description keywords.
ROLE_FAMILIES = {
    "ai automation developer": ("ai automation developer", "automation developer", "ai developer", "ai engineer", "ai agent developer", "llm engineer", "automation engineer", "workflow automation developer"),
    "ai developer": ("ai developer", "ai engineer", "ai automation developer", "ai agent developer", "llm engineer", "machine learning engineer"),
    "python developer": ("python developer", "python engineer", "backend developer", "software developer", "software engineer", "api developer"),
    "junior software developer": ("software developer", "software engineer", "junior developer", "application developer", "backend developer", "python developer"),
    "software developer": ("software developer", "software engineer", "application developer", "backend developer", "python developer", "full stack developer"),
    "web developer": ("web developer", "website developer", "frontend developer", "front end developer", "full stack developer", "full-stack developer"),
    "frontend developer": ("frontend developer", "front end developer", "web developer", "javascript developer", "ui developer"),
    "full stack developer": ("full stack developer", "full-stack developer", "full stack engineer", "full-stack engineer", "web developer", "software developer", "application developer"),
    "backend developer": ("backend developer", "back-end developer", "python developer", "software developer", "api developer"),
    "automation engineer": ("automation engineer", "automation developer", "ai automation", "workflow automation", "rpa developer"),
    "ai agent developer": ("ai agent developer", "ai automation developer", "llm engineer", "ai developer", "automation engineer"),

    "mis": (
        "mis", "management information", "reporting analyst",
        "reporting executive", "business reporting", "data reporting"
    ),
    "data analyst": (
        "data analyst", "business analyst", "bi analyst",
        "business intelligence analyst", "analytics analyst",
        "reporting analyst", "data analytics associate",
        "data analyst associate"
    ),
    "mis analyst": (
        "mis", "management information", "reporting analyst",
        "reporting executive", "business reporting", "data reporting"
    ),
    "mis executive": (
        "mis", "management information", "reporting analyst",
        "reporting executive", "business reporting", "data reporting"
    ),
    "accounts executive": (
        "accounts", "accounting", "accountant", "bookkeeper",
        "finance executive", "finance associate", "accounts payable",
        "accounts receivable", "billing executive"
    ),
    "accounting executive": (
        "accounts", "accounting", "accountant", "bookkeeper",
        "finance executive", "finance associate", "accounts payable",
        "accounts receivable", "billing executive"
    ),
    "ai operations associate": (
        "ai operations", "ai ops", "automation operations",
        "ai support", "ai operations associate"
    ),
    "ai operations": (
        "ai operations", "ai ops", "automation operations",
        "ai support", "ai operations associate"
    ),
    "business analyst": (
        "business analyst", "business operations analyst",
        "operations analyst", "process analyst"
    ),
    "financial analyst": (
        "financial analyst", "finance analyst", "financial data analyst"
    ),
    "finance analyst": (
        "financial analyst", "finance analyst", "financial data analyst"
    ),
    "finance executive": (
        "finance executive", "finance associate", "accounts executive",
        "accounting executive", "accountant"
    ),
    "finance associate": (
        "finance associate", "finance executive", "accounts executive",
        "accounting executive", "accountant"
    ),
    "accounts assistant": (
        "accounts assistant", "accounting assistant", "junior accountant",
        "accountant", "bookkeeper"
    ),
}


def _contains_phrase(text, phrase):
    """Match a phrase on word boundaries, allowing a simple plural 's'."""
    words = [re.escape(part) for part in phrase.lower().split()]
    if not words:
        return False
    # Profile keywords are often singular while job descriptions use plurals.
    words[-1] += r"s?"
    pattern = r"(?<![a-z0-9])" + r"\s+".join(words) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None

def _is_senior(title_text):
    return any(_contains_phrase(title_text, word) for word in SENIOR_TITLE_WORDS)


def _role_patterns(preferred_roles):
    roles = [str(role).strip().lower() for role in (preferred_roles or ROLE_KEYWORDS) if str(role).strip()]
    patterns = set()
    for role in roles:
        patterns.add(role)
        patterns.update(ROLE_FAMILIES.get(role, ()))
    return sorted(patterns, key=len, reverse=True)


def calculate_match(title, description, category="", preferred_roles=None, preferred_skills=None):
    title_text = (title or "").lower()
    category_text = (category or "").lower()
    description_text = (description or "").lower()

    # Exclude clearly senior vacancies before considering any skill matches.
    if _is_senior(title_text):
        return 0, []

    role_text = title_text + " " + category_text
    matched_roles = [
        pattern for pattern in _role_patterns(preferred_roles)
        if _contains_phrase(role_text, pattern)
    ]
    if not matched_roles:
        return 0, []

    skills = [str(skill).strip().lower() for skill in (preferred_skills or SKILL_KEYWORDS) if str(skill).strip()]
    full_text = title_text + " " + category_text + " " + description_text
    matched_skills = [skill for skill in skills if _contains_phrase(full_text, skill)]

    # A title/category role match establishes relevance; profile skills rank it.
    score = 50 + min(45, len(set(matched_skills)) * 7)
    junior_terms = [
        "junior", "entry level", "entry-level", "graduate",
        "associate", "assistant", "0-2 years", "1-2 years"
    ]
    if any(_contains_phrase(title_text, term) for term in junior_terms):
        score += 5

    return min(score, 100), matched_skills
