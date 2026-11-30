"""Dependency-free static tests for the staged video prompt overlay."""
import ast
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "vendor/video-overlay/app/backend/src/weiguang_backend"
SPEC = importlib.util.spec_from_file_location("video_prompt_bundle", OVERLAY / "pipeline/prompt_bundle.py")
bundle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bundle)

def test_overlay_python_syntax():
    for path in OVERLAY.rglob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

def test_fixed_rules_and_example_index():
    assert len(bundle.SHARED) == 13
    assert len(set(bundle.SHARED)) == 13
    shared = bundle.shared_specs()
    assert "静态校验" in shared and "防重叠" in shared
    entries = json.loads((bundle.PROMPTS_DIR / "examples/index.json").read_text())
    assert len({rec["id"] for rec in entries}) == len(entries)
    for rec in entries:
        assert (bundle.PROMPTS_DIR / "examples" / rec["path"]).is_file()

def test_deterministic_example_selection_and_snapshot(tmp_path):
    src = SimpleNamespace(question_meta={"tags":["极限","泰勒公式"]},problem="求极限",reference_solution="泰勒展开",source_sha256="a"*64)
    directory = tmp_path / "candidate"
    system = bundle.snapshot(src, "题源", directory)
    snap = json.loads((directory / "prompt_snapshot.json").read_text())
    assert snap["system"] == system
    assert snap["user_json"] == "题源"
    assert "A01" in {x["id"] for x in snap["examples"]}
    assert "A04" not in {x["id"] for x in snap["examples"]}
    assert bundle.repair_system(directory, "实际错误") == snap["repair_system"]
    assert bundle.snapshot(src, "题源", directory) == system

def test_no_match_and_budget():
    fixed = bundle.shared_specs()
    assert bundle.choose_examples({}, "", "", fixed, "题源") == (fixed, [])
    with pytest.raises(RuntimeError, match="VIDEO_PROMPT_BUDGET_EXCEEDED"):
        bundle.ensure_budget(fixed, "题"*50000)


def test_all_complete_example_drafts_are_python_syntax():
    entries = json.loads((bundle.PROMPTS_DIR / "examples/index.json").read_text())
    assert len(entries) == 64
    assert len([r for r in entries if r["kind"] == "complete"]) == 22
    assert len([r for r in entries if r.get("scope") == "with_proof"]) == 6
    assert len([r for r in entries if r.get("scope") == "without_proof"]) == 6
    assert len([r for r in entries if r.get("scope") == "knowledge"]) == 10
    for item in entries:
        if item["kind"] != "complete":
            continue
        body = (bundle.PROMPTS_DIR / "examples" / item["path"]).read_text()
        import re
        blocks = re.findall(r"```python title=scene_\d+\n(.*?)```", body, re.S)
        assert blocks
        for code in blocks:
            ast.parse(code)


def test_opening_does_not_depend_on_exam_provenance():
    text = (bundle.PROMPTS_DIR / "shared/02_opening_reading.md").read_text()
    assert "不得依赖或主动播报试卷来源" in text
    assert "不强制开场白" in text
    example = (bundle.PROMPTS_DIR / "examples/teaching/B01_opening.md").read_text()
    assert "郑州大学" not in example


def test_job_snapshot_does_not_reread_changed_prompt(monkeypatch,tmp_path):
    source=SimpleNamespace(question_meta={},problem="题",reference_solution="解析",source_sha256="b"*64)
    pinned=bundle.capture_rules({},source.problem,source.reference_solution,"题源")
    monkeypatch.setattr(bundle,"JOB_RULES_PROVIDER",lambda:pinned)
    monkeypatch.setattr(bundle,"shared_specs",lambda: (_ for _ in ()).throw(AssertionError("reread")))
    assert bundle.snapshot(source,"题源",tmp_path)==pinned["system"]
    assert bundle.editor_rules()==pinned["editor_system"]


