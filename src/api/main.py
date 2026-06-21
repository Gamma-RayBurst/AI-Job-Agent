import sys
import os
import shutil
import uuid
import logging
import subprocess
import time
import atexit
import json

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import List
import requests

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'parser'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'fetcher'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'agent'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'resume'))

from resume_parser import parse_resume_with_llm
from job_fetcher import fetch_jsearch_jobs, fetch_naukri_jobs
from jd_extractor import enrich_jobs_with_skills
from gap_analyzer import analyze_gap
from skill_recommender import recommend_skills
from resume_generator import generate_resume_for_job
from pdf_exporter import generate_pdf
from pipeline import run_pipeline_stream

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================
# LLM SERVER LIFECYCLE — auto start/stop llama.cpp server
# ============================================================

LLM_SCRIPT_PATH = "E:\\llama-vulkan\\start-llm.ps1"
LLM_HEALTH_URL = "http://localhost:8080/health"
llm_process = None


def is_llm_running() -> bool:
    try:
        res = requests.get(LLM_HEALTH_URL, timeout=2)
        return res.status_code == 200
    except Exception:
        return False


def start_llm_server():
    """Start llama.cpp server via PowerShell script if not already running."""
    global llm_process

    if is_llm_running():
        logger.info("LLM server already running, skipping start.")
        return

    logger.info("Starting LLM server...")
    llm_process = subprocess.Popen(
        ["powershell.exe", "-ExecutionPolicy", "Bypass", "-File", LLM_SCRIPT_PATH],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # wait for server to become healthy, up to 60 seconds
    for _ in range(60):
        if is_llm_running():
            logger.info("LLM server is up and healthy.")
            return
        time.sleep(1)

    logger.warning("LLM server did not respond to health check within 60s.")


def stop_llm_server():
    """Stop the llama.cpp server process if we started it."""
    global llm_process
    if llm_process is not None:
        logger.info("Stopping LLM server...")
        try:
            llm_process.send_signal(subprocess.signal.CTRL_BREAK_EVENT)
            llm_process.wait(timeout=10)
        except Exception:
            llm_process.kill()
        llm_process = None
        logger.info("LLM server stopped.")


# ============================================================
# FASTAPI APP
# ============================================================

app = FastAPI(title="AI Job Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "E:\\ai-job-agent\\uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# in-memory store for current session — fine for a personal local tool
SESSION = {
    "resume": None,
    "ranked_jobs": None,
    "recommendations": None
}


@app.on_event("startup")
async def startup_event():
    start_llm_server()


@app.on_event("shutdown")
async def shutdown_event():
    stop_llm_server()


# also register atexit as a safety net for hard kills (Ctrl+C etc.)
atexit.register(stop_llm_server)


def build_search_query(resume: dict) -> tuple:
    skills = resume.get("current_skills", [])
    location = resume.get("location", "India")
    top_skills = skills[:3] if skills else ["Software Engineer"]
    query = " ".join(top_skills)
    city = location.split(",")[0].strip() if "," in location else location
    return query, city


@app.get("/llm-status")
async def llm_status():
    """Check if the LLM server is currently running."""
    return {"running": is_llm_running()}


@app.post("/analyze")
async def analyze_resume(file: UploadFile = File(...)):
    """Upload resume -> run full pipeline -> return top 10 jobs with gaps.

    Kept as-is for backwards compatibility / Swagger testing.
    The frontend now uses /analyze-stream instead so it can show
    live progress, but this endpoint still works standalone.
    """

    if not is_llm_running():
        raise HTTPException(status_code=503, detail="LLM server is not ready yet. Please wait and retry.")

    # save uploaded file
    file_id = str(uuid.uuid4())[:8]
    saved_path = os.path.join(UPLOAD_DIR, f"{file_id}_{file.filename}")
    with open(saved_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    logger.info(f"Resume uploaded: {saved_path}")

    # Step 1 — parse resume
    resume = parse_resume_with_llm(saved_path)
    logger.info(f"Resume parsed: {resume.get('name')}")

    # Step 2 — fetch jobs dynamically
    query, city = build_search_query(resume)
    jsearch_jobs = fetch_jsearch_jobs(query=query, location="India")

    try:
        naukri_jobs = fetch_naukri_jobs(query=query, location=city)
    except Exception as e:
        logger.warning(f"Naukri fetch failed: {e}")
        naukri_jobs = []

    all_jobs = jsearch_jobs + naukri_jobs
    logger.info(f"Total jobs fetched: {len(all_jobs)}")

    # Step 3 — enrich with skills
    all_jobs = enrich_jobs_with_skills(all_jobs)

    # Step 4 — gap analysis (includes relevance + experience filtering)
    ranked_jobs = analyze_gap(resume, all_jobs)

    # Step 5 — skill recommendations
    recommendations = recommend_skills(ranked_jobs)

    # keep top 10 for this session
    top_jobs = ranked_jobs[:10]

    # attach a job_id to each job so frontend can reference it
    for i, job in enumerate(top_jobs):
        job["job_id"] = i

    # store in session for PDF generation later
    SESSION["resume"] = resume
    SESSION["ranked_jobs"] = top_jobs
    SESSION["recommendations"] = recommendations

    return {
        "resume": resume,
        "jobs": top_jobs,
        "recommendations": recommendations
    }


@app.post("/analyze-stream")
async def analyze_resume_stream(file: UploadFile = File(...)):
    """
    Same job as /analyze, but streams progress events to the browser
    over Server-Sent Events as each pipeline stage completes, instead
    of blocking silently for 3-5 minutes and returning once at the end.
    """

    if not is_llm_running():
        raise HTTPException(status_code=503, detail="LLM server is not ready yet. Please wait and retry.")

    file_id = str(uuid.uuid4())[:8]
    saved_path = os.path.join(UPLOAD_DIR, f"{file_id}_{file.filename}")
    with open(saved_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    logger.info(f"Resume uploaded (stream): {saved_path}")

    def event_generator():
        for event in run_pipeline_stream(saved_path):
            # Server-Sent Events wire format: "data: <json>\n\n"
            yield f"data: {json.dumps(event)}\n\n"

            if event.get("stage") == "complete":
                # save into SESSION so /generate-pdf keeps working exactly as before
                result = event["result"]
                SESSION["resume"] = result["resume"]
                SESSION["ranked_jobs"] = result["jobs"]
                SESSION["recommendations"] = result["recommendations"]

    return StreamingResponse(event_generator(), media_type="text/event-stream")


class GeneratePdfRequest(BaseModel):
    job_id: int
    selected_gap_skills: List[str] = []


@app.post("/generate-pdf")
async def generate_pdf_endpoint(request: GeneratePdfRequest):
    """Generate tailored PDF for a specific job with selected gap skills."""

    if SESSION["resume"] is None or SESSION["ranked_jobs"] is None:
        raise HTTPException(status_code=400, detail="No resume analyzed yet. Call /analyze first.")

    jobs = SESSION["ranked_jobs"]
    job = next((j for j in jobs if j.get("job_id") == request.job_id), None)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found in current session.")

    logger.info(f"Generating PDF for job_id={request.job_id} with gap skills={request.selected_gap_skills}")

    tailored = generate_resume_for_job(
        SESSION["resume"],
        job,
        selected_gap_skills=request.selected_gap_skills
    )

    pdf_path = generate_pdf(tailored, job)

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=os.path.basename(pdf_path)
    )


@app.get("/health")
async def health_check():
    return {"status": "ok", "llm_running": is_llm_running()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)