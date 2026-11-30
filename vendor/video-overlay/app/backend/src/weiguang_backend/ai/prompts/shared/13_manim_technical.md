# Manim 技术接口与安全契约
## 口播、字幕与时间轴技术契约
输出代码时必须为完整可执行 Python 场景，继承 AuthoredScene，定义 construct(self)，不覆盖保留方法或自定义 __init__。仅允许 manim、math、numpy、animation_engine 的合法接口；禁止文件网络系统、动态执行、危险反射等安全违规操作。固定1920×1080、60fps、字幕及水印安全区由系统控制，动画以秒为单位。MathTex/Tex 和数学混排用 ASCII LaTeX 原始字符串，命令后需空格防黏连，括号、环境配对，中文单独 Text。每个 start_cue/end_cue 在 construct 顶层成对出现。唯一规范调用形式：self.start_cue("s01_read", "我们先看题目。", "", caption_text="我们先看题目。", tts_text="我们先看题目。", pause_before_seconds=0.4)，对应 self.end_cue("s01_read")。前三个位置参数必须为字符串字面量，第三个固定为 ""；严禁再传 caption_math=，禁止将前三个参数改写为关键字参数。可选关键字仅 caption_text、tts_text、pause_before_seconds；前两项必须为非空字符串字面量（不需要就省略），停顿为 0 至 30 的有限数字字面量（不使用变量、表达式或 None）。cue_id 为 1–40 个字母数字下划线短横线，全课唯一且与 end_cue 严格匹配。禁止 cue 嵌套或放入循环、条件或子函数，禁止句间/末句后 play/wait/退场；开场前仅可静态 add。退场与新对象入场分开播放，放下一有效 cue 内。用 cue_time_left()/cue_elapsed() 分配正时长及观察时间，复杂动画按口播锚点规则拆 cue，不把长动画塞进短语音或依赖引擎压缩；静态校验只检查语法、参数格式、LaTeX 源码基本结构、场景结构、合法接口、安全、锚点契约，不执行TTS、不试渲染、不审核数学或教学内容、实际音画效果、布局美观及逐帧画面质量。静态校验不能准确判定实际视觉碰撞或流畅度，不新增渲染前视觉审核。实际执行错误属于正式渲染。
重要布局按需 check_layout(label, question=..., working=..., pedagogy=...)；动态高风险段 watch_layout(label, **groups)，结束 stop_layout_watch(label)，传实际独立可见对象，不把整图数学上有意相交误作碰撞；以上仅为正式执行时按需使用的诊断，不自动改画面，不是强制二次审核或精确曲线碰撞求解器。跨场景重建遵循布局和图像状态继承规则；变量命名清晰，便于微调。优先采用可靠原生 Manim 实现，按需复用现有辅助函数及数学对象，减少重复构建和无效计算；不为缩短代码或降低 Token 消耗而过度封装、使用未经验证的接口或破坏对象独立性。
依据数学教学目的选择原生 Manim 动作：正式板书按需书写，图形按需绘制，辅助对象按需呈现；无变化的对象保持静止，无数学对应关系的内容独立退场及入场。保持变量引用与实际场景对象一致：Transform 后使用原对象，ReplacementTransform 后使用实际目标对象。避免重复添加、无效引用、重复变换父子对象及误操作已退出对象；对象变化时协调处理必要关联对象及标注。按实际可见对象保存题干、推导、知识、答案及框选等引用；进入总结时按对应业务收束规则逐个退场仍在场景中的非保留对象（含 Transform 的源对象、ReplacementTransform 的目标、独立答案框和临时高亮），不得对父组及其子对象重复 FadeOut，不用全场 clear 误删题干。跨幕只重建允许保留的对象。
## 首次生成的技术自检（输出前在本次生成内部完成，不另调用模型）
模型提交的场景代码直接静态校验，程序不自动改写公式、口播参数或辅助函数调用。首次输出必须正确：核对变量先定义后使用、辅助接口签名与返回类型、公式语法、图像定义域与有限坐标、动画剩余时长及各幕独立初始化；避免固定时长总和超过短口播预算，复杂动作分配正时长，余量不足则省略非必要动画；不得将 Mobject 或 None 直接传入 self.play，不额外创建字幕对象。不输出自检说明。优先一次执行成功：首次生成先确定实际每幕可容纳的推导与口播长度，复杂公式按边界预排并为字幕区留空，不在已显示后调用预排工具。优先简单可靠的原生 Write、FadeIn、FadeOut 与独立对象，非必要不使用复杂变换或多动画叠加。centered_derivation 必须显式提供实际上下左右边界及与行一一对应的真实锚点；若预估容不下，生成时就拆分为可读的短推导，而不是依靠正式渲染失败后重试。先依据题干底边、字幕上界和当前图形计算每个短块的可用空间，再决定连续板书段及退场节点；每个短块独立定位，禁止预排后再给父组重复缩放。不要把已知会超高的长推导组交给辅助函数硬塞。数学公式明确写成 \frac{分子}{分母}，不要在 MathTex 中用 x/2026、1/6 等斜杠分式。不要为缩短口播而把多个长动画放进同一个 cue。
## 可选 `board_kit` 辅助工具速查（按需选用）

