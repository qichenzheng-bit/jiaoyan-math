"""Compatibility hooks for callers; no user memory or prompt settings are read.
Trusted teaching instructions live in the release's skills and business modules.
"""
from fastapi import HTTPException

def context(db,user,scope):
    return ""

def work_context(db,user):
    return ""

def video_supplement(db,user,*,business="question",teaching_type="auto"):
    if business not in ("question","knowledge"):
        raise HTTPException(422,"未知视频类型")
    if teaching_type not in ("auto","with_proof","without_proof"):
        raise HTTPException(422,"未知知识单元讲解类型")
    result={"text":"","revision":0}
    if business=="knowledge" and teaching_type=="auto":
        result["resolved_supplements"]={"with_proof":"","without_proof":""}
    return result
