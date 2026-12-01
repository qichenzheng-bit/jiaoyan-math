"""Private Unix-socket adapter for the pinned upstream video runtime.
The original Qoder account, CLI and concurrency guard remain owned by jiaoyan-qoder.
"""
import http.client
import json
import math
import socket
import time
import os
import hmac
from threading import Event
from contextvars import ContextVar
from uuid import UUID, uuid4

SOCKET = "/run/jiaoyan-qoder/worker.sock"
MAX_RESPONSE = 2_000_000
VIDEO_MODEL_TIMEOUT_MAX = 1800
LEGACY_VIDEO_TIMEOUT_MAX = 900
PROMPT_LIMIT = 32000
_job_prompt = ContextVar('job_prompt', default=None)
_session_factory = None
_factory_ready=Event()
_initializing=False


def job_prompt_data():
    if _initializing and not _factory_ready.wait(30):
        raise RuntimeError('VIDEO_PROMPT_STORE_NOT_READY')
    if _session_factory is None:return {}
    from sqlalchemy import select
    from weiguang_backend.services.task_control import active_job
    from weiguang_backend.core.models import ClientSetting
    ident=active_job()
    if not ident:return {}
    with _session_factory() as db:
        row=db.scalar(select(ClientSetting).where(ClientSetting.key=='jiaoyan:video:prompt:'+ident,ClientSetting.account_id==''))
        if row is None:
            from weiguang_backend.core.models import Job
            job=db.get(Job,ident)
            if job is not None and job.kind=='render':
                # Auto-render job carries the generation rules under its own ID.
                return {}
            return {}
        value=json.loads(row.value)
        if not isinstance(value,dict):raise RuntimeError('VIDEO_PROMPT_SNAPSHOT_INVALID')
        return value

def job_source_context():
    context=job_prompt_data().get('source_context') or {}
    if not isinstance(context,dict) or len(json.dumps(context,ensure_ascii=False).encode())>12000:
        raise RuntimeError('VIDEO_SOURCE_CONTEXT_INVALID')
    return context

def job_supplement():
        value=job_prompt_data()
        if value.get('kind')=='edit':return ''
        text=value.get('text','') if isinstance(value,dict) else ''
        if not isinstance(text,str) or '\x00' in text or len(text.encode())>PROMPT_LIMIT:
            raise RuntimeError('VIDEO_PROMPT_SNAPSHOT_INVALID')
        return text


def append_supplement(prompt,text):
    if not text:return prompt
    return prompt+'\n\n【用户教学补充要求；仅覆盖适用作用域内的可调默认教学规范；可信数学内容、固定教学规范中的不可调约束、固定技术参数、渲染校验与安全限制不可覆盖】\n'+text+'\n【补充结束】'


def _job_record(db, ident):
    from sqlalchemy import select
    from weiguang_backend.core.models import ClientSetting
    row = db.scalar(select(ClientSetting).where(ClientSetting.key=='jiaoyan:video:prompt:'+ident, ClientSetting.account_id==''))
    return json.loads(row.value) if row is not None else {}


def job_rules():
    data=job_prompt_data()
    rules=dict(data.get('rules') or {})
    if data.get('kind')=='edit' and rules.get('inherited_supplement'):
        supplement='\n\n原课教学补充要求（当前明确指令优先）：\n'+rules['inherited_supplement']
        for key in ('system','repair_system','static_repair_system'):
            if key in rules:rules[key]+=supplement
    return rules


