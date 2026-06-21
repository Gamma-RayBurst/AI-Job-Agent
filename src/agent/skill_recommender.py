import requests
import json
from collections import Counter

def recommend_skills(all_gap_results: list) -> list:
    # count how many jobs need each missing skill
    skill_counter = Counter()
    for job in all_gap_results:
        for skill in job.get("missing_skills", []):
            skill_counter[skill.lower()] += 1

    # get top 10 most demanded missing skills
    top_missing = [skill for skill, count in skill_counter.most_common(10)]

    if not top_missing:
        return []

    prompt = f"""You are a senior career coach for backend developers.
Based on these skills that appear most frequently in job postings, recommend the top 5 skills to learn next for a Java Spring Boot developer with 6 months experience at TCS.

Most demanded missing skills: {top_missing}

Return ONLY a JSON array of objects, no explanation, no markdown, no backticks:
[
  {{
    "skill": "skill name",
    "priority": 1,
    "reason": "one line why this skill matters",
    "learn_in": "estimated time to learn"
  }}
]

Return ONLY the JSON array:"""

    response = requests.post(
        "http://localhost:8080/v1/chat/completions",
        json={
            "model": "llama3.1",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 600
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