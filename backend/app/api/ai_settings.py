from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import current_user

router=APIRouter(prefix="/ai-settings",dependencies=[Depends(current_user)])

@router.get("/cover-drafts/{ident}")
def cover_draft(ident:str,db:Session=Depends(get_db)):
    from app.api import studio
    from fastapi import HTTPException
    r=studio.existing(db,ident,"work")
    if r.archived or r.data.get("category")!="cover":
        raise HTTPException(404,"封面草稿不存在")
    return studio.public(r)