def capture_job_add(original, root=None):
    def wrapped(db,lesson,kind,*args,**kwargs):
        if kind not in ('generate','edit','render'):
            return original(db,lesson,kind,*args,**kwargs)
        from weiguang_backend.core.models import ClientSetting
        from weiguang_backend.pipeline import prompt_bundle
        from weiguang_backend.pipeline.source_assets import lesson_question_meta, prepare_lesson_source, knowledge_envelope
        snapshot=dict(_job_prompt.get() or {})
        snapshot['kind']=kind
        figures=snapshot.pop('figures',None)
        if kind=='generate':
            # Every explicit generation, including regeneration of a ready lesson,
            # reads the currently installed rules. Never inherit a prior job snapshot.
            meta=lesson_question_meta(lesson)
            if snapshot.get('source_context'):meta['source_context']=snapshot['source_context']
            source=prepare_lesson_source(lesson.problem,lesson.reference_solution,lesson.answer or '',meta=meta)
            user=source.prompt_payload(fps=60)+' '*4096
            snapshot['rules']=prompt_bundle.capture_rules(source.question_meta,source.problem,source.reference_solution,user)
        else:
            prior={}
            actual_type=None
            if root is not None:
                from weiguang_backend.api.storage import resolve_lesson_root
                from weiguang_backend.api.source_guard import active_scene_folder
                from animation_engine.code.scene_contract import SceneContract
                path=active_scene_folder(lesson,resolve_lesson_root(root,lesson.id))/'scene_contract.json'
                if path.is_file():
                    contract=SceneContract.read(path)
                    ident=contract.meta.get('prompt_job_id')
                    actual_type=contract.meta.get('knowledge_teaching_type')
                    if ident:prior=_job_record(db,ident)
            if prior.get('rules'):
                scoped=prompt_bundle.resolve_pinned_scope(prior['rules'],actual_type)
                inherited=prior.get('text','') or prior['rules'].get('inherited_supplement','')
                resolved=prior.get('resolved_supplements') or {}
                if actual_type in resolved:inherited=resolved[actual_type]
                if resolved:snapshot['resolved_supplements']=resolved
                snapshot['rules']={**scoped,'inherited_supplement':inherited}
                snapshot['text']=inherited
                if prior.get('source_context'):snapshot['source_context']=prior['source_context']
            else:
                if knowledge_envelope(lesson.reference_solution) is not None:
                    raise RuntimeError("KNOWLEDGE_PROMPT_SNAPSHOT_MISSING")
                shared=prompt_bundle.shared_specs()
                snapshot['rules']={'editor_system':prompt_bundle.entry('manim_editor.md')+prompt_bundle.SEP+shared,
                    'repair_system':prompt_bundle.entry('manim_repair.md')+prompt_bundle.SEP+shared,
                    'system':prompt_bundle.entry('manim_teacher.md')+prompt_bundle.SEP+shared, 'examples':[]}
        commit=kwargs.pop('commit',True)
        job=original(db,lesson,kind,*args,commit=False,**kwargs)
        if kind=='generate' and figures:
            from weiguang_backend.api.storage import resolve_lesson_root
            from weiguang_backend.pipeline.video_figures_bridge import decode,store
            refs=store(resolve_lesson_root(root,lesson.id),decode(figures))
            lesson.image_refs=json.dumps(refs,ensure_ascii=False)
            snapshot['figure_sha256']=[ref['sha256'] for ref in refs]
        db.add(ClientSetting(key='jiaoyan:video:prompt:'+job.id,account_id='',value=json.dumps(snapshot,ensure_ascii=False)))
        if commit:
            db.commit();db.refresh(job)
        return job
    return wrapped



class LocalConnection(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCKET)


