# app/main.py
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List
import os, json, re, time, httpx

# ======== MODELS =========
class Task(BaseModel):
    id: int
    title: str
    description: str
    duration_minutes: int
    depends_on: List[int]

class PlanRequest(BaseModel):
    goal: str

class PlanResponse(BaseModel):
    goal: str
    tasks: List[Task]

# ======== APP INIT ========
app = FastAPI(title="Smart Task Planner - Hugging Face Edition")

app.mount("/", StaticFiles(directory="static", html=True), name="static")

# ======== SECURITY & CONFIG ========
FRONTEND_TOKEN = os.getenv("FRONTEND_TOKEN", "securetoken123")
HF_API_KEY = os.getenv("HF_API_KEY", "")
MODEL_ID = os.getenv("HF_MODEL", "mistralai/Mistral-7B-Instruct-v0.2")

origins = [
    "https://your-frontend-domain.com",  # Replace with actual frontend URL
    "https://*.railway.app"
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["POST"],
    allow_headers=["*"]
)

# ======== RATE LIMITER ========
request_log = {}

def rate_limit(ip: str, limit: int = 10, per_seconds: int = 60):
    now = time.time()
    if ip not in request_log:
        request_log[ip] = []
    request_log[ip] = [t for t in request_log[ip] if t > now - per_seconds]
    if len(request_log[ip]) >= limit:
        return False
    request_log[ip].append(now)
    return True

# ======== TASK GENERATION ========
async def generate_tasks_with_hf(goal: str):
    prompt = f"""
    You are a smart project planner.
    Break down this goal into 6–10 actionable tasks.
    Each task should include:
    - id (number)
    - title (short)
    - description
    - duration_minutes (integer)
    - depends_on (list of ids)

    Respond ONLY in JSON array format:
    Goal: "{goal}"
    """

    headers = {"Authorization": f"Bearer {HF_API_KEY}"}
    payload = {"inputs": prompt, "parameters": {"max_new_tokens": 600, "temperature": 0.3}}

    async with httpx.AsyncClient() as client:
        r = await client.post(
            f"https://api-inference.huggingface.co/models/{MODEL_ID}",
            headers=headers, json=payload, timeout=40
        )

    if r.status_code != 200:
        raise HTTPException(status_code=500, detail=f"HF API error: {r.text}")

    content = r.json()
    text = content[0]["generated_text"] if isinstance(content, list) else str(content)

    match = re.search(r"(\[.*\])", text, re.S)
    if not match:
        raise HTTPException(status_code=500, detail="Failed to parse model response")

    arr = json.loads(match.group(1))
    return [Task(**t) for t in arr]

# ======== FALLBACK PLANNER ========
def deterministic_planner(goal: str):
    base_tasks = [
        "Define objective",
        "Identify key milestones",
        "Design architecture",
        "Develop backend",
        "Develop frontend",
        "Integrate and test",
        "Prepare documentation and demo"
    ]
    tasks = []
    for i, title in enumerate(base_tasks, start=1):
        tasks.append(Task(
            id=i,
            title=title,
            description=f"{title} for goal: {goal}",
            duration_minutes=45,
            depends_on=[i-1] if i > 1 else []
        ))
    return tasks

# ======== ROUTES ========
@app.post("/plan", response_model=PlanResponse)
async def create_plan(req: PlanRequest, request: Request, x_token: str = Header(None)):
    if x_token != FRONTEND_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid API token")

    if not rate_limit(request.client.host):
        raise HTTPException(status_code=429, detail="Too many requests, slow down")

    if not HF_API_KEY:
        tasks = deterministic_planner(req.goal)
        return PlanResponse(goal=req.goal, tasks=tasks)

    try:
        tasks = await generate_tasks_with_hf(req.goal)
        return PlanResponse(goal=req.goal, tasks=tasks)
    except Exception as e:
        print("HF Fallback:", e)
        tasks = deterministic_planner(req.goal)
        return PlanResponse(goal=req.goal, tasks=tasks)
