from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from resume_analyzer import extract_resume_text, analyze_resume
from ai_engine import review_resume
from job_search import search_jobs
from database import init_db, list_applications, upsert_application, update_application, delete_application
from application import ApplicationCreate, ApplicationUpdate
from application_assistant import prepare_application, close_browser
from approvals import (
    init_approval_db, ApprovalCreate, ApprovalDecision,
    create_approval_request, list_approval_requests, resolve_approval
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    init_approval_db()
    yield

app = FastAPI(title="JOBHUNT AI", description="Your Personal AI Job Discovery Assistant", version="3.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["null"],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def restrict_to_local_clients(request: Request, call_next):
    """Keep this local-first application API inaccessible to remote clients."""
    import ipaddress
    host = request.client.host if request.client else ""
    try:
        is_local = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_local = host == "localhost"
    if not is_local:
        return JSONResponse(status_code=403, content={"detail": "JOBHUNT AI is configured for local-machine use only."})
    return await call_next(request)

@app.get("/")
def home():
    return {"app": "JOBHUNT AI", "message": "Your AI career assistant is running.", "status": "success"}

@app.get("/health")
def health():
    return {"status": "healthy", "app": "JOBHUNT AI"}

@app.get("/jobs")
def get_jobs(keyword: str = "", region: str = "all", roles: str = "", skills: str = ""):
    try:
        role_list = [x.strip() for x in roles.split(",") if x.strip()]
        skill_list = [x.strip() for x in skills.split(",") if x.strip()]
        return search_jobs(keyword=keyword, region=region, preferred_roles=role_list, preferred_skills=skill_list)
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
        return {"filename": file.filename, "status": "success", "target_job": target_job,
                "analysis": basic_analysis, "ai_review": ai_review,
                "ai_available": not str(ai_review).startswith("ERROR:")}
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
        return {"status": "success", "application": upsert_application(payload.model_dump())}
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

@app.get("/approvals")
def get_approvals():
    return {"requests": list_approval_requests()}

@app.post("/approvals")
def request_approval(payload: ApprovalCreate):
    return {"approval": create_approval_request(payload)}

@app.post("/approvals/resolve")
def decide_approval(payload: ApprovalDecision):
    try:
        return resolve_approval(payload.token, payload.decision)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/application-assistant/prepare")
def application_assistant_prepare(payload: dict):
    try:
        profile=payload.get("profile") or {}
        if not isinstance(profile,dict): raise ValueError("Profile must be an object.")
        return prepare_application(str(payload.get("url","")),profile)
    except ValueError as e: raise HTTPException(status_code=400,detail=str(e))
    except RuntimeError as e: raise HTTPException(status_code=503,detail=str(e))
    except Exception as e: raise HTTPException(status_code=502,detail=f"Could not prepare application: {str(e)[:250]}")

@app.post("/application-assistant/close")
def application_assistant_close():
    return close_browser()
