# JOBHUNT AI

A local job-discovery and career-support dashboard with:
- Job listings from the Jobicy and Arbeitnow public feeds
- Heuristic role/skill matching
- PDF resume content analysis
- Optional resume feedback through a local Ollama model
- A SQLite application tracker

## Run locally

All files are currently in the repository root.

```powershell
py -m pip install -r requirements.txt
ollama pull llama3.2
py -m uvicorn main:app --reload
```

Keep the backend terminal open, then open `Index.html` in your browser.

- Health check: http://127.0.0.1:8000/health
- API documentation: http://127.0.0.1:8000/docs

Ollama must be running locally for AI resume feedback. Basic PDF analysis can still work without it.

## Important deployment note

GitHub Pages can host the static dashboard files, but it cannot run this Python FastAPI backend or Ollama. A public deployment needs a separately hosted backend, a configured API URL, and appropriate security settings. The current setup is intended for local development.

Match percentages are heuristic indicators, not hiring probabilities. The resume content score is not a verified ATS score. Always verify a listing on the original employer's website.
