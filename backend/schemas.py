from __future__ import annotations

from typing import Any, Annotated

from pydantic import BaseModel, Field


def merge_dicts(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    if isinstance(left, dict):
        merged.update(left)
    if isinstance(right, dict):
        merged.update(right)
    return merged


def append_unique(left: list[Any] | None, right: list[Any] | None) -> list[Any]:
    items: list[Any] = []
    for value in (left or []) + (right or []):
        if value not in items:
            items.append(value)
    return items


def extend_lists(left: list[Any] | None, right: list[Any] | None) -> list[Any]:
    return [*(left or []), *(right or [])]


class SupervisorDecision(BaseModel):
    missing_fields: list[str] = Field(default_factory=list, description='需要补充的必填字段')
    review_required: bool = Field(default=False, description='是否需要人工确认')
    review_prompt: str = Field(default='', description='确认提示文本')
    review_id: str = Field(default='', description='审核会话标识')


class TripRequest(BaseModel):
    raw_message: str = Field(default='', description='用户原始输入')
    destination: str = Field(default='', description='目的地')
    departure_city: str = Field(default='', description='出发地')
    days: int = Field(default=0, ge=0, le=30, description='旅行天数')
    departure_date: str = Field(default='', description='出发日期')
    return_date: str = Field(default='', description='返回日期')
    start_date: str = Field(default='', description='起止日期文本')
    start_time: str = Field(default='', description='出发时间')
    end_time: str = Field(default='', description='结束时间')
    budget: int | None = Field(default=None, description='预算')
    travelers: int = Field(default=1, ge=1, le=20, description='人数')
    preferences: list[str] = Field(default_factory=list, description='偏好')
    confirmed: bool = Field(default=False, description='是否确认')


class TravelState(BaseModel):
    messages: list[dict[str, str]] = Field(default_factory=list, description='消息列表')
    trip_request: TripRequest = Field(default_factory=TripRequest, description='旅行需求')
    confirmed: bool = Field(default=False, description='根状态确认标记')
    assistant_message: str = Field(default='', description='助手回复文本')
    missing_fields: list[str] = Field(default_factory=list, description='缺失字段')
    task_queue: list[str] = Field(default_factory=list, description='任务队列')
    attraction_results: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    food_results: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    weather_results: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    route_results: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    transport_results: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    budget_estimate: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    draft_plan: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    final_plan: Annotated[dict[str, Any], merge_dicts] = Field(default_factory=dict)
    user_confirmed: bool = Field(default=False, description='用户是否确认')
    error_info: str = Field(default='', description='错误信息')
    supervisor_decision: SupervisorDecision = Field(default_factory=SupervisorDecision)
    review_required: bool = Field(default=False, description='是否需要审核')
    review_prompt: str = Field(default='', description='审核提示')
    review_id: str = Field(default='', description='审核会话标识')
    current_agent: str = Field(default='', description='当前正在执行的 agent 标识')
    ui_events: Annotated[list[dict[str, Any]], extend_lists] = Field(default_factory=list)
    step_statuses: Annotated[list[dict[str, Any]], extend_lists] = Field(default_factory=list)