def test_research05_knowledge_error_rules_and_approved_examples():
    # The original example IDs and selection count remain stable.
    question = bundle.shared_specs("question")
    knowledge = bundle.shared_specs("knowledge")
    course = bundle.knowledge_rules("with_proof")
    assert question.count("## 通用知识点讲解与复用") == 1
    assert knowledge.count("## 通用知识点讲解与复用") == 1
    assert "按原文顺序完整连贯朗读" in knowledge
    for scope in (question, knowledge):
        assert "必要推理与提醒的区别" in scope
        assert "实际风险" in scope
    assert "知识讲解与关联例题的深度分配" in course
    assert "不得另行生成、搜索其他题" in course
    for tag, problem, expected, evidence in (
        ("泰勒", "求极限", "A01", r"\ln(1+x)-x"),
        ("分部积分", "不定积分", "A02", r"\int x^2\ln x"),
    ):
        rules = bundle.capture_rules({"tags":[tag]}, problem, tag, "题源")
        assert expected in {item["id"] for item in rules["examples"]}
        assert evidence in rules["system"]
        assert "首次实际应用完成" in rules["repair_system"]
        assert "首次实际应用完成" in rules["editor_system"]
    assert "二阶项" in bundle.entry("examples/complete/A01_limit.md")
    assert "A02_constant" in bundle.entry("examples/complete/A02_integral.md")


def test_research05_adaptive_guidance_and_multi_knowledge():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "所有例题必须在完整读题之后、正式计算或证明之前进行思维引导" in shared
        assert "简单题一句话" in shared
        assert "为什么这样做、如何想到以及具体构造依据" in shared
        assert "主线连等与分项推导" in shared
        assert "不能在未证存在时" in shared
        assert "不强制用于所有题" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "极限", "泰勒", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "必需的解题前引导" in rules[key]
            assert "主线连等与分项推导" in rules[key]
    assert "递进、并列、主辅、交叉调用和条件分支" in bundle.shared_specs("question")
    for typ in ("with_proof", "without_proof"):
        scope = bundle.knowledge_rules(typ)
        assert "每道关联或自拟例题均须" in scope
        assert "必要思维引导" not in scope
    guidance = bundle.entry("examples/teaching/B03_guidance.md")
    assert "简单极限" in guidance and "复杂极限" in guidance
    aligned = bundle.entry("examples/teaching/B05_aligned.md")
    assert "三项有限极限均已证存在" in aligned
    assert "综合积分" in aligned


def test_research06_1_math_task_route_is_shared_and_source_bound():
    for business in ("question", "knowledge"):
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "极限", "泰勒", "题源")
        for key in ("system", "repair_system", "editor_system"):
            prompt = rules[key]
            assert "数学任务识别与教学路径选择" in prompt
            assert "不强制唯一归类" in prompt
            assert "不因教学模板、动画形式或示例匹配而擅自更换核心解法" in prompt
            assert "所有例题必须在完整读题之后、正式计算或证明之前进行思维引导" in prompt
    assert "题库单选、多选、综合题是管理分类" in bundle.shared_specs("question")
    for typ in ("with_proof", "without_proof"):
        assert "不因路径选择改变含证明与无证明课程的范围" in bundle.knowledge_rules(typ)
    example = bundle.entry("examples/teaching/B03_guidance.md")
    assert "若推荐泰勒" in example and "若推荐洛必达" in example


def test_research06_2_route_combination_preserves_main_goal():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "教学路径组合与自适应组织" in shared
        assert "简单题不刻意拆分" in shared
        assert "不把每次路径切换都变成独立思维引导" in shared
        assert "各局部任务的结论必须按数学依据回归主线" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "二重积分", "积分区域 对称性", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "教学路径组合与自适应组织" in rules[key]
            assert "主线与局部任务衔接" in rules[key]
    sample = bundle.entry("examples/teaching/B12_integral_scan.md")
    assert "公共边界面积为零" in sample
    assert "Jacobian 绝对值为 1" in sample
    assert "=1/6" in sample


def test_research06_3_reasoning_dependencies_and_subgoals():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "数学推理依赖与子目标规划" in shared
        assert "不强制逆向分析" in shared
        assert "简单题直接联系条件与目标" in shared
        assert "逆向探索中的待证结论不得当作已知依据" in shared
        assert "不跨分支误用局部结论" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "矩阵高次幂", "特征值 矩阵 对角化", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "数学推理依赖与子目标规划" in rules[key]
            assert "推理依赖与中间结论的合法调用" in rules[key]
    sample = bundle.entry("examples/teaching/B08_matrix.md")
    assert "矩阵高次幂" in sample
    assert "AP=P" in sample
    assert "3^n+1&3^n-1" in sample


