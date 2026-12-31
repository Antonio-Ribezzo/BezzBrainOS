"""Local SQLite conversation storage. No network access."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid
from bezzbrainos.storage.personal_memory import init_tables, learn, record


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Memory:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY, title TEXT NOT NULL,
                private INTEGER NOT NULL CHECK(private IN (0,1)),
                created TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY, conversation_id TEXT NOT NULL
                    REFERENCES conversations(id),
                question TEXT NOT NULL, answer TEXT NOT NULL,
                target TEXT NOT NULL CHECK(target IN ('local','cloud')),
                model TEXT NOT NULL, seconds REAL NOT NULL, created TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS turns_conversation ON turns(conversation_id,id);
            CREATE TABLE IF NOT EXISTS turn_sources (
                turn_id INTEGER NOT NULL REFERENCES turns(id), label TEXT NOT NULL,
                doc_id TEXT NOT NULL, title TEXT NOT NULL, chunk_no INTEGER NOT NULL,
                location TEXT NOT NULL, visibility TEXT NOT NULL,
                PRIMARY KEY(turn_id,label)
            );
            CREATE INDEX IF NOT EXISTS source_document ON turn_sources(doc_id);
            ''')
            columns = {row['name'] for row in db.execute('PRAGMA table_info(turns)')}
            if 'agent_id' not in columns:
                db.execute("ALTER TABLE turns ADD COLUMN agent_id TEXT NOT NULL DEFAULT 'general'")
            if 'agent_name' not in columns:
                db.execute("ALTER TABLE turns ADD COLUMN agent_name TEXT NOT NULL DEFAULT 'General Assistant'")
            if 'cloud_context' not in columns:
                # Old local turns are not retroactively authorized for export.
                db.execute("ALTER TABLE turns ADD COLUMN cloud_context TEXT NOT NULL DEFAULT 'none'")
            init_tables(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, title, private=False):
        if not title.strip():
            raise ValueError('Conversation title cannot be empty.')
        key = uuid.uuid4().hex[:12]
        with self.connect() as db:
            db.execute('INSERT INTO conversations VALUES (?,?,?,?)',
                       (key, title.strip(), int(private), now()))
        return key

    def get(self, key):
        with self.connect() as db:
            row = db.execute('SELECT * FROM conversations WHERE id=?', (key,)).fetchone()
        if row is None:
            raise ValueError('Unknown conversation ID. Use --list.')
        return dict(row)

    def list(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM conversations ORDER BY created DESC,id')]

    def history(self, key):
        self.get(key)
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM turns WHERE conversation_id=? ORDER BY id', (key,))]

    def delete(self, key):
        """Permanently remove one conversation and its conversation-scoped records.

        Personal facts survive only when they have another conversation source or
        an explicit manual source. Knowledge documents themselves are independent
        and are never deleted here.
        """
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT id FROM conversations WHERE id=?', (key,)).fetchone():
                raise ValueError('Unknown conversation ID.')
            turn_count = db.execute(
                'SELECT COUNT(*) FROM turns WHERE conversation_id=?', (key,)).fetchone()[0]
            removed_memories = 0
            if turn_count:
                fact_ids = [r['id'] for r in db.execute('''
                    SELECT id FROM personal_facts WHERE origin_turn IN
                        (SELECT id FROM turns WHERE conversation_id=?)
                    UNION
                    SELECT fact_id AS id FROM personal_fact_sources WHERE turn_id IN
                        (SELECT id FROM turns WHERE conversation_id=?)''', (key,key))]

                # Remove per-turn source and memory-usage indexes for this chat.
                turn_subquery = '(SELECT id FROM turns WHERE conversation_id=?)'
                db.execute('DELETE FROM turn_sources WHERE turn_id IN '+turn_subquery, (key,))
                db.execute('DELETE FROM turn_memories WHERE turn_id IN '+turn_subquery, (key,))
                db.execute('DELETE FROM personal_fact_sources WHERE turn_id IN '+turn_subquery, (key,))

                # Preserve a fact if another conversation or a manual review still
                # supports it. Otherwise remove it from active personal memory.
                for fact_id in fact_ids:
                    remaining = db.execute('''SELECT turn_id FROM personal_fact_sources
                        WHERE fact_id=? AND source_type='turn' AND turn_id IS NOT NULL
                        ORDER BY turn_id LIMIT 1''', (fact_id,)).fetchone()
                    manual = db.execute('''SELECT 1 FROM personal_fact_sources
                        WHERE fact_id=? AND source_type='manual' LIMIT 1''', (fact_id,)).fetchone()
                    if remaining:
                        db.execute('UPDATE personal_facts SET origin_turn=? WHERE id=?',
                                   (remaining['turn_id'], fact_id))
                    elif manual:
                        db.execute('UPDATE personal_facts SET origin_turn=NULL WHERE id=?',
                                   (fact_id,))
                    else:
                        removed_memories += db.execute(
                            'DELETE FROM personal_facts WHERE id=?', (fact_id,)).rowcount

                db.execute('DELETE FROM turns WHERE conversation_id=?', (key,))
            db.execute('DELETE FROM conversations WHERE id=?', (key,))
            return {'deleted_turns': turn_count, 'deleted_memories': removed_memories}

    def lock_private(self, key):
        self.get(key)
        with self.connect() as db:
            db.execute('UPDATE conversations SET private=1 WHERE id=?', (key,))

    def sources(self, key):
        self.get(key)
        with self.connect() as db:
            return [dict(r) for r in db.execute(
                'SELECT s.*, t.target, t.model, t.created FROM turn_sources s JOIN turns t ON t.id=s.turn_id WHERE t.conversation_id=? ORDER BY s.turn_id,s.label', (key,))]

    def lock_source_conversations(self, doc_id):
        # A privacy downgrade never unlocks a session, even if the source is later deleted.
        with self.connect() as db:
            return db.execute('''UPDATE conversations SET private=1 WHERE private=0 AND id IN
                (SELECT t.conversation_id FROM turns t JOIN turn_sources s ON s.turn_id=t.id WHERE s.doc_id=?)''', (doc_id,)).rowcount

    def append(self, key, question, answer, target, model, seconds, sources=(), agent_id='general', agent_name='General Assistant', personal_items=(), learn_personal=False, cloud_context='none', reviewed_memory=False):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT private FROM conversations WHERE id=?', (key,)).fetchone()
            if row is None:
                raise ValueError('Unknown conversation.')
            if row['private'] and target != 'local':
                raise ValueError('Private conversations cannot store cloud turns.')
            if target == 'cloud' and any(s['visibility'] not in {'public','personal'} for s in sources):
                raise ValueError('Restricted source cannot be recorded in a cloud turn.')
            if reviewed_memory and (target != 'cloud' or cloud_context != 'none' or not personal_items or learn_personal or sources):
                raise ValueError('Invalid reviewed memory turn.')
            if cloud_context not in {'none', 'public_calculation', 'hybrid_fallback', 'hybrid_sol', 'bezz_public_cloud'}:
                raise ValueError('Unknown cloud context provenance.')
            if cloud_context != 'none' and (row['private'] or sources or personal_items or learn_personal
                    or (cloud_context == 'public_calculation' and (target != 'local' or model != 'python/execution-engine'))
                    or (cloud_context == 'hybrid_fallback' and (target != 'local' or not model.startswith('unsloth-studio/')))
                    or (cloud_context in {'hybrid_sol', 'bezz_public_cloud'} and (target != 'cloud' or not model.startswith('openai/')))):
                raise ValueError('Turn is not eligible for shared cloud context.')
            turn = db.execute('INSERT INTO turns (conversation_id,question,answer,target,model,seconds,created,agent_id,agent_name,cloud_context) VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (key, question, answer, target, model, seconds, now(), agent_id, agent_name, cloud_context)).lastrowid
            db.executemany('INSERT INTO turn_sources VALUES (?,?,?,?,?,?,?)',
                ((turn,s['label'],s['doc_id'],s['title'],s['chunk_no'],s.get('location','Text'),s['visibility']) for s in sources))

            record(db, turn, personal_items, target, reviewed=reviewed_memory)
            return learn(db, question, turn, bool(row['private'])) if learn_personal else 0
