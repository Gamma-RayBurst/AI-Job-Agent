import logging
import requests
import os
import json
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

load_dotenv()

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
APIFY_TOKEN = os.getenv("APIFY_API_TOKEN")

def fetch_jsearch_jobs(query: str = "Java Spring Boot developer", location: str = "India") -> list:
    url = "https://jsearch.p.rapidapi.com/search"
    headers = {
        "x-rapidapi-host": "jsearch.p.rapidapi.com",
        "x-rapidapi-key": RAPIDAPI_KEY
    }
    params = {
        "query": f"{query} in {location}",
        "num_pages": "1",
        "date_posted": "month"
    }

    response = requests.get(url, headers=headers, params=params)
    data = response.json()

    jobs = []
    for job in data.get("data", []):
        jobs.append({
            "title": job.get("job_title"),
            "company": job.get("employer_name"),
            "location": (job.get("job_city") or "") + ", " + (job.get("job_country") or ""),
            "description": job.get("job_description", "")[:1000],
            "required_skills": job.get("job_required_skills") or [],
            "experience": job.get("job_required_experience", {}).get("required_experience_in_months", 0),
            "url": job.get("job_apply_link"),
            "source": "jsearch"
        })
    return jobs

def fetch_naukri_jobs(query: str = "Java Spring Boot", location: str = "Chennai") -> list:
    url = "https://api.apify.com/v2/acts/shahidirfan~naukri-jobs-scraper/run-sync-get-dataset-items"
    params = {"token": APIFY_TOKEN}
    payload = {
        "keyword": query,
        "location": location,
        "maxJobs": 10
    }

    response = requests.post(url, params=params, json=payload, timeout=120)
    data = response.json()

    if not isinstance(data, list):
        logger.warning("Unexpected Naukri response format", extra={"raw_response": json.dumps(data, indent=2)[:300]})
        return []

    jobs = []
    for job in data:
        if not isinstance(job, dict):
            continue
        jobs.append({
            "title": job.get("title") or job.get("jobTitle"),
            "company": job.get("company") or job.get("companyName"),
            "location": job.get("location") or job.get("jobLocation"),
            "description": (job.get("jobDescription") or job.get("description") or "")[:1000],
            "required_skills": job.get("keySkills") or job.get("skills") or [],
            "experience": job.get("experience") or job.get("experienceRequired"),
            "url": job.get("jobUrl") or job.get("url"),
            "source": "naukri"
        })
    return jobs

def fetch_all_jobs() -> list:
    logger.info("Fetching jobs from JSearch")
    jsearch_jobs = fetch_jsearch_jobs()
    logger.info("Found JSearch jobs", extra={"count": len(jsearch_jobs)})

    logger.info("Fetching jobs from Naukri")
    try:
        naukri_jobs = fetch_naukri_jobs()
        logger.info("Found Naukri jobs", extra={"count": len(naukri_jobs)})
    except Exception as e:
        logger.error("Naukri fetch failed", exc_info=True)
        naukri_jobs = []

    all_jobs = jsearch_jobs + naukri_jobs
    logger.info("Total jobs fetched", extra={"total_jobs": len(all_jobs)})
    return all_jobs

if __name__ == "__main__":
    import json
    jobs = fetch_all_jobs()
    logger.info("Sample jobs", extra={"jobs": jobs[:2]})