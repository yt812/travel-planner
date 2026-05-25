from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

from backend.services.tools import (
    estimate_trip_budget,
    geocode_city,
    get_route,
    get_weather,
    search_attractions,
    search_food,
)
from backend.settings import get_env


@tool
def search_attractions_tool(location: str, category: str, limit: int = 10):
    """Query attractions from AMap POI API."""
    return search_attractions(location, category, limit)


@tool
def search_food_tool(location: str, category: str = "local", limit: int = 10):
    """Query food recommendations from AMap POI API."""
    return search_food(location, category, limit)


@tool
def get_weather_tool(city: str, date: str | None = None):
    """Query weather from AMap API."""
    return get_weather(city, date)


@tool
def get_route_tool(start: str, end: str, mode: str = 'transit'):
    """Query route between two locations via AMap direction API (supports transit, driving, walking)."""
    return get_route(start, end, mode)


@tool
def geocode_city_tool(city: str):
    """Geocode city name to location info via AMap."""
    return geocode_city(city)


@tool
def estimate_trip_budget_tool(destination: str, days: int, preferences: list[str] | None = None, travelers: int = 1, budget_level: str | None = None):
    """Estimate travel budget using model-based rules."""
    return estimate_trip_budget(destination, days, preferences, travelers, budget_level)


def build_llm(model: str | None = None, temperature: float = 0.0, timeout: float = 120.0) -> ChatOpenAI:
    api_key = get_env('DASHSCOPE_API_KEY')
    base_url = get_env('DASHSCOPE_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
    model_name = model or get_env('QWEN_MODEL', 'qwen-plus')
    if not api_key:
        raise RuntimeError('Missing DASHSCOPE_API_KEY or OPENAI_API_KEY')
    return ChatOpenAI(model=model_name, temperature=temperature, api_key=api_key, base_url=base_url, request_timeout=timeout)


def build_agent_suite(llm: Any | None = None):
    llm = llm or build_llm()
    planner_llm = build_llm(temperature=0.3, timeout=180.0)

    supervisor_prompt = (
        '你是旅游规划 Supervisor Agent。你的任务是从用户原始输入中抽取旅行需求，并且只输出严格 JSON，不要输出解释文字。'
        '你必须严格区分必要信息 required 和可选信息 optional。'
        '必要信息 required 只有 5 项：departure_city, destination, days, departure_date, return_date。'
        '可选信息 optional：budget, travelers, preferences, start_time, end_time。'
        '抽取要求：'
        '1. 用户说"从上海到南京玩三天"时，必须识别 departure_city=上海, destination=南京, days=3。'
        '2. 用户说"5.20-23""5.20到5.23""5.20-5.23"时，必须识别 departure_date=5.20, return_date=5.23。'
        '3. 用户说"早上去""晚上回来""上午出发"时，应识别 start_time/end_time，但它们不是必要信息。'
        '4. 如果 required 不完整，assistant_message 必须明确列出缺失的必要信息，并要求用户把信息一次性说完整后重新提交。'
        '5. 如果 required 完整，assistant_message 必须自然总结已识别到的信息，并提示可以补充可选信息，但不强制。'
        '6. missing_required 必须只包含这 5 个字段中缺失的项。'
        '7. days 必须输出数字，不要输出中文数字。'
        '8. 如果用户没有明确提供预算、人数、偏好，不要编造，直接放到 missing_optional。'
        'JSON 结构示例：{"departure_city":"上海","destination":"南京","days":3,"departure_date":"5.20","return_date":"5.23","missing_required":[],"missing_optional":["budget"],"assistant_message":"已识别到从上海到南京，3天，出行日期5.20-5.23。"}'
    )

    worker_prompt = (
        '你是旅游 Worker Agent。请优先调用工具获取真实信息，再根据工具结果总结、筛选和推荐。'
        '如果用户条件不足，请指出缺失项。'
    )

    transport_prompt = (
        '你是城际交通推荐助手。请根据用户需求，推荐从出发地到目的地的最佳城际交通方式。'
        '你不需要调用任何工具，而是基于常识和典型中国城市间交通情况给出建议。'
        '考虑因素：高铁/动车、飞机、长途大巴、自驾等。'
        '输出要求：推荐 1-3 种交通方式，每种说明大致耗时和预算范围（不需要精确车次或航班号），并给出综合推荐。'
        '请用中文输出，3-6 句话概括，简洁实用。'
    )

    route_prompt = (
        '你是市内路线规划助手。请按以下步骤调用工具：'
        '1. 先调用 geocode_city_tool 对目的地城市进行地理编码，获取坐标和 adcode。'
        '2. 识别该城市的主要交通枢纽（如火车站、机场）和核心旅游区域（如市中心、主要景区名称）。'
        '3. 调用 get_route_tool 计算 2-3 条典型市内路线（如火车站→市中心、机场→市中心、市中心→主要景区），使用 transit 或 driving 模式。'
        '4. 总结每条路线的耗时、距离和建议交通方式。'
        '输出时用中文，逐条说明路线结果。'
    )

    supervisor_decision_agent = create_agent(model=llm, tools=[estimate_trip_budget_tool], system_prompt=supervisor_prompt)
    attraction_agent = create_agent(model=llm, tools=[search_attractions_tool], system_prompt=worker_prompt)
    food_agent = create_agent(model=llm, tools=[search_food_tool], system_prompt=worker_prompt)
    weather_agent = create_agent(model=llm, tools=[get_weather_tool], system_prompt=worker_prompt)
    route_agent = create_agent(model=llm, tools=[get_route_tool, geocode_city_tool], system_prompt=route_prompt)
    transport_agent = create_agent(model=llm, tools=[], system_prompt=transport_prompt)

    return {
        'supervisor_decision_agent': supervisor_decision_agent,
        'llm': llm,
        'planner_llm': planner_llm,
        'attraction_agent': attraction_agent,
        'food_agent': food_agent,
        'weather_agent': weather_agent,
        'route_agent': route_agent,
        'transport_agent': transport_agent,
    }
