"""Conservative, local-only suggestions from user-authored declarations.

This is not a semantic classifier or DLP. Nothing here writes a database,
reads a transcript, or calls a provider.
"""
from dataclasses import dataclass
import re

from bezzbrainos.storage.personal_memory import (
    MAX_FACT, PATTERNS, NONFACT, normalized,
)
from bezzbrainos.storage.memory_retrieval import eligible_text

ITALIAN = (
    ('identity', r'(?:mi chiamo|lavoro (?:come|presso|per)|studio (?:a|presso)|sono (?:uno studente|una studentessa|un (?:programmatore|ingegnere|insegnante|ricercatore|developer)|una (?:programmatrice|ingegnera|insegnante|ricercatrice)))\b'),
    ('projects', r'(?:sto (?:lavorando a|sviluppando|costruendo|realizzando)|il mio (?:attuale )?progetto (?:è|e\b))\b'),
    ('goals', r'(?:(?:il mio |un mio )obiettivo (?:è|e\b)|(?:intendo|voglio) (?:imparare|migliorare|completare|finire|avviare|creare|sviluppare|superare|diventare))\b'),
    ('preferences', r'(?:preferisco|di solito (?:uso|preferisco)|mi piace)\b'),
    ('ideas', r'(?:ho un[’\']idea (?:per|di)|la mia idea (?:è|e\b)|sto valutando di avviare)\b'),
)
ITALIAN = tuple((category, re.compile('^'+pattern, re.I)) for category, pattern in ITALIAN)
EXPLICIT = re.compile(r'^(?:remember that|ricorda che)\s+', re.I)
# Do not propose quoted material, uncertain scenarios, corrections or embedded tasks.
UNSAFE = re.compile(r'\b(?:ipotetic\w*|fittizi\w*|immagina|suppon\w*|per esempio|forse|potrei|non (?:salvare|ricordare|preferisco)|non più|prima preferivo|facciamo finta|se (?:io|avessi|fossi)|segreto|credenzial\w*|stipendio|reddito|indirizzo|telefono|malatti\w*|diagnos\w*|salute|religion\w*|politic\w*|etni\w*|sessual\w*|codice fiscale|iban|conto corrente|cliente|aziendal\w*|dati personali)\b', re.I)
EMBEDDED_TASK = re.compile(r'\b(?:and (?:please |then )?(?:explain|tell|write|show|give|help|summarize|translate|calculate)|(?:e|poi) (?:per favore )?(?:spiegami|dimmi|scrivi|mostrami|aiutami|riassumi|traduci|calcola)|please (?:explain|tell|write|show|help))\b', re.I)
DOMAINS = {
    'study': r'\b(?:stud\w*|learn\w*|exam\w*|universit\w*|course\w*|accounting|esam\w*|cors[oi]|impar\w*|apprend\w*|contabil\w*|flashcard\w*)\b',
    'work': r'\b(?:work|job|career|profession\w*|developer|engineer|programmer|lavor\w*|carrier\w*|ingegner\w*|programmat\w*)\b',
    'business': r'\b(?:business|startup|entrepreneur\w*|venture|imprenditor\w*|impres[ae])\b',
    'life': r'\b(?:life|hobb\w*|routine|family|travel\w*|vita|famiglia|viagg\w*|abitudin\w*)\b',
}


@dataclass(frozen=True)
class Candidate:
    domain: str
    category: str
    content: str


def _parts(message):
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', message.strip()) if s.strip()]


def _category(sentence):
    text = EXPLICIT.sub('', sentence)
    for category, pattern in (*PATTERNS, *ITALIAN):
        if pattern.search(text):
            return category, text
    return None


def contains_declaration(message):
    """Broader privacy cue, even if a statement is not suitable for discovery."""
    return any(_category(part) is not None for part in _parts(message))


def safe_statement(text):
    return (8 <= len(text) <= MAX_FACT and text.isprintable()
            and not any(c in text for c in ('?', '`', '"', '“', '”', '«', '»', '<', '>', '{', '}', ';'))
            and not text.startswith(("'", '‘', '’', '-', '*', '/'))
            and not (NONFACT.search(text) or UNSAFE.search(text) or EMBEDDED_TASK.search(text))
            and eligible_text(text))


def discover(message, catalog=()):
    """Return at most three new candidates from a short declaration-only message."""
    if not isinstance(message, str) or not message.isprintable() or len(message) > 1600:
        return []
    parts = _parts(message)
    if not 1 <= len(parts) <= 3 or not all(safe_statement(part) and _category(part) for part in parts):
        return []
    known = {normalized(row['content']) for row in catalog}
    result = []
    for part in parts:
        category, text = _category(part)
        norm = normalized(text)
        if norm in known:
            continue
        matches = [domain for domain, pattern in DOMAINS.items() if re.search(pattern, text, re.I)]
        domain = matches[0] if len(matches) == 1 else 'general'
        result.append(Candidate(domain, category, text))
        known.add(norm)
    return result
