# AI Hiring Platform

A small hiring workspace for role briefs, structured interviews, and saved interview transcripts. When a Gemini API key is configured, Gemini creates role-specific questions and follow-ups from the job brief and the candidate's prior answers. Without a key or when Gemini is unavailable, interviews use the built-in question templates.

## Run locally

```bash
cd hiring-platform-backend
python3 -m venv .venv
.venv/bin/python -m pip install "fastapi[standard]>=0.168.4,<0.169.0" "openai>=1.40,<3.0" "python-dotenv>=1.0,<2.0"
cp .env.example .env
# Add your Gemini API key to .env
.venv/bin/python -m uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The backend serves the frontend and API from the same origin. SQLite data is stored in `hiring.db` in the backend folder.

## Gemini configuration

Set `GEMINI_API_KEY` in `hiring-platform-backend/.env`. The model defaults to `gemini-3.5-flash-lite`; set `GEMINI_MODEL` to choose another compatible model. The `.env` file is ignored by Git. Do not commit API keys.

Gemini is used to generate interview questions and follow-ups. It does not score or recommend candidates. Interview transcripts remain available to the hiring team for human review.
