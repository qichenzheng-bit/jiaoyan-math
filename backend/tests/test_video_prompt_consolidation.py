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
        bundle.ensure_budget(rules["system"], "题源")


def test_generation_is_not_a_new_review_stage():
    assert "不新增数学或教学质量审核" in bundle.entry("manim_repair.md")
    assert "静态校验只检查语法" in bundle.entry("shared/13_manim_technical.md")


def test_research07_layout_and_full_question_rules():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        for key in ("system", "repair_system", "editor_system"):
            prompt = rules[key]
            assert prompt.count("## 自适应布局决策") == 1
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


def test_research07_visual_decision_layers_and_drawing():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        for key in ("system", "repair_system", "editor_system"):
            prompt = rules[key]
            for title in ("## 数学图像使用决策", "## 数学图像语义分层",
                          "## 数学图像绘制与标注"):
                assert prompt.count(title) == 1
            for rule in ("代数推导已足够清楚时不强行画图", "不强制建立全部层级",
                         "原题静态附图可作完整底图", "间断区间分别绘制", "正确区分空心与实心端点",
                         "动态全过程也应避免碰撞", "不以特殊图形、有限采样或低维示意证明一般结论"):
                assert rule in prompt
        bundle.ensure_budget(rules["system"], "题源")
    assert "不跨越零点绘制" in bundle.entry("examples/teaching/B10_plot.md")
    assert "不重画坐标系与边界" in bundle.entry("examples/teaching/B12_integral_scan.md")
    assert "不从投影外观推出未证结论" in bundle.entry("examples/teaching/B19_spatial_projection.md")
    assert "不是任意曲线与文字的精确碰撞求解器" in bundle.entry("examples/teaching/B11_label_clearance.md")


def test_research07_dynamics_views_state_and_static_boundary():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        variants = [rules]
        variants.extend(rules.get("resolved_scopes", {}).values())
        for variant in variants:
            for key in ("system", "repair_system", "editor_system"):
                if key not in variant:
                    continue
                prompt = variant[key]
                for title in ("## 数学图像动态演示", "## 图像迁移与数学视图转换",
                              "## 图像状态保留、隐藏与恢复", "## 布局技术约束与空间不足处理"):
                    assert prompt.count(title) == 1
                for rule in ("关联对象由统一数学参数驱动", "关键状态留足观察时间",
                             "禁止将无连续数学对应的视图随意形变", "不引用前一场景局部变量",
                             "隐藏策略不得删除题干、条件、选项或小问", "不叠加重复 updater",
                             "静态校验不能准确判定实际视觉碰撞", "不新增渲染前视觉审核",
                             "正式执行时按需使用的诊断"):
                    assert rule in prompt
        bundle.ensure_budget(rules["system"], "题源")
    assert "不依赖未验证的相机接口" in bundle.entry("examples/technical/C11_native_plot.md")
    assert "不试渲染" in bundle.entry("examples/technical/C08_layout_watch.md")
    assert "不重复绘制已建立的图" in bundle.entry("examples/technical/C10_scene_restore.md")
    assert "不恢复无用历史对象" in bundle.entry("examples/technical/C10_scene_restore.md")
    assert "仅调整具体技术错误及其必要依赖" in bundle.entry("manim_repair.md")


def test_research07_review_keeps_hard_rules_consistent():
    opening = bundle.entry("shared/02_opening_reading.md")
    layout = bundle.entry("shared/09_layout_transition.md")
    visual = bundle.entry("shared/08_math_visualization.md")
    summary = bundle.entry("shared/12_summary.md")
    assert "公共规范高于参考示例" in bundle.entry("shared/01_teacher_role.md")
    assert "开场按公共完整题干布局规则展示" in opening
    assert "完整题干、全部条件、选项和小问在本题讲解全程保留" in layout
    assert "切幕不能解决题干自身过高的问题" in layout
    assert "上一幕末帧中保留对象的实际位置" in layout
    assert "首个相关有效 cue" in layout
    assert "不强制所有切幕添加动画" in layout
    assert "不在 cue 外播放" in bundle.entry("examples/technical/C10_scene_restore.md")
    assert "原题附图若是唯一条件载体，不得整体隐藏" in visual
    assert "保持完整原题和全部选项/小问" in summary
    assert "非题干对象" in bundle.entry("examples/teaching/B13_erase.md")
    graph = bundle.entry("examples/complete/A03_graph.md")
    assert "fit_stem(stem_top, bounds)" in graph
    assert ".scale(0.70)" not in graph
    assert "x 大于 x 平方" in graph


