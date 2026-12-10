import fitz
import requests
import json
from langsmith import traceable

def extract_text_from_pdf(pdf_path: str) -> str:
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
      page_text = page.get_text()
      if isinstance(page_text, str):
        text += page_text
    return text.strip()

@traceable
def parse_resume_with_llm(pdf_path: str) -> dict:
    raw_text = extract_text_from_pdf(pdf_path)
    
    prompt = f"""You are a resume parser. Extract information from this resume and return ONLY a JSON object with no extra text, no markdown, no backticks.

The JSON must follow this exact structure:
{{
  "name": "full name",
  "email": "email address",
  "phone": "phone number",
  "location": "city, country",
  "summary": "professional summary in 1-2 sentences",
  "current_skills": ["skill1", "skill2"],
  "experience": [
    {{
      "company": "company name",
      "role": "job title",
      "duration": "start - end",
      "highlights": ["achievement1", "achievement2"]
    }}
  ],
  "education": [
    {{
      "degree": "degree name",
      "institution": "college name",
      "year": "graduation year"
    }}
  ],
  "awards": ["award1", "award2"]
}}

Resume text:
{raw_text}

Return ONLY the JSON object:"""

    response = requests.post(
        "http://localhost:8080/v1/chat/completions",
        json={
            "model": "llama3.1",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 1500
        }
    )

    raw_output = response.json()["choices"][0]["message"]["content"]
    
    start = raw_output.find("{")
    end = raw_output.rfind("}") + 1
    json_str = raw_output[start:end]
    
    return json.loads(json_str)

if __name__ == "__main__":
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    result = parse_resume_with_llm("E:\ai-job-agent\resume.pdf")
    logging.getLogger(__name__).info("Parsed resume result", extra={"result": result})