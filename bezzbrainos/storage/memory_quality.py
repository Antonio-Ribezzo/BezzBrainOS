"""Read-only bounded lexical quality checks; never infer or modify user facts."""
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations
import re
import unicodedata
from bezzbrainos.storage.personal_memory import MAX_FACTS, check_domain

DEFAULT_DAYS = 90
MAX_FINDINGS = 50  # per kind; report total counts separately
WORD = re.compile(r"[+-]?\d+(?:[.,]\d+)*|[^\W\d_]+", re.UNICODE)
NUMBER = re.compile(r'[+-]?\d+(?:[.,]\d+)*\Z')
NEGATION = re.compile(r"\b(?:do not|don't|does not|doesn't|am not|is not|isn't|no longer|not|never|non piu|non|mai)\b")
AMBIGUOUS_NEGATION = re.compile(r'\b(?:not only|non solo|never mind)\b')
STOP = set('i my me the a an to of in on for with and or is am are do does it my io mio mia miei mie il lo la i gli le un una di da del della dei delle al alla a in con per e o sono essere'.split())


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold().replace('’', "'")) if not unicodedata.combining(c))


def signature(text):
    folded = fold(text)
    negative = bool(NEGATION.search(folded))
    ambiguous = bool(AMBIGUOUS_NEGATION.search(folded))
    cleaned = NEGATION.sub(' ', folded)
    sequence = tuple(w for w in WORD.findall(cleaned) if w not in STOP)
    numbers = tuple(w for w in sequence if NUMBER.fullmatch(w))
    shape = tuple('#' if NUMBER.fullmatch(w) else w for w in sequence)
    return sequence, frozenset(sequence), negative, ambiguous, numbers, shape


def classify(left, right):
    a, aw, neg_a, amb_a, nums_a, shape_a = left
    b, bw, neg_b, amb_b, nums_b, shape_b = right
    if min(len(aw), len(bw)) < 3 or amb_a or amb_b:
        return None
    if neg_a != neg_b:
        if a == b:
            return 'possible_conflict', 'Matching statement with opposite explicit polarity.'
        return None
    if nums_a != nums_b:
        if len(nums_a) == len(nums_b) == 1 and shape_a == shape_b and len(aw & bw) >= 3:
            return 'possible_conflict', 'Matching wording with a different numeric value; may be a changed goal or context.'
        return None
    shared = len(aw & bw)
    union = len(aw | bw)
    if a == b or (shared >= 4 and 5 * shared >= 4 * union):
        return 'possible_duplicate', 'Very similar lexical content; inspect qualifiers before editing or removing.'
    return None


def validate_days(days):
    if type(days) is not int or not 1 <= days <= 3650:
        raise ValueError('Review interval must be an integer from 1 to 3650 days.')
    return days


def parse_scope(argument):
    parts = argument.split()
    if len(parts) > 2:
        raise ValueError('Use /memory-audit [DOMAIN|all] [DAYS].')
    domain = parts[0] if parts and parts[0] != 'all' else None
    if domain is not None:
        check_domain(domain)
    if len(parts) == 2:
        try: days = int(parts[1])
        except ValueError: raise ValueError('Review interval must be an integer from 1 to 3650 days.') from None
    else: days = DEFAULT_DAYS
    return domain, validate_days(days)


def age_days(row, now):
    try:
        stamps = [datetime.fromisoformat(row['updated'])]
        if row.get('reviewed_at'):
            stamps.append(datetime.fromisoformat(row['reviewed_at']))
        if any(s.tzinfo is None or s > now for s in stamps):
            return None
        return (now - max(stamps)).days
    except (ValueError, TypeError, OverflowError):
        return None


def audit(catalog, *, domain=None, days=DEFAULT_DAYS, now=None):
    """Only compare within a domain/category. Return capped suggestions and counts."""
    validate_days(days)
    if domain is not None:
        check_domain(domain)
    now = datetime.now(timezone.utc) if now is None else now
    if now.tzinfo is None:
        raise ValueError('Audit time must include a timezone.')
    if len(catalog) > MAX_FACTS:
        raise ValueError('Catalog exceeds the supported memory limit.')
    rows = sorted((r for r in catalog if domain is None or r['domain'] == domain), key=lambda r:r['id'])
    groups = defaultdict(list)
    findings = {k: [] for k in ('possible_duplicate','possible_conflict','review_due')}
    counts = dict.fromkeys(findings, 0)

    def add(kind, ids, reason):
        counts[kind] += 1
        if len(findings[kind]) < MAX_FINDINGS:
            findings[kind].append({'ids': list(ids), 'reason': reason})

    for row in rows:
        groups[row['domain'],row['category']].append((row['id'],signature(row['content'])))
        age = age_days(row, now)
        if age is None or age >= days:
            add('review_due', (row['id'],), 'Review timestamp unavailable or invalid.' if age is None else f'{age} days since last update or reaffirmation; not proof of obsolescence.')
    for group in groups.values():
        for (id_a,a),(id_b,b) in combinations(group,2):
            flag = classify(a,b)
            if flag:
                add(flag[0],(id_a,id_b),flag[1])
    by_id = {r['id']:r for r in rows}
    return {'scanned':len(rows),'domain':domain,'days':days,'counts':counts,
            'findings':{k:[{**f,'records':[by_id[i] for i in f['ids']]} for f in values] for k,values in findings.items()}}


def format_report(result):
    lines = [f"Local memory audit | {result['scanned']} records | domain: {result['domain'] or 'all'} | review interval: {result['days']} days",
             'Suggestions only, not verified duplicates, contradictions or obsolete facts. No data changed. No cloud call.']
    for kind, findings in result['findings'].items():
        count = result['counts'][kind]
        lines.append(f'\n{kind.replace("_"," ").title()}: {count} (showing {len(findings)})')
        for f in findings:
            lines.append('- '+f['reason'])
            for row in f['records']:
                content = ''.join(c if unicodedata.category(c) not in {'Cc','Cf','Cs'} else '?' for c in row['content'])
                lines.append(f'  {row["id"]} | {row["domain"]}/{row["category"]} | {content}')
    lines.append('\nReview actual records: /memory-show ID; /memory-edit or /forget only after checking. /memory-reaffirm ID records that a statement is still current.')
    return '\n'.join(lines)
