"""BezzBrainOS terminal; optional presentation, unchanged shared core."""
import argparse, json, os, sys, time, sqlite3
import threading
import shutil, tempfile
from pathlib import Path
from bezzbrainos.runtime.core import Core, Blocked, PYTHON
from bezzbrainos.storage.memory_retrieval import query_scope, rank
from bezzbrainos.storage.memory_quality import audit, format_report, parse_scope
from bezzbrainos.storage.knowledge_review import query_scope as knowledge_scope
from bezzbrainos.storage.document_import import local_path
from bezzbrainos.storage.knowledge import metadata
from bezzbrainos.tools.skills import local_skill, INSTRUCTIONS
from bezzbrainos.storage.memory_discovery import contains_declaration, discover, safe_statement
from bezzbrainos.storage.personal_memory import CATEGORIES, check_domain, normalized
from bezzbrainos.storage.migration import copy_legacy, exclusive_runtime
from bezzbrainos.providers.model_adapter import OpenCodeAdapter, MODELS, ModelFailure
from bezzbrainos.runtime.model_registry import REGISTRY
from bezzbrainos.ui.terminal_ui import clean, make_rich, TerminalInput, RichPreview

ROOT=Path(__file__).resolve().parents[1]
LEGACY=ROOT.parent/'PersonalAIOS'/'router-v02'/'data'

def prepare_cloud_workspace(template, destination):
    # Keep OpenCode away from the newly initialized Git repository. Copy only
    # the two pinned configuration files, never data, repo instructions or logs.
    destination=destination.resolve()
    if any((p/'.git').exists() for p in (destination,*destination.parents)):
        raise ValueError('Cloud runtime must be outside any Git working tree.')
    for name in ('opencode.json','.opencode/agents/direct-answer.md'):
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(template/name,target)
    return destination

def out(text=''):
    print(clean(text),flush=True)

def heading(text):
    out('\n'+'─'*50+'\n'+text+'\n'+'─'*50)

def confirm(message):
    out(message)
    return input('Type YES to authorize: ').strip().casefold()=='yes'

HELP='''Commands (local unless explicitly noted):
 /new [title]              New conversation
 /sessions                 List saved sessions
 /resume ID                Resume session and show recent turns
 /history                  Show the last eight saved turns
 /cloud [luna|terra|sol|astra]  Authorize cloud + automatic max tier (default sol)
 /local                    Revoke cloud authorization for this session
 /global-local /global-cloud  Disable/enable global cloud availability
 /private                  Permanently lock this session to local operations
 /public                   Start a new public context window in THIS session; previous turns remain on disk
 /share TEXT               Review and authorize this text only (Luna; not reused automatically)
 /memory [DOMAIN[/CATEGORY]]   List saved local memories; use all/CATEGORY across domains
 /memory-find [--domain DOMAIN] QUERY  Rank relevant local memories
 /memory-ask [--domain DOMAIN] QUERY   Review and authorize selected memory for Luna
 /memory-search TEXT       Search saved local memories
 /memory-audit [DOMAIN|all] [DAYS]   Review potential duplicates, conflicts and stale records
 /memory-reaffirm ID       Confirm a memory is still current (local only)
 /memory-show ID           Inspect metadata and provenance
 /remember [DOMAIN/]CATEGORY TEXT   Save a restricted local memory
 /memory-edit ID [DOMAIN/]CATEGORY TEXT   Review and edit a memory locally
 /forget ID                Confirm removal from active memory (not chat history)
 Domains: general, life, study, work, business
 Categories: identity, goals, projects, preferences, ideas
 /documents [CATEGORY]     List local indexed documents (optional exact category)
 /document-import PATH     Import local TXT, Markdown, DOCX or PDF (optional pypdf)
 /document-show ID         Inspect indexed document metadata
 /document-meta ID VISIBILITY CATEGORY   Confirm category and visibility change
 /document-refresh ID PATH  Confirm replacement of indexed text (restricted)
 /document-delete ID       Confirm removal of indexed document
 /search [--document ID | --category CATEGORY] QUERY   Search local indexed excerpts
 /planner [COMMAND]        Local agenda, goals, tasks and recurring plans. Use /planner help
 /drill [SCOPE] TOPIC      Local fill-in exercise with an answer key
 /sources [SCOPE] TOPIC    Local evidence from distinct documents
 /economics FIXED PRICE VARIABLE [UNITS]  Local break-even scenario
 /skill MODE [SCOPE] TOPIC Review once for Luna. Modes: quiz cards lesson brief compare venture interview
                           SCOPE is --document ID or --category CATEGORY
 /knowledge-ask [--document ID | --category CATEGORY] QUERY   Review eligible excerpts for one Luna call
 /usage                    Local execution ledger and estimated daily budget
 /budget CALLS TOKENS      Set daily limits (not official Plus quota)
 /models                   Show model registry and relative weights (no cloud)
 /weighted-budget UNITS    Set optional weighted daily threshold (0 disables)
 /quota [off|balanced|saver] Show or change local adaptive profile
 /quota-windows 5H 7D      Set rolling weighted limits (0 disables each)
 /help                     Show commands
 /exit                     Exit; session and policy persist
Normal prompts: local review of recognized personal declarations; Python fast path; otherwise authorized Luna routing.
'''

