# app/schemas.py
from pydantic import BaseModel
from typing import List, Optional


class PlanRequest(BaseModel):
    goal: str
    deadline_days: Optional[int] = None


class Task(BaseModel):
    id: int
    title: str
    description: str
    duration_minutes: int
    depends_on: List[int] = []


class PlanResponse(BaseModel):
    goal: str
    tasks: List[Task]