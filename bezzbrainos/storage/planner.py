"""Local goal/task board. A confirmed change runs in the same transaction as its recheck."""
from datetime import date, timedelta
import hashlib
import json
import re
import unicodedata
import uuid

LIMIT = 1000
TEMPLATES = {
    'study': [(0, 'Outline concepts and select readings'), (1, 'Practise recall with flashcards'),
              (3, 'Take a practice quiz'), (7, 'Review mistakes and repeat the quiz')],
    'research': [(0, 'Define the research question'), (1, 'Collect and compare sources'),
                 (2, 'Check counterevidence and record gaps'), (3, 'Write the brief with citations')],
    'launch': [(0, 'State the customer problem and hypothesis'), (2, 'Interview potential customers'),
               (4, 'Check unit economics and break-even'), (7, 'Evaluate evidence and decide next experiment')],
}
GUIDE = """Local planner • dates use YYYY-MM-DD or today
agenda [0..365]   |   goals   |   tasks [GOAL_ID|all]   |   today
goal DATE|- TITLE   |   task GOAL_ID|- DATE|- TITLE
plan study|research|launch START_DATE GOAL_TITLE
done ID   |   reopen ID   |   move ID DATE|-   |   rename ID TITLE
repeat TASK_ID DAYS (0 disables)   |   remove ID
A recurring completion advances the due date past today. Disable repeat before closing.
Use tasks all to include completed tasks."""


def parse_day(value, today):
    if value == '-':
        return None
    if value == 'today':
        return today.isoformat()
    if not re.fullmatch(r'\d{4}-\d\d-\d\d', value):
        raise ValueError('Use YYYY-MM-DD, today or - for an undated item.')
    return date.fromisoformat(value).isoformat()


def title(value):
    if not 1 <= len(value.strip()) <= 160:
        raise ValueError('Provide a title of 1 to 160 characters.')
    return value.strip()


def interval(value):
    if not re.fullmatch('[0-9]{1,3}', value) or int(value) > 365:
        raise ValueError('Use 0 to 365 days.')
    return int(value)


def advance(day, days):
    try:
        return (date.fromisoformat(day) + timedelta(days=days)).isoformat()
    except OverflowError as exc:
        raise ValueError('Date outside the supported range.') from exc


def describe(row, today):
    due = row['due'] or 'undated'
    if not row['done'] and row['due'] and due < today.isoformat():
        due += ' overdue'
    link = f" → {row['parent']}" if row['parent'] else ''
    repeat = f" every {row['period']}d" if row['period'] else ''
    count = f" • {row['cycles']} cycles" if row['cycles'] else ''
    return f"{'[x]' if row['done'] else '[ ]'} {row['kind']} {row['id']}{link} | {due}{repeat}{count} | {row['title']}"


