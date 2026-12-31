"""Opt-in web cloud policy; local metadata budgets, never provider quota.

The automatic path sends only the current request and, optionally, prior
Luna turns and explicitly authorized, provenance-tagged public local results.
No knowledge/memory/workspace context.
Keyword screening is conservative, not a DLP or security sandbox.
"""
from datetime import datetime
import json
import re
from bezzbrainos.storage.usage_metrics import FIELDS
from bezzbrainos.runtime.orchestrator import FOLLOWUP
from bezzbrainos.storage.personal_memory import candidates
from bezzbrainos.tools.execution_engine import parse_request, numeric_answer
from bezzbrainos.runtime.orchestrator import PRIVATE

LUNA = 'openai/gpt-6-luna'
MODES = {'quota_saver', 'hybrid', 'local_only'}
UNKNOWN_CHARGE = 12000
DEFAULT = {'mode':'quota_saver', 'daily_calls':50, 'daily_tokens':50000}
# Personal or host-context cues; never offer local retrieval tools to Luna.
LOCAL_CONTEXT = re.compile(r'''\b(?:my|our|mine|about me|di me|mia|mio|mie|miei|nostr[oaie]|tu sai|mi chiamo|abito|vivo a|lavoro (?:per|come|in|presso)|studio (?:a|presso)|sono (?:un|una|di|affetto)|i live|i work|i study|i am|i'm|ricordi|ricorda|ricordami|remember|recall|stored|saved|annotat\w*|salvat\w*|memori\w*|memory|workspaces?|repositor(?:y|ies)|repos?|files?|document\w*|allegat\w*|attachment\w*|knowledge|library|libreria|quot[ae]|usage|utilizzo|statistic\w*|credential\w*|password|tokens?|segreto|secret|confiden\w*|riservat\w*|intern[oaie]|cliente|customer|employer|azienda|codice sorgente|source code|indirizzo|address|telefono|phone|email|e-mail|iban|codice fiscale|health|salute|diagnos\w*)\b''', re.I)
CONTEXTUAL = re.compile(r'^\s*(?:e\b|ma\b|quindi\b|allora\b|continua\b|procedi\w*\b|approfond\w*\b|spiegalo\b|rifai\b|fallo\b|quest[oaie]\b|quell[oaie]\b|sì\b|si\b|ok\b|yes\b|no\b|again\b|it\b|that\b|this\b)', re.I)
# Code/pasted data and likely identifier patterns. The user must still classify content.
DATA_SHAPE = re.compile(r'```|\n|\r|[A-Za-z]:\\|(?:^|\s)/(?:home|Users|mnt|var|etc)/|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\b[A-Fa-f0-9]{32,}\b|\b(?:sk|ghp|gho|xoxb)[-_][A-Za-z0-9_-]{12,}|\b\d{10,}\b')


def public_calculation(question, answer):
    """Only a complete standalone numeric operation with a recomputable answer."""
    request = parse_request(question)
    if (not request or request.kind not in {'calculate', 'percent', 'days_between', 'days_until'}
            or LOCAL_CONTEXT.search(question) or DATA_SHAPE.search(question)
            or PRIVATE.search(question) or candidates(question)):
        return False
    today = None
    if request.kind == 'days_until':
        # Recompute using the date in the deterministic result, not a later
        # wall clock date. The full answer still has to match exactly.
        match = re.match(r'(?:From|Dal) (\d{4}-\d{2}-\d{2}) ', answer)
        if match:
            try:
                today = datetime.strptime(match[1], '%Y-%m-%d').date()
            except ValueError:
                return False
    return numeric_answer(request, today=today) == answer


def safe_fallback_answer(answer):
    # Local fallback had exactly the already-authorized public prompt and no
    # retrieval. Still screen the output; normal prose line breaks are allowed.
    flat = ' '.join(answer.split())
    return bool(flat and len(answer) <= 8000 and not (
        PRIVATE.search(flat) or LOCAL_CONTEXT.search(flat) or DATA_SHAPE.search(flat)
        or candidates(flat) or 'PAIOS_TOOL_V1' in flat))