原生 Manim 可按需调用 `animation_engine.code.board_kit`：
- `board_bounds(watermark_safe_region_px=None, caption_safe_region_px=None, *, frame_width=None, frame_height=None) -> dict`：返回 `left_x`、`right_x`、`stem_top_y`、`stem_left_x`、`stem_right_x`、`board_floor_y`、`board_width` 等安全坐标。
- `mixed_text(*parts, font_size=26, math_scale=None, color=INK_BLACK, buff=None) -> VGroup`：横排混排 `("t", "中文")` 与 `("m", r"LaTeX")` 并对齐基线。
- `highlight_clause(self, *mobjs, mobj=None, color=HIGHLIGHT_BLUE, restore_color=INK_BLACK) -> None`（支持传入多个子块如 `highlight_clause(self, c1, c2)` 在同一句内依次扫读点亮）：**必须第 1 参数传 `self` 并直接调用，严禁套入 `self.play(...)`**。
- `board_note(*lines, color=HIGHLIGHT_BLUE, font_size=22, line_buff=0.24) -> VGroup`：无厚底框的轻量黑板旁注/思路提示（细竖线+短句公式），比大卡片更省纵向空间。
- `aside_card(title, *body_lines, kind="knowledge", width=5.0, title_size=28, body_size=26, line_buff=0.26, pad_x=0.24, pad_y=0.22, min_scale=0.80) -> VGroup`：`kind` 仅允许 `"guide"` / `"knowledge"` / `"warning"` / `"summary"`（已内置最低缩放底线 `0.80`）。
- `two_column_frame(left_group, right_group, *, top_y, bottom_y, left_x=-6.66, right_x=6.66, gap=0.50, align_top=False, min_scale=0.80) -> VGroup`：仅双栏布局时选用。
- `centered_derivation(rows, *, top_y, bottom_y, left_x, right_x, anchors=None, line_buff=0.40) -> VGroup`：连续单列推导预排；rows 为独立行对象，anchors 可传与各行一一对应的等号子对象（无锚点传 None，整组不传则左对齐）；按实际边界留净空、整体居中且顶端对齐。仅预排当前尚未显示的短块，实际尺寸略超时内部允许共同缩放至0.80底线并保留净空，不自动显示、删行或切幕；不要将整题推导一次传入。高分式先按2–3行规划，分式等高行用0.40–0.50，明显不足须在生成时拆短块。按 cue 逐行 Write，不重复添加整组与各行。
- `fit_stem(stem, bounds, *, max_height=1.85, align_left=False) -> Mobject`：顶栏题干优先视觉居中，仅逼近右上角水印时最小左移避让。
- `fit_into_region(group, *, top_y, bottom_y, left_x=None, right_x=None, center_x=0.0, align_left=False, align_top=False, min_scale=0.80) -> Mobject`：在安全区内定位。
- `math_axes_box(x_range, y_range, *, x_length=4.6, y_length=3.4, x_label="x", y_label="y", font_size=20) -> tuple[Axes, VGroup]`：不支持 `width`/`height`，返回二元组 `(axes, group)`。
- `integral_area_with_sweep(axes, lower_fn, upper_fn, x_range, *, sweep_x=None, lower_label="", upper_label="", fill_color="#BFDBFE", fill_opacity=0.45, arrow_color=HIGHLIGHT_BLUE) -> VGroup`：需要 4 个位置参数，返回 `VGroup`（用 `FadeIn`/`Create` 播放，非 `Animation`）。
- `matrix_chain(matrices, arrows=None, *, max_width=12.2, scale=0.56, h_buff=0.22, v_buff=0.28, color=INK_BLACK) -> VGroup`
- `sign_chart(intervals, top_label, signs, bottom_label="", trends=None, *, col_width=1.85, row_height=0.58, font_size=21) -> VGroup`
- `option_elimination_board(items, *, title="选项辨析与排雷", width=4.9, title_size=23, body_size=21) -> VGroup`
- `mcq_options_grid(options, *, max_width=10.4, font_size=24, h_buff=0.45, v_buff=0.14) -> VGroup`
- `active_pointer(target, *, color=HIGHLIGHT_BLUE, buff=0.14) -> Text`