def request(method, path, data=None):
    conn = LocalConnection("localhost", timeout=8)
    try:
        body = None if data is None else json.dumps(data, ensure_ascii=False).encode()
        conn.request(method, path, body, {"Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read(MAX_RESPONSE+1)
        if len(raw) > MAX_RESPONSE:
            raise RuntimeError("QODER_VIDEO_RESPONSE_TOO_LARGE")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise RuntimeError("QODER_VIDEO_INVALID_RESPONSE")
        return response.status, payload
    finally:
        conn.close()


def target(kind):
    if kind != "qoder_cli":
        return {"installed": False, "path": ""}
    try:
        code, data = request("GET", "/status")
        available = code == 200 and data.get("available") and data.get("video_inference")
    except (OSError, ValueError, http.client.HTTPException, RuntimeError):
        available = False
    return {"installed": bool(available), "path": "jiaoyan-qoder-socket" if available else ""}


def effective_video_timeout(requested):
    # Old workers still reject a timeout above 900s.
    duration = max(1, min(VIDEO_MODEL_TIMEOUT_MAX, math.ceil(requested or VIDEO_MODEL_TIMEOUT_MAX)))
    if duration <= LEGACY_VIDEO_TIMEOUT_MAX:
        return duration
    code, status = request("GET", "/status")
    cap = status.get("video_timeout_max_seconds")
    if code == 200 and type(cap) is int and LEGACY_VIDEO_TIMEOUT_MAX <= cap <= VIDEO_MODEL_TIMEOUT_MAX:
        return min(duration, cap)
    return LEGACY_VIDEO_TIMEOUT_MAX


def cancelled(chat_id):
    from weiguang_backend.ai.cli_probe import is_chat_cancelled
    from weiguang_backend.services.task_control import active_job, is_cancel_requested
    job = active_job()
    return bool(is_cancel_requested(job) if job else (chat_id and is_chat_cancelled(chat_id)))


def chat_cli_stream(kind, exe, model, effort="default", speed="default", prompt="",
                    images=None, chat_id="", timeout=900, resume="", max_reply=0,
                    system_prompt_file="", **kwargs):
    started = time.monotonic()
    ident = str(uuid4())
    requested = False
    terminal = False
    def done(status, **extra):
        return {"type":"done","status":status,"latency_ms":int((time.monotonic()-started)*1000),**extra}
    try:
        if kind != "qoder_cli" or speed != "default" or resume:
            raise RuntimeError("QODER_VIDEO_UNSUPPORTED_OPTIONS")
        attachment=None
        if images:
            from weiguang_backend.pipeline.video_figures_bridge import cli_attachment
            attachment=cli_attachment(images)
            prompt+="\n\n参考图附件中的 Figure N 对应题源中的参考附图N；单张图为参考附图1。不得编造图中未提供的条件。"
        prompt=append_supplement(prompt,job_supplement())
        if not prompt or "\x00" in prompt or len(prompt.encode("utf-8")) > 120000:
            raise RuntimeError("QODER_VIDEO_PROMPT_TOO_LONG_OR_EMPTY")
        from weiguang_backend.services.task_control import active_job
        business_job=active_job()
        credit_kind={"generate":"video_generate","edit":"video_edit"}.get(job_prompt_data().get("kind"),"video_other")
        # Worker 27 accepts canonical UUID groups; engine uses UUID.hex.
        # Preserve one business group per engine job, not one per model call.
        group=str(UUID(str(business_job))) if business_job else ident
        duration = effective_video_timeout(timeout)
        deadline = started + duration
        while True:
            if cancelled(chat_id):
                yield done("cancelled", error="JOB_CANCELLED_BEFORE_CLI_START")
                return
            remaining = int(deadline-time.monotonic())
            if remaining < 1:
                raise RuntimeError("QODER_VIDEO_QUEUE_TIMEOUT")
            requested = True
            code, data = request("POST","/video/start",{
                "id":ident,"model":model,"prompt":prompt,"system":system_prompt_file,
                "effort":effort,"timeout":remaining,"credit_group":group,"credit_kind":credit_kind,**({"attachment":attachment} if attachment else {})})
            if code != 409 or "已有模型任务" not in str(data.get("detail","")):
                break
            time.sleep(1)
        if code != 200:
            raise RuntimeError("QODER_VIDEO_REQUEST_REJECTED_"+str(code))
        prior = ""
        while True:
            if cancelled(chat_id):
                yield done("cancelled", error="JOB_CANCELLED")
                return
            state = data.get("state")
            answer = data.get("answer")
            if not isinstance(answer, str):
                raise RuntimeError("QODER_VIDEO_INVALID_RESPONSE")
            if state == "done":
                terminal = True
                if not answer.strip():
                    raise RuntimeError("CLI_RESPONSE_EMPTY")
                yield done("ok",text=answer)
                return
            if state in ("failed","stopped"):
                terminal = True
                reason = data.get("failure_reason")
                code = {"timeout":"QODER_VIDEO_TIMEOUT","output_limit":"QODER_VIDEO_OUTPUT_LIMIT",
                        "model_error":"QODER_VIDEO_MODEL_ERROR","process_exit":"QODER_VIDEO_PROCESS_EXIT",
                        "transport":"QODER_VIDEO_TRANSPORT_ERROR","empty_response":"QODER_VIDEO_EMPTY_RESPONSE",
                        "worker_restart":"QODER_VIDEO_WORKER_RESTART"}.get(reason) if isinstance(reason,str) else None
                raise RuntimeError(code or ("QODER_VIDEO_WORKER_"+state.upper()))
            if time.monotonic() >= deadline:
                raise RuntimeError("QODER_VIDEO_TIMEOUT")
            if state != "running":
                raise RuntimeError("QODER_VIDEO_UNKNOWN_STATE")
            if answer.startswith(prior) and len(answer)>len(prior):
                yield {"type":"text","text":answer[len(prior):]}
            prior = answer
            time.sleep(0.8)
            code,data=request("GET","/chat/"+ident)
            if code != 200:
                raise RuntimeError("QODER_VIDEO_STATUS_UNAVAILABLE")
    except (OSError, ValueError, http.client.HTTPException, RuntimeError) as exc:
        error=str(exc) if isinstance(exc,RuntimeError) else "QODER_VIDEO_TRANSPORT_ERROR"
        yield done("failed",error=error)
    finally:
        if requested and not terminal:
            # A queued or ambiguously accepted job may already reserve an ID.
            try:
                request("POST","/chat/"+ident+"/cancel",{})
            except (OSError, ValueError, http.client.HTTPException, RuntimeError):
                pass


def chat_cli(*args, **kwargs):
    for event in chat_cli_stream(*args, **kwargs):
        if event.get("type")=="done":
            return event
    return {"status":"failed","error":"QODER_VIDEO_NO_RESULT"}


def _source_context_ready():
    try:
        from weiguang_backend.pipeline import source_assets
        return getattr(source_assets,'SOURCE_CONTEXT_PROVIDER',None) is job_source_context
    except ImportError:
        return False


def _reference_figures_ready():
    try:
        from weiguang_backend.pipeline import video_figures_bridge
        code,status=request('GET','/status')
        return code==200 and bool(status.get('video_reference_attachment'))
    except (ImportError,OSError,RuntimeError,ValueError,http.client.HTTPException):
        return False


def _knowledge_schema():
    try:
        from weiguang_backend.pipeline.source_assets import KNOWLEDGE_SCHEMA, knowledge_envelope
        from weiguang_backend.pipeline import prompt_bundle
        if hasattr(prompt_bundle, "knowledge_rules") and callable(knowledge_envelope):
            return KNOWLEDGE_SCHEMA
    except ImportError:
        pass
    return None


def add_prompt_routes(router, root=None):
    from fastapi import HTTPException, Request
    from pydantic import BaseModel, ConfigDict, Field
    original=next((r.endpoint for r in router.routes if getattr(r,'path',None)=='/lessons/{id}/generate' and 'POST' in getattr(r,'methods',set())),None)
    if original is None:raise RuntimeError('VIDEO_GENERATION_ROUTE_MISSING')

    class Supplement(BaseModel):
        model_config=ConfigDict(extra='forbid')
        text:str=Field(default='',max_length=16000)
        revision:int=Field(ge=0)
        source_context:dict|None=None
        figures:list[dict]|None=None
        resolved_supplements:dict[str,str]|None=None

    def authorize(request:Request):
        expected=os.environ.get('WEIGUANG_API_TOKEN','')
        if not expected or not hmac.compare_digest(request.headers.get('X-API-Key','').encode(),expected.encode()):
            raise HTTPException(403,'VIDEO_ENGINE_TOKEN_REQUIRED')

    @router.get('/jiaoyan/lessons/{id}/teaching-info')
    def teaching_info(id:str,request:Request):
        authorize(request)
        from weiguang_backend.api.storage import lesson_get,resolve_lesson_root
        from weiguang_backend.api.source_guard import active_scene_folder
        from weiguang_backend.pipeline.source_assets import knowledge_envelope
        from animation_engine.code.scene_contract import SceneContract
        if root is None or _session_factory is None:
            raise HTTPException(503,"VIDEO_SOURCE_UNAVAILABLE")
        with _session_factory() as db:
            lesson=lesson_get(db,id)
            unit=knowledge_envelope(lesson.reference_solution)
            if unit is None:
                return {"business_type":"question"}
            typ=unit["teaching_type"]
            path=active_scene_folder(lesson,resolve_lesson_root(root,id))/"scene_contract.json"
            if path.is_file():
                meta=SceneContract.read(path).meta
                typ=meta.get("knowledge_teaching_type",typ)
            return {"business_type":"knowledge","teaching_type":typ if typ in ("with_proof","without_proof") else "auto"}

    @router.get('/jiaoyan/overlay-selfcheck')
    def overlay_selfcheck(request:Request):
        authorize(request)
        # This is a fixed, read-only interface check; no user code, AI calls,
        # render jobs, data access or additional privileged operations.
        try:
            from weiguang_backend.pipeline.overlay_selfcheck import main
            main([])
        except Exception as exc:
            raise HTTPException(503,"VIDEO_OVERLAY_INTERFACE_CHECK_FAILED:"+type(exc).__name__) from None
        return {"passed":True}

    @router.get('/jiaoyan/maintenance-state')
    def maintenance_state(request:Request):
        authorize(request)
        from sqlalchemy import select, func, or_
        from weiguang_backend.core.models import Job
        if _session_factory is None:
            raise HTTPException(503, "VIDEO_QUEUE_UNAVAILABLE")
        terminal=("succeeded","success","completed","done","failed","cancelled","canceled","interrupted")
        with _session_factory() as db:
            count=db.scalar(select(func.count()).select_from(Job).where(or_(Job.status.is_(None),Job.status.notin_(terminal))))
        return {"active_jobs":count}

    @router.get('/jiaoyan/prompt-capability')
    def prompt_capability(request:Request):
        authorize(request)
        return {'supported':True,'max_bytes':PROMPT_LIMIT,'snapshot':'job','fresh_generation':True,'source_context':_source_context_ready(),'reference_figures':_reference_figures_ready(),'knowledge_video_schema':_knowledge_schema(),'resolved_supplements':True}

    @router.post('/jiaoyan/lessons/{id}/generate',status_code=202)
    def generate_with_supplement(id:str,body:Supplement,request:Request):
        authorize(request)
        if '\x00' in body.text or len(body.text.encode())>PROMPT_LIMIT:
            raise HTTPException(422,'VIDEO_PROMPT_TOO_LONG')
        if body.resolved_supplements is not None:
            if (set(body.resolved_supplements)!={"with_proof","without_proof"} or
                any("\x00" in value or len(value)>16000 or len(value.encode())>PROMPT_LIMIT for value in body.resolved_supplements.values()) or
                (body.source_context or {}).get("business_type")!="knowledge" or (body.source_context or {}).get("teaching_type")!="auto"):
                raise HTTPException(422,"VIDEO_RESOLVED_SUPPLEMENT_INVALID")
        if body.source_context is not None and (not _source_context_ready() or len(json.dumps(body.source_context,ensure_ascii=False).encode())>12000):
            raise HTTPException(422,'VIDEO_SOURCE_CONTEXT_UNSUPPORTED_OR_TOO_LARGE')
        if body.figures is not None:
            if not _reference_figures_ready():raise HTTPException(503,'VIDEO_REFERENCE_FIGURES_UNAVAILABLE')
            from weiguang_backend.pipeline.video_figures_bridge import decode
            try:decode(body.figures)
            except (ValueError,TypeError):raise HTTPException(422,'VIDEO_REFERENCE_FIGURES_INVALID') from None
        token=_job_prompt.set(body.model_dump(exclude_none=True))
        try:return original(id)
        finally:_job_prompt.reset(token)
    return router


def create_app():
    global _session_factory,_initializing
    from weiguang_backend.api import routers
    from weiguang_backend.api.routers import production, edits
    original_edit_builder=routers.build_edits_router
    def build_with_edit_snapshot(ctx,exports):
        edits.job_add=capture_job_add(edits.job_add,ctx.root)
        return original_edit_builder(ctx,exports)
    routers.build_edits_router=build_with_edit_snapshot
    original_builder=routers.build_production_router
    def build_with_prompt_routes(ctx,exports):
        production.job_add=capture_job_add(production.job_add,ctx.root)
        from weiguang_backend.services.stages import generate
        generate.job_add=capture_job_add(generate.job_add,ctx.root)
        return add_prompt_routes(original_builder(ctx,exports),ctx.root)
    routers.build_production_router=build_with_prompt_routes
    from weiguang_backend.ai import cli_login, cli_probe, model_selection, model_runtime
    cli_login.chat_target = target
    cli_probe.chat_cli = chat_cli
    cli_probe.chat_cli_stream = chat_cli_stream
    model_selection.CLI_PROTOCOLS = ("qoder_cli",)
    model_runtime.CLI_PROTOCOLS = ("qoder_cli",)
    from weiguang_backend.pipeline import source_assets, prompt_bundle
    prompt_bundle.JOB_RULES_PROVIDER=job_rules
    if hasattr(source_assets,'SOURCE_CONTEXT_PROVIDER'):
        source_assets.SOURCE_CONTEXT_PROVIDER=job_source_context
    from weiguang_backend.main import create_app as upstream
    from weiguang_backend.core.models import AiProvider, GlobalAiSetting
    _initializing=True
    _factory_ready.clear()
    try:
        app=upstream()
        _session_factory=app.state.SessionLocal
    finally:
        _initializing=False
        _factory_ready.set()
    with app.state.SessionLocal() as db:
        provider = db.query(AiProvider).filter_by(protocol="qoder_cli",deleted_at=None).first()
        if provider is None:
            provider=AiProvider(name="Qoder CN",preset="qoder_cli",protocol="qoder_cli",
                base_url="local-cli://qoder_cli",encrypted_key="",json_mode=False)
            db.add(provider)
            db.flush()
        for group in ("other","edit"):
            setting=db.get(GlobalAiSetting,group)
            if setting is None:
                db.add(GlobalAiSetting(id=group,provider_id=provider.id,model_id="Auto",
                    reasoning_effort="default",speed="default",timeout_seconds=VIDEO_MODEL_TIMEOUT_MAX))
            elif setting.provider_id != provider.id:
                setting.provider_id=provider.id
                setting.model_id="Auto"
                setting.reasoning_effort="default"
                setting.speed="default"
                setting.timeout_seconds=VIDEO_MODEL_TIMEOUT_MAX
            elif setting.timeout_seconds==LEGACY_VIDEO_TIMEOUT_MAX:
                # Migrate the former system default without changing model/effort.
                setting.timeout_seconds=VIDEO_MODEL_TIMEOUT_MAX
        db.commit()
    return app
