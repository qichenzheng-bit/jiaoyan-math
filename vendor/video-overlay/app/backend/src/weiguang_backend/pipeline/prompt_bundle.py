"""Deterministic example selection; no extra AI call or chat context."""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "ai" / "prompts"
SHARED = ["01_teacher_role.md","02_opening_reading.md","03_thinking_guidance.md","04_knowledge.md","05_derivation.md","06_common_errors.md","07_math_writing.md","08_math_visualization.md","09_layout_transition.md","10_speech.md","11_caption_sync.md","12_summary.md","13_manim_technical.md"]
COMMON = [name for name in SHARED if name != "12_summary.md"]
LIMIT = 120000
# Reserve adapter supplement budget (32 KB) and bridge framing.
RESERVE = 34000
SEP = "\n\n---\n\n"
# Adapter binds this to the immutable DB snapshot for the current job.
JOB_RULES_PROVIDER = lambda: {}

def shared_specs(business="question"):
    if business not in {"question", "knowledge"}:
        raise ValueError("UNKNOWN_VIDEO_BUSINESS")
    files = SHARED if business == "question" else COMMON
    shared = SEP.join((PROMPTS_DIR / "shared" / name).read_text(encoding="utf-8").strip() for name in files)
    return shared + SEP + entry("question/scope.md") if business == "question" else shared

def knowledge_rules(teaching_type):
    common = entry("knowledge/common.md")
    if teaching_type in {"with_proof", "without_proof"}:
        return common + SEP + entry("knowledge/" + teaching_type + ".md")
    if teaching_type == "auto":
        return SEP.join([common, "以下两种专项互斥：仅当原文含实际证明或推导时选择含证明，否则选择无证明；证明略、概念说明、例题解析不属于证明。", entry("knowledge/with_proof.md"), entry("knowledge/without_proof.md")])
    raise ValueError("UNKNOWN_KNOWLEDGE_TEACHING_TYPE")

