"""Unified deterministic request orchestration for CLI and web entry points.

Routing is local, lexical and conservative: it never calls a model to decide
which model should handle the request. Privacy locks always override routing.
"""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Decision:
    target: str
    reason: str


PRIVATE = re.compile(
    r"\b(confidential|private data|personal data|proprietary|internal company|"
    r"riservat[oaie]|confidenzial[ei]|dati personali|codice aziendale|password|"
    r"api key|access token|secret key)\b", re.I)
URGENT = re.compile(r"\b(urgent|asap|time[- ]critical|urgente|immediatamente)\b", re.I)

SIMPLE = re.compile(
    r'^\s*(?:please\s+)?(?:what (?:is|are|does)\b|define\b|explain\b|describe\b|'
    r'summari[sz]e\b|translate\b|rewrite\b|list\b|give me (?:a|an|\d+) '
    r'(?:simple |short )?example\b|convert\b)', re.I)
HARD = re.compile(
    r'\b(root cause|formal proof|prove\b|security audit|production incident|'
    r'race condition|deadlock|strategic analysis|distributed transactions?|'
    r'consistency across|partial failures?|trade[- ]offs?|complex debugging|'
    r'business viability|risk assessment|long[- ]term strateg\w*|financial feasibility)\b', re.I)
DEMAND = re.compile(
    r'\b(design|architect|evaluate|assess|diagnose|debug|solve|prove|optimi[sz]e|'
    r'refactor|review|compare|analy[sz]e|plan|recommend)\b', re.I)
DOMAIN_HARD = re.compile(
    r'\b(distributed|architecture|architectural|microservices?|concurrency|security|'
    r'financial|strateg\w*|business (?:plan|model|opportunity)|entrepreneur\w*|'
    r'production|migration|multiple services|system design|investment|market entry)\b', re.I)
ESCALATE = re.compile(
    r'\b(think deeply|deep reasoning|rigorous|comprehensive analysis|verify your reasoning|'
    r'check your reasoning|independent review|high stakes|critical decision|use (?:gpt|cloud))\b', re.I)
PERSONAL_DECISION = re.compile(r'\b(should i|help me decide|which should i choose|what should i do|evaluate my)\b', re.I)
PERSONAL_STAKES = re.compile(
    r'\b(quit|resign|change careers?|career change|full[- ]time job|start a business|'
    r'entrepreneur\w*|invest|relocat\w*|major decision|life plan)\b', re.I)
FOLLOWUP = re.compile(
    r'^\s*(?:and\b|what about\b|why\b|how so\b|continue\b|go on\b|give me '
    r'(?:a|an) (?:practical )?example\b|make it\b|expand on\b|can you elaborate\b|try again\b)', re.I)

ROLES = (
    ('academic', re.compile(r'\b(teach me|quiz me|active recall|one question at a time|study plan|exam preparation|tutor|practice questions|prepare for (?:an |my )?exam)\b', re.I)),
    ('business', re.compile(r'\b(entrepreneur\w*|business (?:idea|plan|model|opportunit\w*|strateg\w*)|startup|start-up|market validation|paid pilot|customer discovery|value proposition)\b', re.I)),
    ('career', re.compile(r'\b(career|my cv|my resume|job offer|job interview|salary negotiation|professional growth|career development)\b', re.I)),
    ('software', re.compile(r'\b(code|coding|programming|developer|software|sql|python|java|javascript|bug|debug\w*|repository|codebase|workspace|source files?|files?|functions?|classes?|methods?|modules?|refactor\w*|api|rest|soap|microservices?|architecture|database|distributed systems?|unit tests?|transaction\w*|acid|solid)\b|\b[\w.-]+\.(?:py|sql|js|ts|java|php|go|rs|md|json)\b', re.I)),
    ('research', re.compile(r'\b(research|scientific|literature review|evidence|study findings|peer-reviewed|sources?|paper)\b', re.I)),
    ('critical', re.compile(r'\b(decid\w*|decision|evaluate alternatives|trade[- ]offs?|pros and cons|challenge my|personal goals?|personal growth|life plan)\b', re.I)),
    ('creative', re.compile(r'\b(brainstorm\w*|creative|story|invent|name ideas|fiction|write a poem)\b', re.I)),
)


def choose_role(question: str, history=()) -> str:
    for key, pattern in ROLES:
        if pattern.search(question):
            return key
    if history and len(question) <= 180 and FOLLOWUP.search(question):
        previous = history[-1].get('agent_id')
        if previous in {key for key, _ in ROLES}:
            return previous
    return 'general'


def decide_route(question: str, mode: str = 'auto', *, locked: bool = False,
                 private: bool = False, urgent: bool = False) -> Decision:
    """Return the one routing decision shared by CLI and web applications."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError('Empty request.')
    if mode not in {'auto', 'local', 'cloud'}:
        raise ValueError('Unknown routing mode.')
    if locked or private or PRIVATE.search(question):
        return Decision('local', 'Privacy policy takes priority; cloud blocked.')
    if mode == 'local':
        return Decision('local', 'Explicit local mode or agent preference.')
    if mode == 'cloud':
        return Decision('cloud', 'Explicit cloud mode or agent preference; approval required.')
    if urgent or URGENT.search(question) or ESCALATE.search(question):
        return Decision('cloud', 'Urgency or explicit advanced reasoning request; approval required.')
    if PERSONAL_DECISION.search(question) and PERSONAL_STAKES.search(question):
        return Decision('cloud', 'Potentially consequential personal or business decision; approval required.')
    if DEMAND.search(question) and (HARD.search(question) or DOMAIN_HARD.search(question)) and not (
        SIMPLE.search(question) and not re.search(
            r'\b(?:then|also|and)\s+(?:design|evaluate|diagnose|prove|assess|analy[sz]e|compare|solve|debug|review)\b',
            question, re.I)):
        return Decision('cloud', 'Complex requested action; approval required.')
    if HARD.search(question) and not SIMPLE.search(question):
        return Decision('cloud', 'Advanced problem signals; approval required.')
    if len(question) > 4000 and not SIMPLE.search(question):
        return Decision('cloud', 'Long non-routine request; approval required.')
    return Decision('local', 'Local-first: routine or uncertain complexity; no extra inference.')


class Orchestrator:
    """Single orchestration facade used by all PersonalAIOS entry points."""

    def select_agent(self, question: str, history=(), requested_id: str = 'general',
                     automatic: bool = False) -> str:
        if automatic and requested_id == 'automatic':
            return choose_role(question, history)
        return requested_id

    def decide(self, question: str, mode: str = 'auto', *, locked: bool = False,
               urgent: bool = False) -> Decision:
        return decide_route(question, mode, locked=locked, urgent=urgent)
