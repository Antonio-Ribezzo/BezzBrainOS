"""Deterministic, bounded selection of *already authorized* session history.

The caller must validate the entire eligible history before calling this module.
No external access, persistence, model inference, or privacy authorization.
The newest turn is always the focus; lexical matches supply older evidence.
"""
from dataclasses import dataclass
import json
import re
from collections import Counter

MAX_HISTORY = 8
SEARCH_WINDOW = 64
STOP = frozenset('''a an the to of in on for by is are was were be been being and or but
it its this that these those your you my me our we he she they them his her their
as from at with without how what why when where who which do does did can could
would should will may might must please give tell make use more less some same
new old previous earlier last first second third three two one four five
explain describe summarize summarise summary proposal proposed answer response
example examples sentences sentence words word short briefly detailed detail practical concrete simple clear specific briefly concise
translate translation english italian language continue elaborate expand compare
both all everything whole entire above below context history conversation chat
turn question questions about based using want need help show list write
il lo la i gli le un una uno di del della dei delle degli al alla alle ai
in su per da dal con senza tra fra e o ma che come cosa quale quali quanto
quanti quando dove chi questo questa questi queste quello quella quelli quelle
suo sua tuo tua tuoi tue mio mia miei mie nostro nostra mi ti ci si sono essere
puoi potresti puoi vorrei fammi dammi spiega spiegami descrivi riassumi riassunto
sintesi sintetizza proposta proposte risposta risposte esempio esempi frase frasi
parole parola breve brevemente traduci italiano inglese continua prosegui pratico pratica pratici pratiche concreto concreta concreti concrete semplice semplici dettagliato dettagliata conciso concisa
approfondisci precedente precedenti prima dopo ultimo ultima ultimi ultime
primo prima secondo seconda due tre quattro cinque tutto tutta tutti tutte
entrambi entrambe confronta confronto rispetto domanda domande conversazione
chat contesto storico intera intero'''.split())
WORDS = re.compile(r'[^\W\d_][\w-]{2,}', re.UNICODE)
# Explicit requests spanning multiple turns keep a wider recent window. This is
# a heuristic, not a guarantee of reference resolution.
BROAD = re.compile(r'\b(?:entire (?:chat|conversation|discussion)|whole (?:chat|conversation|discussion)|all (?:previous |earlier )?(?:messages|answers|proposals|options|turns)|both (?:answers|proposals|options|approaches|strategies)|everything (?:we|above|so far)|(?:tutta|intera) (?:la )?(?:chat|conversazione|discussione)|tutte le (?:risposte|proposte|opzioni)|entrambe le (?:proposte|opzioni|strategie)|tutto (?:quanto|quello che)|compare (?:the )?(?:two|both)|confronta (?:le )?(?:due|entrambe))\b',re.I)
# For a deictic follow-up, the most recent response is the default referent.
# If that turn was itself a follow-up, bring one predecessor for grounding.
FOLLOW = re.compile(r'^\s*(?:please\s+)?(?:summari[sz]e\b|translate\b|give (?:me )?(?:an?|another) (?:(?:practical|concrete|simple) )?example\b|continue\b|go on\b|why\b|how so\b|make it\b|elaborate\b|expand\b|try again\b|riassumi\b|sintetizza\b|traduci\b|(?:fammi|dammi) un (?:(?:pratico|concreto|semplice) )?esempio\b|continua\b|prosegui\b|perch[eé]\b|approfondisci\b)',re.I)


def terms(text):
    return {w for w in WORDS.findall(text.casefold()) if w not in STOP}


def as_turn(turn, index):
    return {'turn_number': index+1, 'user': turn['question'], 'assistant': turn['answer']}


@dataclass(frozen=True)
class ContextPlan:
    payload: str
    included: int
    omitted: int
    clipped: int
    mode: str


def select_context(question, history, fits):
    """Return a JSON payload within the caller's exact serialized size bound.

    Newest authorized turn is mandatory when any history exists. Its question
    stays intact; if necessary, only its answer is explicitly excerpted. Older
    turns are whole or omitted. Full raw transcript remains in SQLite.
    """
    history = list(history)
    count = len(history)
    query = terms(question)
    broad = bool(BROAD.search(question))
    mode = 'recent_and_relevant' if count else 'new'
    if broad and count:
        mode = 'broad_recent'
    elif count and FOLLOW.search(question) and not query:
        mode = 'latest_focus'
    recent = as_turn(history[-1], count-1) if count else None
    older = {}
    clipped = 0

    def payload(focus, extra, clipped_count=0):
        # Put the current request last, next to its immediate referent.
        return json.dumps({'context_mode': mode, 'omitted_turns': count-len(extra)-int(focus is not None),
                           'clipped_turns': clipped_count,
                           'older_context': [extra[i] for i in sorted(extra)],
                           'most_recent_turn': focus, 'request': question},
                          ensure_ascii=False,separators=(',',':'))

    if not fits(payload(None, {})):
        raise ValueError('Request exceeds context budget; split it into smaller tasks.')
    if recent is not None and not fits(payload(recent, {})):
        # Never silently replace the recent subject with a stale older answer.
        source = recent['assistant']
        def excerpt(n):
            head = (n+1)//2
            tail = n//2
            return {'turn_number': recent['turn_number'], 'user': recent['user'], 'assistant_excerpt': source[:head]+('\n[... omitted ...]\n'+source[-tail:] if tail else '\n[... omitted ...]'),
                    'omitted_answer_chars': len(source)-n}
        minimum = min(256, len(source))
        if not fits(payload(excerpt(minimum), {}, 1)):
            raise ValueError('Most recent turn cannot fit in context. Start a new public context or shorten the request.')
        lo, hi = minimum, len(source)-1
        while lo < hi:
            mid = (lo+hi+1)//2
            if fits(payload(excerpt(mid), {}, 1)):
                lo = mid
            else:
                hi = mid-1
        recent = excerpt(lo)
        clipped = 1
    if count > 1 and not clipped:
        # Score older turns by query-term overlap, emphasizing the prior user
        # question. Rare terms are more informative than repeated domain words.
        indices = range(max(0,count-SEARCH_WINDOW),count-1)
        if broad:
            order = list(range(count-2,max(-1,count-MAX_HISTORY-1),-1))
        else:
            order = []
            if query:
                candidates = [(i,terms(history[i]['question'])&query,terms(history[i]['answer'])&query) for i in indices]
                frequency = Counter(t for _,q,a in candidates for t in q|a)
                def score(item):
                    i,q,a = item
                    return (sum(3/frequency[t] for t in q)+sum(1/frequency[t] for t in a),i)
                order = [i for i,q,a in sorted(candidates,key=score,reverse=True) if q or a]
            # A follow-up to a follow-up may need the preceding anchor.
            if FOLLOW.search(question) and FOLLOW.search(history[-1]['question']) and count-2 not in order:
                order.insert(0,count-2)
        for i in order:
            if len(older)>=MAX_HISTORY-1:
                break
            candidate = {**older,i:as_turn(history[i],i)}
            if fits(payload(recent,candidate)):
                older = candidate
    result = payload(recent,older,clipped)
    included = int(recent is not None)+len(older)
    return ContextPlan(result,included,count-included,clipped,mode)
