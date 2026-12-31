"""Persistent local execution metadata, not a subscription quota meter."""
from datetime import datetime, timedelta
import json
import math
import time
from bezzbrainos.storage.usage_metrics import FIELDS

class UsageLedger:
    def __init__(self,memory):
        self.memory=memory
        with memory.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS execution_usage (
                id TEXT PRIMARY KEY, started REAL NOT NULL, finished REAL,
                route TEXT NOT NULL, model TEXT NOT NULL, engine TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('started','completed','failed','interrupted')),
                seconds REAL, usage_json TEXT);
                CREATE INDEX IF NOT EXISTS execution_usage_started ON execution_usage(started);''')
            # Single-user single-server policy. Unfinished runs may have consumed tokens.
            db.execute("UPDATE execution_usage SET state='interrupted' WHERE state='started'")
    def begin(self,key,route,model,engine):
        with self.memory.connect() as db:
            db.execute('INSERT INTO execution_usage(id,started,route,model,engine,state) VALUES(?,?,?,?,?,?)',
                       (key,time.time(),route,model,engine,'started'))
    def finish(self,key,state,seconds,usage=None):
        safe=None
        if isinstance(usage,dict):
            def count(x): return x if type(x) is int and 0<=x<=2**63-1 else None
            tokens=usage.get('tokens') or {}
            safe={'status':usage.get('status') if usage.get('status') in {'observed','partial','unavailable','not_applicable'} else 'unavailable',
                  'started_steps':count(usage.get('started_steps')),'finished_steps':count(usage.get('finished_steps')),
                  'tokens':{k:count(tokens.get(k)) for k in FIELDS}}
        with self.memory.connect() as db:
            db.execute("UPDATE execution_usage SET finished=?,state=?,seconds=?,usage_json=? WHERE id=? AND state='started'",
                       (time.time(),state,seconds if math.isfinite(seconds) and seconds>=0 else None,json.dumps(safe) if safe is not None else None,key))
    def summary(self,since=None):
        with self.memory.connect() as db:
            rows=db.execute('SELECT route,model,engine,state,usage_json FROM execution_usage WHERE started>=? ORDER BY started', (since if since is not None else 0,))
            groups={}
            for row in rows:
                r=dict(row);key=(r['route'],r['model'],r['engine'])
                g=groups.setdefault(key,{'route':key[0],'model':key[1],'engine':key[2], 'started':0,'completed':0,'failed':0,'interrupted':0,'in_progress':0,'unknown_usage_runs':0,'partial_usage_runs':0,'observed_tokens':{k:0 for k in FIELDS},'runs_with_counter':{k:0 for k in FIELDS}})
                g['started']+=1;g['in_progress' if r['state']=='started' else r['state']]+=1
                if r['engine'].startswith('python'): continue
                u=json.loads(r['usage_json']) if r['usage_json'] else None
                if not u or u['status']=='unavailable':g['unknown_usage_runs']+=1;continue
                if u['status']!='observed':g['partial_usage_runs']+=1
                for k,v in u['tokens'].items():
                    if v is not None:g['observed_tokens'][k]+=v;g['runs_with_counter'][k]+=1
            for g in groups.values():
                for k in FIELDS:
                    if not g['runs_with_counter'][k]:g['observed_tokens'][k]=None
            return {'scope':'BezzBrainOS and imported PersonalAIOS executions; not official Plus quota','groups':list(groups.values())}

    def answer(self,week=False,italian=False):
        if week:
            now=datetime.now().astimezone()
            # Naive local midnight converted using OS timezone for that date (DST aware).
            start=now.date()-timedelta(days=now.weekday())
            since=datetime.combine(start,datetime.min.time()).timestamp()
            groups=[g for g in self.summary(since)['groups'] if g['route']=='cloud']
            count=sum(g['started'] for g in groups)
            return (f'Esecuzioni cloud avviate da BezzBrainOS questa settimana (dal {start.isoformat()}): {count}. Include tentativi falliti/interrotti. Non comprende ChatGPT o OpenCode esterno, né misura la quota Plus.' if italian else f'Cloud executions started in BezzBrainOS this week (from {start.isoformat()}): {count}. Includes failed/interrupted attempts. Excludes ChatGPT and external OpenCode; not a Plus quota meter.')
        lines=['Registro locale BezzBrainOS dalla v0.11.3 (non quota Plus):' if italian else 'BezzBrainOS local ledger since v0.11.3 (not Plus quota):']
        for g in self.summary()['groups']:
            lines.append(f"- {g['model']} [{g['engine']}]: {g['started']} started, {g['completed']} completed, {g['failed']} failed, {g['interrupted']} interrupted, {g['in_progress']} in progress.")
            if not g['engine'].startswith('python'):
                lines.append('  Observed token counters: '+', '.join(f"{k}={v if v is not None else 'n/a'}" for k,v in g['observed_tokens'].items())+f"; unknown runs={g['unknown_usage_runs']}, partial runs={g['partial_usage_runs']}.")
        if len(lines)==1:lines.append('No executions recorded yet.')
        return '\n'.join(lines)
