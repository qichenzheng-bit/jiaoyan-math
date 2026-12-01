import importlib.util
import sys
from types import ModuleType

import pytest
from pathlib import Path

spec=importlib.util.spec_from_file_location("video_qoder_adapter",Path(__file__).resolve().parents[2]/"deploy/video_qoder_adapter.py")
adapter=importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)

@pytest.fixture(autouse=True)
def upstream_job_context(monkeypatch):
    # The standalone main-backend suite does not install the pinned video runtime.
    # Explicitly substitute only its job-context boundary; production imports stay strict.
    for name in ("weiguang_backend", "weiguang_backend.services", "weiguang_backend.services.task_control"):
        if name not in sys.modules:
            module = ModuleType(name)
            if not name.endswith("task_control"):
                module.__path__ = []
            else:
                module.active_job = lambda: ""
            monkeypatch.setitem(sys.modules, name, module)


def test_full_prompt_and_output(monkeypatch):
    prompt="题"*35000
    answer="x"*60000
    calls=[]
    def request(method,path,data=None):
        calls.append((method,path,data))
        return 200,{"state":"done","answer":answer}
    monkeypatch.setattr(adapter,"request",request)
    monkeypatch.setattr(adapter,"cancelled",lambda _:False)
    result=adapter.chat_cli("qoder_cli","socket","Auto",prompt=prompt,timeout=900)
    assert result["status"]=="ok" and result["text"]==answer
    assert calls[0][1]=="/video/start" and calls[0][2]["prompt"]==prompt

def test_reject_other_provider_or_oversize(monkeypatch):
    monkeypatch.setattr(adapter,"request",lambda *a,**k: (_ for _ in ()).throw(AssertionError("called worker")))
    assert adapter.chat_cli("codex_cli","","Auto",prompt="test")["status"]=="failed"
    assert adapter.chat_cli("qoder_cli","","Auto",prompt="题"*41000)["status"]=="failed"

def test_worker_unavailable(monkeypatch):
    monkeypatch.setattr(adapter,"request",lambda *a,**k:(200,{"available":True,"worker_version":4}))
    assert not adapter.target("qoder_cli")["installed"]

def test_cancel_propagates(monkeypatch):
    calls=[]
    def request(method,path,data=None):
        calls.append((method,path))
        return 200,{"state":"running","answer":""}
    check=iter([False,True])
    monkeypatch.setattr(adapter,"cancelled",lambda _:next(check))
    monkeypatch.setattr(adapter,"request",request)
    assert adapter.chat_cli("qoder_cli","","Auto",prompt="test")["status"]=="cancelled"
    assert calls[-1][1].endswith("/cancel")


def test_supplement_preserves_base_prompt(monkeypatch):
    calls=[]
    monkeypatch.setattr(adapter,"job_supplement",lambda:"逐步书写")
    monkeypatch.setattr(adapter,"cancelled",lambda _:False)
    def request(method,path,data=None):
        calls.append(data)
        return 200,{"state":"done","answer":"code"}
    monkeypatch.setattr(adapter,"request",request)
    result=adapter.chat_cli("qoder_cli","socket","Auto",prompt="固定教学内容")
    assert result["status"]=="ok"
    assert calls[0]["prompt"].startswith("固定教学内容")
    assert "逐步书写" in calls[0]["prompt"] and "固定教学规范" in calls[0]["prompt"]

def test_prompt_route_requires_token_and_preserves_task_context(monkeypatch):
    from fastapi import APIRouter,FastAPI
    from fastapi.testclient import TestClient
    router=APIRouter()
    seen=[]
    @router.post("/lessons/{id}/generate")
    def generate(id:str):
        seen.append((id,adapter._job_prompt.get()))
        return {"id":id,"status":"queued"}
    app=FastAPI()
    app.include_router(adapter.add_prompt_routes(router),prefix="/api/v1")
    monkeypatch.setenv("WEIGUANG_API_TOKEN","test-only")
    with TestClient(app) as client:
        url="/api/v1/jiaoyan/lessons/test/generate"
        body={"text":"逐步推导","revision":2}
        assert client.post(url,json=body).status_code==403
        assert not seen
        response=client.post(url,json=body,headers={"X-API-Key":"test-only"})
        assert response.status_code==202,response.text
        assert seen==[("test",body)]
        assert adapter._job_prompt.get() is None
        capability=client.get("/api/v1/jiaoyan/prompt-capability",headers={"X-API-Key":"test-only"}).json()
        assert capability["snapshot"]=="job" and capability["fresh_generation"] is True


