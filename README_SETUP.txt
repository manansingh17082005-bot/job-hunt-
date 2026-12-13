JOBHUNT AI - LOCAL SETUP

IMPORTANT
All project files currently live in the repository root.
The dashboard is a local-first development app. It is not a cloud service.

1. Download or clone this repository.

2. Open PowerShell in the project folder (the folder containing main.py):
   cd "C:\PATH\TO\job-hunt-"

3. Install Python dependencies:
   py -m pip install -r requirements.txt

4. Make sure Ollama is installed and the model is available:
   ollama pull llama3.2
   Ollama normally runs in the background on Windows. If it is not running,
   open a separate PowerShell window and run: ollama serve

5. Start the backend from the project root:
   py -m uvicorn main:app --reload

6. Open Index.html in your browser.
   The dashboard connects to http://127.0.0.1:8000.

7. Run the offline regression tests from the project root:
   py -m unittest discover -s tests -v
   These tests do not call external job feeds or send email.

8. Check the backend:
   http://127.0.0.1:8000/health
   API documentation: http://127.0.0.1:8000/docs


JOB SOURCES

The job-search adapter currently supports these public sources:
- Jobicy
- Arbeitnow
- Remotive (remote roles; credit Remotive and link to the original post)
- RemoteOK (remote roles; credit RemoteOK and link to the original post)
- Adzuna India (optional; requires your own API app_id and app_key)
- Greenhouse public career boards (optional; configure board tokens)
- Lever public career boards (optional; configure site names)

The two existing sources, Jobicy and Arbeitnow, work without credentials.
Remotive and RemoteOK are remote-focused feeds. Adzuna provides India job
search through its API and requires registration for credentials.
Greenhouse and Lever adapters search only the employer boards you configure.
This is not a crawler for every company, and it does not bypass logins,
CAPTCHAs, robots rules, or platform access controls.

OPTIONAL SOURCE CONFIGURATION (PowerShell)

Adzuna India:
   $env:JOBHUNT_ADZUNA_APP_ID = "YOUR_APP_ID"
   $env:JOBHUNT_ADZUNA_APP_KEY = "YOUR_APP_KEY"

Greenhouse public board tokens (comma-separated):
   $env:JOBHUNT_GREENHOUSE_BOARDS = "companytoken1,companytoken2"

Lever public site names (comma-separated):
   $env:JOBHUNT_LEVER_SITES = "companysite1,companysite2"

These environment variables apply to the current PowerShell session. Do not
commit API keys or passwords to GitHub. Register for Adzuna credentials at:
https://developer.adzuna.com/overview

For company ATS boards, use the public board token/site name from the employer's
own Greenhouse or Lever careers URL. Do not guess company tokens.


IMPORTANT WORKFLOW LIMITATIONS

- Uploading a PDF runs resume analysis. Recognized skills are copied into the
  browser's matching preferences and a fresh job search is started.
- Preferred job titles remain controlled by your selected role preferences.
- Match scores are heuristic relevance indicators, not hiring probabilities.
- Job feeds can be incomplete, delayed, duplicated, or contain expired listings.
  Verify every vacancy and eligibility on the original employer page.
- Application submission is NOT automatic in this version. Approval requests
  only record your decision; they do not send an application, email, or WhatsApp.
- Automatic application submission is possible only where the employer/platform
  provides an authorized integration and the required candidate fields can be
  validated. Many job boards do not provide applicant-side submission APIs.
- Email sending requires a separately configured mail integration. WhatsApp
  sending requires an approved WhatsApp Business integration. Do not store
  normal account passwords in source code.

TROUBLESHOOTING

- If the dashboard cannot connect, keep the backend PowerShell window open and
  confirm /health returns a healthy status.
- If using the GitHub Pages copy, the page is only the static frontend. The
  Python backend and Ollama still need to run locally unless deployed separately.
- If the tracker is unavailable, job discovery should still be attempted.
- Resume AI feedback requires local Ollama and the llama3.2 model.
- SQLite data is created automatically in the project's DATA folder.
- This is a local development setup, not a production deployment.
