import logging
import requests
import json

logger = logging.getLogger(__name__)

def extract_skills_from_jd(job: dict) -> list:
    title = job.get("title", "")
    description = job.get("description", "")
    existing_skills = job.get("required_skills", [])

    # if we already have 3+ skills skip LLM call
    if existing_skills and len(existing_skills) >= 3:
        return existing_skills

    prompt = f"""You are a technical recruiter. Extract ALL required technical skills from this job posting.
Return ONLY a JSON array of skill strings. No explanation, no markdown, no backticks.

Job Title: {title}
Job Description: {description}

Example output: ["Java", "Spring Boot", "Microservices", "REST APIs", "Docker"]

Return ONLY the JSON array:"""

    response = requests.post(
        "http://localhost:8080/v1/chat/completions",
        json={
            "model": "llama3.1",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 300
        }
    )

    raw = response.json()["choices"][0]["message"]["content"]
    start = raw.find("[")
    end = raw.rfind("]") + 1
    if start == -1 or end == 0:
        return []

    try:
        return json.loads(raw[start:end])
    except:
        return []

def enrich_jobs_with_skills(jobs: list) -> list:
    enriched = []
    for i, job in enumerate(jobs):
        logger.info("Extracting skills from job description", extra={
            "index": i + 1,
            "total_jobs": len(jobs),
            "job_title": job.get("title", ""),
            "company": job.get("company", "")
        })
        skills = extract_skills_from_jd(job)
        job["required_skills"] = skills
        enriched.append(job)
    return enriched