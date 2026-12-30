"""Best-effort OpenCode JSONL usage observation, never quota estimation.

Counts are reported separately because provider token definitions may differ.
A matching number of step events does not prove complete provider accounting.
"""
import json

FIELDS = ('input', 'output', 'reasoning', 'cache_read', 'cache_write')


def _count(value):
    return value if type(value) is int and value >= 0 else None


def observe_usage(stdout):
    """Return only observed counters; missing fields/events are never zero-filled."""
    events = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            return None
        if isinstance(event, dict):
            events.append(event)
    sessions = {e['sessionID'] for e in events if e.get('type') == 'text'
                and isinstance(e.get('sessionID'), str) and e['sessionID']}
    if len(sessions) != 1:
        return None
    session = next(iter(sessions))
    starts = set()
    anonymous_starts = 0
    finishes = {}
    ambiguous = False
    for e in events:
        if e.get('type') not in ('step_start', 'step_finish'):
            continue
        if e.get('sessionID') != session:
            ambiguous = True
            continue
        part = e.get('part')
        part = part if isinstance(part, dict) else {}
        key = part.get('id')
        if e['type'] == 'step_start':
            if isinstance(key, str) and key:
                starts.add(key)
            else:
                anonymous_starts += 1
            continue
        if not isinstance(key, str) or not key:
            ambiguous = True
            continue
        tokens = part.get('tokens')
        tokens = tokens if isinstance(tokens, dict) else {}
        cache = tokens.get('cache')
        cache = cache if isinstance(cache, dict) else {}
        counts = tuple(_count(v) for v in (tokens.get('input'), tokens.get('output'),
                        tokens.get('reasoning'), cache.get('read'), cache.get('write')))
        if key in finishes and finishes[key] != counts:
            # Conflicting duplicates cannot be reconciled safely.
            finishes[key] = (None,) * len(FIELDS)
            ambiguous = True
        else:
            finishes.setdefault(key, counts)
    started = len(starts) + anonymous_starts
    finished = len(finishes)
    totals = {field: (sum(row[i] for row in finishes.values())
                      if finished and all(row[i] is not None for row in finishes.values()) else None)
              for i, field in enumerate(FIELDS)}
    status = ('unavailable' if not any(v is not None for v in totals.values()) else
              'observed' if started == finished and started > 0 and not ambiguous
              and all(v is not None for v in totals.values()) else 'partial')
    return {'status': status, 'started_steps': started, 'finished_steps': finished, 'tokens': totals}
