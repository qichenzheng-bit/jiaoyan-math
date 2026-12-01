#!/usr/bin/env python3
"""Explicit two-question production smoke. No automatic retry or model change.

Only the existing trusted release runner may invoke this after deployment.
Creates two synthetic engine lessons, never changes question-bank/user projects.
Only safe fixed test labels, status and numbers are printed to public CI.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, ProxyHandler, HTTPRedirectHandler, build_opener
from uuid import UUID

ID = re.compile(r"[0-9a-f]{32}")
TERMINAL = {"succeeded","success","completed","done","failed","cancelled","canceled","interrupted"}
OK = {"succeeded","success","completed","done"}
CASES = [
    ("limit-2026", r"求极限 $\lim_{x\to0^+}\ln(2026x)\ln\frac{\ln(2026x)}{\ln(x/2026)}$。",
     r"令 $t=\ln(2026x)\to-\infty$，则 $\ln(x/2026)=t-2\ln2026$。原式等于 $-\lim_{t\to-\infty}t\ln(1-\frac{2\ln2026}{t})$。由于 $-\frac{2\ln2026}{t}\to0$，由 $\ln(1+u)\sim u$ 得 $2\ln2026$。此时不能将负数的商拆成两个单独对数。", r"$2\ln2026$"),
    ("area-integral", r"求曲线 $y=x$ 与 $y=x^2$ 在 $[0,1]$ 上所围成的平面图形面积。",
     r"交点为 $(0,0),(1,1)$。当 $0<x<1$ 时 $x>x^2$，故上方曲线是 $y=x$。面积 $S=\int_0^1(x-x^2)\,dx=[\frac{x^2}{2}-\frac{x^3}{3}]_0^1=\frac16$。用原生曲线、交点标注和阴影示意上下界。", r"$\frac16$"),
]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

OPENER = build_opener(ProxyHandler({}), NoRedirect())

def open_api(method,path,body=None):
    port=os.environ.get("VIDEO_ENGINE_PORT","8766")
    token=os.environ.get("VIDEO_ENGINE_TOKEN","")
    if port!="8766" or not token:
        raise RuntimeError("ENGINE_CONFIG_UNAVAILABLE")
    headers={"X-API-Key":token,"Accept":"application/json"}
    data=None
    if body is not None:
        headers["Content-Type"]="application/json"
        data=json.dumps(body,ensure_ascii=False).encode()
    try:
        return OPENER.open(Request("http://127.0.0.1:8766/api/v1"+path,data=data,headers=headers,method=method),timeout=20)
    except HTTPError as exc:
        code=exc.code
        exc.close()
        raise RuntimeError(f"ENGINE_HTTP_{code}") from None

def api(method,path,body=None):
    with open_api(method,path,body) as response:
        return json.loads(response.read(8*1024*1024))

def ident(value):
    if not isinstance(value,str) or not ID.fullmatch(value):
        raise RuntimeError("INVALID_ENGINE_ID")
    return value

def jobs_for(lesson):
    data=api("GET","/jobs?"+urlencode({"lesson_id":lesson,"limit":30}))
    if not isinstance(data,list):
        raise RuntimeError("INVALID_JOB_LIST")
    return [j for j in data if j.get("lesson_id")==lesson]

def logs(job):
    raw=job.get("log")
    return [str(x.get("text","")) for x in raw if isinstance(x,dict)] if isinstance(raw,list) else []

def usage(ids):
    # Query existing worker over the same authorized adapter. Missing data is
    # unknown, not free; do not print arbitrary response strings.
    try:
        from video_qoder_adapter import request
        rows=[]
        for job in ids:
            code,data=request("GET","/credit-ledger?"+urlencode({"group_id":str(UUID(job))}))
            if code!=200 or not data.get("available"):
                return None
            rows.extend(data.get("rows") or [])
        if not rows:
            return None
        result={}
        for field in ("calls","credits","input_tokens","output_tokens","total_tokens"):
            vals=[r.get(field) for r in rows]
            result[field]=sum(vals) if all(type(v) in (int,float) for v in vals) else None
        return result
    except Exception:
        return None

def validate_media(lesson):
    # Fetch actual completed media privately; never publish files to the public repo.
    with tempfile.TemporaryDirectory(prefix="wg-video-smoke-") as folder:
        path=Path(folder)/"test.mp4"
        with open_api("GET",f"/videos/{lesson}/download") as response:
            if response.headers.get_content_type()!="video/mp4":
                raise RuntimeError("VIDEO_MEDIA_TYPE_INVALID")
            with path.open("wb") as output:
                shutil.copyfileobj(response,output)
        size=path.stat().st_size
        if size<1024:
            raise RuntimeError("VIDEO_MEDIA_EMPTY")
        with path.open("rb") as f:
            if b"ftyp" not in f.read(64):
                raise RuntimeError("VIDEO_MEDIA_INVALID")
        probe=shutil.which("ffprobe")
        if not probe:
            return {"bytes":size,"probe":"unavailable"}
        data=json.loads(subprocess.check_output([probe,"-v","error","-show_streams","-show_format","-of","json",str(path)],stderr=subprocess.DEVNULL,timeout=30))
        video=next((s for s in data["streams"] if s.get("codec_type")=="video"),None)
        audio=next((s for s in data["streams"] if s.get("codec_type")=="audio"),None)
        from fractions import Fraction
        if not video or not audio or video.get("width")!=1920 or video.get("height")!=1080 or Fraction(video["avg_frame_rate"])!=60:
            raise RuntimeError("VIDEO_STREAM_SPEC_MISMATCH")
        return {"bytes":size,"width":1920,"height":1080,"fps":60,"audio":True,"seconds":round(float(data["format"]["duration"]),2)}

def case(item):
    label,problem,solution,answer=item
    lesson=None
    created_jobs=[]
    start=time.monotonic()
    result={"case":label,"first_pass":False,"status":"not_started"}
    try:
        if api("GET","/jiaoyan/maintenance-state").get("active_jobs")!=0:
            raise RuntimeError("ENGINE_BUSY_NO_TEST_STARTED")
        src={"title":"[渲染验收测试] "+label,"problem":problem,"reference_solution":solution,
             "answer":answer,"subject":"高等数学","chapter":"","exam_type":"","question_type":"综合题",
             "analysis":"","tags":[],"fps":60}
        lesson=ident(api("POST","/lessons",src).get("id"))
        submitted=api("POST",f"/jiaoyan/lessons/{lesson}/generate",{"text":"","revision":0})
        gen_id=ident(submitted.get("id"))
        created_jobs.append(gen_id)
        deadline=start+4200
        while time.monotonic()<deadline:
            gen=api("GET",f"/jobs/{gen_id}")
            if gen.get("status") in TERMINAL-OK:
                result["status"]="generation_failed"
                gtext=logs(gen)
                result["generation_repair"]=any(re.search(r"AI 正在修复代码|修复代码（第",line) for line in gtext)
                result["error_codes"]=sorted(set(re.findall(r"\b(?:LAYOUT_[A-Z_]+|SCENE_[A-Z_]+|CAPTION_[A-Z_]+|RUNTIME_REPAIR_[A-Z_]+|QODER_VIDEO_[A-Z_0-9]+|MODEL_CALL_FAILED|CHAT_TIMEOUT)\b","\n".join(gtext))))[:12]
                break
            if gen.get("status") in OK:
                renders=[j for j in jobs_for(lesson) if j.get("kind")=="render"]
                if len(renders)>1:
                    raise RuntimeError("UNEXPECTED_DUPLICATE_RENDER")
                if renders:
                    render_id=ident(renders[0].get("id"))
                    if render_id not in created_jobs:
                        created_jobs.append(render_id)
                    render=api("GET",f"/jobs/{render_id}")
                    if render.get("status") in TERMINAL:
                        gtext=logs(gen)
                        rtext=logs(render)
                        result["generation_repair"]=any(re.search(r"第\s*[1-9]\d*\s*轮失败|AI 正在修复代码|修复代码（第",s) for s in gtext)
                        result["runtime_repair"]=any(re.search(r"首次 Manim 渲染失败|AI 定向修复|真实 Manim 渲染报错",s) for s in rtext)
                        result["status"]="rendered" if render.get("status") in OK else "render_failed"
                        if result["status"]=="rendered":
                            result["media"]=validate_media(lesson)
                            result["first_pass"]=bool(gtext and rtext and not result["generation_repair"] and not result["runtime_repair"])
                        # Only known safe diagnostic codes, no private raw logs.
                        result["error_codes"]=sorted(set(re.findall(r"\b(?:LAYOUT_[A-Z_]+|SCENE_[A-Z_]+|CAPTION_[A-Z_]+|RUNTIME_REPAIR_[A-Z_]+|QODER_VIDEO_[A-Z_0-9]+|MODEL_CALL_FAILED|CHAT_TIMEOUT)\b","\n".join(gtext+rtext))))[:12]
                        break
            time.sleep(5)
        else:
            result["status"]="timeout"
    except Exception as exc:
        result["status"]="blocked_or_failed"
        message=str(exc)
        result["error"]=message if re.fullmatch(r"[A-Z_0-9]{3,80}",message) else type(exc).__name__
    finally:
        if lesson:
            # Cancel only the two test lesson's own active jobs on timeout/error.
            # Never retry POST after an uncertain response.
            try:
                for j in jobs_for(lesson):
                    jid=ident(j.get("id"))
                    if jid not in created_jobs:
                        created_jobs.append(jid)
                    if j.get("status") not in TERMINAL:
                        api("POST",f"/jobs/{jid}/cancel",{})
            except Exception:
                result["cleanup"]="check_test_task_status"
        result["usage"]=usage(created_jobs)
        # Logs prove no repair; the independent ledger must also prove exactly
        # one AI call before this is classified as a confirmed first-pass video.
        result["first_pass_by_logs"]=result["first_pass"]
        result["first_pass"]=bool(result["first_pass_by_logs"] and result["usage"] is not None and result["usage"].get("calls")==1)
        result["elapsed_seconds"]=round(time.monotonic()-start,1)
        print(json.dumps(result,ensure_ascii=False),flush=True)
    return result


def cleanup_test_lessons(cases=CASES):
    """Delete only the two fixed synthetic test fixtures, retaining Qoder ledger.

    The owner explicitly requested this cleanup. Refuse ambiguous matches,
    active jobs, approved works and any lesson mapped to the production bank.
    """
    targets=[]
    if api("GET","/jiaoyan/maintenance-state").get("active_jobs")!=0:
        raise RuntimeError("ENGINE_BUSY_CLEANUP_DEFERRED")
    for label,problem,solution,answer in cases:
        title="[渲染验收测试] "+label
        query={"q":title,"include_deleted":"true","limit":200}
        all_rows=api("GET","/lessons?"+urlencode(query))
        query["include_deleted"]="false"
        live_rows=api("GET","/lessons?"+urlencode(query))
        if not isinstance(all_rows,list) or not isinstance(live_rows,list):
            raise RuntimeError("INVALID_LESSON_LIST")
        exact=[r for r in all_rows if r.get("title")==title]
        if len(exact)>1:
            raise RuntimeError("AMBIGUOUS_TEST_LESSON")
        if not exact:
            print("TEST_CLEANUP_NOT_PRESENT "+label,flush=True)
            continue
        row=exact[0]
        lid=ident(row.get("id"))
        expected={"problem":problem,"reference_solution":solution,"answer":answer}
        if any(str(row.get(k) or "").strip()!=v.strip() for k,v in expected.items()):
            raise RuntimeError("TEST_FIXTURE_CONTENT_MISMATCH")
        if row.get("project_id") or row.get("video_review_status")=="approved" or row.get("in_videos"):
            raise RuntimeError("TEST_FIXTURE_LINKED_OR_APPROVED")
        # Check the application mapping as well as the original engine's project.
        # lid passed strict 32 lowercase hex validation above.
        linked=subprocess.check_output(["psql","-X","-d","jiaoyan","-tAc",
            "SELECT count(*) FROM video_projects WHERE engine_id = '"+lid+"'"],
            stderr=subprocess.DEVNULL,timeout=15,text=True).strip()
        if linked!="0":
            raise RuntimeError("TEST_FIXTURE_LINKED_TO_USER_PROJECT")
        if any(j.get("status") not in TERMINAL for j in jobs_for(lid)):
            raise RuntimeError("TEST_FIXTURE_HAS_ACTIVE_JOB")
        targets.append((label,lid,any(r.get("id")==lid for r in live_rows)))
    # Validate all candidates before mutating either one.
    for label,lid,live in targets:
        if live:
            result=api("DELETE","/lessons/"+lid)
            if result.get("deleted")!=[lid]:
                raise RuntimeError("TEST_FIXTURE_DELETE_NOT_CONFIRMED")
        # Upstream purge with empty ids clears ALL trash. Always send one
        # previously validated, nonempty ID; never call the bulk default.
        result=api("POST","/trash/purge",{"ids":[lid]})
        if result.get("purged")!=[lid]:
            raise RuntimeError("TEST_FIXTURE_PURGE_NOT_CONFIRMED")
        print("TEST_CLEANUP_PURGED "+label,flush=True)
    # Verify only the requested synthetic fixtures are absent.
    for label,_,_,_ in cases:
        title="[渲染验收测试] "+label
        rows=api("GET","/lessons?"+urlencode({"q":title,"include_deleted":"true","limit":200}))
        if not isinstance(rows,list) or any(r.get("title")==title for r in rows):
            raise RuntimeError("TEST_FIXTURE_STILL_PRESENT")
    print("TEST_CLEANUP_COMPLETE "+json.dumps({"purged":len(targets),"remaining":0,"credit_ledger_preserved":True}),flush=True)

def verify_worker_for_retest():
    """Verify the actual independently installed Worker before any paid call."""
    from video_qoder_adapter import request
    code, status = request("GET", "/status")
    if code != 200 or not isinstance(status, dict):
        raise RuntimeError("QODER_WORKER_STATUS_UNAVAILABLE")
    version = status.get("worker_version")
    timeout = status.get("video_timeout_max_seconds")
    if type(version) is not int or version < 28 or timeout != 1800:
        raise RuntimeError("QODER_WORKER_UPGRADE_NOT_VERIFIED")
    if status.get("busy") or status.get("login", {}).get("state") in ("starting", "waiting"):
        raise RuntimeError("QODER_WORKER_BUSY_NO_TEST_STARTED")
    if not status.get("available") or not status.get("video_inference") or not status.get("credit_ledger"):
        raise RuntimeError("QODER_WORKER_CAPABILITY_UNAVAILABLE")
    print("VIDEO_WORKER_VERIFIED " + json.dumps({"worker_version":version,"video_timeout_max_seconds":timeout}),flush=True)


def main():
    import argparse
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--confirm-two-paid-tests",action="store_true")
    group.add_argument("--confirm-one-paid-test",choices=[c[0] for c in CASES])
    group.add_argument("--cleanup-only",action="store_true")
    args=parser.parse_args()
    if args.cleanup_only:
        cleanup_test_lessons()
        return
    selected = CASES if args.confirm_two_paid_tests else [c for c in CASES if c[0]==args.confirm_one_paid_test]
    if not selected:
        raise SystemExit("Explicit test approval required")
    verify_worker_for_retest()
    groups=api("GET","/ai/groups").get("groups",{})
    model=groups.get("other",{})
    if not model.get("configured") or model.get("mode")!="qoder_cli":
        raise SystemExit("No configured Qoder video model; no inference started")
    if model.get("timeout_seconds") != 1800:
        raise SystemExit("VIDEO_MODEL_TIMEOUT_NOT_UPDATED; no inference started")
    # Print only validated identifiers; do not change configured model.
    info={k:v for k in ("model_id","reasoning_effort") if isinstance((v:=model.get(k)),str) and re.fullmatch(r"[A-Za-z0-9._:/-]{1,80}",v)}
    print("VIDEO_TEST_MODEL "+json.dumps(info),flush=True)
    # The preceding owner-authorized cleanup may already have removed the
    # old fixtures. Verify that before creating the two fresh test lessons.
    # Fail closed on ambiguity or linked user data, before any paid calls.
    cleanup_test_lessons(selected)
    results=[case(c) for c in selected]
    print("FIRST_PASS_SUMMARY "+json.dumps({"tested":len(results),"rendered":sum(r["status"]=="rendered" for r in results),"first_pass":sum(r["first_pass"] for r in results)}),flush=True)
    if not all(r["first_pass"] for r in results):
        raise SystemExit(1)

if __name__=="__main__":
    main()
