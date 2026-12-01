import importlib.util
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
import pytest

spec=importlib.util.spec_from_file_location("video_smoke_cleanup",Path(__file__).resolve().parents[2]/"deploy/video-first-pass-smoke.py")
smoke=importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)

def fixtures():
    rows={}
    for index,(label,problem,solution,answer) in enumerate(smoke.CASES):
        lid=str(index+1)*32
        rows[lid]={"id":lid,"title":"[渲染验收测试] "+label,"problem":problem,"reference_solution":solution,"answer":answer,"video_review_status":"pending"}
    rows["a"*32]={"id":"a"*32,"title":"正式题目"}
    return rows

def setup(monkeypatch,rows):
    deleted=set()
    calls=[]
    def api(method,path,body=None):
        calls.append((method,path,body))
        if path=="/jiaoyan/maintenance-state":return {"active_jobs":0}
        if path.startswith("/lessons?"):
            q=parse_qs(urlsplit(path).query)
            return [r for lid,r in rows.items() if q["q"][0] in r["title"] and (q["include_deleted"]==["true"] or lid not in deleted)]
        if path.startswith("/jobs?"):return []
        if method=="DELETE":
            lid=path.rsplit("/",1)[1];deleted.add(lid)
            return {"deleted":[lid]}
        if path=="/trash/purge":
            assert body and len(body["ids"])==1
            lid=body["ids"][0];assert lid in deleted
            rows.pop(lid)
            return {"purged":[lid]}
        raise AssertionError(path)
    monkeypatch.setattr(smoke,"api",api)
    monkeypatch.setattr(smoke.subprocess,"check_output",lambda *a,**k:"0\n")
    return calls

def test_cleanup_only_removes_exact_synthetic_fixtures(monkeypatch):
    rows=fixtures()
    calls=setup(monkeypatch,rows)
    smoke.cleanup_test_lessons()
    assert list(rows)==["a"*32]
    assert sum(method=="DELETE" for method,_,_ in calls)==2
    assert sum(path=="/trash/purge" for _,path,_ in calls)==2
    assert not any("/generate" in path for _,path,_ in calls)
    smoke.cleanup_test_lessons()

def test_cleanup_refuses_changed_or_linked_fixture_before_deleting(monkeypatch):
    rows=fixtures()
    rows["2"*32]["answer"]="different"
    calls=setup(monkeypatch,rows)
    with pytest.raises(RuntimeError,match="TEST_FIXTURE_CONTENT_MISMATCH"):
        smoke.cleanup_test_lessons()
    assert not any(method in ("POST","DELETE") for method,_,_ in calls)
    rows=fixtures()
    calls=setup(monkeypatch,rows)
    monkeypatch.setattr(smoke.subprocess,"check_output",lambda *a,**k:"1\n")
    with pytest.raises(RuntimeError,match="TEST_FIXTURE_LINKED_TO_USER_PROJECT"):
        smoke.cleanup_test_lessons()
    assert not any(method in ("POST","DELETE") for method,_,_ in calls)


def test_worker_preflight_checks_live_version_before_paid_calls(monkeypatch):
    import sys
    from types import SimpleNamespace
    state={"worker_version":28,"video_timeout_max_seconds":1800,"available":True,
           "video_inference":True,"credit_ledger":True,"busy":False}
    calls=[]
    def request(method,path):
        calls.append((method,path))
        return 200,dict(state)
    monkeypatch.setitem(sys.modules,"video_qoder_adapter",SimpleNamespace(request=request))
    smoke.verify_worker_for_retest()
    assert calls==[("GET","/status")]
    state["worker_version"]=27
    with pytest.raises(RuntimeError,match="QODER_WORKER_UPGRADE_NOT_VERIFIED"):
        smoke.verify_worker_for_retest()
    state["worker_version"]=28
    state["video_timeout_max_seconds"]=900
    with pytest.raises(RuntimeError,match="QODER_WORKER_UPGRADE_NOT_VERIFIED"):
        smoke.verify_worker_for_retest()
    state["video_timeout_max_seconds"]=1800
    state["busy"]=True
    with pytest.raises(RuntimeError,match="QODER_WORKER_BUSY_NO_TEST_STARTED"):
        smoke.verify_worker_for_retest()
    assert all(method=="GET" for method,path in calls)


def test_single_case_cleanup_preserves_successful_other_video(monkeypatch):
    rows=fixtures()
    calls=setup(monkeypatch,rows)
    smoke.cleanup_test_lessons([smoke.CASES[0]])
    assert set(rows)=={"2"*32,"a"*32}
    assert sum(method=="DELETE" for method,_,_ in calls)==1
    assert sum(path=="/trash/purge" for _,path,_ in calls)==1

def test_single_case_main_only_runs_selected_fixture(monkeypatch):
    import sys
    seen=[]
    monkeypatch.setattr(sys,"argv",["smoke","--confirm-one-paid-test","limit-2026"])
    monkeypatch.setattr(smoke,"verify_worker_for_retest",lambda:None)
    monkeypatch.setattr(smoke,"api",lambda *a,**k:{"groups":{"other":{"configured":True,"mode":"qoder_cli","timeout_seconds":1800,"model_id":"DeepSeek-V4-Pro","reasoning_effort":"high"}}})
    monkeypatch.setattr(smoke,"cleanup_test_lessons",lambda cases:seen.append(("cleanup",[c[0] for c in cases])))
    def run_case(item):
        seen.append(("run",item[0]))
        return {"status":"rendered","first_pass":True}
    monkeypatch.setattr(smoke,"case",run_case)
    smoke.main()
    assert seen==[("cleanup",["limit-2026"]),("run","limit-2026")]