def test_disconnected_worker_does_not_loop_or_restart_model(monkeypatch):
    calls=[]
    monkeypatch.setattr(adapter,"cancelled",lambda _:False)
    def request(method,path,data=None):
        calls.append(path)
        return 409,{"detail":"已退出本系统 AI，请主动登录"}
    monkeypatch.setattr(adapter,"request",request)
    result=adapter.chat_cli("qoder_cli","","Auto",prompt="test")
    assert result["status"]=="failed" and calls.count("/video/start")==1
    assert calls[-1].endswith("/cancel")

def test_video_queued_cancel_releases_same_id(monkeypatch):
    calls=[]
    check=iter([False,True])
    monkeypatch.setattr(adapter,"cancelled",lambda _:next(check))
    monkeypatch.setattr(adapter.time,"sleep",lambda _:None)
    def request(method,path,data=None):
        calls.append((path,data))
        return 409,{"detail":"当前已有模型任务或授权，按队列等待"}
    monkeypatch.setattr(adapter,"request",request)
    assert adapter.chat_cli("qoder_cli","","Auto",prompt="test")["status"]=="cancelled"
    assert calls[-1][0]=="/chat/"+calls[0][1]["id"]+"/cancel"


def test_structured_source_context_is_separate_from_user_supplement(monkeypatch):
    context={"opening_source":{"source_name":"郑州大学数学分析","year":"2025"},"knowledge_tags":[]}
    monkeypatch.setattr(adapter,"job_prompt_data",lambda:{"text":"逐步讲解","revision":1,"source_context":context})
    assert adapter.job_source_context()==context
    assert adapter.job_supplement()=="逐步讲解"

def test_auto_teaching_supplement_metadata_is_validated(monkeypatch):
    from fastapi import APIRouter,FastAPI
    from fastapi.testclient import TestClient
    router=APIRouter()
    @router.post("/lessons/{id}/generate")
    def generate(id:str):return adapter._job_prompt.get()
    app=FastAPI()
    app.include_router(adapter.add_prompt_routes(router))
    monkeypatch.setenv("WEIGUANG_API_TOKEN","test-only")
    monkeypatch.setattr(adapter,"_source_context_ready",lambda:True)
    body={"text":"条件规则","revision":1,"source_context":{"business_type":"knowledge","teaching_type":"auto"},
          "resolved_supplements":{"with_proof":"证明专属","without_proof":"无证明专属"}}
    with TestClient(app) as client:
        headers={"X-API-Key":"test-only"}
        url="/jiaoyan/lessons/test/generate"
        assert client.post(url,json=body,headers=headers).json()["resolved_supplements"]==body["resolved_supplements"]
        assert client.post(url,json={**body,"resolved_supplements":{"with_proof":"x"}},headers=headers).status_code==422

@pytest.mark.parametrize("kind,credit_kind", [
    ("generate", "video_generate"), ("edit", "video_edit"), ("render", "video_other"),
])
def test_credit_attribution_uses_business_job(monkeypatch, kind, credit_kind):
    context = sys.modules["weiguang_backend.services.task_control"]
    monkeypatch.setattr(context, "active_job", lambda: "12345678123412341234123456789abc")
    monkeypatch.setattr(adapter, "job_prompt_data", lambda: {"kind": kind})
    monkeypatch.setattr(adapter, "cancelled", lambda _: False)
    calls = []
    def request(method, path, data=None):
        calls.append(data)
        return 200, {"state": "done", "answer": "code"}
    monkeypatch.setattr(adapter, "request", request)
    assert adapter.chat_cli("qoder_cli", "", "Auto", prompt="test")["status"] == "ok"
    assert calls[0]["credit_group"] == "12345678-1234-1234-1234-123456789abc"
    assert calls[0]["credit_kind"] == credit_kind


