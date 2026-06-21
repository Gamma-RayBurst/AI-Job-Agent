import logging
import requests
import json

logger = logging.getLogger(__name__)

def rewrite_resume_for_job(resume: dict, job: dict) -> dict:
    """Tailor resume for a job — only reorder skills and rewrite summary."""
    import copy
    tailored = copy.deepcopy(resume)

    job_title = job.get("title", "")
    job_company = job.get("company", "")
    job_skills = job.get("required_skills", [])
    matched_skills = job.get("matched_skills", [])

    # Step 1 — reorder skills, matched ones first
    original_skills = resume.get("current_skills", [])
    matched_lower = [s.lower() for s in matched_skills]
    priority = [s for s in original_skills if s.lower() in matched_lower]
    rest = [s for s in original_skills if s.lower() not in matched_lower]
    tailored["current_skills"] = priority + rest

    # Step 2 — rewrite only the summary via Llama
    prompt = f"""Write a professional resume summary in 2 sentences for this candidate applying to a specific job.

Candidate skills: {matched_skills}
Target role: {job_title}

Rules:
- Maximum 2 sentences
- Mention the TARGET ROLE/TITLE, not the company name
- Highlight matched skills
- Do not invent anything
- Do not mention any company name
- Return ONLY the summary text, no labels, no quotes

Summary:"""

    response = requests.post(
        "http://localhost:8080/v1/chat/completions",
        json={
            "model": "llama3.1",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 150
        }
    )

    summary = response.json()["choices"][0]["message"]["content"].strip()
    tailored["summary"] = summary

    # Step 3 — keep ALL original experience highlights untouched
    tailored["experience"] = resume.get("experience", [])

    return tailored


def inject_gap_skills(tailored_resume: dict, selected_gap_skills: list) -> dict:
    """Add user selected gap skills to resume skills section as normal skills."""
    if not selected_gap_skills:
        return tailored_resume

    existing = tailored_resume.get("current_skills", [])
    existing_lower = [s.lower() for s in existing]

    for skill in selected_gap_skills:
        if skill.lower() not in existing_lower:
            existing.append(skill)

    tailored_resume["current_skills"] = existing
    return tailored_resume


def generate_resume_for_job(resume: dict, job: dict, selected_gap_skills: list = []) -> dict:
    """Full resume generation for one job."""
    logger.info("Rewriting resume for job", extra={
        "title": job.get("title"),
        "company": job.get("company")
    })

    # Step 1 — rewrite resume for job
    tailored = rewrite_resume_for_job(resume, job)

    # Step 2 — inject selected gap skills if user chose any
    if selected_gap_skills:
        tailored = inject_gap_skills(tailored, selected_gap_skills)
        logger.info("Added gap skills to tailored resume", extra={"selected_gap_skills": selected_gap_skills})

    return tailored


def generate_resumes_for_top_jobs(resume: dict, ranked_jobs: list, top_n: int = 10) -> list:
    """Generate tailored resumes for top N jobs."""
    results = []
    for i, job in enumerate(ranked_jobs[:top_n]):
        logger.info("Generating resume for top job", extra={
            "index": i + 1,
            "top_n": top_n,
            "title": job.get("title"),
            "company": job.get("company")
        })
        tailored_resume = generate_resume_for_job(resume, job)
        results.append({
            "job": job,
            "tailored_resume": tailored_resume,
            "gap_skills": job.get("missing_skills", [])
        })
    return results


if __name__ == "__main__":
    # Sample/placeholder data for standalone testing only.
    # No real personal info here on purpose — this file is committed to
    # git. For real end-to-end use, run via the FastAPI app or
    # pipeline.py with your own resume.pdf at the project root (it's
    # gitignored, so it stays private), or set the RESUME_PATH env var.
    sample_resume = {
        "name": "Jane Doe",
        "email": "jane.doe@example.com",
        "phone": "+91 90000 00000",
        "location": "Bengaluru, India",
        "summary": "Backend developer with experience in Java and Spring Boot.",
        "current_skills": ["Java", "Spring Boot", "Microservices", "REST APIs"],
        "experience": [
            {
                "company": "Example Corp",
                "role": "Software Engineer",
                "duration": "Jan 2024 – Present",
                "highlights": [
                    "Built RESTful APIs using Java Spring Boot.",
                    "Implemented async messaging with Kafka."
                ]
            }
        ],
        "education": [
            {
                "degree": "BE Computer Science",
                "institution": "Example University",
                "year": "2023"
            }
        ],
        "awards": ["Sample Award"]
    }

    sample_job = {
        "title": "Software Engineer - Java Backend",
        "company": "Sample Company",
        "required_skills": ["Java", "Spring Boot", "Microservices", "GEN AI"],
        "matched_skills": ["Java", "Spring Boot", "Microservices"],
        "missing_skills": ["GEN AI"]
    }

    result = generate_resume_for_job(sample_resume, sample_job)
    print("\nTailored resume (no gap skills):")
    print(json.dumps(result, indent=2))

    result_with_gap = generate_resume_for_job(
        sample_resume, sample_job,
        selected_gap_skills=["GEN AI"]
    )
    print("\nTailored resume (with GEN AI added):")
    print(json.dumps(result_with_gap, indent=2))