import requests
from matching import calculate_match

JOBICY_URL = "https://jobicy.com/api/jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"

def fetch_jobicy(preferred_roles=None, preferred_skills=None):
    response = requests.get(
        JOBICY_URL,
        params={"count": 100},
        timeout=25
    )
    response.raise_for_status()

    results = []

    for job in response.json().get("jobs", []):
        title = job.get("jobTitle", "Untitled")
        description = job.get("jobDescription", "")
        category = str(job.get("jobIndustry", "Not stated"))

        score, matched = calculate_match(
            title, description, category, preferred_roles, preferred_skills
        )

        results.append({
            "id": f"jobicy-{job.get('id', '')}",
            "title": title,
            "company": job.get("companyName", "Not stated"),
            "location": job.get("jobGeo", "Not stated"),
            "category": category,
            "salary": job.get("annualSalaryMin") or "Not stated",
            "source": "Jobicy",
            "url": job.get("url", ""),
            "description": description[:1500],
            "match_score": score,
            "matched_skills": matched,
            "status": "Live listing - verify before applying"
        })

    return results

def fetch_arbeitnow(preferred_roles=None, preferred_skills=None):
    response = requests.get(
        ARBEITNOW_URL,
        timeout=25
    )
    response.raise_for_status()

    results = []

    for job in response.json().get("data", []):
        title = job.get("title", "Untitled")
        description = job.get("description", "")
        category = ", ".join(job.get("tags", []))

        score, matched = calculate_match(
            title, description, category, preferred_roles, preferred_skills
        )

        results.append({
            "id": f"arbeitnow-{job.get('slug', '')}",
            "title": title,
            "company": job.get("company_name", "Not stated"),
            "location": job.get("location", "Not stated"),
            "category": category,
            "salary": "Not stated",
            "source": "Arbeitnow",
            "url": job.get("url", ""),
            "description": description[:1500],
            "match_score": score,
            "matched_skills": matched,
            "status": "Live listing - verify before applying"
        })

    return results

def search_jobs(keyword="", region="all", preferred_roles=None, preferred_skills=None):
    all_jobs = []
    errors = []

    sources = [
        ("Jobicy", lambda: fetch_jobicy(preferred_roles, preferred_skills)),
        ("Arbeitnow", lambda: fetch_arbeitnow(preferred_roles, preferred_skills))
    ]

    for source_name, fetch_function in sources:
        try:
            all_jobs.extend(fetch_function())
        except Exception as error:
            errors.append(f"{source_name}: {str(error)}")

    # Remove duplicate listings
    unique_jobs = {}

    for job in all_jobs:
        unique_jobs[job["id"]] = job

    jobs = list(unique_jobs.values())

    # Remove irrelevant jobs
    jobs = [
        job for job in jobs
        if job["match_score"] > 0
    ]

    # Keyword filtering
    if keyword.strip():
        search_term = keyword.lower().strip()

        jobs = [
            job for job in jobs
            if search_term in (
                job["title"] + " " +
                job["company"] + " " +
                job["description"] + " " +
                job["category"]
            ).lower()
        ]

    # Remote filtering: require evidence in listing text
    if region == "remote":
        jobs = [
            job for job in jobs
            if "remote" in (
                job["location"] + " " +
                job["description"]
            ).lower()
        ]

    jobs.sort(
        key=lambda job: job["match_score"],
        reverse=True
    )

    return {
        "total_jobs": len(jobs),
        "jobs": jobs,
        "sources_checked": [name for name, _ in sources],
        "source_errors": errors,
        "notice": (
            "Live listings from connected job feeds. "
            "Verify eligibility, salary and closing dates "
            "on the original employer listing."
        )
    }
