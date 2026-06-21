import logging
import requests
import json

logger = logging.getLogger(__name__)

def compare_skills(resume_skills: list, job_skills: list) -> dict:
    resume_lower = [s.lower() for s in resume_skills]

    matched = [s for s in job_skills if s.lower() in resume_lower]
    missing = [s for s in job_skills if s.lower() not in resume_lower]
    match_percent = round((len(matched) / len(job_skills)) * 100) if job_skills else 0

    return {
        "matched_skills": matched,
        "missing_skills": missing,
        "match_percent": match_percent
    }

def categorize_gap_skills(missing_skills: list) -> dict:
    if not missing_skills:
        return {"quick": [], "medium": [], "longterm": []}

    prompt = f"""You are a senior software engineer and career coach.
Categorize these missing skills by how long it takes to learn them for a Java Spring Boot developer with 6 months experience.

Missing skills: {missing_skills}

Return ONLY a JSON object, no explanation, no markdown, no backticks:
{{
  "quick": ["skill1"],
  "medium": ["skill2"],
  "longterm": ["skill3"]
}}

Categories:
- quick: 1-2 weeks to learn (e.g. new library, tool, minor framework)
- medium: 1-3 months to learn (e.g. Docker, Kubernetes, new language basics)
- longterm: 3+ months to learn (e.g. AWS architect, ML, system design)

Return ONLY the JSON:"""

    response = requests.post(
        "http://localhost:8080/v1/chat/completions",
        json={
            "model": "llama3.1",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 400
        }
    )

    raw = response.json()["choices"][0]["message"]["content"]
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start == -1 or end == 0:
        return {"quick": [], "medium": [], "longterm": []}

    try:
        return json.loads(raw[start:end])
    except:
        return {"quick": [], "medium": [], "longterm": []}

def analyze_gap(resume: dict, jobs: list) -> list:
    resume_skills = resume.get("current_skills", [])
    resume_months = parse_experience_months(resume)
    # filter irrelevant jobs
    before = len(jobs)
    jobs = [j for j in jobs if is_relevant_job(j, resume)]
    logger.info("Filtered relevant jobs", extra={
        "before": before,
        "after": len(jobs),
        "resume_experience_months": resume_months
    })
    results = []

    for job in jobs:
        if not is_relevant_job(job, resume):
            continue

        job_skills = job.get("required_skills", [])
        comparison = compare_skills(resume_skills, job_skills)
        exp_match = check_experience_match(resume_months, job)

        logger.info("Analyzing skill gap for job", extra={
            "title": job.get("title", ""),
            "company": job.get("company", ""),
            "match_percent": comparison["match_percent"],
            "missing_skills_count": len(comparison["missing_skills"])
        })
        categories = categorize_gap_skills(comparison["missing_skills"])

        # penalize match % if experience requirement not met
        match_percent = comparison["match_percent"]
        if not exp_match["meets_experience"] and exp_match["required_experience_months"] > 0:
            match_percent = round(match_percent * 0.7)  # 30% penalty

        results.append({
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "url": job.get("url"),
            "source": job.get("source"),
            "required_skills": job_skills,
            "matched_skills": comparison["matched_skills"],
            "missing_skills": comparison["missing_skills"],
            "match_percent": match_percent,
            "experience_match": exp_match,
            "gap_categories": categories
        })

    results.sort(key=lambda x: x["match_percent"], reverse=True)
    return results   

def parse_experience_months(resume: dict) -> int:
    """Extract total experience in months from resume."""
    from datetime import datetime
    total_months = 0
    for exp in resume.get("experience", []):
        duration = exp.get("duration", "")
        # e.g "December 2024 – Present"
        try:
            parts = duration.replace("–", "-").replace("—", "-").split("-")
            start_str = parts[0].strip()
            end_str = parts[1].strip() if len(parts) > 1 else "Present"
            
            if end_str.lower() == "present":
                end_date = datetime.now()
            else:
                end_date = datetime.strptime(end_str.strip(), "%B %Y")
            
            start_date = datetime.strptime(start_str.strip(), "%B %Y")
            months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month)
            total_months += max(0, months)
        except:
            pass
    return total_months

def check_experience_match(resume_months: int, job: dict) -> dict:
    """Check if candidate experience matches job requirement."""
    experience = job.get("experience", 0)
    
    # handle string like "3-6 yrs" from Naukri
    required_months = 0
    if isinstance(experience, str):
        import re
        numbers = re.findall(r'\d+', experience)
        if numbers:
            required_months = int(numbers[0]) * 12  # use minimum
    elif isinstance(experience, (int, float)):
        required_months = int(experience)  # JSearch returns months directly

    meets = resume_months >= required_months
    return {
        "resume_experience_months": resume_months,
        "required_experience_months": required_months,
        "meets_experience": meets
    }

def is_relevant_job(job: dict, resume: dict) -> bool:
    """Filter out irrelevant jobs based on title and skills overlap."""
    title = (job.get("title") or "").lower()
    description = (job.get("description") or "").lower()
    resume_skills = [s.lower() for s in resume.get("current_skills", [])]

    # must have at least one tech keyword in title
    tech_keywords = [
        "java", "spring", "backend", "software", "developer",
        "engineer", "fullstack", "microservice", "api", "cloud",
        "devops", "architect", "programmer", "technical"
    ]
    title_relevant = any(kw in title for kw in tech_keywords)

    # must have at least 2 resume skills mentioned in description
    skills_in_desc = sum(1 for s in resume_skills if s in description)
    skills_relevant = skills_in_desc >= 2

    return title_relevant or skills_relevant