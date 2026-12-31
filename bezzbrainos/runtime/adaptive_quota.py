"""Local adaptive escalation policy. No provider quota discovery or network access.

All units are estimates from this installation's execution ledger. The rolling
windows are local rolling durations, not provider resets or entitlements.
"""
from collections import defaultdict
import json
import math
import time
from bezzbrainos.runtime.cloud_policy import UNKNOWN_CHARGE
from bezzbrainos.runtime.model_registry import REGISTRY
from bezzbrainos.storage.usage_metrics import FIELDS

PROFILES = ('off', 'balanced', 'saver')
WINDOWS = {'5h': 5 * 3600, '7d': 7 * 86400}
MAX_LIMIT = 1_000_000_000
COLD_ESTIMATE = 4000
MIN_ESTIMATE = 2000
WEIGHTS = {m.id: m.weight for m in REGISTRY.values()}


def charged_tokens(raw):
    try:
        usage = json.loads(raw) if raw else {}
        values = [(usage.get('tokens') or {}).get(k) for k in FIELDS]
        observed = sum(x for x in values if type(x) is int and x >= 0)
        complete = usage.get('status') == 'observed' and all(type(x) is int and x >= 0 for x in values)
    except (ValueError, TypeError, AttributeError):
        observed, complete = 0, False
    return observed if complete else max(UNKNOWN_CHARGE, observed), complete


class AdaptiveQuota:
    def __init__(self, memory):
        self.memory = memory
        with memory.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS bezz_adaptive_quota (
                id INTEGER PRIMARY KEY CHECK(id=1), profile TEXT NOT NULL,
                limit_5h INTEGER NOT NULL, limit_7d INTEGER NOT NULL)''')
            db.execute("INSERT OR IGNORE INTO bezz_adaptive_quota VALUES(1,'balanced',0,0)")

    def settings(self):
        with self.memory.connect() as db:
            row = db.execute('SELECT profile,limit_5h,limit_7d FROM bezz_adaptive_quota WHERE id=1').fetchone()
        settings = dict(row)
        self.validate(settings)
        return settings

    @staticmethod
    def validate(settings):
        if settings['profile'] not in PROFILES or any(type(settings[k]) is not int or not 0 <= settings[k] <= MAX_LIMIT for k in ('limit_5h','limit_7d')):
            raise ValueError('Invalid quota profile or rolling limit (0..1000000000; 0 disables).')

    def configure(self, *, profile=None, limit_5h=None, limit_7d=None):
        s = self.settings()
        for k, v in (('profile', profile), ('limit_5h', limit_5h), ('limit_7d', limit_7d)):
            if v is not None:
                s[k] = v
        self.validate(s)
        with self.memory.connect() as db:
            db.execute('UPDATE bezz_adaptive_quota SET profile=?,limit_5h=?,limit_7d=? WHERE id=1', (s['profile'],s['limit_5h'],s['limit_7d']))

    def snapshot(self, daily, *, now=None):
        now = time.time() if now is None else now
        s = self.settings()
        windows = {name: {'units': 0, 'limit': s['limit_'+name], 'attempts': 0, 'unknown_runs': 0} for name in WINDOWS}
        samples = defaultdict(list)
        with self.memory.connect() as db:
            rows = db.execute("SELECT started,model,usage_json FROM execution_usage WHERE route='cloud' AND started>? ORDER BY started DESC", (now-WINDOWS['7d'],))
            for row in rows:
                charge, complete = charged_tokens(row['usage_json'])
                weight = WEIGHTS.get(row['model'], max(WEIGHTS.values()))
                for name, duration in WINDOWS.items():
                    if row['started'] > now-duration:
                        w = windows[name]
                        w['units'] += charge*weight
                        w['attempts'] += 1
                        w['unknown_runs'] += int(not complete)
                if row['model'] in WEIGHTS and len(samples[row['model']]) < 32:
                    samples[row['model']].append(charge)
        estimates = {}
        sample_counts = {}
        for tier, model in REGISTRY.items():
            values = sorted(samples[model.id])
            sample_counts[tier] = len(values)
            estimates[tier] = max(MIN_ESTIMATE, values[math.ceil(.75*len(values))-1]) if len(values)>=3 else max([COLD_ESTIMATE,*values])
        limits = [(daily['calls_started'],daily['daily_calls']), (daily['budget_tokens'],daily['daily_tokens']), (daily['weighted_units'],daily['weighted_limit'])]
        limits.extend((w['units'],w['limit']) for w in windows.values())
        active = [(used,limit) for used,limit in limits if limit]
        # Integer comparisons avoid rounding a nearly exhausted budget to 100%.
        pressure = max((used*10000//limit for used,limit in active),default=0)
        rolling_allowed = all(not w['limit'] or w['units'] < w['limit'] for w in windows.values())
        return {'profile':s['profile'], 'windows':windows, 'pressure_basis_points':pressure,
                'estimates_raw':estimates, 'sample_counts':sample_counts, 'rolling_allowed':rolling_allowed}


def eligible_tiers(daily, authorized, *, before_luna):
    """Return affordable escalations only; never expand session consent.

    Preserve one estimated future Luna call. The base call itself still uses
    the old threshold rule; estimates are soft escalation gates, not guarantees.
    """
    a = daily['adaptive']
    if not daily['allowed']:
        return []
    if a['profile'] == 'off':
        return list(authorized)
    pressure = a['pressure_basis_points']
    if a['profile'] == 'saver':
        ceiling = 'luna' if pressure>=7500 else 'terra' if pressure>=5000 else 'sol'
    else:
        ceiling = 'luna' if pressure>=9000 else 'terra' if pressure>=7000 else 'astra'
    tiers = list(REGISTRY)
    luna_calls = 2 if before_luna else 1  # current router + future reserve, or just reserve
    count = luna_calls+1
    if daily['calls_started']+count > daily['daily_calls']:
        return []
    reserve = luna_calls*a['estimates_raw']['luna']
    result=[]
    for tier in authorized:
        if tiers.index(tier)>tiers.index(ceiling):
            continue
        estimate=a['estimates_raw'][tier]
        if daily['budget_tokens']+reserve+estimate>daily['daily_tokens']:
            continue
        weighted=reserve+estimate*REGISTRY[tier].weight
        if daily['weighted_limit'] and daily['weighted_units']+weighted>daily['weighted_limit']:
            continue
        if any(w['limit'] and w['units']+weighted>w['limit'] for w in a['windows'].values()):
            continue
        result.append(tier)
    return result