def test_research07_knowledge_examples_retain_full_stems():
    for folder, prefix in (("with_proof", "D"), ("without_proof", "E")):
        for idx in range(1, 7):
            sample = bundle.entry(f"examples/knowledge/{folder}/{prefix}{idx:02}.md")
            scene = sample.split("```python title=scene_03", 1)[1].split("```", 1)[0]
            assert "line_1 = mixed_text" in scene or "line_1 = VGroup(mixed_text" in scene
            assert "完整题干在本题讲解中持续可见" in sample
    d02 = bundle.entry("examples/knowledge/with_proof/D02.md").split("```python title=scene_03", 1)[1].split("```", 1)[0]
    assert "FadeOut(line_1)" not in d02
    e02 = bundle.entry("examples/knowledge/without_proof/E02.md").split("```python title=scene_03", 1)[1].split("```", 1)[0]
    assert e02.index('self.end_cue("E02_3_1")') < e02.index("answer_1 = MathTex")
    assert e02.index('self.end_cue("E02_3_1a")') < e02.index("FadeOut(line_1)")


def test_research08_speech_and_cue_rules():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        variants = [rules, *rules.get("resolved_scopes", {}).values()]
        for variant in variants:
            for key in ("system", "repair_system", "editor_system"):
                if key not in variant:
                    continue
                prompt = variant[key]
                for title in ("## 教师自然口播与数学表达", "## 数学公式朗读规范",
                              "## 自适应教学节奏", "## 教学语句与口播锚点划分"):
                    assert prompt.count(title) == 1
                for rule in ("π→pie", "ln→lawn", "lg→log", "sin/cos/tan→sine/cosine/tangent",
                             "x_1 读 x 1", "a_ij 读 a i j", "纯读音微调只改 tts_text",
                             "不擅自改变系统TTS音色及语速参数", "不添加无意义填充台词",
                             "锚点结束不意味着清除板书或切换场景", "不新增时间控制协议"):
                    assert rule in prompt
                assert "π→pi，" not in prompt
        bundle.ensure_budget(rules["system"], "题源")
    sample = bundle.entry("examples/complete/A01_limit.md")
    assert "自然对数" not in sample
    assert 'tts_text="当 x 趋于零时，lawn' in sample
    assert sample.index('self.end_cue("A01_apply")') < sample.index('self.start_cue("A01_cancel"')
    assert 'self.end_cue("A01_cancel")' in sample
    speech = bundle.entry("examples/technical/C09_speech.md")
    assert "2πr" in speech and "pie" in speech and "x 1 等于零" in speech


def test_research08_synchronization_and_static_contract():
    titles = (
        "## 口播与板书同步",
        "## 口播与数学图像同步",
        "## 字幕生成与数学混排",
        "## 口播停顿与教学衔接",
        "## 口播、字幕与时间轴技术契约",
    )
    phrases = (
        "不提前展示未建立的推导及结论", "未讲完不擦除",
        "静态解释保持稳定", "引用对象保持可见",
        "默认 caption_math 传空字符串", "必要时用 caption_text",
        "不截断公式、上下标、范围、必要条件或否定关系",
        "优先分段而非缩小字号", "完整语义边界静默衔接",
        "按依赖继承完整题干", "不刻意控制情绪、重音或互动",
        "不执行TTS、不试渲染", "禁止 cue 嵌套",
        "不新增时间控制协议",
    )
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        for variant in [rules, *rules.get("resolved_scopes", {}).values()]:
            for key in ("system", "repair_system", "editor_system"):
                if key not in variant:
                    continue
                prompt = variant[key]
                for title in titles:
                    assert prompt.count(title) == 1
                for phrase in phrases:
                    assert phrase in prompt
                assert "## 08.9" not in prompt
        bundle.ensure_budget(rules["system"], "题源")
    assert "字幕" in bundle.entry("manim_repair.md")
    assert "不在 cue 外 play/wait" in bundle.entry("examples/technical/C03_timing.md")
    assert "不截断分式、上下标及适用条件" in bundle.entry("examples/technical/C09_speech.md")
    assert "不重画原区域" in bundle.entry("examples/teaching/B12_integral_scan.md")
    assert "静态恢复完整题干" in bundle.entry("examples/technical/C10_scene_restore.md")


