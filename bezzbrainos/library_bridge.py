"""Typed local library operations for the desktop bridge; no arbitrary commands."""
from dataclasses import asdict
from bezzbrainos.tools.skills import local_skill
import hashlib
import json
from bezzbrainos.storage.memory_discovery import contains_declaration, discover, safe_statement
from bezzbrainos.storage.personal_memory import normalized
from bezzbrainos.storage.memory_quality import audit, format_report


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def row_snapshot(row):
    return {**row, 'snapshot': digest(row)}


def discovery(core, key, question):
    if not contains_declaration(question):
        return None
    if core.memory.get(key)['private']:
        return {'candidates': [], 'message': 'Private session: discovery disabled. No cloud call.'}
    return {'candidates': [asdict(c) for c in discover(question, core.personal.catalog())],
            'message': 'Local memory review only. No cloud call. Ask a separate question if needed.'}


def dispatch_library(core, req, require, text):
    op = req['op']
    if op == 'planner_items':
        require(req, ('op',))
        return {'items': core.planner.items()}
    if op in ('planner_preview', 'planner_apply'):
        if op == 'planner_preview':
            require(req, ('op', 'command'))
            return core.planner.run(text(req['command'], 400))
        require(req, ('op', 'command', 'snapshot', 'confirmed'))
        confirmed(req)
        return core.planner.run(text(req['command'], 400), snapshot=text(req['snapshot'], 64), confirmed=True)
    if op == 'local_skill':
        require(req, ('op', 'skill', 'question', 'document_id', 'category'))
        return {'report': local_skill(core.knowledge, text(req['skill'], 24), text(req['question'], 1600),
                                     optional(req['document_id'], 64, text), optional(req['category'], 80, text))}
    if op == 'memory_catalog':
        require(req, ('op',))
        core.personal.reconcile()
        return {'rows': [row_snapshot(r) for r in core.personal.catalog()]}
    if op == 'memory_audit':
        require(req, ('op','domain','days'))
        report=audit(core.personal.catalog(),domain=optional(req['domain'],32,text),days=req['days'])
        return {'report':format_report(report)}
    if op == 'memory_reaffirm':
        require(req, ('op','id','snapshot','confirmed'))
        confirmed(req)
        key=text(req['id'],64)
        row=core.personal.describe(key)
        if digest(row)!=req['snapshot']:
            raise ValueError('Record changed. Refresh the catalog and review again.')
        return row_snapshot(core.personal.reaffirm(key,row,confirmed=True))
    if op == 'document_catalog':
        require(req, ('op',))
        return {'rows': [row_snapshot(r) for r in core.knowledge.list()][:2000]}
    if op == 'document_search':
        require(req, ('op','query','document_id','category'))
        return {'rows': core.knowledge.search(text(req['query'],1600),
                optional(req['document_id'],64,text), optional(req['category'],160,text))}
    if op in ('memory_prepare','knowledge_prepare','memory_send','knowledge_send'):
        fields = ('op','session','question','domain') if op.startswith('memory') else ('op','session','question','document_id','category')
        skill = None
        if op.startswith('knowledge') and 'skill' in req:
            fields += ('skill',)
            skill = text(req['skill'], 24)
        sending = op.endswith('_send')
        require(req, fields + (('snapshot','confirmed') if sending else ()))
        key = text(req['session'],64)
        question = text(req['question'],1600)
        # Never construct a review from client-provided evidence.
        is_memory = op.startswith('memory')
        if is_memory:
            review = core.prepare_memory(key,question,optional(req['domain'],32,text))
        else:
            review = core.prepare_knowledge(key, question, optional(req['document_id'],64,text), optional(req['category'],160,text), skill=skill)
        snapshot = digest(asdict(review))
        if not sending:
            return {'payload':review.payload,'snapshot':snapshot}
        if req['confirmed'] is not True or req['snapshot'] != snapshot:
            raise ValueError('Review changed or not confirmed. Prepare a new review. Nothing sent.')
        return asdict(core.ask_memory(key,review,confirmed=True) if is_memory else core.ask_knowledge(key,review,confirmed=True))
    if op in ('memory_add','discovery_save'):
        require(req, ('op','domain','category','content','confirmed')+(('session',) if op=='discovery_save' else ()))
        confirmed(req)
        core.personal.reconcile()
        content = text(req['content'],400)
        if op=='discovery_save' and (core.memory.get(text(req['session'],64))['private'] or not safe_statement(content)):
            raise ValueError('Discovery statement is not eligible. Use intentional local memory management if appropriate.')
        if any(normalized(r['content']) == normalized(content) for r in core.personal.catalog()):
            raise ValueError('Equivalent memory already exists. Edit it explicitly.')
        return core.personal.add(text(req['category'],32),content,'restricted',domain=text(req['domain'],32))
    if op == 'document_import':
        require(req, ('op','path','confirmed'))
        confirmed(req)
        return {'id':core.import_document(text(req['path'],4096))}
    if op in ('memory_edit','memory_delete','document_meta','document_refresh','document_delete'):
        extra = {'memory_edit':('domain','category','content'),'document_meta':('category','visibility'),'document_refresh':('path',)}.get(op,())
        require(req, ('op','id','snapshot','confirmed')+extra)
        confirmed(req)
        key = text(req['id'],64)
        if op.startswith('memory'):
            core.personal.reconcile()
            row = core.personal.describe(key)
        else:
            row = next((r for r in core.knowledge.list() if r['id']==key),None)
        if row is None or digest(row)!=req['snapshot']:
            raise ValueError('Record changed. Refresh the catalog and review again.')
        if op=='memory_edit':
            core.personal.edit(key,text(req['category'],32),text(req['content'],400),'restricted',domain=text(req['domain'],32))
        elif op=='memory_delete':
            core.personal.delete(key)
        elif op=='document_meta':
            core.document_metadata(key,text(req['category'],160),text(req['visibility'],32))
        elif op=='document_refresh':
            core.import_document(text(req['path'],4096),replace_id=key)
        else:
            core.delete_document(key)
        return {'id':key}
    raise ValueError('Unknown library operation.')


def optional(value, limit, text):
    return None if value is None else text(value,limit)


def confirmed(req):
    if req['confirmed'] is not True:
        raise ValueError('Explicit local confirmation required.')


OPERATIONS = frozenset('planner_items planner_preview planner_apply local_skill memory_audit memory_reaffirm memory_catalog document_catalog document_search memory_prepare knowledge_prepare memory_send knowledge_send memory_add discovery_save document_import memory_edit memory_delete document_meta document_refresh document_delete'.split())
CLOUD_OPERATIONS = frozenset(('ask','memory_send','knowledge_send'))
