from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from fastapi import HTTPException
from app.core import ai_preferences as prefs

def test_video_supplements_do_not_read_deleted_user_configuration():
    db=Mock()
    user=SimpleNamespace(id=1)
    for business,typ in (("question","auto"),("knowledge","with_proof"),("knowledge","without_proof")):
        assert prefs.video_supplement(db,user,business=business,teaching_type=typ)=={"text":"","revision":0}
    assert prefs.video_supplement(db,user,business="knowledge")["resolved_supplements"]=={"with_proof":"","without_proof":""}
    db.get.assert_not_called()
    with pytest.raises(HTTPException):
        prefs.video_supplement(db,user,business="invalid")
