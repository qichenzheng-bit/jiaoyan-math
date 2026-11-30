"""Static regression tests for consolidated teaching rules and scoped prompts."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "vendor/video-overlay/app/backend/src/weiguang_backend"
SPEC = importlib.util.spec_from_file_location("consolidated_prompt_bundle", OVERLAY / "pipeline/prompt_bundle.py")
bundle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bundle)


def test_common_knowledge_is_loaded_once_in_each_business():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        meta = {"source_context": {"business_type": business, "teaching_type": typ}}
        rules = bundle.capture_rules(meta, "", "", "题源")
        for key in ("system", "repair_system", "editor_system"):
            prompt = rules[key]
            assert prompt.count("## 通用知识点讲解与复用") == 1
            assert "首次实际应用完成" in prompt
            assert "每个小问涉及尚未讲解的核心知识点时，必须" in prompt
            assert "多选题必须对全部选项建立充分的数学判断依据" in prompt
            assert "生成前自查" not in prompt
            assert "恢复完整原题" in prompt if business == "question" else "恢复完整原题" not in prompt
            assert "静态校验" in prompt
        assert len(rules["system"].encode("utf-8")) < 40000


def test_generation_is_not_a_new_review_stage():
    assert "不新增数学或教学质量审核" in bundle.entry("manim_repair.md")
    assert "静态校验只检查语法" in bundle.entry("shared/13_manim_technical.md")


def test_research07_layout_and_full_question_rules():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        for key in ("system", "repair_system", "editor_system"):
            prompt = rules[key]
            assert prompt.count("## 07.1 自适应布局决策") == 1
            assert "推导区域整体居中、内部对齐" in prompt
            assert "完整题干、全部条件、选项和小问在本题讲解全程保留" in prompt
            assert "不固定左右比例" in prompt
            assert "原题附图忠实保留，读题时可以直接完整展示" in prompt
            assert "不逐行分别居中" in prompt
    sample = bundle.entry("examples/complete/A10_multi_question.md")
    assert "VGroup(l1, l2, l3)" in sample
    assert "Transform(full_stem, stem_p1)" in sample
    assert "FadeOut(l3)" not in sample
    assert "VGroup(l1, l3)" not in sample