def status(core, adapter, key, presentation=None):
    s=core.memory.get(key);p=core.session_policy(key);b=core.budget()
    from bezzbrainos import __version__
    title = f'BezzBrainOS v{__version__} | Terminal & IDE'
    if presentation: presentation.banner(title)
    else: heading(title)
    out(f'Session: {s["title"]} [{key}] | '+('PRIVATE' if s['private'] else 'Cloud opt-in '+('ON' if p['cloud'] else 'OFF')))
    out(f'Max model tier: {p["tier"]} | Daily budget: {b["calls_started"]}/{b["daily_calls"]} attempts, {b["budget_tokens"]}/{b["daily_tokens"]} estimated tokens')
    out('Python ready | SQLite ready | Local LLM not required | No HTTP server')
    out(f'Weighted proxy: {b["weighted_units"]}/{b["weighted_limit"] or "off"} units | Reasoning variants: '+('experimental' if getattr(adapter,'adaptive_effort',False) else 'provider default'))
    a=b['adaptive'];out(f'Adaptive quota: {a["profile"]} | local pressure: {a["pressure_basis_points"]/100:.1f}% | rolling 5h: {a["windows"]["5h"]["units"]}/{a["windows"]["5h"]["limit"] or "off"} | 7d: {a["windows"]["7d"]["units"]}/{a["windows"]["7d"]["limit"] or "off"} (not Plus quota)')
    try:
        exe=adapter.check();out('OpenCode configuration: OK (no inference or authentication/billing verification)')
    except (OSError,ValueError,RuntimeError):out('OpenCode unavailable or configuration invalid. Local operations remain available.')

def history(core,key):
    rows=core.memory.history(key)
    if not rows:out('No completed turns.');return
    for t in rows[-8:]:
        out(f'\nYou > {t["question"]}\n[{t["model"]} | {t["seconds"]:.2f}s]\n{t["answer"]}')

class TerminalPreview:
    """Append-only provisional output; replace with a verified answer on mismatch."""
    def __init__(self):
        self.lock=threading.Lock()
        self.reset()
    def reset(self):
        with self.lock:
            self.model=None;self.text='';self.invalid=False
    def update(self,model,text):
        with self.lock:
            if self.invalid:return
            if self.model is not None and (model!=self.model or not text.startswith(self.text)):
                self.invalid=True;return
            if self.model is None:
                self.model=model
                out('\n'+model+' | live preview (unverified)')
            delta=text[len(self.text):]
            print(clean(delta),end='',flush=True)
            self.text=text
    def finish(self,result):
        with self.lock:
            shown=bool(self.text)
            if shown:
                if not self.invalid and self.model==result.model and result.text.startswith(self.text):
                    print(clean(result.text[len(self.text):]),end='',flush=True)
                else:
                    out('\n[Verified answer follows; preview was incomplete or changed.]')
                    out(result.text)
                out()
            self.model=None;self.text='';self.invalid=False
            return shown
    def abort(self):
        with self.lock:
            if self.model is not None:
                out('\n[Preview not verified or saved as a completed turn.]')
            self.model=None;self.text='';self.invalid=False


