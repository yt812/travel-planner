from __future__ import annotations

import json
import re
import sys
import time
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Send, interrupt

from backend.agents import build_agent_suite
from backend.schemas import TravelState
from backend.services.tools import estimate_trip_budget

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def _truncate_text(text: str, max_chars: int = 800) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + '…[已截断]'


_AGENT_LABELS: dict[str, str] = {
    'weather_agent': '天气',
    'attraction_agent': '景点',
    'food_agent': '美食',
    'transport_agent': '城际交通',
    'route_agent': '市内路线',
}

# Phase 1: 并行执行的 worker（彼此无依赖）
_PARALLEL_WORKERS = ['weather_agent', 'attraction_agent', 'food_agent', 'transport_agent']


class TravelWorkflow:
    def __init__(self):
        self.agents = build_agent_suite()
        self.checkpointer = MemorySaver()

    # ── 工具方法 ──────────────────────────────────────────────

    def _extract_text(self, result: Any) -> str:
        def _clean(text: str) -> str:
            text = text.strip()
            if text.startswith('```'):
                lines = [line for line in text.splitlines() if not line.strip().startswith('```')]
                text = '\n'.join(lines).strip()
            return text

        if result is None:
            return ''
        if isinstance(result, str):
            return _clean(result)
        if isinstance(result, dict):
            for key in ('output_text', 'output', 'content', 'text', 'final', 'final_plan', 'answer'):
                value = result.get(key)
                if isinstance(value, str) and value.strip():
                    return _clean(value)
                if isinstance(value, dict):
                    nested = value.get('content') or value.get('text') or value.get('output') or value.get('final_plan')
                    if isinstance(nested, str) and nested.strip():
                        return _clean(nested)
            structured = result.get('structured_response')
            if isinstance(structured, str) and structured.strip():
                return _clean(structured)
            messages = result.get('messages')
            if isinstance(messages, list):
                for message in reversed(messages):
                    content = getattr(message, 'content', None)
                    if isinstance(message, dict):
                        content = message.get('content')
                    if isinstance(content, str) and content.strip():
                        return _clean(content)
        return ''

    def _safe_tool_text(self, value: Any) -> str:
        if value is None:
            return '暂无信息'
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for key in ('text', 'content', 'summary', 'note'):
                item = value.get(key)
                if isinstance(item, str) and item.strip():
                    return item.strip()
            pois = value.get('pois')
            if isinstance(pois, list) and pois:
                lines = []
                for p in pois[:5]:
                    name = p.get('name', '')
                    addr = p.get('address', '')
                    tp = p.get('type', '')
                    lines.append(f"{name}（{tp}，{addr}）")
                return '；'.join(lines)
            forecasts = value.get('forecasts')
            if isinstance(forecasts, list):
                lines = []
                for fc in forecasts[:3]:
                    date = fc.get('date', '')
                    day_weather = fc.get('dayweather', '')
                    night_weather = fc.get('nightweather', '')
                    day_temp = fc.get('daytemp', '')
                    night_temp = fc.get('nighttemp', '')
                    lines.append(f"{date}：白天{day_weather} {day_temp}°C，夜间{night_weather} {night_temp}°C")
                return '；'.join(lines)
            route = value.get('route')
            if isinstance(route, dict):
                transits = route.get('transits')
                if isinstance(transits, list) and transits:
                    t = transits[0]
                    return f"推荐公共交通：{t.get('duration', '?')}秒，步行{t.get('walking_distance', '?')}米，费用约{t.get('cost', '?')}元"
            return json.dumps(value, ensure_ascii=False, default=str)
        return str(value)

    def _extract_poi_names(self, results: dict[str, Any]) -> list[str]:
        """从 agent 结果中提取景点/POI 名称列表。"""
        names: list[str] = []
        if not isinstance(results, dict):
            return names
        # 尝试从 data.pois 提取
        data = results.get('data') or results
        if isinstance(data, dict):
            pois = data.get('pois')
            if isinstance(pois, list):
                for p in pois:
                    name = p.get('name', '') if isinstance(p, dict) else ''
                    if name:
                        names.append(name)
        # 如果没找到，尝试从 text 中提取
        if not names:
            text = results.get('text') or results.get('content') or ''
            # 匹配中文名称（2-10字）后跟（或英文或地址的
            found = re.findall(r'([一-鿿]{2,10}(?:寺|庙|塔|湖|山|园|宫|街|馆|林|河|楼|阁|洞|瀑|峡|桥|陵|墓|堂|院|坊|城|岛|湾|滩|关|门))', text)
            names = list(dict.fromkeys(found))  # 去重保持顺序
        return names[:5]

    def _extract_request(self, state: TravelState) -> dict[str, Any]:
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request or {})
        raw_message = str(trip.get('raw_message') or '')
        text = raw_message.strip()

        if not trip.get('confirmed') and getattr(state, 'user_confirmed', False):
            trip['confirmed'] = True
        if not trip.get('confirmed') and getattr(state, 'confirmed', False):
            trip['confirmed'] = True

        if not trip.get('departure_date'):
            m = re.search(r'(\d{1,2}[./-]\d{1,2})\s*(?:-|到|至|~)\s*(\d{1,2}[./-]\d{1,2})', text)
            if m:
                trip['departure_date'], trip['return_date'] = m.group(1), m.group(2)
                trip['start_date'] = f'{m.group(1)}-{m.group(2)}'
        if not trip.get('departure_city') or not trip.get('destination'):
            m = re.search(r'([一-鿿]{2,12})\s*(?:->|→|到|去)\s*([一-鿿]{2,12})', text)
            if m:
                trip.setdefault('departure_city', m.group(1))
                trip.setdefault('destination', m.group(2))
        if not trip.get('days'):
            m = re.search(r'(\d+)\s*天', text)
            if m:
                trip['days'] = int(m.group(1))
        if not trip.get('travelers'):
            m = re.search(r'(\d+)\s*人', text)
            if m:
                trip['travelers'] = int(m.group(1))
        return trip

    def _review_payload(self, trip: dict[str, Any], review_id: str) -> dict[str, Any]:
        return {
            'review_id': review_id,
            'summary': {
                'departure_city': trip.get('departure_city', ''),
                'destination': trip.get('destination', ''),
                'days': trip.get('days', 0),
                'departure_date': trip.get('departure_date', ''),
                'return_date': trip.get('return_date', ''),
                'budget': trip.get('budget'),
                'travelers': trip.get('travelers', 1),
                'preferences': trip.get('preferences', []),
            },
            'prompt': f"我已识别到你的旅行需求：{trip.get('departure_city')}→{trip.get('destination')}，{trip.get('days')}天，日期{trip.get('departure_date')}-{trip.get('return_date')}。请确认是否正确。",
        }

    def _run_agent_with_tool(self, agent_name: str, prompt: str, result_key: str, query: dict[str, Any]):
        t0 = time.time()
        print(f'[{agent_name}] start')
        try:
            result = self.agents[agent_name].invoke({'messages': [{'role': 'user', 'content': prompt}]})
        except Exception as exc:
            elapsed = time.time() - t0
            print(f'[{agent_name}] FAILED after {elapsed:.1f}s: {exc}')
            result = {'error': str(exc)}
        elapsed = time.time() - t0
        msgs = result.get('messages') if isinstance(result, dict) else None
        msg_count = len(msgs) if isinstance(msgs, list) else 0
        last_msg_content = ''
        if msg_count > 0:
            last_msg = msgs[-1]
            last_msg_content = str(getattr(last_msg, 'content', '') or '')[:120]
        print(f'[{agent_name}] done in {elapsed:.1f}s: {msg_count} messages, last={last_msg_content}')
        text = self._extract_text(result)
        step_key = agent_name.replace('_agent', '')
        step_label = _AGENT_LABELS.get(agent_name, step_key)
        return {
            result_key: {'agent': agent_name, 'query': query, 'ok': isinstance(result, dict) and 'error' not in result, 'data': result, 'text': text, 'content': text},
            'step_statuses': [{'step': step_key, 'label': f'查询{step_label}', 'status': 'done'}],
        }

    # ── 图节点 ────────────────────────────────────────────────

    def supervisor(self, state: TravelState):
        trip = self._extract_request(state)
        required = ['departure_city', 'destination', 'days', 'departure_date', 'return_date']
        missing = [field for field in required if not trip.get(field)]
        if missing:
            prompt = f"请补全必填信息：{'、'.join(missing)}。"
            payload = {'type': 'missing_fields', 'missing_fields': missing, 'prompt': prompt}
            paused = interrupt(payload)
            if isinstance(paused, dict):
                if paused.get('confirmed'):
                    trip['confirmed'] = True
                if paused.get('trip_request'):
                    trip.update(paused['trip_request'])
            return {
                'trip_request': trip,
                'missing_fields': missing,
                'review_required': False,
                'review_prompt': prompt,
                'assistant_message': prompt,
            }

        if not trip.get('confirmed'):
            review_id = state.review_id or ''
            payload = self._review_payload(trip, review_id)
            paused = interrupt({'type': 'review_request', **payload})
            if isinstance(paused, dict):
                if paused.get('confirmed'):
                    trip['confirmed'] = True
                if paused.get('trip_request'):
                    trip.update(paused['trip_request'])
            if not trip.get('confirmed'):
                return {
                    'trip_request': trip,
                    'missing_fields': [],
                    'review_required': True,
                    'review_id': review_id,
                    'review_prompt': payload['prompt'],
                    'assistant_message': payload['prompt'],
                }

        print('[TravelWorkflow] confirmed=True, Phase 1: dispatching 4 parallel workers')
        return {
            'trip_request': trip,
            'missing_fields': [],
            'review_required': False,
            'review_prompt': '',
            'assistant_message': '好的，正在并行查询天气、景点、美食、城际交通，请稍等……',
            'step_statuses': [
                {'step': 'analysis', 'label': '正在分析需求', 'status': 'done'},
                {'step': 'weather', 'label': '正在查询天气', 'status': 'pending'},
                {'step': 'attraction', 'label': '正在查询景点', 'status': 'pending'},
                {'step': 'food', 'label': '正在查询美食', 'status': 'pending'},
                {'step': 'transport', 'label': '正在查询城际交通', 'status': 'pending'},
                {'step': 'route', 'label': '正在查询景点间路线', 'status': 'pending'},
                {'step': 'planner', 'label': '正在生成最终方案', 'status': 'pending'},
            ],
            'ui_events': [{'type': 'step', 'text': 'Phase 1: 并行查询天气、景点、美食、城际交通…'}],
        }

    # ── Phase 1: 并行 Worker ───────────────────────────────────

    def weather_agent(self, state: TravelState):
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request)
        destination = str(trip.get('destination') or '')
        start_date = trip.get('start_date')
        print(f'[weather_agent] start: destination={destination}, start_date={start_date}')
        prompt = f'查询{destination}天气并调用天气工具。出行日期：{start_date}。简要总结温度、降水、穿衣建议。'
        return self._run_agent_with_tool('weather_agent', prompt, 'weather_results', {'city': destination, 'date': start_date})

    def attraction_agent(self, state: TravelState):
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request)
        destination = str(trip.get('destination') or '')
        prefs = trip.get('preferences', ['culture'])
        category = ','.join(prefs) if isinstance(prefs, list) else str(prefs)
        print(f'[attraction_agent] start: destination={destination}, category={category}')
        prompt = f'请查询目的地景点并调用景点工具。\n目的地：{destination}\n偏好：{category}\n请推荐 3-5 个最值得去的景点，每个简要说明特色和游玩时间。'
        return self._run_agent_with_tool('attraction_agent', prompt, 'attraction_results', {'location': destination, 'category': category, 'limit': 5})

    def food_agent(self, state: TravelState):
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request)
        destination = str(trip.get('destination') or '')
        print(f'[food_agent] start: destination={destination}')
        prompt = f'请查询目的地美食并调用美食工具。\n目的地：{destination}\n请推荐 3-5 家特色餐厅或本地美食，简要说明推荐理由。'
        return self._run_agent_with_tool('food_agent', prompt, 'food_results', {'location': destination, 'category': 'local', 'limit': 5})

    def transport_agent(self, state: TravelState):
        """城际交通推荐 —— Phase 1 并行执行。"""
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request)
        origin = str(trip.get('departure_city') or '')
        dest = str(trip.get('destination') or '')
        budget = trip.get('budget')
        travelers = trip.get('travelers', 1)
        print(f'[transport_agent] start: {origin} → {dest}')
        prompt = (
            f'请推荐从 {origin} 到 {dest} 的城际交通方式。\n'
            f'人数：{travelers} 人，预算：{budget or "不限"}。\n'
            '请基于中国典型城市间交通情况给出建议，考虑高铁/动车、飞机、长途大巴、自驾等。\n'
            '输出时用中文 3-6 句话，说明推荐交通方式、大致耗时和人均费用范围，最后给出综合推荐。'
        )
        return self._run_agent_with_tool('transport_agent', prompt, 'transport_results', {'origin': origin, 'destination': dest, 'budget': budget, 'travelers': travelers})

    # ── Phase 2: 景点间路线（依赖 Phase 1 的 attraction_results）──

    def route_agent(self, state: TravelState):
        """市内景点间路线 —— Phase 2 串行，拿到景点列表后计算真实路线。"""
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request)
        dest = str(trip.get('destination') or '')

        # 从 attraction_results 中提取具体景点名称
        attraction_text = self._safe_tool_text(state.attraction_results)
        poi_names = self._extract_poi_names(state.attraction_results)

        print(f'[route_agent] start: destination={dest}, attraction_count={len(poi_names)}, names={poi_names}')

        if len(poi_names) >= 2:
            # 有具体景点 → 计算景点之间的路线
            pairs = []
            for i in range(len(poi_names) - 1):
                pairs.append(f"  {poi_names[i]} → {poi_names[i+1]}")
            route_prompt = (
                f'目的地：{dest}\n'
                f'推荐景点列表：{", ".join(poi_names)}\n\n'
                '请按以下步骤调用工具计算景点之间的真实路线：\n'
                '1. 对每个景点调用 geocode_city_tool 获取坐标（参数用景点全名）。\n'
                '2. 调用 get_route_tool 计算以下相邻景点间的公交路线（使用 transit 模式）：\n'
                + '\n'.join(pairs) + '\n\n'
                '3. 输出每条路线的详细信息：具体公交/地铁线路名称、步行距离、总耗时、预估费用。\n'
                '输出时用中文，按"出发地 → 目的地：线路详情"格式逐条说明。'
            )
        else:
            # 没有提取到具体景点 → 计算通用路线（市中心 ↔ 主要景区）
            route_prompt = (
                f'目的地：{dest}\n'
                f'已有的景点信息：{attraction_text}\n\n'
                '请按以下步骤操作：\n'
                '1. 调用 geocode_city_tool 对目的地城市进行地理编码。\n'
                '2. 识别该城市的主要交通枢纽（火车站、机场）和核心景区。\n'
                '3. 调用 get_route_tool 计算 2-3 条典型市内路线（火车站→市中心、市中心→主要景区），使用 transit 模式。\n'
                '4. 总结每条路线的耗时、距离和换乘方式。\n'
                '输出时用中文逐条说明。'
            )

        return self._run_agent_with_tool('route_agent', route_prompt, 'route_results', {'destination': dest, 'poi_names': poi_names})

    def collect_results(self, state: TravelState):
        """确认所有数据就绪后进入 planner。"""
        weather_ok = bool(self._safe_tool_text(state.weather_results) != '暂无信息')
        attraction_ok = bool(self._safe_tool_text(state.attraction_results) != '暂无信息')
        food_ok = bool(self._safe_tool_text(state.food_results) != '暂无信息')
        route_ok = bool(self._safe_tool_text(state.route_results) != '暂无信息')
        transport_ok = bool(self._safe_tool_text(state.transport_results) != '暂无信息')
        print(f'[collect_results] weather={weather_ok} attraction={attraction_ok} food={food_ok} route={route_ok} transport={transport_ok}')
        return {
            'step_statuses': [
                {'step': 'weather', 'label': '正在查询天气', 'status': 'done' if weather_ok else 'pending'},
                {'step': 'attraction', 'label': '正在查询景点', 'status': 'done' if attraction_ok else 'pending'},
                {'step': 'food', 'label': '正在查询美食', 'status': 'done' if food_ok else 'pending'},
                {'step': 'route', 'label': '正在查询景点间路线', 'status': 'done' if route_ok else 'pending'},
                {'step': 'transport', 'label': '正在查询城际交通', 'status': 'done' if transport_ok else 'pending'},
            ],
            'ui_events': [{'type': 'step', 'text': '全部数据采集完成，正在生成行程方案…'}],
        }

    def planner(self, state: TravelState):
        """直接调用 LLM 生成方案。"""
        t0 = time.time()
        trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request)
        destination = str(trip.get('destination') or '')
        days = int(trip.get('days') or 3)

        budget_estimate = state.budget_estimate or estimate_trip_budget(
            destination=destination,
            days=days,
            preferences=trip.get('preferences') if isinstance(trip.get('preferences'), list) else [],
            travelers=int(trip.get('travelers') or 1),
            budget_level=str(trip.get('budget') or '') if trip.get('budget') else None,
        )

        weather_text = _truncate_text(self._safe_tool_text(state.weather_results), 600)
        attraction_text = _truncate_text(self._safe_tool_text(state.attraction_results), 800)
        food_text = _truncate_text(self._safe_tool_text(state.food_results), 600)
        route_text = _truncate_text(self._safe_tool_text(state.route_results), 600)
        transport_text = _truncate_text(self._safe_tool_text(state.transport_results), 400)

        print(f'[planner] start: destination={destination}, days={days}')
        print(f'[planner] inputs: weather={len(weather_text)}chars, attraction={len(attraction_text)}chars, food={len(food_text)}chars, route={len(route_text)}chars, transport={len(transport_text)}chars')

        planner_prompt = f"""你是资深旅游规划师。请根据以下数据生成一份完整、可执行的 {days} 日游方案。

## 用户需求
- 出发地：{trip.get('departure_city', '未知')}
- 目的地：{destination}
- 天数：{days} 天
- 日期：{trip.get('start_date') or trip.get('departure_date', '')} - {trip.get('return_date', '')}
- 人数：{trip.get('travelers', 1)} 人
- 偏好：{', '.join(trip.get('preferences', [])) if trip.get('preferences') else '无特殊偏好'}
- 预算参考：{self._safe_tool_text(budget_estimate)}

## 实时数据
### 天气
{weather_text}

### 推荐景点
{attraction_text}

### 美食推荐
{food_text}

### 景点间真实路线（高德 API 实测数据，优先使用）
{route_text}

### 城际交通建议
{transport_text}

## 输出要求
严格输出以下 JSON（不要 Markdown 代码块标记，不要额外解释）：

**交通衔接要求**：每天的行程中，上午→中午→下午→晚上各时段之间必须写明交通方式。优先使用"景点间真实路线"中的高德实测数据（具体公交线路、耗时），如果没有对应数据则用常识估算（如"打车约20分钟，费用约30元"）。

{{
  "title": "吸引人的方案标题（10字以内）",
  "subtitle": "简短副标题（15字以内）",
  "warm_tips": "出行温馨提示（200字以内，包含天气穿衣建议、必备物品、注意事项）",
  "daily_plan": [
    {{
      "day": 1,
      "title": "第1天主题",
      "morning": "上午行程（含时间、地点、活动、结束后怎么前往午餐点）",
      "midday": "中午用餐建议（含怎么从上午景点到达、推荐菜品）",
      "afternoon": "下午行程（含怎么从餐厅到达、时间、地点、活动）",
      "evening": "晚上安排（含怎么从下午景点到达、以及回酒店交通）",
      "notes": "当天备注、交通总览"
    }}
  ],
  "schedule_text": "每日详细行程文本（按天分段，每段包含上午/中午/下午/晚上，必须写明景点之间的交通方式和大致耗时）",
  "budget_breakdown": {{
    "交通": "预估金额",
    "住宿": "预估金额",
    "餐饮": "预估金额",
    "门票": "预估金额",
    "其他": "预估金额",
    "总计": "预估总金额"
  }}
}}"""

        try:
            llm_response = self.agents['planner_llm'].invoke(planner_prompt)
        except Exception as exc:
            elapsed = time.time() - t0
            print(f'[planner] LLM call FAILED after {elapsed:.1f}s: {exc}')
            fail_text = f'方案生成失败：LLM 调用异常（{elapsed:.0f}秒超时或网络问题），请稍后重试。'
            return {
                'assistant_message': fail_text,
                'review_required': False,
                'review_prompt': fail_text,
                'error_info': fail_text,
                'ui_events': [{'type': 'error', 'text': fail_text}],
            }

        elapsed = time.time() - t0
        raw_text = str(llm_response.content) if hasattr(llm_response, 'content') else str(llm_response)
        print(f'[planner] LLM responded in {elapsed:.1f}s, {len(raw_text)} chars')

        try:
            clean = raw_text.strip()
            if clean.startswith('```'):
                lines = clean.splitlines()
                lines = [l for l in lines if not l.strip().startswith('```')]
                clean = '\n'.join(lines).strip()
            parsed = json.loads(clean)
        except Exception:
            print(f'[planner] JSON parse failed, raw preview: {raw_text[:300]}')
            parsed = {'warm_tips': raw_text, 'schedule_text': raw_text, 'daily_plan': []}

        daily_plan = parsed.get('daily_plan', [])
        if not isinstance(daily_plan, list):
            daily_plan = []

        final_plan = {
            'title': parsed.get('title', f'{destination} {days} 日游'),
            'subtitle': parsed.get('subtitle', ''),
            'warm_tips': parsed.get('warm_tips') or parsed.get('summary') or '',
            'schedule_text': parsed.get('schedule_text') or '',
            'daily_plan': daily_plan,
            'budget_breakdown': parsed.get('budget_breakdown', {}),
            'destination': destination,
            'days': days,
            'departure_city': trip.get('departure_city') or '',
            'start_date': trip.get('start_date') or '',
            'budget_estimate': budget_estimate,
            'summary': parsed.get('warm_tips') or parsed.get('summary') or '',
        }

        print(f'[planner] done in {elapsed:.1f}s: title={final_plan["title"]}, daily_plan items={len(daily_plan)} chars')

        review_prompt = f"最终方案已生成：{destination} {days} 天游玩方案，请查看。"
        return {
            'final_plan': final_plan,
            'review_required': True,
            'review_prompt': review_prompt,
            'assistant_message': review_prompt,
            'step_statuses': [{'step': 'planner', 'label': '正在生成最终方案', 'status': 'done'}],
            'ui_events': [
                {'type': 'final_plan', 'plan': final_plan},
                {'type': 'review', 'text': review_prompt},
            ],
        }

    def format_output(self, state: TravelState):
        plan = state.final_plan.model_dump() if hasattr(state.final_plan, 'model_dump') else dict(state.final_plan or {})
        if not plan:
            return {'error_info': 'no final plan'}
        schedule_text = plan.get('schedule_text') or ''
        cards = [{
            'type': 'summary_plan',
            'title': plan.get('title') or f"{plan.get('departure_city') or '出发地'} → {plan.get('destination') or '目的地'} {plan.get('days') or 3} 天游玩方案",
            'content': f"温馨提示\n{plan.get('warm_tips') or plan.get('summary') or ''}\n\n具体规划\n{schedule_text}",
            'meta': plan.get('subtitle') or plan.get('start_date', ''),
            'icon': '🧳',
        }]
        final_plan = {**plan, 'cards': cards, 'summary': plan.get('summary') or plan.get('warm_tips') or '', 'source': 'agent_execution'}
        return {
            'final_plan': final_plan,
            'assistant_message': '',
        }

    # ── 图构建 ────────────────────────────────────────────────

    def build(self):
        graph = StateGraph(TravelState)
        graph.add_node('supervisor', self.supervisor)
        graph.add_node('weather_agent', self.weather_agent)
        graph.add_node('attraction_agent', self.attraction_agent)
        graph.add_node('food_agent', self.food_agent)
        graph.add_node('transport_agent', self.transport_agent)
        graph.add_node('route_agent', self.route_agent)
        graph.add_node('collect_results', self.collect_results)
        graph.add_node('planner', self.planner)
        graph.add_node('format_output', self.format_output)

        def _route_after_supervisor(state: TravelState):
            """Phase 1: 并行扇出到 4 个无依赖 worker。"""
            trip = state.trip_request.model_dump() if hasattr(state.trip_request, 'model_dump') else dict(state.trip_request or {})
            missing = list(state.missing_fields or [])
            if missing or not trip.get('confirmed'):
                return END
            return [Send(agent, state) for agent in _PARALLEL_WORKERS]

        graph.set_entry_point('supervisor')
        graph.add_conditional_edges('supervisor', _route_after_supervisor, [END] + _PARALLEL_WORKERS)

        # Phase 1 的 4 个并行 worker 全部汇聚到 route_agent（Phase 2）
        for agent in _PARALLEL_WORKERS:
            graph.add_edge(agent, 'route_agent')

        # Phase 2 → collect → planner → format → END
        graph.add_edge('route_agent', 'collect_results')
        graph.add_edge('collect_results', 'planner')
        graph.add_edge('planner', 'format_output')
        graph.add_edge('format_output', END)

        return graph.compile(checkpointer=self.checkpointer)


def build_travel_graph():
    return TravelWorkflow().build()
