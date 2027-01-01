"""Document skills share the library's retrieval, review and consent contract."""
from decimal import Decimal
import re
import unicodedata
from bezzbrainos.storage.knowledge import search_terms

INSTRUCTIONS = {
    'quiz': 'Create up to five exam questions, then a separate answer key with explanations and source labels for each answer.',
    'cards': 'Produce up to eight concise flashcards with front, back and source label. Test one idea per card.',
    'lesson': 'Teach the topic step by step, with definitions, one worked example and a self-check. Cite each substantive claim.',
    'brief': 'Write a research brief. Separate supported findings, conflicting claims, limitations and unanswered questions. Cite each finding.',
    'compare': 'Compare distinct sources in a table by claim, supporting passage and disagreement. Cite each side and flag missing evidence.',
    'venture': 'Assess the customer problem, alternatives, value proposition and revenue assumptions. Separate cited evidence from hypotheses. Propose a measurable validation experiment and a stopping criterion.',
    'interview': 'Prepare a customer discovery interview. Identify assumptions, cite their basis, then give neutral questions and signals that would contradict each assumption.',
}


def economics(argument):
    """Integer cents avoid rounding at the break-even boundary."""
    parts = argument.split()
    if (len(parts) not in (3, 4) or
            not all(re.fullmatch(r'[0-9]{1,12}(?:[.,][0-9]{1,2})?', p) for p in parts[:3]) or
            (len(parts) == 4 and not re.fullmatch('[0-9]{1,9}', parts[3]))):
        raise ValueError('Enter fixed costs, unit price, variable unit cost and optional whole units. Use one currency and period.')
    fixed, price, variable = (int(Decimal(p.replace(',', '.')) * 100) for p in parts[:3])
    margin = price - variable

    def money(value):
        return f'{Decimal(value) / 100:.2f}'

    result = [f'Contribution per unit = {money(margin)}']
    if margin > 0:
        result.append(f'Break-even (whole units) = {(fixed + margin - 1) // margin}')
    elif not fixed:
        result.append('Break-even at zero units. No positive profit at these prices.')
    else:
        result.append('No break-even at these prices.')
    if len(parts) == 4:
        units = int(parts[3])
        result.extend([f'Revenue = {money(units * price)}', f'Total cost = {money(fixed + units * variable)}',
                       f'Operating result = {money(units * margin - fixed)}'])
    return '\n'.join(result)


def local_skill(knowledge, mode, topic, document_id=None, category=None):
    if mode == 'economics':
        if document_id or category:
            raise ValueError('Economics takes numbers only.')
        return economics(topic)
    if mode not in ('drill', 'sources') or not topic.strip() or len(topic) > 1600:
        raise ValueError('Choose drill or sources and provide a topic.')
    if document_id:
        knowledge.get(document_id)
    hits = knowledge.search(topic, document_id, category, distinct_documents=mode == 'sources')
    if not hits:
        raise ValueError('No matching passages. Try a term from the text.')
    if mode == 'sources':
        rows = [f'Local evidence • {len(hits)} matching documents']
        for i, hit in enumerate(hits, 1):
            rows.append(f"[K{i}] {hit['title']} | {hit['doc_id']} | {hit['location']} | passage {hit['chunk_no']}\n"
                        f"{hit['content']}")
        return '\n\n'.join(rows)
    # Match the accent-insensitive FTS lookup while preserving original text.
    def fold(word):
        return ''.join(c for c in unicodedata.normalize('NFD', word.casefold())
                       if not unicodedata.combining(c))

    terms = {fold(term) for term in search_terms(topic)}
    questions, answers, seen = [], [], set()
    for hit in hits:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', hit['content']):
            sentence = sentence.strip()
            if not 20 <= len(sentence) <= 400 or sentence.casefold() in seen:
                continue
            words = re.findall(r'[^\W_]{2,}', sentence)
            candidates = [w for w in words if len(w) >= 3]
            if len(words) < 3 or not candidates or not terms.intersection(map(fold, words)):
                continue
            word = max(candidates, key=lambda w: (fold(w) not in terms, len(w)))
            masked = re.sub(r'(?<![^\W_])' + re.escape(word) + r'(?![^\W_])', '____', sentence, flags=re.I)
            i = len(questions) + 1
            questions.append(f'{i}. {masked}')
            answers.append(f"{i}. {word} — {hit['title']} | {hit['location']} | passage {hit['chunk_no']}")
            seen.add(sentence.casefold())
            if i == 6:
                break
        if len(questions) == 6:
            break
    if not questions:
        raise ValueError('No suitable sentences. Try another term or a longer passage.')
    return '\n'.join(['Fill in the blanks', *questions, '', 'Answer key', *answers])