def render(result,preview=None):
    shown=preview.finish(result) if preview is not None else False
    label=result.model + f' | {result.seconds:.2f}s | {len(result.calls)} cloud call(s)'
    lines=[label]
    if len(result.calls)>1:lines.append('Route: '+' -> '.join(result.calls))
    if result.calls:lines.append('Decision: '+result.route_reason+' | requested variant(s): '+', '.join(result.efforts))
    if result.calls and result.quota_profile:lines.append('Quota profile: '+result.quota_profile+' | offered escalations: '+(', '.join(result.quota_tiers) or 'none')+(' | quota-limited' if result.quota_limited else ''))
    if result.isolated_turns:lines.append(f'Privacy: {result.isolated_turns} earlier turns excluded; only the current public segment is eligible.')
    if result.calls:lines.append(f'Context: {result.context_mode} | {result.included_turns} included | {result.omitted_turns} omitted | {result.clipped_turns} excerpted | prompt chars: '+', '.join(map(str,result.prompt_chars)))
    if result.clipped_turns:lines.append('Context warning: newest answer excerpted; full transcript remains local.')
    if isinstance(preview,RichPreview):preview.metadata(lines)
    else:
        heading(label)
        for line in lines[1:]:out(line)
    if not shown:out(result.text)


def ask_and_render(core,key,question,preview=None,**kwargs):
    if isinstance(preview,RichPreview):preview.begin()
    render(core.ask(key,question,**kwargs),preview)


def memory_scope(value):
    domain, sep, category = value.partition('/')
    return (domain, category) if sep else (None, domain)


def show_memories(items):
    out(f'Local memories: {len(items)}')
    for f in items:
        out(f'{f["id"]} | {f["domain"]}/{f["category"]} | {f["visibility"]} | {f["content"]}')


def review_discovery(core,key,message):
    """Intercept recognized declarations before ordinary terminal dispatch.

    Confirmed entries are manual restricted facts, not implicitly learned chat
    turns. Private conversations are never mined by this flow.
    """
    if not contains_declaration(message):
        return False
    if core.memory.get(key)['private']:
        out('Private session: automatic memory discovery is disabled. No cloud call.')
        return True
    catalog=core.personal.catalog()
    proposals=discover(message,catalog)
    if not proposals:
        out('No new eligible memory candidate. Existing entries are unchanged. No cloud call. Use /remember for intentional local storage or restate a separate public task.')
        return True
    for candidate in proposals:
        domain,category,text=candidate.domain,candidate.category,candidate.content
        out(f'New local memory candidate: {domain}/{category} | {text}')
        action=input('Save / Edit / Ignore: ').strip().casefold()
        if action=='edit':
            replacement=input('Replacement DOMAIN/CATEGORY TEXT (empty cancels): ').strip()
            scope,_,text=replacement.partition(' ')
            if not replacement:
                out('Memory ignored.');continue
            domain,category=memory_scope(scope)
            check_domain(domain)
            if category not in CATEGORIES or not safe_statement(text):
                out('Replacement rejected. Use /remember for intentional local storage.');continue
            out(f'Revised local memory: {domain}/{category} | {text}')
            if not confirm('Save this revised statement locally as restricted memory?'):
                out('Memory ignored.');continue
        elif action not in ('save','yes'):
            out('Memory ignored.');continue
        if any(normalized(row['content'])==normalized(text) for row in core.personal.catalog()):
            out('Equivalent memory already exists; unchanged.');continue
        fact=core.personal.add(category,text,'restricted',domain=domain)
        out('Saved locally: '+fact['id'])
    out('Local memory review complete. No cloud call. Ask a separate question if needed.')
    return True