def test_deduplicated_teaching_rules_keep_core_requirements():
    for business, typ in (("question", "auto"), ("knowledge", "with_proof"),
                          ("knowledge", "without_proof"), ("knowledge", "auto")):
        rules = bundle.capture_rules({"source_context": {"business_type": business, "teaching_type": typ}}, "", "", "题源")
        for variant in [rules, *rules.get("resolved_scopes", {}).values()]:
            for key in ("system", "repair_system", "editor_system"):
                if key not in variant:
                    continue
                prompt = variant[key]
                for phrase in (
                    "正式计算或证明之前进行思维引导",
                    "每个小问正式求解前必须有针对当前设问的思维引导",
                    "在执行前通过思维引导板书及口播说明为什么这样做、如何想到以及具体构造依据",
                    "必须有简洁可见的思维引导板书及对应口播",
                    "不能仅口播、仅高亮题干或仅显示字幕",
                    "融入原题或当前推导画面，不独立切幕",
                    "每个小问正式求解前必须有针对当前设问的思维引导板书及口播",
                    "首次实际使用前或使用处引入",
                    "首次实际应用完成",
                    "多选题必须对全部选项建立充分的数学判断依据",
                    "每个小问涉及尚未讲解的核心知识点时，必须",
                    "不以提醒替代",
                    "不以等号连接非等价命题",
                    "不把一问的特殊假设无依据地推广到其他小问",
                ):
                    assert phrase in prompt
                assert prompt.count("## 自适应深度") == 1
    assert "禁止将本题具体答案或计算式解释为有总结价值而残留" in bundle.entry("shared/12_summary.md")


def test_deduplicated_business_rules_preserve_lesson_scope():
    question = bundle.shared_specs("question")
    assert "题库单选、多选、综合题是管理分类" in question
    assert "知识单元本身是核心教学对象" not in question
    for typ in ("with_proof", "without_proof", "auto"):
        scoped = bundle.knowledge_rules(typ)
        for phrase in (
            "知识单元本身是核心教学对象",
            "存在关联题时必须从中选1～2道",
            "不得另行生成、搜索其他题",
            "无关联时自拟1～2道简单例题",
            "有关联但资料缺失，不得当作无关联",
            "每道关联或自拟例题均须完整大字展示、准确读题",
            "不因路径选择改变含证明与无证明课程的范围",
            "教学路径收束与方法迁移（知识单元）",
        ):
            assert phrase in scoped
        assert scoped.count("## 关联例题") == 1
        assert ("# 含证明专项" in scoped) == (typ != "without_proof")
        assert ("# 无证明专项" in scoped) == (typ != "with_proof")
    assert "以录入证明为依据，不擅自更换核心路径" in bundle.knowledge_rules("with_proof")
    assert "不擅自添加正式证明，允许帮助理解的解释性计算和公式变形" in bundle.knowledge_rules("without_proof")


def test_operation_contracts_match_explicit_and_resolved_knowledge_scopes():
    auto = bundle.capture_rules({"source_context": {"business_type": "knowledge", "teaching_type": "auto"}}, "", "", "题源")
    for typ in ("with_proof", "without_proof"):
        explicit = bundle.capture_rules({"source_context": {"business_type": "knowledge", "teaching_type": typ}}, "", "", "题源")
        resolved = bundle.resolve_pinned_scope(auto, typ)
        assert resolved["teaching_type"] == typ
        assert resolved["scope_sha256"] == explicit["scope_sha256"]
        for key in ("repair_system", "editor_system"):
            assert resolved[key] == explicit[key]
            assert "知识单元教学类型注释" in resolved[key]
            assert "不改变教学类型" in resolved[key] or "不改变其数学内容或教学类型" in resolved[key]
    question = bundle.capture_rules({}, "", "", "题源")
    for rules in (question, auto):
        assert "遵守当前生成、微调或修复入口的输出契约" in rules["system"]
        assert "输出代码时必须为完整可执行 Python 场景" in rules["editor_system"]
        assert "NO_MATCH" in rules["editor_system"]
        assert "仅调整具体技术错误及其必要依赖" in rules["repair_system"]
        assert "voice_only=true" in rules["editor_system"]
        assert "只输出规定的原生代码" not in rules["editor_system"]

 
def test_readable_derivation_and_clean_summary_contract():
    for business in ("question", "knowledge"):
        rules = bundle.capture_rules({"source_context": {"business_type": business}}, "", "", "题源")
        for key in ("system", "repair_system", "editor_system"):
            prompt = rules[key]
            assert "必须采用全宽单列" in prompt
            assert "按实际对象上、下边界计算净空" in prompt
            assert "centered_derivation(" in prompt
            assert "仅判断题型不算思维引导" in prompt
            assert "次要运算风险不得另设长段讲解" in prompt
            assert "非逐字复述可见板书" in prompt
            if business == "question":
                assert "先完整退场本题具体答案" in prompt
            bundle.ensure_budget(prompt, "题源")
    notes = bundle.entry("examples/runtime_notes.json")
    assert "先完整退场具体演算" in notes


def test_first_pass_planning_is_capacity_first_and_no_source_rewriting():
    layout=bundle.entry("shared/09_layout_transition.md")
    tech=bundle.entry("shared/13_manim_technical.md")
    assert "空间容量优先于连续书写" in layout
    assert "H = top_y - bottom_y" in layout
    assert "高分式先规划1–2行" in layout
    assert "程序不自动改写公式" in tech
    assert "高分式先按2–3行" not in tech