def resolve(rows, command, today):
    """Return display text and the proposed rows. None represents a read."""
    action, _, args = command.strip().partition(' ')
    action, args = action.lower(), args.strip()
    board = {r['id']: r for r in rows}

    def item(key):
        if key not in board:
            raise ValueError('Unknown planner ID. Check goals or tasks all.')
        return board[key]

    def children(key):
        return [r for r in rows if r['parent'] == key]

    def create(kind, due, name, parent=None):
        return dict(kind=kind, due=due, title=title(name), parent=parent, done=0, period=0, cycles=0)

    if action in ('help', 'today', 'goals', 'tasks', 'agenda'):
        if action in ('help', 'today', 'goals') and args:
            raise ValueError('Unexpected planner arguments.')
        if action == 'help':
            return GUIDE, None
        if action == 'goals':
            selected = [r for r in rows if r['kind'] == 'goal']
        elif action == 'tasks':
            if args and args != 'all' and item(args)['kind'] != 'goal':
                raise ValueError('Choose a goal ID.')
            selected = [r for r in rows if r['kind'] == 'task' and
                        (args == 'all' or (r['parent'] == args if args else not r['done']))]
        else:
            end = advance(today.isoformat(), 0 if action == 'today' else interval(args or '7'))
            selected = [r for r in rows if not r['done'] and r['due'] and r['due'] <= end]
        lines = [f'{action.title()} • {today} • {len(selected)} items']
        for row in sorted(selected, key=lambda r: (r['done'], r['due'] or 'z', r['title'], r['id'])):
            line = describe(row, today)
            if row['kind'] == 'goal':
                tasks = children(row['id'])
                if tasks:
                    line += f" | {sum(t['done'] for t in tasks)}/{len(tasks)} tasks done"
            lines.append(line)
        return '\n'.join(lines), None

    key, _, rest = args.partition(' ')
    rest = rest.strip()
    if action in ('goal', 'task', 'plan'):
        if action == 'goal':
            updates = [create('goal', parse_day(key, today), rest)]
        else:
            when, _, name = rest.partition(' ')
            due = parse_day(when, today)
            if action == 'task':
                if key != '-' and (item(key)['kind'] != 'goal' or item(key)['done']):
                    raise ValueError('Choose an open goal or - for a standalone task.')
                updates = [create('task', due, name, None if key == '-' else key)]
            else:
                if key not in TEMPLATES or not due:
                    raise ValueError('Use plan study|research|launch START_DATE TITLE.')
                steps = TEMPLATES[key]
                updates = [create('goal', advance(due, steps[-1][0]), name)]
                updates.extend(create('task', advance(due, offset), label, '@new') for offset, label in steps)
        if len(rows) + len(updates) > LIMIT:
            raise ValueError('Planner full. Remove completed items first.')
        return 'Create locally\n' + '\n'.join(describe(dict(r, id='(new)'), today) for r in updates), updates

    if action not in ('done', 'reopen', 'move', 'rename', 'repeat', 'remove'):
        raise ValueError('Unknown planner action. Use /planner help.')
    before = item(key)
    after = before.copy()
    if action in ('done', 'reopen', 'remove') and rest:
        raise ValueError('Provide only the item ID.')
    if action == 'remove':
        if children(key):
            raise ValueError('Remove linked tasks first.')
        return 'Remove locally\n' + describe(before, today), []
    if action == 'rename':
        after['title'] = title(rest)
    elif action == 'move':
        after['due'] = parse_day(rest, today)
        if before['period'] and not after['due']:
            raise ValueError('Turn off recurrence before removing the date.')
    elif action == 'repeat':
        if before['kind'] != 'task' or before['done'] or not before['due']:
            raise ValueError('Select an open, dated task.')
        after['period'] = interval(rest)
    elif action == 'reopen':
        if before['parent'] and item(before['parent'])['done']:
            raise ValueError('Reopen the goal first.')
        after['done'] = 0
    elif before['period']:
        period = before['period']
        elapsed = (today - date.fromisoformat(before['due'])).days
        after['due'] = advance(before['due'], period * max(1, elapsed // period + 1))
        after['cycles'] += 1
    else:
        if any(not t['done'] for t in children(key)):
            raise ValueError('Complete the linked tasks first.')
        after['done'] = 1
    if after == before:
        raise ValueError('No change.')
    return 'Before\n' + describe(before, today) + '\nAfter\n' + describe(after, today), [after]


class Planner:
    def __init__(self, memory):
        self.memory = memory
        with memory.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS bezz_plan (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('goal','task')),
                title TEXT NOT NULL, due TEXT, parent TEXT REFERENCES bezz_plan(id) ON DELETE RESTRICT,
                done INTEGER NOT NULL CHECK(done IN (0,1)), period INTEGER NOT NULL CHECK(period BETWEEN 0 AND 365),
                cycles INTEGER NOT NULL DEFAULT 0, CHECK(kind='task' OR parent IS NULL),
                CHECK(period=0 OR (kind='task' AND due IS NOT NULL AND done=0)))""")

            # Bind approvals to this installation even when two boards are empty.
            db.execute("""CREATE TABLE IF NOT EXISTS bezz_plan_revision (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision TEXT NOT NULL)""")
            db.execute("INSERT OR IGNORE INTO bezz_plan_revision VALUES(1, ?)", (uuid.uuid4().hex,))

    def run(self, command, *, snapshot=None, confirmed=False):
        if not isinstance(command, str) or len(command) > 400 or any(
                unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') for c in command):
            raise ValueError('Use one plain planner command of up to 400 characters.')
        writing = snapshot is not None or confirmed is not False
        if writing and (confirmed is not True or not isinstance(snapshot, str)):
            raise ValueError('Confirm a current planner preview.')
        with self.memory.connect() as db:
            db.execute('BEGIN IMMEDIATE' if writing else 'BEGIN')
            today = date.today()
            rows = [dict(r) for r in db.execute('SELECT * FROM bezz_plan ORDER BY id')]
            report, changes = resolve(rows, command, today)
            if changes is None:
                if writing:
                    raise ValueError('Read operations cannot be applied.')
                return {'report': report}
            revision = db.execute('SELECT revision FROM bezz_plan_revision WHERE singleton=1').fetchone()[0]
            state = json.dumps([revision, today.isoformat(), command, rows, changes], sort_keys=True)
            token = hashlib.sha256(state.encode()).hexdigest()
            if not writing:
                return {'report': report, 'snapshot': token}
            if snapshot != token:
                raise ValueError('Plan changed. Review it again.')
            # A change followed by its inverse must not revive an old approval.
            # SQLite rolls the revision back with the rows if any step fails.
            db.execute("UPDATE bezz_plan_revision SET revision=? WHERE singleton=1", (uuid.uuid4().hex,))
            if not changes:
                db.execute('DELETE FROM bezz_plan WHERE id=?', (command.split()[1],))
                return {'report': 'Removed locally.'}
            saved = []
            for row in changes:
                if 'id' in row:
                    db.execute("""UPDATE bezz_plan SET title=:title,due=:due,done=:done,
                               period=:period,cycles=:cycles WHERE id=:id""", row)
                else:
                    row['id'] = uuid.uuid4().hex[:12]
                    if row['parent'] == '@new':
                        row['parent'] = saved[0]['id']
                    db.execute("""INSERT INTO bezz_plan(id,kind,title,due,parent,done,period,cycles)
                                  VALUES(:id,:kind,:title,:due,:parent,:done,:period,:cycles)""", row)
                saved.append(row)
            return {'report': 'Saved locally\n' + '\n'.join(describe(r, today) for r in saved)}

    def items(self):
        with self.memory.connect() as db:
            return [dict(row) for row in db.execute(
                'SELECT * FROM bezz_plan ORDER BY done, due IS NULL, due, title, id')]