def command(core,key,line,preview=None):
    cmd,_,arg=line.partition(' ');arg=arg.strip();cmd=cmd.lower()
    if cmd=='/exit':return key,False
    if cmd=='/help':out(HELP)
    elif cmd=='/new':key=core.new(arg or 'New conversation');out(f'New session: {key}. Cloud off; use /cloud once to authorize.')
    elif cmd=='/sessions':
        for s in core.memory.list():out(f'{s["id"]} | {s["title"]} | '+('private' if s['private'] else 'normal'))
    elif cmd=='/resume':key=core.resume(arg);history(core,key)
    elif cmd=='/history':history(core,key)
    elif cmd=='/cloud':
        tier=arg or 'sol'
        if tier not in MODELS:raise ValueError('Choose luna, terra, sol or astra.')
        if confirm(f'Authorize non-confidential current requests and eligible public history to OpenAI through OpenCode. Max tier: {tier}; up to two model calls per prompt. Verify ChatGPT subscription sign-in, not API billing. This is not a quota exemption.'):
            core.consent(key,True,tier,confirmed=True);out('Cloud authorized for this session. Model is selected anew on each prompt.')
            if core.policy.get()['mode']=='local_only':out('Global legacy Local Only is still active; cloud remains blocked. /global-cloud enables it after confirmation.')
        else:out('Cloud authorization cancelled. Session policy unchanged.')
    elif cmd=='/global-cloud':
        if confirm('Enable global cloud availability. Each session still requires its own consent.'):
            p=core.policy.get();p['mode']='quota_saver';core.policy.save(p,confirmed=True)
    elif cmd=='/global-local':
        p=core.policy.get();p['mode']='local_only';core.policy.save(p);out('Global cloud disabled.')
    elif cmd=='/local':core.consent(key,False);out('Session cloud revoked.')
    elif cmd=='/private':
        if confirm('Permanently lock this session to local operations. Earlier transfers cannot be undone.'):
            core.memory.lock_private(key);core.personal.reconcile();core.consent(key,False);out('Private session locked.')
    elif cmd=='/public':
        if confirm('Start a new public context window in this session. Older turns remain on disk but will not be sent to a model.'):
            core.public_boundary(key,confirmed=True);out('Public context window reset; previous history preserved.')
    elif cmd=='/share':
        if not arg:raise ValueError('Provide only the text you want to send.')
        out('Text selected for one-time cloud sharing (no previous transcript or retrieved data):\n'+arg)
        if confirm('Send this exact user-supplied text to Luna? Do not include secrets or employer/client data. No automatic reuse in subsequent calls.'):
            ask_and_render(core,key,arg,preview,share_current=True,confirmed=True)
    elif cmd=='/memory':
        if '/' in arg:
            domain,category=memory_scope(arg)
            show_memories(core.personal.catalog(domain=None if domain=='all' else domain,category=category))
        else:
            show_memories(core.personal.catalog(domain=None if arg in ('','all') else arg))
    elif cmd=='/memory-find':
        question,domain=query_scope(arg)
        matches=rank(core.personal.catalog(),question,domain)
        out(f'Relevant local memories: {len(matches)}')
        for item in matches:
            out(f'{item["id"]} | {item["domain"]}/{item["category"]} | score={item["score"]} | {item["content"]}')
    elif cmd=='/memory-ask':
        question,domain=query_scope(arg)
        review=core.prepare_memory(key,question,domain)
        out(f'Reviewed memory candidates: {len(review.fact_ids)}; excluded from ranked candidates: {review.excluded}')
        out('Exact current request for one-time Luna sharing (no previous transcript):\n'+review.payload)
        if confirm('Send the reviewed statements and task to Luna once? The request and answer are retained locally and excluded from automatic cloud reuse. Share only information you are entitled to disclose.'):
            if isinstance(preview,RichPreview):preview.begin()
            render(core.ask_memory(key,review,confirmed=True),preview)
        else:out('Memory sharing cancelled. No cloud call.')
    elif cmd=='/memory-search':
        if not arg:raise ValueError('Provide a memory search term.')
        show_memories(core.personal.catalog(query=arg))
    elif cmd=='/memory-audit':
        domain,days=parse_scope(arg)
        out(format_report(audit(core.personal.catalog(),domain=domain,days=days)))
    elif cmd=='/memory-reaffirm':
        old=core.personal.describe(arg)
        out(f'{old["domain"]}/{old["category"]} | {old["content"]}')
        if confirm('Confirm this statement is still current? Only the local review date changes.'):
            row=core.personal.reaffirm(arg,old,confirmed=True);out('Reaffirmed locally: '+row['id']+' | '+row['reviewed_at'])
        else:out('Review cancelled. No data changed.')
    elif cmd=='/memory-show':
        out(json.dumps(core.personal.describe(arg),indent=2,ensure_ascii=False))
    elif cmd=='/remember':
        scope,_,text=arg.partition(' ');domain,cat=memory_scope(scope)
        f=core.personal.add(cat,text,'restricted',domain=domain);out('Saved locally: '+f['id'])
    elif cmd=='/memory-edit':
        fact_id,_,rest=arg.partition(' ');scope,_,text=rest.partition(' ')
        domain,cat=memory_scope(scope)
        old=core.personal.describe(fact_id)
        out('Current: '+old['content']);out('Replacement: '+text)
        if confirm('Update this memory locally? The revised entry is restricted; linked conversations may become local-only. Previous chat text is not rewritten.'):
            core.personal.edit(fact_id,cat,text,'restricted',domain=domain)
            core.personal.reconcile();out('Memory updated: '+fact_id)
    elif cmd=='/forget':
        old=core.personal.describe(arg);out('Remove: '+old['content'])
        if confirm('Remove this active memory? Linked conversations will be locked locally; their text, backups and provider records are not erased.'):
            core.personal.delete(arg);core.personal.reconcile();out('Removed from active memory: '+arg)
    elif cmd=='/documents':
        docs=core.knowledge.list(arg or None)
        out(f'Local documents: {len(docs)}')
        for d in docs:out(f'{d["id"]} | {d["category"]} | {d["visibility"]} | {d["title"]} | {d["chunks"]} passages')
    elif cmd=='/document-import':
        path=local_path(arg)
        if confirm('Import extracted text from this trusted local file? No cloud call. '+str(path)):
            doc_id=core.import_document(path);out('Imported locally: '+doc_id)
            doc=core.knowledge.get(doc_id)
            if doc['warnings']:out(doc['warnings'])
        else:out('Import cancelled.')
    elif cmd=='/document-show':
        doc=core.knowledge.get(arg);doc['characters']=len(doc.pop('content'))
        out(json.dumps(doc,ensure_ascii=True,indent=2))
    elif cmd=='/document-meta':
        doc_id,_,rest=arg.partition(' ');visibility,_,category=rest.strip().partition(' ')
        category,visibility=metadata(category,visibility)
        doc=core.knowledge.get(doc_id)
        out(f'Current: {doc["title"]} | {doc["category"]} | {doc["visibility"]}')
        out(f'New category: {category} | visibility: {visibility}')
        if confirm('Change local metadata? Public/personal permit reviewed excerpts only; restricted blocks document sharing. A more restrictive change locks linked conversations. Share only information you may disclose.'):
            core.document_metadata(doc_id,category,visibility);out('Document metadata updated: '+doc_id)
        else:out('Metadata change cancelled.')
    elif cmd=='/document-refresh':
        doc_id,_,path=arg.partition(' ');doc=core.knowledge.get(doc_id);path=local_path(path)
        if confirm(f'Replace indexed text of {doc["title"]} from {path}? The document becomes restricted; linked conversations are locked. Original files are unchanged.'):
            core.import_document(path,replace_id=doc_id);out('Document refreshed: '+doc_id)
            doc=core.knowledge.get(doc_id)
            if doc['warnings']:out(doc['warnings'])
        else:out('Refresh cancelled.')
    elif cmd=='/document-delete':
        doc=core.knowledge.get(arg)
        if confirm('Remove indexed document '+doc['title']+'? Linked conversations are locked; original files, old chat text, backups and provider records are not erased.'):
            core.delete_document(arg);out('Removed from active library: '+arg)
        else:out('Removal cancelled.')
    elif cmd=='/search':
        question,doc_id,category=knowledge_scope(arg)
        if doc_id:core.knowledge.get(doc_id)
        hits=core.knowledge.search(question,doc_id,category)
        out(f'Local excerpts: {len(hits)}')
        for hit in hits:out(f'\n{hit["doc_id"]} | {hit["title"]} — {hit["location"]} | passage {hit["chunk_no"]}\n{hit["content"]}')
    elif cmd == '/planner':
        action = arg or 'agenda'
        proposal = core.planner.run(action)
        out(proposal['report'])
        if 'snapshot' in proposal:
            if confirm('Apply these changes to your local planner?'):
                out(core.planner.run(action, snapshot=proposal['snapshot'], confirmed=True)['report'])
            else:
                out('Plan unchanged.')
    elif cmd in ('/drill', '/sources'):
        question, doc_id, category = knowledge_scope(arg)
        out(local_skill(core.knowledge, cmd[1:], question, doc_id, category))
    elif cmd == '/economics':
        out(local_skill(core.knowledge, 'economics', arg))
    elif cmd in ('/knowledge-ask', '/skill'):
        skill = None
        if cmd == '/skill':
            skill, _, arg = arg.partition(' ')
            if skill not in INSTRUCTIONS:
                raise ValueError('Choose a skill from ' + ', '.join(INSTRUCTIONS))
        question,doc_id,category=knowledge_scope(arg)
        review=core.prepare_knowledge(key,question,doc_id,category,skill=skill)
        out('Exact current request for one-time Luna sharing (no previous transcript):\n'+review.payload)
        if confirm('Send the reviewed excerpts and task to Luna once? The request and answer are retained locally and excluded from automatic cloud reuse. Share only information you may disclose.'):
            if isinstance(preview,RichPreview):preview.begin()
            render(core.ask_knowledge(key,review,confirmed=True),preview)
        else:out('Document sharing cancelled. No cloud call.')
    elif cmd=='/usage':out(core.ledger.answer());out(json.dumps(core.budget(),indent=2,ensure_ascii=False))
    elif cmd=='/models':
        for tier,m in REGISTRY.items():out(f'{tier} | {m.id} | weight {m.weight} | {m.purpose}')
        out('Weights are local Standard credit-rate proxies, not actual Plus usage.')
    elif cmd=='/quota':
        if arg:core.adaptive_quota.configure(profile=arg)
        out(json.dumps(core.budget()['adaptive'],indent=2,ensure_ascii=False))
    elif cmd=='/quota-windows':
        five,week=map(int,arg.split());core.adaptive_quota.configure(limit_5h=five,limit_7d=week)
        out(json.dumps(core.budget()['adaptive'],indent=2,ensure_ascii=False))
    elif cmd=='/weighted-budget':
        core.set_weighted_budget(int(arg));out('Weighted local threshold updated (0 disables).')
    elif cmd=='/budget':
        calls,tokens=map(int,arg.split());core.set_budget(calls,tokens);out('Local daily budget updated.')
    else:out('Unknown command. /help')
    return key,True

