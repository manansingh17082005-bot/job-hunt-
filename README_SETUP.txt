JOBHUNT AI - COMPLETED LOCAL SETUP

1. Keep the folder structure:
   JOBHUNT_AI_completed/
     Backend/
     Frontend/
     DATA/  (created automatically)

2. Open PowerShell in Backend:
   cd "PATH_TO_JOBHUNT_AI_completed\Backend"

3. Install dependencies:
   py -m pip install -r requirements.txt

4. Ensure Ollama is installed and the model is available:
   ollama pull llama3.2
   ollama serve

   If Ollama is already running in the background, do not start a second server.

5. Start the API:
   py -m uvicorn main:app --reload

6. Open the frontend:
   Open Frontend\Index.html in your browser.
   The frontend calls http://127.0.0.1:8000.

7. API documentation:
   http://127.0.0.1:8000/docs

Notes:
- Application tracker records are stored in DATA\jobhunt.db (SQLite).
- Job feeds depend on the external Jobicy and Arbeitnow services.
- Match percentages are heuristic relevance indicators, not hiring probabilities.
- Resume content score is preliminary, not a verified ATS score.
- Ollama review is local; if Ollama is stopped, basic PDF analysis may still complete
  with an error message in the AI review field.
- This is a local development setup, not a public production deployment.