def test_every_generate_job_captures_current_rules_again(monkeypatch):
    from types import SimpleNamespace
    import json
    modules={}
    for name in ("weiguang_backend.core","weiguang_backend.core.models",
                 "weiguang_backend.pipeline","weiguang_backend.pipeline.prompt_bundle",
                 "weiguang_backend.pipeline.source_assets"):
        module=ModuleType(name)
        module.__path__=[]
        monkeypatch.setitem(sys.modules,name,module)
        modules[name]=module
    models=modules["weiguang_backend.core.models"]
    models.ClientSetting=SimpleNamespace
    pipeline=modules["weiguang_backend.pipeline"]
    pipeline.prompt_bundle=modules["weiguang_backend.pipeline.prompt_bundle"]
    source=modules["weiguang_backend.pipeline.source_assets"]
    source.lesson_question_meta=lambda lesson: {}
    source.prepare_lesson_source=lambda problem,solution,answer,meta: SimpleNamespace(
        problem=problem,reference_solution=solution,question_meta=meta,prompt_payload=lambda fps:"题源")
    source.knowledge_envelope=lambda solution:None
    current={"system":"old rules"}
    pipeline.prompt_bundle.capture_rules=lambda *args:dict(current)
    saved=[]
    db=SimpleNamespace(add=saved.append,commit=lambda:None,refresh=lambda job:None)
    lesson=SimpleNamespace(problem="same problem",reference_solution="same solution",answer="same answer",latest_video="old.mp4")
    jobs=[]
    def enqueue(db,lesson,kind,commit):
        assert kind=="generate" and commit is False
        job=SimpleNamespace(id=f"job-{len(jobs)+1}")
        jobs.append(job)
        return job
    wrapped=adapter.capture_job_add(enqueue)
    wrapped(db,lesson,"generate")
    current["system"]="new rules"
    wrapped(db,lesson,"generate")
    assert [r.key for r in saved]==["jiaoyan:video:prompt:job-1","jiaoyan:video:prompt:job-2"]
    assert [json.loads(r.value)["rules"]["system"] for r in saved]==["old rules","new rules"]
    assert lesson.latest_video=="old.mp4"


@pytest.mark.parametrize("cap,expected", [(None,900),(1800,1800),(1200,1200)])
def test_video_timeout_negotiates_worker_cap_without_retry(monkeypatch,cap,expected):
    calls=[]
    monkeypatch.setattr(adapter,"cancelled",lambda _:False)
    def req(method,path,data=None):
        calls.append((method,path,data))
        if path=="/status":
            return 200,{} if cap is None else {"video_timeout_max_seconds":cap}
        return 200,{"state":"done","answer":"code"}
    monkeypatch.setattr(adapter,"request",req)
    assert adapter.chat_cli("qoder_cli","","Auto",prompt="test",timeout=1800)["status"]=="ok"
    sent=[d for _,path,d in calls if path=="/video/start"]
    assert len(sent)==1 and expected-2<=sent[0]["timeout"]<=expected

@pytest.mark.parametrize("reason,code", [("timeout","QODER_VIDEO_TIMEOUT"),("output_limit","QODER_VIDEO_OUTPUT_LIMIT"),("model_error","QODER_VIDEO_MODEL_ERROR"),("process_exit","QODER_VIDEO_PROCESS_EXIT"),("worker_restart","QODER_VIDEO_WORKER_RESTART")])
def test_worker_failure_reasons_are_preserved_without_retry(monkeypatch,reason,code):
    monkeypatch.setattr(adapter,"cancelled",lambda _:False)
    calls=[]
    def req(method,path,data=None):
        calls.append(path)
        return 200,{"state":"failed","answer":"","failure_reason":reason}
    monkeypatch.setattr(adapter,"request",req)
    result=adapter.chat_cli("qoder_cli","","Auto",prompt="test",timeout=900)
    assert result["error"]==code and calls==["/video/start"]
