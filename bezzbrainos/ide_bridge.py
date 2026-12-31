"""Local, single-operation JSONL stdio bridge for trusted desktop IDE clients.

The caller keeps stdin open until result; CANCEL or EOF requests cooperative
cancellation. No listener, arbitrary commands, workspace access or new provider.
"""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

from bezzbrainos.cli import ROOT, LEGACY, prepare_cloud_workspace
from bezzbrainos.providers.model_adapter import OpenCodeAdapter, MODELS
from bezzbrainos.runtime.core import Core
from bezzbrainos.storage.migration import exclusive_runtime

from bezzbrainos.library_bridge import dispatch_library, discovery, OPERATIONS, CLOUD_OPERATIONS

MAX_REQUEST = 128 * 1024


def require(request, names):
    if set(request) != set(names):
        raise ValueError('Invalid request fields.')


def text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError('Invalid or oversized text.')
    return value


def session_info(core, key):
    row = core.memory.get(key)
    return dict(id=key, title=row['title'], private=bool(row['private']),
                **core.session_policy(key))


def dispatch(core, req):
    if not isinstance(req, dict):
        raise ValueError('Expected request object.')
    op = req.get('op')
    if op == 'sessions':
        require(req, ('op',))
        return {'active':core.active(), 'sessions':[session_info(core,s['id']) for s in core.memory.list()]}
    if op == 'new':
        require(req, ('op','title'))
        return session_info(core,core.new(text(req['title'],120)))
    if op == 'budget':
        require(req, ('op',))
        return core.budget()
    if op == 'quota_profile':
        require(req, ('op','profile','confirmed'))
        if req['confirmed'] is not True or not isinstance(req['profile'],str):
            raise ValueError('Explicit quota profile confirmation required.')
        core.adaptive_quota.configure(profile=req['profile'])
        return core.budget()
    if op in OPERATIONS:
        return dispatch_library(core,req,require,text)
    key=text(req.get('session'), 64)
    core.memory.get(key)
    if op == 'resume':
        require(req, ('op','session'))
        core.resume(key)
        return session_info(core,key)
    if op == 'history':
        require(req, ('op','session'))
        rows=core.memory.history(key)
        return {'session':session_info(core,key), 'total':len(rows),
                'turns':[{k:t[k] for k in ('question','answer','model','seconds')} for t in rows[-12:]]}
    if op == 'consent':
        require(req, ('op','session','enabled','tier','confirmed'))
        if type(req['enabled']) is not bool or req['confirmed'] is not True or req['tier'] not in MODELS:
            raise ValueError('Explicit policy confirmation required.')
        core.consent(key,req['enabled'],req['tier'],confirmed=True)
        return session_info(core,key)
    if op == 'public_boundary':
        require(req, ('op','session','confirmed'))
        core.public_boundary(key,confirmed=req['confirmed'] is True)
        return session_info(core,key)
    if op == 'ask':
        require(req, ('op','session','question','share_current','confirmed'))
        if type(req['share_current']) is not bool or type(req['confirmed']) is not bool:
            raise ValueError('Invalid sharing flags.')
        question=text(req['question'],12000)
        if not req['share_current']:
            candidate=discovery(core,key,question)
            if candidate is not None:
                return {'discovery':candidate}
        return asdict(core.ask(key,question,share_current=req['share_current'],confirmed=req['confirmed']))
    raise ValueError('Unknown bridge operation.')


def read_request():
    data=b''
    while b'\n' not in data:
        chunk=os.read(0,4096)
        if not chunk:raise ValueError('Missing request line.')
        data+=chunk
        if len(data)>MAX_REQUEST:raise ValueError('Request too large.')
    line, tail=data.split(b'\n',1)
    return json.loads(line.decode('utf-8')),tail


def monitor_cancel(cancel, tail):
    # Raw fd reads avoid a daemon thread holding a buffered stdin lock at shutdown.
    if tail:
        cancel.set();return
    try:
        os.read(0,1024)  # any further bytes, or EOF, mean stop
    finally:
        cancel.set()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=ROOT/'data')
    args=parser.parse_args(argv)
    lock=threading.Lock()
    cancel=threading.Event()
    def emit(kind, **fields):
        with lock:
            # ASCII escapes provide reliable UTF-8 transport on Windows as well.
            print(json.dumps({'type':kind,**fields},ensure_ascii=True),flush=True)
    last_preview = {}
    preview_counts = {}
    stream_reports = []
    def stream_debug(report):
        # Only bounded counters and known states; never provider text or IDs.
        if len(stream_reports) >= 2:
            return
        allowed = ("subscription_ms", "event_frames", "text_frames", "matched_frames",
                   "early_replayed", "early_dropped", "delta_updates", "marked_preview_updates")
        safe = {k: v for k in allowed if type(v := report.get(k)) is int and 0 <= v <= 1_000_000_000}
        for k in ("ready_event", "final_marked_answer", "final_control_frame"):
            if type(report.get(k)) is bool:
                safe[k] = report[k]
        state = report.get("observer_state")
        if state in ("starting", "receiving", "ended", "read_error", "spawn_failed"):
            safe["observer_state"] = state
        stream_reports.append(safe)
    def preview(model, body):
        now=time.monotonic()
        if not cancel.is_set() and now-last_preview.get(model,0)>=.05:
            last_preview[model]=now
            emit('preview',model=model,text=body)
            preview_counts[model] = preview_counts.get(model, 0) + 1
    try:
        req,tail=read_request()
        if isinstance(req,dict) and req.get('op') in CLOUD_OPERATIONS:
            threading.Thread(target=monitor_cancel,args=(cancel,tail),daemon=True).start()
        data=args.data.resolve()
        if data==LEGACY.resolve() or not (data/'conversations.sqlite3').is_file():
            raise ValueError('No initialized BezzBrainOS data store. Run the existing CLI --init or --migrate first.')
        with exclusive_runtime(data.parent), tempfile.TemporaryDirectory(prefix='bezz-ide-') as runtime:
            workspace=prepare_cloud_workspace(ROOT/'cloud-workspace',Path(runtime))
            adapter=OpenCodeAdapter(workspace,os.environ.get('BEZZ_OPENCODE_EXE'),
                                    on_preview=preview,on_stream_debug=stream_debug,cancel_event=cancel)
            core=Core(data,adapter)
            result=dispatch(core,req)
            if req.get('op') in CLOUD_OPERATIONS and 'discovery' not in result:
                result['stream'] = {'updates': sum(preview_counts.values()), 'runs': stream_reports}
            emit('result',data=result)
        return 0
    except KeyboardInterrupt:
        emit('error',message='Interrupted locally. Provider cancellation is not confirmed; no automatic retry.')
        return 1
    except Exception as exc:
        # Avoid dumping raw provider output or tracebacks to the IDE.
        from bezzbrainos.runtime.core import Blocked
        from bezzbrainos.providers.model_adapter import ModelFailure
        if isinstance(exc,(Blocked,ModelFailure)):
            message=str(exc)
        elif isinstance(exc,ValueError) and not isinstance(exc,json.JSONDecodeError):
            message=str(exc) if len(str(exc))<=300 else 'Invalid request.'
        else:
            message='Bridge operation failed. Check local setup and close other BezzBrainOS instances.'
        emit('error',message=message,**({'code':exc.code} if isinstance(exc,Blocked) and getattr(exc,'code',None)=='context_boundary_required' else {}))
        return 1

if __name__=='__main__':
    raise SystemExit(main())