def test_research06_4_construct_motivation_and_validity():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "关键数学变形与构造的形成过程" in shared
        assert "基础运算、常规变形和关键构造" in shared
        assert "不在公布构造后才补理由" in shared
        assert "构造后的正式推导与合法性" in shared
        assert "不偏离可信推荐解析" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "证明", "辅助函数 罗尔定理", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "关键数学变形与构造的形成过程" in rules[key]
            assert "构造后的正式推导与合法性" in rules[key]
    guide = bundle.entry("examples/teaching/B03_guidance.md")
    assert "不强制将换元引导另设一幕" in guide
    assert "不需要独立分项计算" in guide or "误当成需要独立分项计算" in guide
    proof = bundle.entry("examples/teaching/B20_proof.md")
    assert "这只是目标，不是已知" in proof
    assert "F(0)=f(0)=0=F(1)" in proof


def test_research06_5_classification_and_constraints():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "分类与多约束的思维引导" in shared
        assert "分类讨论与多约束求解" in shared
        assert "不因出现参数、绝对值、分段函数或多个约束而机械分类" in shared
        assert "同时满足取交集" in shared
        assert "临界值、退化情况及特殊参数" in shared
        assert "最后统一汇总全部合法结果" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "含参极限", "分类讨论 绝对值", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "分类与多约束的思维引导" in rules[key]
            assert "分类讨论与多约束求解" in rules[key]
    sample = bundle.entry("examples/teaching/B04_knowledge_classification.md")
    assert "a\\ne1" in sample
    assert "(-1,2)" in sample
    assert "a>\\sqrt2-1" in sample


def test_research06_6_choice_routes_and_option_knowledge():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "选择题差异化讲解与选项知识点" in shared
        assert "不强制分析其他选项" in shared
        assert "多选题必须对全部选项建立充分的数学判断依据" in shared
        assert "判定方法及本选项对应关系" in shared
        assert "反例需满足的条件及构造方向" in shared
        assert "区分命题正误与是否被选中" in shared
        assert "数学依据充分建立后才标记" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "多选题", "可逆 矩阵 对角化", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "选择题差异化讲解与选项知识点" in rules[key]
    for typ in ("with_proof", "without_proof"):
        assert "关联或自拟选择题遵循公共选择题差异化讲解" in bundle.knowledge_rules(typ)
    sample = bundle.entry("examples/teaching/B16_choices.md")
    assert "计算型单选" in sample
    assert "几何重数等于代数重数" in sample
    assert "n-1" in sample
    assert "n=1" in sample


def test_research06_7_subquestion_guidance_knowledge_and_inheritance():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "多小问的整体与局部思维引导" in shared
        assert "每个小问正式求解前必须有针对当前设问的思维引导" in shared
        assert "多小问关联、知识点与结论继承" in shared
        assert "每个小问涉及尚未讲解的核心知识点时，必须" in shared
        assert "不把一问的特殊假设无依据地推广到其他小问" in shared
        assert "没有新核心知识时不硬凑知识点模块" in shared
        assert "全题保持一致" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "多小问综合题", "导数 单调性 证明", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "多小问的整体与局部思维引导" in rules[key]
            assert "多小问关联、知识点与结论继承" in rules[key]
    for typ in ("with_proof", "without_proof"):
        assert "关联或自拟多小问例题同样遵循" in bundle.knowledge_rules(typ)
    sample = bundle.entry("examples/teaching/B15_subquestions.md")
    assert "第一问引导" in sample and "第二问引导" in sample and "第三问引导" in sample
    assert "本问没有新核心知识" in sample
    assert "新核心方法" in sample


