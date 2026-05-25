from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, AsyncGenerator, Iterable

from dotenv import load_dotenv
from fastapi import FastAPI

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from langgraph.types import Command

load_dotenv(Path(__file__).resolve().parents[1] / '.env', override=True)

from backend.graph import build_travel_graph
from backend.models import AgentOutput, ModifyRequest, PlanDetailResponse, PlanListResponse, PlanSummary, RealtimeRequest, ResumeReviewRequest, ReviewRequest, TravelPlanRequest, TravelRequest
from backend.services.state import new_session_id
from backend.services.store import store

app = FastAPI(title='LangGraph Travel Planner API', version='0.8.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv('BACKEND_CORS_ORIGINS', 'http://localhost:5173').split(',')],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

travel_graph = build_travel_graph()


@app.get('/health')
def health_check():
    return {'status': 'ok'}


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _sse_event(event_type: str, **data: Any) -> str:
    payload = {'type': event_type, **data}
    return f"data: {json.dumps(_json_safe(payload), ensure_ascii=False)}\n\n"


def _iter_graph_events(result_chunk: dict[str, Any]) -> Iterable[dict[str, Any]]:
    if '__interrupt__' in result_chunk:
        interrupt_val = result_chunk['__interrupt__']
        items = interrupt_val if isinstance(interrupt_val, (list, tuple)) else [interrupt_val]
        for item in items:
            interrupt_data = getattr(item, 'value', item)
            if isinstance(interrupt_data, dict):
                yield {'__interrupt__': interrupt_data, 'ui_events': [interrupt_data], 'assistant_message': interrupt_data.get('prompt', '')}
        return
    for node_state in result_chunk.values():
        if isinstance(node_state, dict):
            yield node_state


def _make_config(thread_id: str) -> dict[str, Any]:
    return {'configurable': {'thread_id': thread_id}}


def _clean_trip_request(request: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(request)
    for key in ('raw_message', 'destination', 'departure_city', 'departure_date', 'return_date', 'start_date', 'start_time', 'end_time'):
        if cleaned.get(key) is None:
            cleaned[key] = ''
    if cleaned.get('start_date') == '' and cleaned.get('departure_date') and cleaned.get('return_date'):
        cleaned['start_date'] = f"{cleaned.get('departure_date')}-{cleaned.get('return_date')}"
    if cleaned.get('preferences') is None:
        cleaned['preferences'] = []
    if cleaned.get('travelers') is None:
        cleaned['travelers'] = 1
    return cleaned


@app.post('/api/chat/stream')
def chat_stream(payload: TravelRequest):
    session_id = payload.session_id or new_session_id()
    trip_request = payload.trip_request or {}
    confirmed = bool(trip_request.pop('confirmed', False))
    state = {'messages': [{'role': 'user', 'content': payload.message}], 'trip_request': {**trip_request, 'raw_message': payload.message}, 'confirmed': confirmed, 'review_id': session_id}

    def generator() -> AsyncGenerator[str, None]:
        yield _sse_event('session', session_id=session_id, task_type='chat')
        final_result: dict[str, Any] | None = None
        interrupted = False
        for chunk in travel_graph.stream(state, config=_make_config(session_id)):
            if not isinstance(chunk, dict):
                continue
            for node_state in _iter_graph_events(chunk):
                if node_state.get('__interrupt__'):
                    interrupted = True
                    interrupt_data = node_state['__interrupt__']
                    review_id = interrupt_data.get('review_id') or session_id
                    safe_state = _json_safe(interrupt_data)
                    store.save_session(session_id, safe_state, review_id)
                    store.save_review(review_id, session_id, trip_request, safe_state)
                    yield _sse_event('pause', pause=interrupt_data)
                    break
                if node_state.get('step_statuses'):
                    for step in node_state.get('step_statuses', []):
                        yield _sse_event('step', step=step)
                if node_state.get('ui_events'):
                    for event in node_state.get('ui_events', []):
                        if event.get('type') in ('review_request', 'missing_fields'):
                            yield _sse_event('pause', pause=event)
                        else:
                            yield _sse_event('event', event=event)
                if node_state.get('final_plan'):
                    plan = node_state['final_plan']
                    if isinstance(plan, dict) and plan.get('source') == 'agent_execution':
                        print('[save_plan] saved:', plan.get('title', 'NO TITLE'))
                        store.save_plan(plan)
                    yield _sse_event('final_plan', final_plan=_json_safe(plan))
                if node_state.get('assistant_message'):
                    yield _sse_event('assistant', text=node_state.get('assistant_message', ''))
                final_result = node_state
            if interrupted:
                break
        if interrupted:
            return
        if final_result and final_result.get('review_required'):
            review_id = final_result.get('review_id') or session_id
            final_result['review_id'] = review_id
            safe_result = _json_safe(final_result)
            store.save_session(session_id, safe_result, review_id)
            store.save_review(review_id, session_id, trip_request, safe_result)
        else:
            store.delete_session(session_id)
        yield _sse_event('done')

    return StreamingResponse(generator(), media_type='text/event-stream')


@app.post('/api/travel/prepare', response_model=AgentOutput)
def prepare_trip(payload: TravelPlanRequest):
    session_id = new_session_id()
    request = _clean_trip_request(payload.model_dump())
    result = travel_graph.invoke({'trip_request': request, 'confirmed': False, 'review_id': session_id}, config=_make_config(session_id))
    review_id = result.get('review_id') or session_id
    result['review_id'] = review_id
    summary = {
        'departure_city': request.get('departure_city'),
        'destination': request.get('destination'),
        'days': request.get('days'),
        'departure_date': request.get('departure_date'),
        'return_date': request.get('return_date'),
        'budget': request.get('budget'),
        'travelers': request.get('travelers', 1),
        'preferences': request.get('preferences', []),
    }
    review_prompt = result.get('review_prompt', '请确认当前旅行需求是否正确。')
    safe_result = _json_safe(result)
    store.save_session(session_id, safe_result, review_id)
    store.save_review(review_id, session_id, request, safe_result)
    return AgentOutput(session_id=session_id, task_type='travel_prepare', review_required=True, review_prompt=review_prompt, data={'review_id': review_id, 'summary': summary, 'review_prompt': review_prompt})


@app.post('/api/travel/plan', response_model=AgentOutput)
def create_plan(payload: TravelPlanRequest):
    session_id = new_session_id()
    request = _clean_trip_request(payload.model_dump())
    request['confirmed'] = True
    result = travel_graph.invoke({'trip_request': request, 'confirmed': True, 'review_id': session_id}, config=_make_config(session_id))
    review_required = bool(result.get('review_required'))
    review_prompt = result.get('review_prompt', '请确认当前旅行方案是否继续。') if review_required else ''
    safe_result = _json_safe(result)
    if result.get('review_required'):
        review_id = result.get('review_id') or session_id
        store.save_session(session_id, safe_result, review_id)
        store.save_review(review_id, session_id, request, safe_result)
    else:
        store.delete_session(session_id)
    return AgentOutput(session_id=session_id, task_type='travel_plan', review_required=review_required, review_prompt=review_prompt, data=safe_result)


@app.post('/api/travel/plan/stream')
def create_plan_stream(payload: TravelPlanRequest):
    session_id = new_session_id()
    request = _clean_trip_request(payload.model_dump())
    request['confirmed'] = True
    state = {'trip_request': request, 'confirmed': True, 'review_id': session_id}

    def generator() -> AsyncGenerator[str, None]:
        yield _sse_event('session', session_id=session_id, task_type='travel_plan')
        final_result: dict[str, Any] | None = None
        for chunk in travel_graph.stream(state, config=_make_config(session_id)):
            if not isinstance(chunk, dict):
                continue
            for node_state in _iter_graph_events(chunk):
                if node_state.get('step_statuses'):
                    for step in node_state.get('step_statuses', []):
                        yield _sse_event('step', step=step)
                if node_state.get('ui_events'):
                    for event in node_state.get('ui_events', []):
                        if event.get('type') in ('review_request', 'missing_fields'):
                            yield _sse_event('pause', pause=event)
                        else:
                            yield _sse_event('event', event=event)
                if node_state.get('final_plan'):
                    plan = node_state['final_plan']
                    if isinstance(plan, dict) and plan.get('source') == 'agent_execution':
                        print('[save_plan] saved:', plan.get('title', 'NO TITLE'))
                        store.save_plan(plan)
                    yield _sse_event('final_plan', final_plan=_json_safe(plan))
                final_result = node_state
        if final_result and final_result.get('assistant_message'):
            yield _sse_event('assistant', text=final_result.get('assistant_message', ''))
        yield _sse_event('done')

    return StreamingResponse(generator(), media_type='text/event-stream')


@app.post('/api/travel/modify', response_model=AgentOutput)
def modify_plan(payload: ModifyRequest):
    return AgentOutput(session_id=new_session_id(), task_type='modify_plan', review_required=False, data={'plan_id': payload.plan_id, 'modification': payload.modification, 'status': 'received'})


@app.post('/api/travel/realtime', response_model=AgentOutput)
def realtime_info(payload: RealtimeRequest):
    return AgentOutput(session_id=new_session_id(), task_type='realtime', review_required=False, data={'city': payload.city, 'query_type': payload.query_type, 'entities': payload.entities})


@app.post('/api/review/confirm', response_model=AgentOutput)
def confirm_review(payload: ReviewRequest):
    review_id = payload.review_id or payload.session_id or ''
    return _do_resume_review(review_id=review_id, confirmed=True, payload=payload.payload, session_id=payload.session_id)


def _do_resume_review(review_id: str, confirmed: bool = True, payload: dict[str, Any] | None = None, session_id: str | None = None):
    record = store.get_review(review_id)
    if not record:
        return AgentOutput(session_id=session_id or new_session_id(), task_type='review_resume', review_required=False, data={'status': 'not_found'})
    print(f"[review] resuming review_id={review_id}")

    request = dict(record.get('request') or {})
    if payload:
        request.update(payload)
    request = _clean_trip_request(request)
    request['confirmed'] = confirmed

    resume_state = {
        'confirmed': confirmed,
        'review_id': review_id,
        'payload': payload or {},
        'trip_request': request,
    }
    result = travel_graph.invoke(Command(resume=resume_state), config=_make_config(review_id))
    safe_result = _json_safe(result)
    store.delete_review(review_id)
    if record.get('session_id'):
        store.delete_session(record['session_id'])
    final_plan = result.get('final_plan') or result.get('draft_plan') or safe_result
    if isinstance(final_plan, dict) and final_plan.get('source') == 'agent_execution':
        store.save_plan(final_plan)
    elif isinstance(final_plan, dict) and final_plan.get('source') != 'agent_execution':
        final_plan = None
    return AgentOutput(
        session_id=record.get('session_id') or session_id or new_session_id(),
        task_type='review_resume',
        review_required=bool(result.get('review_required')),
        review_prompt=result.get('review_prompt', ''),
        data={
            'status': 'resumed',
            'final_plan': final_plan,
            'result': safe_result,
        },
    )


@app.post('/api/review/resume', response_model=AgentOutput)
def resume_review(body: ResumeReviewRequest):
    return _do_resume_review(review_id=body.review_id, confirmed=body.confirmed, payload=body.payload)


@app.post('/api/review/resume/stream')
def resume_review_stream(body: ResumeReviewRequest):
    record = store.get_review(body.review_id)
    if not record:
        def err_gen() -> AsyncGenerator[str, None]:
            yield _sse_event('error', message='review not found')
            yield _sse_event('done')
        return StreamingResponse(err_gen(), media_type='text/event-stream')

    review_id = body.review_id
    confirmed = body.confirmed
    payload = body.payload or {}

    request = dict(record.get('request') or {})
    if payload:
        request.update(payload)
    request = _clean_trip_request(request)
    request['confirmed'] = confirmed

    resume_state = {
        'confirmed': confirmed,
        'review_id': review_id,
        'payload': payload,
        'trip_request': request,
    }

    def generator() -> AsyncGenerator[str, None]:
        yield _sse_event('session', session_id=review_id, task_type='review_resume')
        final_result: dict[str, Any] | None = None
        try:
            for chunk in travel_graph.stream(Command(resume=resume_state), config=_make_config(review_id)):
                if not isinstance(chunk, dict):
                    continue
                for node_state in _iter_graph_events(chunk):
                    if node_state.get('step_statuses'):
                        for step in node_state.get('step_statuses', []):
                            yield _sse_event('step', step=step)
                    if node_state.get('ui_events'):
                        for event in node_state.get('ui_events', []):
                            if event.get('type') in ('review_request', 'missing_fields'):
                                yield _sse_event('pause', pause=event)
                            else:
                                yield _sse_event('event', event=event)
                    if node_state.get('final_plan'):
                        plan = node_state['final_plan']
                        if isinstance(plan, dict) and plan.get('source') == 'agent_execution':
                            print('[save_plan] saved:', plan.get('title', 'NO TITLE'))
                            store.save_plan(plan)
                        yield _sse_event('final_plan', final_plan=_json_safe(plan))
                    if node_state.get('assistant_message'):
                        yield _sse_event('assistant', text=node_state.get('assistant_message', ''))
                    final_result = node_state
        except Exception as exc:
            yield _sse_event('error', message=f'执行异常：{exc}')
        finally:
            store.delete_review(review_id)
            if record.get('session_id'):
                store.delete_session(record['session_id'])
        yield _sse_event('done')

    return StreamingResponse(generator(), media_type='text/event-stream')


@app.post('/api/review/reject', response_model=AgentOutput)
def reject_review(payload: ReviewRequest):
    review_id = payload.review_id or payload.session_id
    if review_id:
        store.delete_review(review_id)
    if payload.session_id:
        store.delete_session(payload.session_id)
    return AgentOutput(session_id=payload.session_id or new_session_id(), task_type=payload.task_type, review_required=True, review_prompt='请修改后重新提交。', data={'status': 'rejected', 'payload': payload.payload})


# ── 历史方案 ──────────────────────────────────────────────

@app.get('/api/plans', response_model=PlanListResponse)
def list_plans():
    plans = store.list_plans()
    return PlanListResponse(plans=[PlanSummary(**p) for p in plans])


@app.get('/api/plans/{plan_id}', response_model=PlanDetailResponse)
def get_plan(plan_id: str):
    plan = store.get_plan(plan_id)
    if not plan:
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'plan not found'}, status_code=404)
    return PlanDetailResponse(**plan)


@app.delete('/api/plans/{plan_id}')
def delete_plan(plan_id: str):
    ok = store.delete_plan(plan_id)
    if not ok:
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'plan not found'}, status_code=404)
    return {'status': 'deleted', 'plan_id': plan_id}
