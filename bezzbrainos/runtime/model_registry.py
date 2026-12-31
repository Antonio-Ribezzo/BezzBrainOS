"""Versioned model catalog and conservative local quota proxy, not billing.
Weights are Standard input/output purchased-credit ratios to Luna (2026-12-30).
The proxy weights all observed counters equally, including cache/reasoning;
it is deliberately NOT a purchased-credit calculation or Plus usage estimate.
"""
from dataclasses import dataclass
from datetime import datetime
import json
from bezzbrainos.storage.usage_metrics import FIELDS
from bezzbrainos.runtime.cloud_policy import UNKNOWN_CHARGE

SOURCE = 'https://learn.chatgpt.com/docs/pricing'
@dataclass(frozen=True)
class Model:
    id: str
    weight: int
    purpose: str
    efforts: tuple

REGISTRY = {
    'luna': Model('openai/gpt-6-luna', 1, 'Routine answers, extraction and bounded tasks', ('low',)),
    'terra': Model('openai/gpt-6.1-terra', 10, 'Intermediate or visual reasoning when suitable', ('low','medium')),
    'sol': Model('openai/gpt-6.2-sol', 20, 'Difficult reasoning, coding and multi-constraint planning', ('low','medium','high')),
    'astra': Model('openai/gpt-6.3-astra', 80, 'Exceptional depth when explicitly authorized', ('medium','high')),
}
MODELS = {tier: m.id for tier,m in REGISTRY.items()}
REASONS = ('complex_reasoning','technical_analysis','multi_constraint','quality_risk')
DEFAULT_EFFORT = {'luna':'low','terra':'low','sol':'medium','astra':'high'}

def weighted_today(memory):
    midnight = datetime.combine(datetime.now().date(),datetime.min.time()).timestamp()
    weights = {m.id:m.weight for m in REGISTRY.values()}
    total=unknown=unmapped=0
    with memory.connect() as db:
        rows=db.execute("SELECT model,usage_json FROM execution_usage WHERE route='cloud' AND started>=?",(midnight,)).fetchall()
    for row in rows:
        weight=weights.get(row['model'])
        if weight is None:
            # Conservative upper catalog weight for historical/unknown models.
            weight=max(weights.values());unmapped+=1
        try:
            u=json.loads(row['usage_json']) if row['usage_json'] else {}
            values=[(u.get('tokens') or {}).get(k) for k in FIELDS]
            subtotal=sum(x for x in values if type(x) is int and x>=0)
            complete=u.get('status')=='observed' and all(type(x) is int and x>=0 for x in values)
        except (ValueError,TypeError,AttributeError):
            subtotal,complete=0,False
        if not complete:unknown+=1
        total+=weight*(subtotal if complete else max(UNKNOWN_CHARGE,subtotal))
    return {'units':total,'unknown_runs':unknown,'unmapped_runs':unmapped}
