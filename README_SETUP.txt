JOBHUNT AI - LOCAL SETUP

IMPORTANT: All project files currently live in the repository root.
There are no separate Backend or Frontend folders.

1. Download or clone this repository.

2. Open PowerShell in the project folder (the folder containing main.py):
   cd "C:\PATH\TO\job-hunt-"

3. Install Python dependencies:
   py -m pip install -r requirements.txt

4. Make sure Ollama is installed and the model is available:
   ollama pull llama3.2

   Ollama normally runs in the background on Windows. If it is not running,
   open a separate PowerShell window and run:
   ollama serve

5. Start the backend from the project root:
   py -m uvicorn main:app --reload

6. Open the dashboard:
   Open Index.html in your browser.
   The dashboard connects to http://127.0.0.1:8000.

7. Check the backend:
   http://127.0.0.1:8000/health
   API documentation: http://127.0.0.1:8000/docs

TROUBLESHOOTING
- If the dashboard says it cannot connect, keep the backend PowerShell window
  open and confirm /health returns {"status":"healthy","app":"JOBHUNT AI"}.
- If using the GitHub Pages copy, the page is only the static frontend.
  The Python backend and Ollama still need to run on your computer. A public
  hosted version requires deploying the backend separately and changing the
  frontend API address to that hosted backend.
- If the tracker is unavailable, job discovery will still be attempted.
- Job feeds depend on external Jobicy and Arbeitnow services.
- Match percentages are heuristic relevance indicators, not hiring probabilities.
- The resume content score is preliminary and is not a verified ATS score.
- Resume AI feedback requires the local Ollama service and llama3.2 model.
- The SQLite database is created automatically in the project's DATA folder.
- This is a local development setup, not a production deployment.
