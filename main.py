from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from resume_analyzer import extract_resume_text, analyze_resume
from ai_engine import review_resume
from job_search import search_jobs
from database import init_db, list_applications, upsert_application, update_application, delete_application
from application import ApplicationCreate, ApplicationUpdate

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(
    title="JOBHUNT AI",
    description="Your Personal AI Job Discovery Assistant",
    version="3.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"app": "JOBHUNT AI", "message": "Your AI career assistant is running.", "status": "success"}

@app.get("/health")
def health():
    return {"status": "healthy", "app": "JOBHUNT AI"}

@app.get("/jobs")
def get_jobs(keyword: str = "", region: str = "all"):
    try:
        return search_jobs(keyword=keyword, region=region)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Job search failed: {str(error)}")

@app.post("/analyze-resume")
async def analyze_uploaded_resume(file: UploadFile = File(...), target_job: str = ""):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF resume.")
    try:
        resume_text = extract_resume_text(file.file)
        if not resume_text.strip():
            raise HTTPException(status_code=400, detail="No readable text found in this PDF.")
        basic_analysis = analyze_resume(resume_text)
        ai_review = review_resume(resume_text, target_job)
        return {
            "filename": file.filename,
            "status": "success",
            "target_job": target_job,
            "analysis": basic_analysis,
            "ai_review": ai_review,
            "ai_available": not str(ai_review).startswith("ERROR:")
        }
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Unable to analyze this PDF: {str(error)}")
    finally:
        await file.close()

@app.get("/applications")
def get_applications():
    return {"applications": list_applications()}

@app.post("/applications")
def create_application(payload: ApplicationCreate):
    try:
        result = upsert_application(payload.model_dump())
        return {"status": "success", "application": result}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

@app.patch("/applications/{job_id}")
def edit_application(job_id: str, payload: ApplicationUpdate):
    try:
        result = update_application(job_id, payload.status, payload.notes)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if result is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    return {"status": "success", "application": result}

@app.delete("/applications/{job_id}")
def remove_application(job_id: str):
    if not delete_application(job_id):
        raise HTTPException(status_code=404, detail="Application not found.")
    return {"status": "success", "message": "Application deleted."}
