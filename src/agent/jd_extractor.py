import logging
import requests
import json
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr
from dotenv import load_dotenv
load_dotenv()
class JobSkills(BaseModel):
    skills: list[str] = Field(description="Technical skills required by the job")

llm = ChatOpenAI(
    base_url="http://localhost:8080/v1",
    api_key=SecretStr("not-needed"),
    model="local",
    temperature=0,
    max_completion_tokens=512,
)

prompt = ChatPromptTemplate.from_messages([
    ("system", "Extract only the technical skills the job description asks for."),
    ("human", "{description}"),
])

chain = (prompt | llm.with_structured_output(JobSkills, method="json_schema")).with_retry(stop_after_attempt=2)

logger = logging.getLogger(__name__)

def extract_skills_from_jd(job: dict) -> list[str]:
    try:
        result = chain.invoke({"description": job.get("description", "")})
        return JobSkills.model_validate(result).skills
    except Exception as e:
        print(f"Skill extraction failed: {e}")
        return job.get("required_skills", [])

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