def main(argv=None):
    parser=argparse.ArgumentParser(description='BezzBrainOS terminal runtime')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--migrate',action='store_true',help='Copy legacy SQLite databases, no overwrite')
    modes.add_argument('--init',action='store_true',help='Explicitly create a new empty data store')
    modes.add_argument('--status',action='store_true',help='Local checks, no model invocation')
    parser.add_argument('--legacy-data',type=Path,default=LEGACY)
    parser.add_argument('--data',type=Path,default=ROOT/'data')
    parser.add_argument('--stream-debug',action='store_true',help='Show content-free live event counters')
    parser.add_argument('--adaptive-effort',action='store_true',help='Experimental per-call reasoning variants; requires catalog support, no retry')
    parser.add_argument('--plain',action='store_true',help='Use the original plain terminal without optional UI libraries')
    parser.add_argument('--no-stream',action='store_true',help='Disable optional live preview')
    parser.add_argument('--opencode-exe',help='Full path to native OpenCode binary (or auto-discovery)')
    args=parser.parse_args(argv);data=args.data.resolve()
    if data==args.legacy_data.resolve() or data==LEGACY.resolve():
        out('Refusing to use legacy data in place. Import into a separate directory.');return 2
    if not sys.stdin.isatty() and not (args.status or args.migrate or args.init):
        out('Interactive terminal required. No cloud requests from redirected input.');return 2
    try:
        with exclusive_runtime(data.parent), tempfile.TemporaryDirectory(prefix="bezz-cloud-") as runtime:
            if args.migrate:
                copied=copy_legacy(args.legacy_data,data);out('Imported: '+', '.join(copied));out('Legacy database files unchanged.');
                if 'knowledge.sqlite3' not in copied:out('Warning: no legacy knowledge.sqlite3 was found; the new library will start empty.')
                return 0
            if args.init:
                if data.exists():raise ValueError('Data directory already exists; initialization refused.')
                data.mkdir();out('New empty store created.')
            elif not (data/'conversations.sqlite3').is_file():
                out('No data store. Run --migrate to import existing PersonalAIOS databases, or --init for a new empty store.');return 2
            enhanced=make_rich(args.plain) if not (args.status or args.init) else None
            preview=enhanced or (TerminalPreview() if not args.no_stream and not (args.status or args.init) else None)
            editor=TerminalInput(args.plain)
            debug=(enhanced.diagnostic if enhanced else lambda d: out("\n[Streaming] "+json.dumps(d,sort_keys=True))) if args.stream_debug else None
            workspace=prepare_cloud_workspace(ROOT/'cloud-workspace',Path(runtime))
            adapter=OpenCodeAdapter(workspace,args.opencode_exe or os.environ.get('BEZZ_OPENCODE_EXE'),preview.update if preview and not args.no_stream else None, debug, adaptive_effort=args.adaptive_effort)
            core=Core(data,adapter);key=core.active();status(core,adapter,key,enhanced)
            if args.status or args.init:return 0
            out('Terminal: '+('Rich' if enhanced else 'plain output')+' | '+('interactive editor' if editor.enabled else 'standard input'))
            out('Type /help for commands. Type /cloud once per session to enable GPT.')
            while True:
                reading=True
                try:
                    if preview:preview.reset()
                    line=editor.read(key).strip()
                    reading=False
                    if not line:continue
                    if line.startswith('/'):
                        key,keep=command(core,key,line,preview)
                        if not keep:return 0
                        if line.split(' ',1)[0].lower() in {'/public','/private','/resume','/new'}:editor.clear()
                    elif not review_discovery(core,key,line):ask_and_render(core,key,line,preview)
                except EOFError:
                    if preview:preview.abort()
                    return 0
                except KeyboardInterrupt:
                    if preview:preview.abort()
                    out('\nInput cancelled; no request submitted.' if reading else '\nInterrupted locally. Provider cancellation is not confirmed; no automatic retry.')
                except (ValueError,RuntimeError,OSError,sqlite3.Error) as exc:
                    if preview:preview.abort()
                    out('Not completed: '+str(exc))
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:out('Startup error: '+str(exc));return 1
    except KeyboardInterrupt:return 130

def entrypoint():
    # Windows consoles can have a legacy code page; do not crash on Unicode replies.
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='replace')
    raise SystemExit(main())

if __name__ == "__main__":
    entrypoint()
