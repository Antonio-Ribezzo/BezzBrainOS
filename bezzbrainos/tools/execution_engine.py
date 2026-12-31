"""Conservative, zero-inference request parsing and calculations.
Only fully matched, self-contained operations are eligible. No eval or exec.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, DecimalException, Inexact, ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext
import ast
import re

NUMBER = r'[+-]?\d{1,20}(?:[.,]\d{1,12})?'
DATE = r'(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})'
MAX_RESULTS = 20

@dataclass(frozen=True)
class Request:
    kind: str
    args: tuple = ()
    italian: bool = False
    unit: str | None = None  # optional, allowlisted semantic output label


def parse_request(text):
    q = text.strip()
    if len(q) > 400: return None
    # A final attached exclamation mark can mean factorial, not punctuation.
    ambiguous_math = bool(re.search(r'[0-9)]!$', q)) or bool(re.search(r'\b0[xX][0-9a-fA-F]+\b', q))
    # Do not strip decimal separators or arbitrary suffixes.
    q = re.sub(r'[?!.]$', '', q).strip()
    # Normalize only arithmetic glyphs; all routes still require a full match.
    math_q = q.translate(str.maketrans({'×':'*', '÷':'/', '−':'-'}))
    math_q = re.sub(r'(?<=\d)\s*[xX]\s*(?=\d)', '*', math_q)
    lead = r"(calculate|compute|calcola|quanto fa|quanto è|what is|what's)"
    # Bare dates are not subtraction or division. Explicit Calculate remains
    # available for intentional arithmetic on such sequences.
    if not ambiguous_math and not re.fullmatch(r'\d{4}-\d{1,2}-\d{1,2}|\d{1,4}\s*/\s*\d{1,2}\s*/\s*\d{2,4}', math_q):
        bare = re.fullmatch(r'[0-9.,+*/()\- ]{1,200}', math_q)
        if bare:
            try:
                tree = ast.parse(math_q.replace(',', '.'), mode='eval')
            except (SyntaxError, ValueError, RecursionError):
                pass
            else:
                if any(isinstance(n, ast.BinOp) for n in ast.walk(tree)):
                    return Request('calculate', (math_q,))
    percent = re.fullmatch(rf'({NUMBER})\s*%\s+(of|di)\s+({NUMBER})', math_q, re.I)
    if percent and not ambiguous_math:
        return Request('percent', (percent[1], percent[3]), percent[2].lower() == 'di')
    patterns = [
        ('calculate', rf'{lead}\s+([0-9.,+*/()\- ]{{1,200}})'),
        ('percent', rf'{lead}\s+({NUMBER})\s*%\s+(?:of|di)\s+({NUMBER})'),
        ('savings', rf'(?:calculate my monthly savings: income|calcola il mio risparmio mensile: entrate)\s+({NUMBER})\s*(?:eur|€)?\s*,\s*(?:expenses|spese)\s+({NUMBER})\s*(?:eur|€)?'),
        ('days_until', rf'(?:how many days until|how many days are left until|quanti giorni mancano al)\s+({DATE})'),
        ('days_between', rf'(?:how many days between|quanti giorni tra)\s+({DATE})\s+(?:and|e)\s+({DATE})'),
        ('memory', r'(?:list my saved|show my saved|elenca i miei|elenca le mie)\s+(identity|goals|projects|preferences|ideas|obiettivi|progetti|preferenze|idee)(?: salvati| salvate)?'),
        ('identity', r'(?:what do you know about my professional background|what do you remember about my professional background|cosa sai del mio percorso professionale)'),
        ('business_goals', r'(?:list my saved business goals|elenca i miei obiettivi imprenditoriali salvati)'),
        ('documents', r'(?:list my saved documents|elenca i miei documenti salvati)'),
        ('search', r'(?:search my documents for|cerca nei miei documenti)\s+"([^"\r\n]{1,120})"'),
        ('usage', r'(?:show my usage statistics|show usage statistics|mostra le statistiche di utilizzo)'),
        ('cloud_week', r'(?:how many cloud requests have i made this week|quante richieste cloud ho fatto questa settimana)'),
    ]
    for kind, pattern in patterns:
        if ambiguous_math and kind in {'calculate','percent'}:
            continue
        m = re.fullmatch(pattern, math_q if kind in {'calculate','percent'} else q, re.I)
        if m:
            italian = bool(re.match(r'(calcola|quanto|quanti|quante|elenca|cosa|cerca|mostra)\b', q, re.I))
            args = m.groups()
            if kind in {'calculate','percent'}: args = args[1:]
            return Request(kind, args, italian)
    return None


def number(s):
    return Decimal(s.replace(',', '.'))


def expression(s):
    # Decimal comma only as a decimal separator; no grouping syntax.
    s = s.replace(',', '.').strip()
    if '//' in s or '**' in s or len(s) > 200: raise ValueError()
    tree = ast.parse(s, mode='eval')
    if sum(1 for _ in ast.walk(tree)) > 100: raise ValueError()
    def walk(node, depth=0):
        if depth > 16: raise ValueError()
        if isinstance(node, ast.Constant) and type(node.value) in (int,float):
            raw = ast.get_source_segment(s,node)
            if not raw or not re.fullmatch(r'\d{1,20}(?:\.\d{1,12})?',raw): raise ValueError()
            return Decimal(raw)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            value = walk(node.operand,depth+1)
            return value if isinstance(node.op,ast.UAdd) else -value
        if isinstance(node,ast.BinOp):
            a,b = walk(node.left,depth+1),walk(node.right,depth+1)
            if isinstance(node.op,ast.Add): result=a+b
            elif isinstance(node.op,ast.Sub): result=a-b
            elif isinstance(node.op,ast.Mult): result=a*b
            elif isinstance(node.op,ast.Div): result=a/b
            else: raise ValueError()
            if not result.is_finite() or abs(result)>Decimal('1e40'): raise ValueError()
            return result
        raise ValueError()
    return walk(tree.body)


def date_value(s):
    if '/' in s:
        d,m,y=map(int,s.split('/'));return date(y,m,d)
    return date.fromisoformat(s)


def numeric_answer(request, today=None):
    """Return result for a numeric request or None for other categories."""
    k,a,it=request.kind,request.args,request.italian
    if k not in {'calculate','percent','savings','days_until','days_between'}: return None
    try:
        if k.startswith('days_'):
            start,end=((today or date.today()),date_value(a[0])) if k=='days_until' else (date_value(a[0]),date_value(a[1]))
            delta=(end-start).days
            return (f'Dal {start.isoformat()} al {end.isoformat()}: {delta} giorni (differenza con segno, giorno iniziale escluso).' if it else f'From {start.isoformat()} to {end.isoformat()}: {delta} days (signed difference, start date excluded).')
        with localcontext(Context(prec=50, rounding=ROUND_HALF_EVEN)) as ctx:
            if k=='calculate': value=expression(a[0])
            elif k=='percent': value=number(a[0])*number(a[1])/Decimal(100)
            else:
                value=(number(a[0])-number(a[1])).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
                return (f'Risparmio mensile: {value:.2f} EUR (entrate − spese; ROUND_HALF_UP).' if it else f'Monthly savings: {value:.2f} EUR (income minus expenses; ROUND_HALF_UP).')
            if not value.is_finite() or abs(value)>Decimal('1e40'): raise ValueError()
            out=format(value,'f')
            if len(out)>200: raise ValueError()
            if '.' in out: out=out.rstrip('0').rstrip('.')
            if value==0: out='0'
            approximate=ctx.flags[Inexact]
            return ('≈ ' if approximate else '= ')+out+(' (arrotondato a 50 cifre significative)' if it and approximate else ' (rounded at 50 significant digits)' if approximate else '')
    except (ValueError, SyntaxError, DecimalException, ArithmeticError, RecursionError):
        return ('Calcolo non valido o fuori dai limiti supportati. Usa numeri espliciti, senza separatori delle migliaia, e +, -, *, /, parentesi.' if it else 'Invalid calculation or outside supported limits. Use explicit numbers, no thousands separators, and +, -, *, /, parentheses.')
