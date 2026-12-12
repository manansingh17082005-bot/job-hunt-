from ollama_ai import analyze_resume_with_ai

def review_resume(resume_text: str, target_job: str = "") -> str:
    """Run the local Ollama resume review."""
    return analyze_resume_with_ai(resume_text, target_job)