def history_block_reason(history):
    for t in history:
        if t.get('target') == 'cloud' and (t.get('model') == LUNA or
                (t.get('cloud_context') == 'hybrid_sol' and t.get('model','').startswith('openai/'))):
            continue
        if t.get('target') == 'local':
            tag = t.get('cloud_context')
            if (tag == 'public_calculation' and t.get('model') == 'python/execution-engine'
                    and public_calculation(t['question'], t['answer'])):
                continue
            if (tag == 'hybrid_fallback' and t.get('model', '').startswith('unsloth-studio/')
                    and safe_fallback_answer(t['answer'])
                    and not (LOCAL_CONTEXT.search(t['question']) or DATA_SHAPE.search(t['question'])
                             or PRIVATE.search(t['question']) or candidates(t['question']))):
                continue
        return 'prior turn not authorized for automatic cloud context'
    return None


def question_block_reason(question, history):
    if len(question) > 1600:
        return 'request exceeds automatic cloud text limit'
    if LOCAL_CONTEXT.search(question) or DATA_SHAPE.search(question) or candidates(question) or PRIVATE.search(question):
        return 'potentially personal, confidential or local context'
    reason = history_block_reason(history)
    if reason:
        return reason
    if not history and (CONTEXTUAL.search(question) or FOLLOWUP.search(question)):
        return 'context-dependent request without prior context'
    return None


def eligible_question(question, history):
    return question_block_reason(question, history) is None


class CloudPolicy:
    def __init__(self, memory):
        self.memory = memory
        with memory.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS cloud_policy (
                id INTEGER PRIMARY KEY CHECK(id=1), mode TEXT NOT NULL,
                daily_calls INTEGER NOT NULL, daily_tokens INTEGER NOT NULL,
                context_version INTEGER NOT NULL DEFAULT 1)''')
            columns = {r['name'] for r in db.execute('PRAGMA table_info(cloud_policy)')}
            if 'context_version' not in columns:
                db.execute('ALTER TABLE cloud_policy ADD COLUMN context_version INTEGER NOT NULL DEFAULT 1')
                # Expanded data scope needs a one-time renewed consent.
                db.execute("UPDATE cloud_policy SET mode='quota_saver' WHERE mode='hybrid'")
            db.execute('INSERT OR IGNORE INTO cloud_policy(id,mode,daily_calls,daily_tokens) VALUES(1,?,?,?)', tuple(DEFAULT.values()))

    def get(self):
        with self.memory.connect() as db:
            row = db.execute('SELECT mode,daily_calls,daily_tokens FROM cloud_policy WHERE id=1').fetchone()
        settings = dict(row)
        self.validate(settings)
        return settings

    @staticmethod
    def validate(settings):
        if settings['mode'] not in MODES or type(settings['daily_calls']) is not int or not 1<=settings['daily_calls']<=1000 or type(settings['daily_tokens']) is not int or not 1000<=settings['daily_tokens']<=10000000:
            raise ValueError('Invalid cloud mode or budget.')

    def save(self, settings, confirmed=False):
        self.validate(settings)
        if settings['mode']=='hybrid' and not confirmed:
            raise ValueError('Explicit cloud consent is required to enable Automatic Hybrid.')
        with self.memory.connect() as db:
            db.execute('UPDATE cloud_policy SET mode=?, daily_calls=?, daily_tokens=? WHERE id=1', (settings['mode'],settings['daily_calls'],settings['daily_tokens']))
        return self.snapshot()

    def snapshot(self):
        settings = self.get()
        today = datetime.now().date()
        midnight = datetime.combine(today,datetime.min.time()).timestamp()
        with self.memory.connect() as db:
            rows = db.execute("SELECT usage_json,state FROM execution_usage WHERE route='cloud' AND started>=?", (midnight,)).fetchall()
        charged = observed = unknown = 0
        for row in rows:
            try:
                u=json.loads(row['usage_json']) if row['usage_json'] else {}
                tokens=u.get('tokens') or {}
                values=[tokens.get(k) for k in FIELDS]
                subtotal=sum(x for x in values if type(x) is int and x>=0)
                complete=u.get('status')=='observed' and all(type(x) is int and x>=0 for x in values)
            except (ValueError,TypeError,AttributeError):
                subtotal,complete=0,False
            observed+=subtotal
            if not complete:
                unknown+=1
            charged+=subtotal if complete else max(UNKNOWN_CHARGE,subtotal)
        allowed=settings['mode']!='local_only' and len(rows)<settings['daily_calls'] and charged<settings['daily_tokens']
        return dict(settings, date=today.isoformat(), calls_started=len(rows), observed_tokens=observed,
                    budget_tokens=charged, unknown_runs=unknown, unknown_charge=UNKNOWN_CHARGE, allowed=allowed,
                    scope='PersonalAIOS web only; local calendar day; estimated counter sum, not Plus quota or billing. Token threshold is checked before each call and may be exceeded by the final call.')