def test_research06_8_visual_teaching_purpose_and_mathematical_use():
    for business in ("question", "knowledge"):
        shared = bundle.shared_specs(business)
        assert "数形结合与图像教学用途" in shared
        assert "代数推导已足够清楚时不强行画图" in shared
        assert "探索性观察可先出现" in shared
        assert "转化为规范数学表达式" in shared
        assert "图像不代替必要的公式、推导与严格证明" in shared
        assert "不以特殊图形、有限采样或低维示意证明一般结论" in shared
        meta = {"source_context": {"business_type": business, "teaching_type": "with_proof"}}
        rules = bundle.capture_rules(meta, "二重积分换序", "积分区域 图像", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "数形结合与图像教学用途" in rules[key]
    scan = bundle.entry("examples/teaching/B12_integral_scan.md")
    assert "满足相应可积及换序条件" in scan
    assert r"y\le x\le\sqrt y" in scan
    plot = bundle.entry("examples/teaching/B10_plot.md")
    assert "有限的左右导数均存在且相等" in plot
    assert "不强行画对数曲线" in plot


def test_research06_9_summary_transfer_and_scope_isolation():
    question = bundle.shared_specs("question")
    assert "教学路径收束与方法迁移" in question
    assert "不在总结阶段首次补充正式推导中遗漏的必要数学依据" in question
    assert "恢复完整原题" in question
    for typ in ("with_proof", "without_proof", "auto"):
        meta = {"source_context": {"business_type": "knowledge", "teaching_type": typ}}
        rules = bundle.capture_rules(meta, "知识单元", "分部积分 方法", "题源")
        for key in ("system", "repair_system", "editor_system"):
            assert "教学路径收束与方法迁移（知识单元）" in rules[key]
            assert "恢复完整原题" not in rules[key]
            assert "无证明课程不新增正式证明" in rules[key]
    rules = bundle.capture_rules({}, "积分", "换元 分部积分", "题源")
    for key in ("system", "repair_system", "editor_system"):
        assert "教学路径收束与方法迁移" in rules[key]
        assert "教学路径收束与方法迁移（知识单元）" not in rules[key]
    assert "不是固定的三步积分法" in bundle.entry("examples/teaching/B18_summary.md")
    assert "无证明课程仅总结" in bundle.entry("examples/knowledge/teaching/F10.md")


def test_final_prompt_budgets_and_scope_isolation():
    entries = json.loads((bundle.PROMPTS_DIR / "examples/index.json").read_text())
    by_id = {rec["id"]: rec for rec in entries}
    all_tags = sorted({keyword for rec in entries for keyword in rec["keywords"]})
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        context = {"business_type": business, "teaching_type": typ}
        base = bundle.capture_rules({"source_context": context}, "", "", "题源")
        assert base["examples"] == []
        for variant in [base, *base.get("resolved_scopes", {}).values()]:
            for key in ("system", "repair_system", "editor_system"):
                if key in variant:
                    bundle.ensure_budget(variant[key], "题源")
        meta = {"source_context": context, "tags": all_tags}
        selected = bundle.capture_rules(meta, "", "", "题源")
        assert selected == bundle.capture_rules(meta, "", "", "题源")
        bundle.ensure_budget(selected["system"], "题源")
        counts = {"complete": 0, "teaching": 0, "technical": 0}
        ids = [item["id"] for item in selected["examples"]]
        assert ids and len(ids) == len(set(ids))
        for ident in ids:
            rec = by_id[ident]
            counts[rec["kind"]] += 1
            scope = rec.get("scope", "question" if rec["kind"] == "complete" else "shared")
            if business == "question":
                assert scope in {"question", "shared"}
            else:
                assert scope in {"shared", "knowledge", typ}
                assert ident not in {"B01", "B02", "B03", "B04", "B15", "B16", "B17", "B18"}
            assert len(next(item["sha256"] for item in selected["examples"] if item["id"] == ident)) == 64
        assert counts["complete"] <= 1
        assert counts["teaching"] <= 3
        assert counts["technical"] <= 2
        assert selected["repair_system"] == base["repair_system"]
        assert selected["editor_system"] == base["editor_system"]

def test_research12_guidance_board_and_optional_summary():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        meta = {"source_context": {"business_type": business, "teaching_type": typ}}
        rules = bundle.capture_rules(meta, "", "", "题源")
        for variant in [rules, *rules.get("resolved_scopes", {}).values()]:
            for key in ("system", "repair_system", "editor_system"):
                if key not in variant:
                    continue
                prompt = variant[key]
                assert "必须有简洁可见的思维引导板书及对应口播" in prompt
                assert "不能仅口播、仅高亮题干或仅显示字幕" in prompt
                assert "每个小问正式求解前必须有针对当前设问的思维引导板书及口播" in prompt
                assert "必需的思维引导、核心知识及关键推导仍须按对应公共规则板书" in prompt
                assert "核心知识通过板书与口播" in prompt
                assert "可仅口播或配合题干高亮" not in prompt
                assert "完整题干、全部条件、选项和小问在本题讲解全程保留" in prompt
                if business == "question":
                    assert "简单题无额外迁移价值时直接自然结束" in prompt
                else:
                    assert "简单题无额外迁移价值时直接自然结束" not in prompt
                    assert "教学路径收束与方法迁移（知识单元）" in prompt
                bundle.ensure_budget(prompt, "题源")
    assert "所有必需引导均须有对应板书" in bundle.entry("examples/teaching/B03_guidance.md")
    assert "不强制总结" in bundle.entry("examples/teaching/B18_summary.md")

def test_runtime_notes_replace_unverified_code_and_are_complete():
    records = json.loads(bundle.entry("examples/index.json"))
    notes = json.loads(bundle.entry("examples/runtime_notes.json"))
    assert set(notes) == {r["id"] for r in records}
    assert all(note.strip() and " ```python" not in note and "class " not in note for note in notes.values())
    rules = bundle.capture_rules({"tags": ["泰勒"]}, "求极限", "泰勒展开", "题源")
    assert "A01" in {x["id"] for x in rules["examples"]}
    assert "非代码模板" in rules["system"]
    assert "class A01Lesson" not in rules["system"]
    assert "matrix_chain(" not in rules["system"]
    assert "线代—" not in rules["system"]
    matrix = bundle.capture_rules({"tags": ["矩阵"]}, "矩阵", "初等行变换", "题源")
    assert "matrix_chain(" in matrix["system"]
    assert "线代—" in matrix["system"]
    assert "integral_area_with_sweep(" not in matrix["system"]
    empty = bundle.capture_rules({"source_context": {"source_name": "泰勒积分矩阵"}}, "证明", "计算", "题源")
    assert empty["examples"] == []

def test_narrow_operations_are_pinned_and_keep_full_edit_contract(monkeypatch, tmp_path):
    rules = bundle.capture_rules({}, "", "", "题源")
    assert len(rules["static_repair_system"]) < len(rules["repair_system"])
    assert len(rules["voice_editor_system"]) < len(rules["editor_system"])
    assert "仅调整具体技术错误及其必要依赖" in rules["static_repair_system"]
    assert "静态校验只检查语法" in rules["static_repair_system"]
    assert "tts_text" in rules["voice_editor_system"]
    assert "NO_MATCH" in rules["voice_editor_system"]
    monkeypatch.setattr(bundle, "JOB_RULES_PROVIDER", lambda: rules)
    assert bundle.editor_rules(voice_only=True) == rules["voice_editor_system"]
    assert bundle.editor_rules() == rules["editor_system"]
    (tmp_path / "prompt_snapshot.json").write_text(json.dumps(rules), encoding="utf-8")
    assert bundle.repair_system(tmp_path, "错误", static_only=True) == rules["static_repair_system"]
    assert bundle.repair_system(tmp_path, "错误") == rules["repair_system"]

def test_caption_and_first_generation_technical_rules():
    caption = bundle.entry("shared/11_caption_sync.md")
    assert "优先分段而非缩小字号" in caption
    assert "禁止额外公式行" in caption
    technical = bundle.entry("shared/13_manim_technical.md")
    assert "输出前在本次生成内部完成，不另调用模型" in technical
    assert "不另调用模型" in technical

def test_runtime_diagnostic_preserves_error_code_and_traceback(tmp_path):
    path = OVERLAY / "pipeline/runtime_render_repair.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    definition = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_diagnostic")
    namespace = {"Path": Path}
    exec(compile(ast.Module(body=[definition], type_ignores=[]), str(path), "exec"), namespace)
    work = tmp_path / "work"
    work.mkdir()
    for index in range(3):
        (work / f"scene_{index:02d}.error.log").write_text("x"*20000+"\nValueError: final traceback", encoding="utf-8")
    result = namespace["_diagnostic"](tmp_path, RuntimeError("SCENE_RENDER_FAILED: scene_01"))
    assert result.startswith("SCENE_RENDER_FAILED: scene_01")
    assert result.endswith("ValueError: final traceback")
    assert len(result) <= 12000


