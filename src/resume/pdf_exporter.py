import os
import re
import logging
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

logger = logging.getLogger(__name__)

# Configurable so this works on any machine, not just the original E:\ drive.
# Falls back to a "resumes" folder at the project root if no env var is set.
PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
OUTPUT_DIR = os.environ.get("RESUME_OUTPUT_DIR", os.path.join(PROJECT_ROOT, "resumes"))
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")


def ensure_output_dir():
    os.makedirs(OUTPUT_DIR, exist_ok=True)


def clean(text):
    if not text:
        return ""
    return str(text).strip()


def safe_filename(text: str) -> str:
    """Remove characters that aren't safe for filenames."""
    text = re.sub(r'[\\/*?:"<>|]', '', text)
    text = text.replace(" ", "_")
    return text


def generate_pdf(resume: dict, job: dict, filename: str = None) -> str:
    """Generate a tailored, ATS-safe PDF resume using Jinja2 + WeasyPrint."""
    ensure_output_dir()

    if not filename:
        company = safe_filename(clean(job.get("company", "company")))[:25]
        title = safe_filename(clean(job.get("title", "job")))[:25]
        filename = f"{company}_{title}.pdf"

    filepath = os.path.join(OUTPUT_DIR, filename)

    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
    template = env.get_template("resume_template.html")

    # clean text fields before rendering
    safe_resume = {
        "name": clean(resume.get("name")),
        "phone": clean(resume.get("phone")),
        "email": clean(resume.get("email")),
        "location": clean(resume.get("location")),
        "summary": clean(resume.get("summary")),
        "current_skills": resume.get("current_skills", []),
        "experience": resume.get("experience", []),
        "education": resume.get("education", []),
        "awards": resume.get("awards", []),
    }

    html_content = template.render(resume=safe_resume)
    HTML(string=html_content).write_pdf(filepath)

    if os.path.exists(filepath):
        size = os.path.getsize(filepath)
        print(f"  PDF saved: {filepath} ({size} bytes)")
    else:
        print(f"  WARNING: PDF write reported success but file NOT found at: {filepath}")

    logger.info("PDF generated", extra={"filepath": filepath})
    return filepath


if __name__ == "__main__":
    # Sample/placeholder data for standalone testing only.
    # No real personal info here on purpose — this file is committed to
    # git. For real end-to-end use, run via the FastAPI app or
    # pipeline.py with your own resume.pdf at the project root (it's
    # gitignored, so it stays private).
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), os.pardir, 'parser'))
    sys.path.append(os.path.dirname(__file__))
    from resume_generator import generate_resume_for_job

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

    tailored = generate_resume_for_job(
        sample_resume, sample_job,
        selected_gap_skills=["GEN AI"]
    )

    path = generate_pdf(tailored, sample_job)
    print(f"\nGenerated: {path}")