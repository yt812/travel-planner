from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class TravelRequest(BaseModel):
    message: str
    session_id: str | None = None
    trip_request: dict[str, Any] | None = None


class ResumeReviewRequest(BaseModel):
    review_id: str
    confirmed: bool = True
    payload: dict[str, Any] = {}


class TravelPlanRequest(BaseModel):
    destination: str
    departure_city: str
    days: int = Field(ge=1, le=30)
    departure_date: str
    return_date: str
    budget: int | None = None
    preferences: list[str] = []
    travelers: int = Field(default=1, ge=1, le=20)
    start_date: str | None = None
    end_date: str | None = None


class ModifyRequest(BaseModel):
    plan_id: str
    modification: str


class RealtimeRequest(BaseModel):
    city: str
    query_type: Literal["weather", "hotel", "route", "attraction"]
    entities: dict[str, Any] = {}


class ReviewRequest(BaseModel):
    session_id: str | None = None
    review_id: str | None = None
    task_type: str
    payload: dict[str, Any] = {}


class ReviewDecisionRequest(BaseModel):
    session_id: str | None = None
    review_id: str
    task_type: str
    confirmed: bool
    payload: dict[str, Any] = {}


class AgentOutput(BaseModel):
    session_id: str
    task_type: str
    review_required: bool = False
    review_prompt: str | None = None
    data: dict[str, Any]


class PlanSummary(BaseModel):
    id: str
    title: str
    destination: str
    days: int
    departure_city: str
    depart_date: str
    created_at: str


class PlanListResponse(BaseModel):
    plans: list[PlanSummary]


class PlanDetailResponse(BaseModel):
    id: str
    title: str
    destination: str
    days: int
    departure_city: str
    depart_date: str
    created_at: str
    plan: dict[str, Any]