def test_cue_parameter_normalization_preserves_math_and_other_source():
    spec = importlib.util.spec_from_file_location("cue_normalization", OVERLAY / "pipeline/cue_normalization.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    original = r'''class Example(AuthoredScene):
    def construct(self):
        self.start_cue("s1_read", "现在看题。", "", caption_math="", tts_text="", caption_text="")
        self.end_cue("s1_read")
        self.start_cue("s2", "公式不变。", caption_math="", pause_before_seconds=0.4)
        self.end_cue("s2")
        self.start_cue("s3", "下一步。")
        self.end_cue("s3")
        self.start_cue("s4", "公式是 x。", "", caption_math=r"x^2", tts_text="公式是 x。")
        self.end_cue("s4")
        self.add(MathTex(r"\frac{1}{x}"))
'''
    fixed, count = mod.normalize_cue_source(original)
    assert count == 4
    calls = [n for n in ast.walk(ast.parse(fixed))
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "start_cue"]
    assert [len(c.args) for c in calls] == [3, 3, 3, 3]
    assert [c.args[2].value for c in calls] == ["", "", "", "x^2"]
    assert not calls[0].keywords
    assert calls[1].keywords[0].arg == "pause_before_seconds"
    assert calls[3].keywords[0].arg == "tts_text"
    assert r'self.add(MathTex(r"\frac{1}{x}"))' in fixed
    assert mod.normalize_cue_source(fixed) == (fixed, 0)
    for bad in ('"x", caption_math="y"', '"", caption_math=formula', '"", unexpected=1'):
        code = 'class C(AuthoredScene):\n    def construct(self):\n        self.start_cue("x", "说明", '+bad+')\n'
        assert mod.normalize_cue_source(code) == (code, 0)


def test_static_repair_targets_and_latest_draft(tmp_path):
    import re
    path = OVERLAY / "pipeline/scene_repair_support.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {"_failed_scenes", "_signature", "merge_static_repair", "_current_sources"}
    module = ast.Module(body=[node for node in tree.body
                              if isinstance(node, ast.FunctionDef) and node.name in names],
                        type_ignores=[])
    namespace = {"Path": Path, "re": re, "json": json}
    exec(compile(module, str(path), "exec"), namespace)
    previous = {"scene_02": "original2", "scene_01": "original1"}
    errors = ["[scene_01] SCENE_CUE_INVALID: bad option"]
    merge = namespace["merge_static_repair"]
    assert merge(previous, [("", "candidate2")], errors) == [
        ("scene_02", "original2"), ("scene_01", "candidate2")]
    for blocks in ([], [("scene_02", "unrelated")], [("scene_01", "a"), ("scene_01", "b")]):
        with pytest.raises(ValueError):
            merge(previous, blocks, errors)
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "scene_01.py").write_text("candidate2")
    (draft / "scene_02.py").write_text("original2")
    (draft / "order.json").write_text(json.dumps(["scene_02", "scene_01"]))
    old = tmp_path / "scenes"
    old.mkdir()
    (old / "scene_01.py").write_text("stale")
    latest = namespace["_current_sources"](tmp_path)
    assert list(latest.items()) == [("scene_02", "original2"), ("scene_01", "candidate2")]
    assert merge(latest, [("scene_01", "candidate3")], errors)[-1] == ("scene_01", "candidate3")
    assert namespace["_signature"](["error: " + "a"*80 + "1"]) != namespace["_signature"](["error: " + "a"*80 + "2"])


def test_narrow_static_repair_has_real_cue_contract():
    rules = bundle.capture_rules({}, "题", "解析", "题源")
    for key in ("system", "repair_system", "static_repair_system", "editor_system"):
        assert "严禁再传 caption_math=" in rules[key]
        assert "可选关键字仅 caption_text、tts_text、pause_before_seconds" in rules[key]
        assert "禁止额外公式行" in rules[key]


def test_board_helper_repairs_are_narrow_and_preserve_other_animations():
    spec = importlib.util.spec_from_file_location("cue_normalization", OVERLAY / "pipeline/cue_normalization.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    original = '''from animation_engine.code.board_kit import math_axes_box as axes_box, highlight_clause
class Example(AuthoredScene):
    def construct(self):
        axes, group = axes_box([-1, 1], [-2, 2], width=4, height=3)
        self.play(highlight_clause(self, group))
        self.play(highlight_clause(self, group), run_time=1)
        self.play(FadeIn(group))
'''
    fixed, count = mod.normalize_board_helper_source(original)
    assert count == 2
    assert "x_length=4, y_length=3" in fixed
    assert "\n        highlight_clause(self, group)\n" in fixed
    assert "self.play(highlight_clause(self, group), run_time=1)" in fixed
    assert "self.play(FadeIn(group))" in fixed
    assert mod.normalize_board_helper_source(fixed) == (fixed, 0)
    conflicting = original.replace("width=4, height=3", "width=4, x_length=5, height=3")
    fixed, count = mod.normalize_board_helper_source(conflicting)
    assert count == 1
    assert "width=4, x_length=5, height=3" in fixed


def test_supplementary_caption_uses_horizontal_layout():
    path = ROOT / "vendor/video-overlay/app/animation_engine/src/animation_engine/speech/spoken_captions.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    frame = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_caption_frame")
    branch = next(n for n in frame.body if isinstance(n, ast.If) and ast.unparse(n.test) == "math and kind != 'math'")
    text = ast.unparse(branch)
    assert ".arrange(RIGHT," in text
    assert ".arrange(DOWN," not in text
    assert "split_mixed_caption(display)" in text


def test_public_render_diagnostic_has_actual_location_but_no_private_data():
    path=OVERLAY/"pipeline/runtime_render_repair.py"
    tree=ast.parse(path.read_text())
    nodes=[n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name=="public_render_diagnostic") or (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="_SCENE_NAME_RE" for t in n.targets))]
    import re
    ns={"re":re}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),"exec"),ns)
    msg=ns["public_render_diagnostic"]('SCENE_RENDER_FAILED: scene_02\n  File "/private/secret/scene_02.py", line 86\nEngineError: LAYOUT_DERIVATION_TOO_TALL: secret-key')
    assert "推导区域高度不足" in msg and "scene_02.py 第 86 行" in msg and "EngineError" in msg
    assert "secret" not in msg and "/private" not in msg


def test_simple_fraction_normalization_does_not_guess_math():
    import importlib.util
    spec=importlib.util.spec_from_file_location("fraction_norm", OVERLAY/"pipeline/cue_normalization.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    source=r'''from manim import *
class Demo(AuthoredScene):
    def construct(self):
        a=MathTex(r"\ln(x/2026)")
        b=MathTex("1/6")
        c=MathTex("a/b/c")
        d=MathTex("x^2/3")
        e=MathTex("2x/3")
        f=Text("x/2026")
        g=mixed_text(("m","(t/2)"))
'''
    fixed,count=mod.normalize_simple_fraction_source(source)
    assert count==3
    values=[n.value for n in ast.walk(ast.parse(fixed)) if isinstance(n,ast.Constant) and isinstance(n.value,str)]
    assert r"\ln(\frac{x}{2026})" in values
    assert r"\frac{1}{6}" in values
    assert r"(\frac{t}{2})" in values
    for untouched in ("a/b/c","x^2/3","2x/3","x/2026"):
        assert untouched in values
    assert mod.normalize_simple_fraction_source(fixed)==(fixed,0)

def test_video_repair_call_budget_is_shared():
    root=OVERLAY/"pipeline"
    assert "MAX_ROUNDS = 2" in (root/"scene_repair_support.py").read_text()
    assert "MAX_RUNTIME_REPAIRS = 1" in (root/"runtime_render_repair.py").read_text()
    text=(OVERLAY/"services/stages/render.py").read_text()
    assert 'len(generation_attempts) >= 2' in text
    assert "RUNTIME_REPAIR_BUDGET_EXHAUSTED" in text
