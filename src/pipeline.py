import logging
import sys
import os
import json

logger = logging.getLogger(__name__)

sys.path.append(os.path.join(os.path.dirname(__file__), 'parser'))
sys.path.append(os.path.join(os.path.dirname(__file__), 'fetcher'))
sys.path.append(os.path.join(os.path.dirname(__file__), 'agent'))
sys.path.append(os.path.join(os.path.dirname(__file__), 'resume'))
from resume_generator import generate_resume_for_job
from pdf_exporter import generate_pdf

from resume_parser import parse_resume_with_llm
from job_fetcher import fetch_jsearch_jobs, fetch_naukri_jobs
from jd_extractor import extract_skills_from_jd
from gap_analyzer import analyze_gap
from skill_recommender import recommend_skills

# Configurable via env var so this isn't tied to one machine's E:\ drive.
# Defaults to "resume.pdf" at the project root (gitignored, stays private).
PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..")
RESUME_PATH = os.environ.get("RESUME_PATH", os.path.join(PROJECT_ROOT, "resume.pdf"))


def build_search_query(resume: dict) -> tuple:
    skills = resume.get("current_skills", [])
    location = resume.get("location", "India")
    top_skills = skills[:3] if skills else ["Software Engineer"]
    query = " ".join(top_skills)
    city = location.split(",")[0].strip() if "," in location else location
    return query, city


def run_pipeline_stream(resume_path: str = None):
    """
    Generator version of the pipeline.

    Instead of computing everything and returning once at the end,
    this yields a small dict after every meaningful step. The caller
    (the /analyze-stream SSE endpoint in main.py) forwards each
    yielded dict to the browser immediately, so the UI can show real
    progress instead of a fake timer.

    Every yielded event has a "stage" key the frontend uses to know
    what kind of update this is, plus a human readable "message".
    The very last yielded event has stage == "complete" and carries
    the full result payload under "result" — this mirrors exactly
    what the old /analyze endpoint used to return in one shot.
    """
    resume_path = resume_path or RESUME_PATH

    # ---- Step 1: parse resume ----
    yield {"stage": "parsing_resume", "message": "Parsing resume..."}
    resume = parse_resume_with_llm(resume_path)
    logger.info("Parsed resume", extra={
        "resume_name": resume.get("name"),
        "current_skills": resume.get("current_skills")
    })
    yield {
        "stage": "parsed_resume",
        "message": f"Parsed resume for {resume.get('name')} — {len(resume.get('current_skills', []))} skills found",
    }

    # ---- Step 2: fetch jobs ----
    query, city = build_search_query(resume)
    yield {"stage": "fetching_jobs", "message": f"Searching jobs for '{query}' near {city}..."}

    jsearch_jobs = fetch_jsearch_jobs(query=query, location="India")
    yield {"stage": "fetched_jsearch", "message": f"Found {len(jsearch_jobs)} jobs from JSearch"}

    try:
        naukri_jobs = fetch_naukri_jobs(query=query, location=city)
        yield {"stage": "fetched_naukri", "message": f"Found {len(naukri_jobs)} jobs from Naukri"}
    except Exception as e:
        logger.error("Naukri fetch failed", exc_info=True)
        naukri_jobs = []
        yield {"stage": "fetched_naukri", "message": "Naukri fetch failed, continuing with JSearch only"}

    all_jobs = jsearch_jobs + naukri_jobs
    yield {"stage": "total_jobs", "message": f"Total jobs fetched: {len(all_jobs)}"}

    # ---- Step 3: extract required skills from each job description ----
    # this is the slow step (one LLM call per job) — yield progress after
    # every single job so the frontend can show a real "[7/23]" counter
    total = len(all_jobs)
    for i, job in enumerate(all_jobs):
        title = (job.get("title") or "")[:50]
        yield {
            "stage": "extracting_skills",
            "message": f"[{i + 1}/{total}] {title}",
            "current": i + 1,
            "total": total,
        }
        skills = extract_skills_from_jd(job)
        job["required_skills"] = skills

    yield {"stage": "extracted_skills", "message": f"Extracted required skills for all {total} jobs"}

    # ---- Step 4: gap analysis ----
    yield {"stage": "analyzing_gaps", "message": "Scoring match % and analyzing skill gaps..."}
    ranked_jobs = analyze_gap(resume, all_jobs)
    yield {"stage": "analyzed_gaps", "message": f"Ranked {len(ranked_jobs)} relevant jobs"}

    # ---- Step 5: skill recommendations ----
    yield {"stage": "recommending_skills", "message": "Generating prioritized skill recommendations..."}
    recommendations = recommend_skills(ranked_jobs)
    yield {"stage": "recommended_skills", "message": f"Generated {len(recommendations)} skill recommendations"}

    # attach job_id for frontend reference (same as old /analyze did)
    top_jobs = ranked_jobs[:10]
    for i, job in enumerate(top_jobs):
        job["job_id"] = i

    # ---- final event: everything the frontend needs, same shape as /analyze used to return ----
    yield {
        "stage": "complete",
        "message": "Analysis complete",
        "result": {
            "resume": resume,
            "jobs": top_jobs,
            "recommendations": recommendations,
        },
    }


def run_pipeline(resume_path: str = None) -> dict:
    """
    Non-streaming wrapper kept for backwards compatibility —
    drains the generator and returns only the final result.
    Lets you still run `python src/pipeline.py` directly from
    the terminal exactly like before.
    """
    final_result = None
    for event in run_pipeline_stream(resume_path):
        stage = event.get("stage")
        message = event.get("message")
        print(f"[{stage}] {message}")
        if stage == "complete":
            final_result = event["result"]
    return final_result


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    result = run_pipeline()
    print(f"\nTotal jobs analyzed: {len(result['jobs'])}")