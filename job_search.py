import html
import re
import time
from html.parser import HTMLParser

import requests

from matching import calculate_match

JOBICY_URL = "https://jobicy.com/api/jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"

# Cache feeds for six hours. This keeps the dashboard responsive and respects
# Remotive's recommendation not to request its public feed more than four times daily.
CACHE_TTL_SECONDS = 6 * 60 * 60
JOBICY_MAX_PAGES = 2
ARBEITNOW_MAX_PAGES = 2
REQUEST_TIMEOUT = 25

_FEED_CACHE = None
_FEED_CACHE_AT = 0


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden_depth += 1
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag in ("p", "div", "li", "h1", "h2", "h3"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden_depth:
            self.parts.append(data)


def clean_description(value, limit=1800):
    parser = _TextExtractor()
    try:
        parser.feed(str(value or ""))
        text = " ".join("".join(parser.parts).split())
    except Exception:
        text = re.sub(r"<[^>]+>", " ", str(value or ""))
        text = " ".join(html.unescape(text).split())
    return text[:limit]


def _match_job(title, description, category):
    score, matched = calculate_match(title, description, category)
    return score, matched


def fetch_jobicy():
    results = []
    params = {"count": 100}
    session = requests.Session()

    for _ in range(JOBICY_MAX_PAGES):
        response = session.get(
            JOBICY_URL,
            params=params,
            headers={"Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()

        if payload.get("success") is False:
            raise RuntimeError(payload.get("error", "Jobicy API returned an error"))

        for job in payload.get("jobs", []):
            title = job.get("jobTitle") or job.get("title") or "Untitled"
            description = clean_description(
                job.get("jobDescription") or job.get("description")
            )
            raw_category = job.get("jobIndustry") or job.get("category") or ""
            category = ", ".join(raw_category) if isinstance(raw_category, list) else str(raw_category or "Not stated")
            score, matched = _match_job(title, description, category)

            salary_min = job.get("annualSalaryMin")
            salary_max = job.get("annualSalaryMax")
            salary = job.get("salary") or (
                f"{salary_min} - {salary_max}" if salary_min and salary_max
                else salary_min or salary_max or "Not stated"
            )

            results.append({
                "id": f"jobicy-{job.get('id') or job.get('slug') or job.get('url')}",
                "title": title,
                "company": job.get("companyName") or job.get("company") or "Not stated",
                "location": job.get("jobGeo") or job.get("location") or "Not stated",
                "category": category,
                "salary": salary,
                "source": "Jobicy",
                "url": job.get("url", ""),
                "description": description,
                "match_score": score,
                "matched_skills": matched,
                "remote": True,
                "status": "Live feed — confirm details on the original listing",
            })

        next_cursor = payload.get("nextCursor")
        if not next_cursor:
            break
        params["cursor"] = next_cursor

    return results


def fetch_arbeitnow():
    results = []
    session = requests.Session()

    for page in range(1, ARBEITNOW_MAX_PAGES + 1):
        response = session.get(
            ARBEITNOW_URL,
            params={"page": page},
            headers={"Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()

        for job in payload.get("data", []):
            title = job.get("title") or "Untitled"
            description = clean_description(job.get("description"))
            tags = job.get("tags") or []
            category = ", ".join(tags) if isinstance(tags, list) else str(tags)
            score, matched = _match_job(title, description, category)

            results.append({
                "id": f"arbeitnow-{job.get('slug') or job.get('url')}",
                "title": title,
                "company": job.get("company_name") or "Not stated",
                "location": job.get("location") or "Not stated",
                "category": category or "Not stated",
                "salary": job.get("salary") or "Not stated",
                "source": "Arbeitnow",
                "url": job.get("url", ""),
                "description": description,
                "match_score": score,
                "matched_skills": matched,
                "remote": bool(job.get("remote")),
                "status": "Live feed — confirm details on the original listing",
            })

        if not (payload.get("links") or {}).get("next"):
            break

    return results


def fetch_remotive():
    response = requests.get(
        REMOTIVE_URL,
        params={"limit": 500},
        headers={"Accept": "application/json"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    results = []

    for job in response.json().get("jobs", []):
        title = job.get("title") or "Untitled"
        description = clean_description(job.get("description"))
        category = job.get("category") or "Remote"
        score, matched = _match_job(title, description, category)

        results.append({
            "id": f"remotive-{job.get('id')}",
            "title": title,
            "company": job.get("company_name") or "Not stated",
            "location": job.get("candidate_required_location") or "Remote",
            "category": category,
            "salary": job.get("salary") or "Not stated",
            "source": "Remotive",
            "url": job.get("url", ""),
            "description": description,
            "match_score": score,
            "matched_skills": matched,
            "remote": True,
            "status": "Remotive feed — listings may be delayed by 24 hours; verify before applying",
        })

    return results


def _fetch_all_sources():
    global _FEED_CACHE, _FEED_CACHE_AT

    now = time.time()
    if _FEED_CACHE is not None and now - _FEED_CACHE_AT < CACHE_TTL_SECONDS:
        return _FEED_CACHE

    all_jobs = []
    errors = []
    sources = [
        ("Jobicy", fetch_jobicy),
        ("Arbeitnow", fetch_arbeitnow),
        ("Remotive", fetch_remotive),
    ]

    for source_name, fetch_function in sources:
        try:
            all_jobs.extend(fetch_function())
        except Exception as error:
            errors.append(f"{source_name}: {str(error)}")

    _FEED_CACHE = {
        "jobs": all_jobs,
        "sources_checked": [name for name, _ in sources],
        "source_errors": errors,
        "fetched_at": int(now),
    }
    _FEED_CACHE_AT = now
    return _FEED_CACHE


def search_jobs(keyword="", region="all"):
    feed = _fetch_all_sources()
    unique_jobs = {}

    for job in feed["jobs"]:
        job_id = str(job.get("id") or job.get("url") or "")
        if job_id:
            unique_jobs[job_id] = job

    jobs = [
        job for job in unique_jobs.values()
        if job.get("match_score", 0) > 0
    ]

    if keyword.strip():
        search_term = keyword.lower().strip()
        jobs = [
            job for job in jobs
            if search_term in " ".join([
                str(job.get("title", "")),
                str(job.get("company", "")),
                str(job.get("description", "")),
                str(job.get("category", "")),
                str(job.get("location", "")),
                " ".join(job.get("matched_skills") or []),
            ]).lower()
        ]

    if region == "remote":
        jobs = [
            job for job in jobs
            if job.get("remote") is True or re.search(
                r"\bremote\b|\bwork from home\b|\bwfh\b|\bworldwide\b|\banywhere\b",
                " ".join([
                    str(job.get("location", "")),
                    str(job.get("description", "")),
                ]),
                re.IGNORECASE,
            )
        ]

    jobs.sort(
        key=lambda job: (
            job.get("match_score", 0),
            job.get("source") == "Remotive",
            job.get("title", "").lower(),
        ),
        reverse=True,
    )

    return {
        "total_jobs": len(jobs),
        "jobs": jobs,
        "sources_checked": feed["sources_checked"],
        "source_errors": feed["source_errors"],
        "fetched_at": feed["fetched_at"],
        "notice": (
            "Aggregated listings from public job feeds. Remotive listings may be "
            "delayed by 24 hours. Always confirm location eligibility, experience, "
            "salary and closing date on the original listing before applying."
        ),
    }
