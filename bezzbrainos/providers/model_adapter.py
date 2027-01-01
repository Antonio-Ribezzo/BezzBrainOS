"""One verified OpenCode invocation per call. No automatic retries or native tools."""
from dataclasses import dataclass
from pathlib import Path
import subprocess, hashlib
from bezzbrainos.providers.executor import find_executable
from bezzbrainos.providers.luna_transport import check_agent, parse_events, verify_export
from bezzbrainos.storage.usage_metrics import observe_usage
from bezzbrainos.providers.streaming import run_live, preview_answer

from bezzbrainos.runtime.model_registry import MODELS, REGISTRY

@dataclass(frozen=True)
class Response:
    text: str
    usage: dict | None

class ModelFailure(RuntimeError):
    def __init__(self, usage=None):
        super().__init__('OpenCode request or verification failed. No automatic retry; provider usage may have occurred.')
        self.usage = usage

class OpenCodeAdapter:
    def __init__(self, workspace: Path, executable=None, on_preview=None, on_stream_debug=None, adaptive_effort=False, cancel_event=None):
        self.workspace = workspace
        self.executable = executable
        self.on_preview = on_preview
        self.on_stream_debug = on_stream_debug
        self.adaptive_effort = adaptive_effort
        self.cancel_event = cancel_event

    def check_cancelled(self):
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise KeyboardInterrupt

    def choose_effort(self, model, effort):
        allowed=next((m.efforts for m in REGISTRY.values() if m.id==model),())
        return effort if self.adaptive_effort and effort in allowed else "default"

    def check(self):
        check_agent(self.workspace)
        expected={'opencode.json':'c1ae547ae4f15d0ee1cfda1a004feb141212442c00149b3db253c661cc83a92b', '.opencode/agents/direct-answer.md':'3b7f1c4ec8cfed335cf60174cbcc92e7f7c11d42dcb19d08fb2a1bafd513c206'}
        for name,digest in expected.items():
            file=self.workspace/name
            # Normalize CRLF for Windows extraction/editors; no other changes accepted.
            if not file.is_file() or hashlib.sha256(file.read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=digest:
                raise ValueError('Dedicated cloud workspace differs from shipped deny-all configuration.')
        return find_executable(self.executable)

    def __call__(self, model, prompt, *, effort="default"):
        if model not in MODELS.values() or '\n' in prompt or '\r' in prompt or not prompt.startswith('BezzBrainOS '):
            raise ValueError('Invalid provider request.')
        if effort != 'default' and self.choose_effort(model,effort)!=effort:
            raise ValueError('Unapproved reasoning variant.')
        self.check_cancelled()
        exe = self.check()
        selector=model if effort=='default' else model+'#'+effort
        args=[str(exe),'run','--model',selector,'--agent','direct-answer','--format','json',prompt]
        if len(subprocess.list2cmdline(args).encode('utf-16-le'))//2 > 28000:
            raise ValueError('Prompt exceeds Windows argument limit.')
        usage=None
        try:
            if self.on_preview is None:
                result=subprocess.run(args,cwd=self.workspace,shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,encoding='utf-8-sig',errors='strict',timeout=120)
            else:
                def notify(raw):
                    body=preview_answer(raw)
                    if body is not None:
                        self.on_preview(model, body)
                result=run_live(args,self.workspace,notify,**({"cancel_event":self.cancel_event} if self.cancel_event is not None else {}))
            self.check_cancelled()
            usage=observe_usage(result.stdout)
            if result.returncode or len(result.stdout)>2_000_000:
                raise ModelFailure(usage)
            raw,metrics=parse_events(result.stdout)
            if self.on_stream_debug is not None and self.on_preview is not None:
                diagnostic = dict(getattr(result, 'stream_diagnostics', {}))
                diagnostic['final_marked_answer'] = preview_answer(raw) is not None
                diagnostic['final_control_frame'] = raw.lstrip().startswith(('BEZZ_ROUTE_V1','BEZZ_ROUTE_V2','PAIOS_TOOL_V1'))
                self.on_stream_debug(diagnostic)
            result=subprocess.run([str(exe),'session','export',metrics['session_id']],cwd=self.workspace,shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,encoding='utf-8-sig',errors='strict',timeout=15,check=True)
            if len(result.stdout)>2_000_000:
                raise ModelFailure(usage)
            verify_export(result.stdout,prompt,metrics['session_id'],raw,expected_model=model,expected_variant=effort if effort!='default' else None)
            self.check_cancelled()
            return Response(raw,usage)
        except KeyboardInterrupt:
            raise
        except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,subprocess.SubprocessError) as exc:
            raise ModelFailure(usage) from exc
