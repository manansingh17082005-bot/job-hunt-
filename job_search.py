"""Multi-source job discovery for JOBHUNT AI.

Public feeds are used where available. Optional aggregators and employer ATS
boards are enabled through environment variables; this module never bypasses
site logins, CAPTCHAs, or access controls.
"""
import os
import re
import html
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from matching import calculate_match

JOBICY_URL = "https://jobicy.com/api/jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
REMOTEOK_URL = "https://remoteok.com/api"
ADZUNA_URL = "https://api.adzuna.com/v1/api/jobs"

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "JOBHUNT-AI/1.0 (personal job discovery tool)", "Accept": "application/json"})
TIMEOUT = 12
MAX_ARBEITNOW_PAGES = 3
REQUEST_HEADERS = {"User-Agent": "JOBHUNT-AI/1.1 (personal job discovery tool)", "Accept": "application/json"}


class _DescriptionParser(HTMLParser):
    """Extract readable text from HTML job descriptions and ignore scripts/styles."""
    BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "section"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden_depth += 1
        elif not self.hidden_depth and tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden_depth:
            self.hidden_depth -= 1
        elif not self.hidden_depth and tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden_depth:
            self.parts.append(data)


def _clean(value, limit=1800):
    if value is None:
        return ""
    raw = html.unescape(str(value))
    parser = _DescriptionParser()
    try:
        parser.feed(raw)
        parser.close()
        raw = " ".join(parser.parts)
    except Exception:
        raw = re.sub(r"<[^>]*>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()[:limit]


def _make_job(source, source_id, title, company, location, category, salary,
              url, description, preferred_roles, preferred_skills):
    title = _clean(title, 300) or "Untitled"
    company = _clean(company, 250) or "Not stated"
    location = _clean(location, 250) or "Not stated"
    category = _clean(category, 300) or "Not stated"
    description = _clean(description, 1800)
    score, matched = calculate_match(
        title, description, category, preferred_roles, preferred_skills
    )
    return {
        "id": f"{source.lower()}-{source_id}",
        "title": title,
        "company": company,
        "location": location,
        "category": category,
        "salary": _clean(salary, 120) or "Not stated",
        "source": source,
        "url": _clean(url, 1000),
        "description": description,
        "match_score": score,
        "matched_skills": matched,
        "status": "Live listing - verify availability and eligibility on employer site"
    }


def _get_json(url, params=None):
    response = requests.get(url, params=params, headers=REQUEST_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def fetch_jobicy(preferred_roles=None, preferred_skills=None):
    payload = _get_json(JOBICY_URL, {"count": 100})
    jobs = []
    for item in payload.get("jobs", []):
        jobs.append(_make_job(
            "Jobicy", item.get("id", item.get("url", "")),
            item.get("jobTitle"), item.get("companyName"), item.get("jobGeo"),
            item.get("jobIndustry"), item.get("annualSalaryMin"),
            item.get("url"), item.get("jobDescription"),
            preferred_roles, preferred_skills
        ))
    return jobs


def fetch_arbeitnow(preferred_roles=None, preferred_skills=None):
    # Fetch a few pages of this public feed to widen coverage without
    # making discovery wait on an unbounded crawl.
    jobs = []
    for page in range(1, MAX_ARBEITNOW_PAGES + 1):
        payload = _get_json(ARBEITNOW_URL, {"page": page})
        rows = payload.get("data", [])
        if not rows:
            break
        for item in rows:
            jobs.append(_make_job(
                "Arbeitnow", item.get("slug", item.get("url", "")),
                item.get("title"), item.get("company_name"), item.get("location"),
                ", ".join(item.get("tags") or []), "Not stated",
                item.get("url"), item.get("description"),
                preferred_roles, preferred_skills
            ))
    return jobs


def fetch_remotive(preferred_roles=None, preferred_skills=None):
    # Remotive's public API is remote-only and asks downstream users to credit
    # Remotive and link candidates to the original listing.
    payload = _get_json(REMOTIVE_URL, {"limit": 100})
    jobs = []
    for item in payload.get("jobs", []):
        jobs.append(_make_job(
            "Remotive", item.get("id", item.get("url", "")),
            item.get("title"), item.get("company_name"),
            item.get("candidate_required_location") or "Remote",
            item.get("category"), item.get("salary"),
            item.get("url"), item.get("description"),
            preferred_roles, preferred_skills
        ))
    return jobs


def fetch_remoteok(preferred_roles=None, preferred_skills=None):
    payload = _get_json(REMOTEOK_URL)
    jobs = []
    # RemoteOK returns a metadata object first; skip entries without a position.
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or not item.get("position"):
            continue
        tags = item.get("tags") or []
        jobs.append(_make_job(
            "RemoteOK", item.get("id", item.get("url", "")),
            item.get("position"), item.get("company"),
            item.get("location") or "Remote", ", ".join(tags),
            item.get("salary"), item.get("url"),
            item.get("description"), preferred_roles, preferred_skills
        ))
    return jobs


def fetch_adzuna_india(preferred_roles=None, preferred_skills=None):
    app_id = os.getenv("JOBHUNT_ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("JOBHUNT_ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        return []
    roles = [r.strip() for r in (preferred_roles or []) if r.strip()]
    search_terms = roles[:5] or ["MIS Executive", "Data Analyst", "Accounts Executive"]
    jobs = []
    seen = set()
    for term in search_terms:
        payload = _get_json(
            f"{ADZUNA_URL}/in/search/1",
            {
                "app_id": app_id,
                "app_key": app_key,
                "results_per_page": 30,
                "what": term,
                "content-type": "application/json"
            }
        )
        for item in payload.get("results", []):
            item_id = str(item.get("id", ""))
            if not item_id or item_id in seen:
                continue
            seen.add(item_id)
            location = (item.get("location") or {}).get("display_name", "India")
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            salary = f"{salary_min:g} - {salary_max:g}" if isinstance(salary_min, (int, float)) and isinstance(salary_max, (int, float)) else "Not stated"
            jobs.append(_make_job(
                "Adzuna India", item_id, item.get("title"),
                (item.get("company") or {}).get("display_name"),
                location, (item.get("category") or {}).get("label"),
                salary, item.get("redirect_url"), item.get("description"),
                preferred_roles, preferred_skills
            ))
    return jobs


def _csv_env(name):
    return [part.strip() for part in os.getenv(name, "").split(",") if part.strip()]


def fetch_greenhouse_boards(preferred_roles=None, preferred_skills=None):
    # Set JOBHUNT_GREENHOUSE_BOARDS to comma-separated public board tokens.
    jobs = []
    for token in _csv_env("JOBHUNT_GREENHOUSE_BOARDS"):
        payload = _get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", {"content": "true"})
        for item in payload.get("jobs", []):
            jobs.append(_make_job(
                "Greenhouse", f"{token}-{item.get('id')}", item.get("title"),
                token, (item.get("location") or {}).get("name"),
                ", ".join(d.get("name", "") for d in item.get("departments", [])),
                "Not stated", item.get("absolute_url"), item.get("content"),
                preferred_roles, preferred_skills
            ))
    return jobs


def fetch_lever_sites(preferred_roles=None, preferred_skills=None):
    # Set JOBHUNT_LEVER_SITES to comma-separated public Lever site names.
    jobs = []
    for site in _csv_env("JOBHUNT_LEVER_SITES"):
        payload = _get_json(f"https://api.lever.co/v0/postings/{site}", {"mode": "json", "limit": 100})
        for item in payload if isinstance(payload, list) else []:
            categories = item.get("categories") or {}
            location = categories.get("location") or categories.get("allLocations")
            jobs.append(_make_job(
                "Lever", f"{site}-{item.get('id')}", item.get("text"),
                site, location, categories.get("team") or categories.get("department"),
                "Not stated", item.get("hostedUrl") or item.get("applyUrl"),
                item.get("descriptionPlain") or item.get("description"),
                preferred_roles, preferred_skills
            ))
    return jobs


def search_jobs(keyword="", region="all", preferred_roles=None, preferred_skills=None):
    all_jobs = []
    errors = []
    sources = [
        ("Jobicy", lambda: fetch_jobicy(preferred_roles, preferred_skills)),
        ("Arbeitnow", lambda: fetch_arbeitnow(preferred_roles, preferred_skills)),
        ("Remotive", lambda: fetch_remotive(preferred_roles, preferred_skills)),
        ("RemoteOK", lambda: fetch_remoteok(preferred_roles, preferred_skills)),
        ("Adzuna India", lambda: fetch_adzuna_india(preferred_roles, preferred_skills)),
        ("Greenhouse company boards", lambda: fetch_greenhouse_boards(preferred_roles, preferred_skills)),
        ("Lever company boards", lambda: fetch_lever_sites(preferred_roles, preferred_skills))
    ]

    active_sources = []
    for source_name, fetch_function in sources:
        if source_name == "Adzuna India" and not (os.getenv("JOBHUNT_ADZUNA_APP_ID") and os.getenv("JOBHUNT_ADZUNA_APP_KEY")):
            continue
        if source_name == "Greenhouse company boards" and not _csv_env("JOBHUNT_GREENHOUSE_BOARDS"):
            continue
        if source_name == "Lever company boards" and not _csv_env("JOBHUNT_LEVER_SITES"):
            continue
        active_sources.append((source_name, fetch_function))

    checked = []
    # Query independent sources concurrently; a slow feed no longer delays
    # every other source from starting.
    with ThreadPoolExecutor(max_workers=max(1, min(7, len(active_sources)))) as executor:
        future_sources = {executor.submit(fn): name for name, fn in active_sources}
        for future in as_completed(future_sources):
            source_name = future_sources[future]
            try:
                rows = future.result()
                checked.append(source_name)
                all_jobs.extend(rows)
            except Exception as error:
                errors.append(f"{source_name}: {type(error).__name__}: {str(error)[:240]}")

    unique_jobs = {}
    for job in all_jobs:
        key = job.get("url") or job.get("id")
        if key:
            unique_jobs[key] = job
    fetched_count = len(unique_jobs)
    jobs = [job for job in unique_jobs.values() if job["match_score"] > 0]

    if keyword.strip():
        term = keyword.lower().strip()
        jobs = [job for job in jobs if term in (
            job["title"] + " " + job["company"] + " " +
            job["description"] + " " + job["category"]
        ).lower()]

    if region == "remote":
        jobs = [job for job in jobs if "remote" in (
            job["location"] + " " + job["description"]
        ).lower()]

    jobs.sort(key=lambda job: job["match_score"], reverse=True)
    source_order = [name for name, _ in active_sources]
    checked.sort(key=lambda name: source_order.index(name))
    return {
        "total_jobs": len(jobs),
        "total_fetched": fetched_count,
        "jobs": jobs,
        "sources_checked": checked,
        "source_errors": errors,
        "notice": (
            "Listings come from the named connected public feeds and configured employer career boards, "
            "not every company website or job platform. Remotive and RemoteOK listings link to their "
            "original posts. Verify that each vacancy is still open and that you meet its requirements."
        )
    }
