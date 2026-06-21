# AI Job Agent

A fully local, zero-cost AI agent that reads your resume, finds real job openings, scores skill gaps against each one, and generates a tailored resume PDF per job — all running on your own GPU, no cloud API calls, no subscription.

## What it does

1. **Parses your resume** (PDF) into structured data using a local LLM
2. **Fetches live job listings** from JSearch (RapidAPI) and Naukri (Apify), built dynamically from your actual skills — no hardcoded search terms
3. **Extracts required skills** from every job description using the LLM
4. **Scores match %** between your skills and each job, with experience-level and relevance filtering so irrelevant or out-of-reach postings get filtered out
5. **Recommends top skills to learn**, ranked by how often they show up across your job matches
6. **Generates a tailored resume PDF per job** — reorders your skills by relevance, rewrites the summary for the target role, and lets you choose which gap skills to add once you've actually learned them (never auto-added)

## Why it's built this way

- **100% local LLM inference** — runs Llama 3.1 8B via `llama.cpp` with the Vulkan backend, so it works on AMD GPUs without needing ROCm. No OpenAI/Anthropic API costs.
- **Live progress streaming** — the backend streams real pipeline progress (Server-Sent Events) to the frontend as each job description is processed, instead of a fake loading bar.
- **Resume integrity preserved** — the LLM is deliberately *not* allowed to rewrite your actual work experience bullets. It only reorders skills and rewrites the summary, so your real achievements never get diluted or hallucinated.
- **No company-name leakage** — generated resumes reference the target *role*, never the target *company*, so one tailored resume can't accidentally get sent to the wrong employer.

## Stack

| Layer | Tech |
|---|---|
| LLM runtime | `llama.cpp` + Vulkan (local, GPU-accelerated) |
| Model | Llama 3.1 8B Instruct (Q4_K_M GGUF) |
| Backend | Python, FastAPI, Server-Sent Events |
| PDF generation | Jinja2 + WeasyPrint (ATS-safe single-column template) |
| Frontend | React + Vite |
| Job data | JSearch (RapidAPI), Naukri (via Apify) |

## Architecture

```
resume.pdf
    │
    ▼
resume_parser.py ──► structured resume JSON (skills, experience, education)
    │
    ▼
job_fetcher.py ──► live job listings from JSearch + Naukri
    │
    ▼
jd_extractor.py ──► required skills per job (LLM)
    │
    ▼
gap_analyzer.py ──► match %, skill gaps, experience/relevance filtering
    │
    ▼
skill_recommender.py ──► top skills to learn, ranked by demand
    │
    ▼
resume_generator.py + pdf_exporter.py ──► tailored PDF per job
```

All of this is orchestrated by `pipeline.py`, which streams progress events that the FastAPI backend forwards live to the React frontend.

## Setup

### 1. Prerequisites

- Python 3.12
- Node.js (LTS)
- A GGUF-format LLM (this project was built and tested with Llama 3.1 8B Instruct Q4_K_M)
- `llama.cpp` built with Vulkan support ([releases](https://github.com/ggml-org/llama.cpp/releases))
- API keys: [JSearch on RapidAPI](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch) (free tier available), [Apify](https://apify.com) (free tier available)

### 2. Clone and configure

```bash
git clone https://github.com/yourusername/ai-job-agent.git
cd ai-job-agent
cp .env.example .env
# edit .env and add your RAPIDAPI_KEY and APIFY_API_TOKEN
```

### 3. Backend setup

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

Place your own resume as `resume.pdf` in the project root (this file is gitignored and never committed).

### 4. Frontend setup

```bash
cd frontend
npm install
```

### 5. LLM server

Point `LLM_START_SCRIPT` (see Configuration below) at a PowerShell/shell script that launches your local `llama-server` binary with your model loaded. An example:

```powershell
& "path\to\llama-server.exe" `
  -m "path\to\your-model.gguf" `
  -ngl 99 `
  -c 4096 `
  --flash-attn on `
  --port 8080
```

### 6. Run everything

Easiest: double-click `start-ai-job-agent.bat` (Windows) — it starts the LLM server, backend, and frontend in sequence.

Or manually, in three terminals:

```bash
# Terminal 1 — LLM server
./start-llm.ps1

# Terminal 2 — backend
venv\Scripts\activate
python src\api\main.py

# Terminal 3 — frontend
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Configuration

All machine-specific paths are configurable via environment variables instead of being hardcoded, so this runs the same way on any machine:

| Variable | Default | Purpose |
|---|---|---|
| `RESUME_PATH` | `./resume.pdf` | Path to your resume |
| `LLM_START_SCRIPT` | `./llm/start-llm.ps1` | Script that launches your local LLM server |
| `UPLOAD_DIR` | `./uploads` | Where uploaded resumes are temporarily stored |
| `RESUME_OUTPUT_DIR` | `./resumes` | Where generated tailored PDFs are saved |
| `RAPIDAPI_KEY` | — | JSearch API key |
| `APIFY_API_TOKEN` | — | Apify API token (for Naukri scraping) |

## Privacy

Your resume, uploaded files, and every generated tailored PDF are gitignored by default — none of your personal data is ever committed to this repository. The `.env` file holding your API keys is also gitignored; only `.env.example` (a template with no real values) is tracked.

## Notes

- This was built as a learning project to go from a Java/Spring Boot background into local LLM serving, FastAPI, and React — see the code for inline comments explaining design decisions made along the way.
- Skills selected from the "gap skills" panel are only added to a resume once you've actually learned them — nothing is auto-injected or fabricated.
