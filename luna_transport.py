"""Strict Luna transport verification, shared with the tested benchmark.
No shell, no live personal context, no tool execution, no API key handling.
"""
from __future__ import annotations
import json
import re

MODEL = 'openai/gpt-6-luna'
AGENT = 'direct-answer'


class CloudProtocolError(RuntimeError):
    pass


def parse_events(stdout):
    events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    if not events or any(not isinstance(e, dict) for e in events):
        raise CloudProtocolError('Invalid event stream')
    if any(e.get('type') not in {'step_start', 'step_finish', 'text', 'reasoning'} for e in events):
        raise CloudProtocolError('Unexpected event (including tools or errors)')
    sessions = {e.get('sessionID') for e in events}
    if len(sessions) != 1:
        raise CloudProtocolError('Ambiguous session')
    session = sessions.pop()
    if not isinstance(session, str) or not re.fullmatch(r'ses_[A-Za-z0-9]+', session):
        raise CloudProtocolError('Invalid session ID')
    starts = [e for e in events if e['type'] == 'step_start']
    finishes = [e for e in events if e['type'] == 'step_finish']
    texts = [e for e in events if e['type'] == 'text']
    if len(starts) != 1 or len(finishes) != 1 or len(texts) != 1:
        raise CloudProtocolError('Expected exactly one completed step and text event')
    if events[0] != starts[0] or events[-1] != finishes[0]:
        raise CloudProtocolError('Incomplete step')
    messages = {e.get('part', {}).get('messageID') for e in events}
    if len(messages) != 1 or not all(isinstance(m, str) and m for m in messages):
        raise CloudProtocolError('Ambiguous message')
    finish = finishes[0]['part']
    raw = texts[0]['part'].get('text')
    if finish.get('reason') != 'stop' or not isinstance(raw, str):
        raise CloudProtocolError('Unfinished response')
    tokens = finish.get('tokens') or {}
    def count(value):
        return value if type(value) is int and value >= 0 else None
    cache = tokens.get('cache') or {}
    metrics = {k + '_tokens': count(tokens.get(k)) for k in ('input','output','reasoning')}
    metrics.update(cache_read_tokens=count(cache.get('read')), cache_write_tokens=count(cache.get('write')),
                   reported_cost=finish.get('cost') if type(finish.get('cost')) in (int,float) else None,
                   session_id=session, step_events=1)
    t0,t1 = starts[0].get('timestamp'),finishes[0].get('timestamp')
    metrics['step_ms'] = t1-t0 if type(t0) is int and type(t1) is int and t1>=t0 else None
    return raw, metrics


def verify_export(stdout, prompt, session, raw, expected_model=MODEL, expected_variant=None):
    data = json.loads(stdout)
    info = data['info']
    if info.get('id') != session or info.get('agent') != AGENT or info.get('outcome') != 'succeeded':
        raise CloudProtocolError('Unexpected exported session')
    model = info.get('model', {})
    if (model.get('providerID'), model.get('id')) != tuple(expected_model.split('/', 1)):
        raise CloudProtocolError('Unexpected exported model')
    if expected_variant is not None and model.get('variant') != expected_variant:
        raise CloudProtocolError('Unexpected exported reasoning variant')
    messages = data['messages']
    users = [m for m in messages if m.get('type') == 'user']
    answers = [m for m in messages if m.get('type') == 'assistant']
    if len(users)!=1 or users[0].get('text') != prompt or users[0].get('files') != []:
        raise CloudProtocolError('Prompt mismatch or unexpected attachments')
    if len(answers)!=1 or answers[0].get('agent')!=AGENT or answers[0].get('finish')!='stop':
        raise CloudProtocolError('Unexpected assistant message')
    model = answers[0].get('model', {})
    if (model.get('providerID'), model.get('id')) != tuple(expected_model.split('/', 1)):
        raise CloudProtocolError('Unexpected assistant model')
    if expected_variant is not None and model.get('variant') != expected_variant:
        raise CloudProtocolError('Unexpected assistant reasoning variant')
    content=answers[0].get('content', [])
    if any(c.get('type') not in {'text','reasoning'} for c in content):
        raise CloudProtocolError('Unexpected assistant content')
    texts=[c.get('text') for c in content if c.get('type')=='text']
    if texts != [raw]:
        raise CloudProtocolError('Exported response mismatch')


def check_agent(workspace, agent_name='direct-answer'):
    if agent_name not in {'direct-answer','semantic-answer','code-editor'}:
        raise CloudProtocolError('Unsupported deny-all agent')
    agent = workspace / '.opencode' / 'agents' / f'{agent_name}.md'
    if not agent.is_file():
        raise CloudProtocolError('Missing cloud-test direct-answer agent')
    front = agent.read_text(encoding='utf-8-sig').split('---',2)
    if len(front)!=3 or front[0].strip() or not re.fullmatch(r'\s*(?:description:[^\n]*\n|mode: primary\s*\n|steps: [12]\s*\n)*permissions:\s*\n\s*- action: "\*"\s*\n\s*resource: "\*"\s*\n\s*effect: deny\s*',front[1]):
        raise CloudProtocolError('Cloud agent does not match the deny-all configuration')