def entry(name):
    return (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()

def ensure_budget(system, user):
    if len(system.encode("utf-8")) + len(user.encode("utf-8")) + RESERVE > LIMIT:
        raise RuntimeError("VIDEO_PROMPT_BUDGET_EXCEEDED: 题源与必要规范超过视频提示词预算，不截断")

GENERIC_WORDS = {"证明", "极限", "积分", "计算", "推导", "综合", "方法", "定义", "条件", "图像", "公式", "代码", "场景", "答案", "结论", "应用", "例题", "总结", "布局", "函数", "知识单元", "选择题", "小问", "矩阵", "曲线", "题干", "符号", "性质"}
# Only teaching metadata participates in matching; provenance, user preferences,
# answer keys and unrelated source-context fields are not matching evidence.
MATCH_FIELDS = {"tags", "knowledge_tags", "knowledge_points", "knowledge_point", "main_tag", "subject", "question_type", "type", "difficulty", "title", "name", "knowledge_unit", "recommended_method", "method"}
def matching_text(meta, problem, solution):
    meta = meta or {}
    fields = {k: v for k, v in meta.items() if k in MATCH_FIELDS}
    context = meta.get("source_context") or {}
    if isinstance(context, dict):
        fields.update({k: v for k, v in context.items() if k in MATCH_FIELDS and k != "knowledge_unit"})
    return (json.dumps(fields, ensure_ascii=False).casefold(),
            (problem or "").casefold(), (solution or "").casefold())

# These helpers are available to the engine regardless of prompt inclusion.
# Include only the specialized signatures relevant to the source; general
# layout and cue interfaces remain present for every lesson.
HELPER_HINTS = {
    "math_axes_box": ("图像", "函数", "曲线", "坐标", "几何", "面积", "积分", "极限", "导数"),
    "integral_area_with_sweep": ("积分", "面积", "区域", "曲线"),
    "matrix_chain": ("矩阵", "行列式", "线性代数", "高等代数", "特征值", "行变换"),
    "sign_chart": ("单调", "符号", "不等式", "绝对值", "导数", "极值", "分类"),
    "option_elimination_board": ("选项", "选择", "单选", "多选"),
    "mcq_options_grid": ("选项", "选择", "单选", "多选"),
}
def source_guidance(system, meta, problem, solution):
    structured, question, method = matching_text(meta, problem, solution)
    evidence = " ".join((structured, question, method))
    for name, hints in HELPER_HINTS.items():
        if not any(word in evidence for word in hints):
            system = re.sub(r"(?m)^- `" + name + r"\([^\n]*\n?", "", system)
    # Risk examples are optional aids, not mandatory rules. Only add a
    # discipline list when a recognizable subject or method supports it.
    disciplines = {
        "高数": ("高等数学", "高数", "泰勒", "洛必达", "积分", "级数", "等价无穷小"),
        "线代": ("线性代数", "线代", "矩阵", "行列式", "特征值", "对角化"),
        "概率": ("概率", "随机变量", "分布", "统计", "方差", "期望"),
        "数分": ("数学分析", "数分", "一致收敛", "一致连续", "量词"),
        "高代": ("高等代数", "高代", "线性空间", "线性映射", "数域", "多项式"),
    }
    matched = [line for line in entry("shared/subject_risks.md").splitlines()
               if any(line.startswith(subject + "—") and any(word in evidence for word in words)
                      for subject, words in disciplines.items())]
    if matched:
        system += SEP + "适用学科风险线索（仅当前真实风险才讲）\n" + "\n".join(matched)
    return system

def choose_examples(meta, problem, solution, system, user, *, business='question', teaching_type='auto'):
    ensure_budget(system, user)
    folder = PROMPTS_DIR / "examples"
    if not (folder / "index.json").is_file():
        return system, []
    records = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    structured, question, method = matching_text(meta, problem, solution)
    notes = json.loads((folder / "runtime_notes.json").read_text(encoding="utf-8"))
    ranked = []
    for rec in records:
        scope = rec.get("scope", "question" if rec["kind"] == "complete" else "shared")
        if business == "question" and scope != "question" and scope != "shared":
            continue
        if business == "knowledge":
            if scope == "question" or rec["id"] in {"B01", "B02", "B03", "B04", "B15", "B16", "B17", "B18"}:
                continue
            if scope in {"with_proof", "without_proof"} and teaching_type != scope:
                continue
        if rec["id"] not in notes:
            continue
        hits = [(k.casefold(), 1 if k in GENERIC_WORDS else 3) for k in rec["keywords"]]
        score = sum(weight * (3 * (k in structured) + (k in question) + 5 * (k in method)) for k, weight in hits)
        specific = any(weight > 1 and (k in structured or k in question or k in method) for k, weight in hits)
        if score >= 3 and specific:
            ranked.append((-score, rec["id"], rec))
    counts = {"complete": 0, "teaching": 0, "technical": 0}
    limits = {"complete": 1, "teaching": 1, "technical": 1}
    selected = []
    for _, _, rec in sorted(ranked, key=lambda x: (x[0], x[1])):
        kind = rec["kind"]
        if counts[kind] >= limits[kind]:
            continue
        path = (folder / rec["path"]).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file():
            continue
        content = notes[rec["id"]].strip()
        candidate = system + SEP + "教学参考 " + rec["id"] + "（只参考局部思路，非代码模板）\n" + content
        if len(candidate.encode("utf-8")) + len(user.encode("utf-8")) + RESERVE > LIMIT:
            continue
        system = candidate
        counts[kind] += 1
        selected.append({"id": rec["id"], "sha256": hashlib.sha256(content.encode()).hexdigest()})
    return system, selected

def knowledge_operation_rules(shared, scoped):
    """Use identical operation contracts for explicit and resolved auto scopes."""
    repair = SEP.join([entry("manim_repair.md"), shared, scoped,
                       "题源字段指可信知识单元、证明及已关联例题；不改变其数学内容或教学类型。"])
    editor = SEP.join([entry("manim_editor.md"), shared, scoped,
                       "当前课程主体为知识单元；仅按明确指令修改对应知识解释、证明、例题及必要衔接，不改变教学类型。"])
    return {"repair_system": repair, "editor_system": editor}


def narrow_operation_rules():
    technical = entry("shared/13_manim_technical.md")
    # Static fixes may need the exact helper signatures; retain technical
    # contracts but omit the unrelated teaching decision system and examples.
    static = SEP.join([entry("manim_repair.md"), technical, entry("shared/11_caption_sync.md"),
        "保留原课已采用的全部教学规则与数学内容，不重新设计；只修复当前静态错误或直接依赖。按技术契约及当前源码核查必要的辅助函数签名。"])
    voice = SEP.join([entry("manim_editor.md"), entry("shared/10_speech.md"),
        "本任务只改读音。严格保持场景顺序和所有非 tts_text 源码；不执行教学重写。"])
    return {"static_repair_system": static, "voice_editor_system": voice}

def capture_rules(meta, problem, solution, user):
    """Read all necessary rule text once, before the job is committed."""
    context = (meta or {}).get("source_context") or {}
    business = context.get("business_type", "question")
    shared = shared_specs(business)
    if business == "knowledge":
        teaching_type = context.get("teaching_type", "auto")
        scoped = knowledge_rules(teaching_type)
        fixed = SEP.join([entry("manim_knowledge_teacher.md"), shared, scoped])
        # Existing complete example classroom and question-only teaching references
        # must not be injected into a knowledge lesson as a full-course template.
        system, selected = choose_examples(meta, problem, solution, source_guidance(fixed, meta, problem, solution), user, business="knowledge", teaching_type=teaching_type)
        operations = knowledge_operation_rules(shared, scoped)
        result = {"version":"v1", "business_type":business, "teaching_type":teaching_type, "shared_sha256":hashlib.sha256(shared.encode()).hexdigest(), "scope_sha256":hashlib.sha256(scoped.encode()).hexdigest(), "examples":selected, "system":system, **operations, **narrow_operation_rules()}
        if teaching_type == "auto":
            # Capture both possible edit/repair scopes at submission. Once the
            # generation declares its type, select the pinned alternative.
            result["resolved_scopes"] = {}
            for typ in ("with_proof","without_proof"):
                rules=knowledge_rules(typ)
                result["resolved_scopes"][typ] = {
                    **knowledge_operation_rules(shared, rules),
                    "scope_sha256":hashlib.sha256(rules.encode()).hexdigest()}
        return result
    fixed = entry("manim_teacher.md") + SEP + shared
    system, selected = choose_examples(meta, problem, solution, source_guidance(fixed, meta, problem, solution), user)
    return {"version":"v1", "business_type":"question", "shared_sha256":hashlib.sha256(shared.encode()).hexdigest(),
            "examples":selected, "system":system, **narrow_operation_rules(),
            "repair_system":entry("manim_repair.md") + SEP + shared,
            "editor_system":entry("manim_editor.md") + SEP + shared}

def resolve_pinned_scope(rules, actual_type):
    scoped = (rules.get("resolved_scopes") or {}).get(actual_type)
    if not scoped:
        return dict(rules)
    return {**rules, **scoped, "teaching_type":actual_type}


def snapshot(source, user, output_dir):
    pinned = JOB_RULES_PROVIDER() or capture_rules(
        source.question_meta, source.problem, source.reference_solution, user)
    system = pinned["system"]
    ensure_budget(system, user)
    data = {**pinned, "source_sha256":source.source_sha256, "user_json":user}
    target = Path(output_dir) / "prompt_snapshot.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return system

def repair_system(output_dir, user, *, static_only=False):
    target = Path(output_dir) / "prompt_snapshot.json"
    rules = json.loads(target.read_text(encoding="utf-8"))
    system = (rules.get("static_repair_system") if static_only else None) or rules["repair_system"]
    ensure_budget(system, user)
    return system


def editor_rules(*, voice_only=False):
    pinned = JOB_RULES_PROVIDER()
    if pinned:
        system = (pinned.get("voice_editor_system") if voice_only else None) or pinned["editor_system"]
        inherited = pinned.get("inherited_supplement", "")
        if inherited:
            system += SEP + "原课已采用的用户教学要求（只用于维持未涉及内容；当前明确微调指令优先，不据此扩大修改范围）：\n" + inherited
        return system
    if voice_only:
        return narrow_operation_rules()["voice_editor_system"]
    return entry("manim_editor.md") + SEP + shared_specs()
