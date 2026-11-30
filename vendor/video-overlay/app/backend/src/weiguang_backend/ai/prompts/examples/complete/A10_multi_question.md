### 示例五：两小问跨幕衔接（`fit_stem` 居中避让 + 全部小问保留 + 小问切换保留结论）

```python title=scene_05
from manim import *
from animation_engine.code.authored_scene import AuthoredScene
from animation_engine.code.board_kit import (
    HIGHLIGHT_BLUE, INK_BLACK, board_bounds, board_note,
    fit_stem, highlight_clause, mixed_text,
)


class MeanValueScene01(AuthoredScene):
    def construct(self):
        self.camera.background_color = "#FFFFFF"
        bounds = board_bounds()

        l1 = mixed_text(("t", "设可导函数 "), ("m", r"f(x)"), ("t", " 严格单调递增，且 "), ("m", r"\int_{-1}^{1}f(x)\,\mathrm{d}x=0"), ("t", "，设 "), ("m", r"a=\int_{0}^{1}f(x)\,\mathrm{d}x"), ("t", "。"), font_size=26, color=INK_BLACK)
        l2 = mixed_text(("m", r"(1)"), ("t", " 证明："), ("m", r"a>0"), ("t", "；"), font_size=26, color=INK_BLACK)
        l3 = mixed_text(("m", r"(2)"), ("t", " 若 "), ("m", r"F(x)=a(1-x^2)+\int_{1}^{x}f(t)\,\mathrm{d}t"), ("t", "，证明存在 "), ("m", r"\xi\in(-1,1)"), ("t", " 使得 "), ("m", r"F''(\xi)=0"), ("t", "。"), font_size=26, color=INK_BLACK)
        full_stem = VGroup(l1, l2, l3).arrange(DOWN, aligned_edge=LEFT, buff=0.20).move_to([0.0, 0.35, 0.0])

        self.start_cue(
            "mv_01",
            "这道题结合积分不等式和罗尔定理，先完整读题。",
            "",
            tts_text="同学们，证明大题往往第一问就是第二问的铺垫，今天来看一道积分与中值定理结合的证明题。",
        )
        self.play(FadeIn(full_stem), run_time=min(0.65, max(0.1, self.cue_time_left() * 0.45)))
        self.end_cue("mv_01")

        self.start_cue(
            "mv_02",
            "设可导函数 f(x) 严格单调递增，积分 ∫[-1,1] f(x) dx=0，设 a=∫[0,1] f(x) dx。第一问证明 a>0；第二问若 F(x)=a(1-x^2)+∫[1,x] f(t) dt，证明存在 ξ∈(-1,1)，使 F''(ξ)=0。",
            "",
            tts_text="设可导函数 f x 严格单调递增，f x 从负一到一的积分等于零，设 a 等于 f x 从零到一的积分。第一问证明 a 大于零；第二问若 F x 等于 a 乘括号内一减 x 平方，再加上 f t 从一到 x 的积分，证明存在开区间负一到一内的 xi，使 F 两撇 xi 等于零。",
        )
        highlight_clause(self, l1, l2, l3)
        self.end_cue("mv_02")

        # 讲第 (1) 小问时完整题干及两问整体移至顶部，保持视觉居中
        stem_p1 = full_stem.copy().arrange(DOWN, aligned_edge=LEFT, buff=0.14)
        fit_stem(stem_p1, bounds, max_height=1.85)

        guide1 = board_note(
            [("t", "突破口：把 "), ("m", r"\int_{-1}^{1}f(x)\,\mathrm{d}x=0"), ("t", " 从 "), ("m", r"0"), ("t", " 拆成对称两段，利用 "), ("m", r"f(-x)<f(x)\ (x>0)"), ("t", " 比较大小。")],
            color="#6D28D9",
            font_size=22,
        )
        guide1.next_to(stem_p1, DOWN, buff=0.34).set_x(0.0)

        p1_s1 = MathTex(r"\int_{-1}^{0}f(x)\,\mathrm{d}x + \int_{0}^{1}f(x)\,\mathrm{d}x = 0", color=INK_BLACK, font_size=30)
        p1_s2 = mixed_text(("t", "当 "), ("m", r"t\in(0,1]"), ("t", " 时，"), ("m", r"-t<t\Rightarrow f(-t)<f(t)"), ("t", "，故 "), ("m", r"\int_{-1}^{0}f(x)\,\mathrm{d}x = \int_{0}^{1}f(-t)\,\mathrm{d}t < \int_{0}^{1}f(t)\,\mathrm{d}t = a"), font_size=24, color=INK_BLACK)
        p1_s3 = MathTex(r"\Longrightarrow -a < a \Longrightarrow 2a > 0 \Longrightarrow a > 0", color=INK_BLACK, font_size=30)
        proof1 = VGroup(p1_s1, p1_s2, p1_s3).arrange(DOWN, aligned_edge=LEFT, buff=0.30)
        proof1.next_to(guide1, DOWN, buff=0.34).set_x(0.0)

        self.start_cue(
            "mv_03",
            "先来看第 (1) 问：怎么证 a 大于 0？——把 -1 到 1 拆成 -1 到 0 加 0 到 1，再借助严格单调递增比一比两边大小就行。",
            "",
            pause_before_seconds=0.45,
            tts_text="先来看第 1 问：怎么证 a 大于 0？把负 1 到 1 拆成负 1 到 0 加 0 到 1，再借助严格单调递增比一比两边大小就行。",
        )
        self.play(Transform(full_stem, stem_p1), run_time=min(0.45, max(0.1, self.cue_time_left() * 0.25)))
        self.play(FadeIn(guide1), run_time=min(0.65, max(0.1, self.cue_time_left() * 0.35)))
        self.end_cue("mv_03")

        self.start_cue(
            "mv_04",
            "把积分区间从零拆成两段：当 t 大于 0 时 -t 小于 t，由严格递增有 f(-t) 小于 f(t)，因此左半段积分小于 a，也就是 -a 小于 a，立刻证出 a 大于 0。",
            "",
            tts_text="把积分区间从零拆成两段：当 t 大于 0 时负 t 小于 t，由严格递增有 f 负 t 小于 f t，因此左半段积分小于 a，也就是负 a 小于 a，立刻证出 a 大于 0。",
        )
        self.play(Write(proof1), run_time=min(1.0, max(0.1, self.cue_time_left() * 0.55)))
        p1_box = SurroundingRectangle(p1_s3, color=HIGHLIGHT_BLUE, buff=0.08)
        self.play(Create(p1_box), run_time=min(0.32, max(0.05, self.cue_time_left() * 0.22)))
        self.end_cue("mv_04")
```

```python title=scene_06
from manim import *
from animation_engine.code.authored_scene import AuthoredScene
from animation_engine.code.board_kit import (
    HIGHLIGHT_BLUE, INK_BLACK, aside_card, board_bounds,
    board_note, fit_stem, mixed_text,
)


class MeanValueScene02(AuthoredScene):
    def construct(self):
        self.camera.background_color = "#FFFFFF"
        bounds = board_bounds()

        # 切幕进入第 (2) 问：完整重建题干；本问不依赖第一问的正性结论
        l1 = mixed_text(("t", "设可导函数 "), ("m", r"f(x)"), ("t", " 严格单调递增，且 "), ("m", r"\int_{-1}^{1}f(x)\,\mathrm{d}x=0"), ("t", "，设 "), ("m", r"a=\int_{0}^{1}f(x)\,\mathrm{d}x"), ("t", "。"), font_size=26, color=INK_BLACK)
        l3 = mixed_text(("m", r"(2)"), ("t", " 若 "), ("m", r"F(x)=a(1-x^2)+\int_{1}^{x}f(t)\,\mathrm{d}t"), ("t", "，证明存在 "), ("m", r"\xi\in(-1,1)"), ("t", " 使得 "), ("m", r"F''(\xi)=0"), ("t", "。"), font_size=26, color=INK_BLACK)
        l2 = mixed_text(("m", r"(1)"), ("t", " 证明："), ("m", r"a>0"), ("t", "；"), font_size=26, color=INK_BLACK)
        stem_p2 = VGroup(l1, l2, l3).arrange(DOWN, aligned_edge=LEFT, buff=0.14)
        fit_stem(stem_p2, bounds, max_height=1.85)

        self.add(stem_p2)

        s1 = MathTex(r"F(1)=0,\quad F(-1)=-\int_{-1}^{1}f(t)\,\mathrm{d}t=0,\quad F(0)=a-\int_{0}^{1}f(t)\,\mathrm{d}t=0", color=INK_BLACK, font_size=30)
        warn_r = board_note(
            [("t", "易错提醒："), ("m", r"f"), ("t", " 可导保证 "), ("m", r"F"), ("t", " 在 "), ("m", r"[-1,1]"), ("t", " 二阶可导；本法只需找到 "), ("m", r"3"), ("t", " 个函数值相等的点。")],
            color="#B91C1C",
            font_size=22,
        )
        s2 = mixed_text(("t", "对 "), ("m", r"F(x)"), ("t", " 在 "), ("m", r"[-1,0]"), ("t", " 与 "), ("m", r"[0,1]"), ("t", " 分别用罗尔定理，得 "), ("m", r"F'(\xi_1)=F'(\xi_2)=0\ (\xi_1<0<\xi_2)"), font_size=24, color=INK_BLACK)
        s3 = mixed_text(("t", "再对 "), ("m", r"F'(x)"), ("t", " 在 "), ("m", r"[\xi_1,\xi_2]"), ("t", " 用罗尔定理，即存在 "), ("m", r"\xi\in(-1,1)"), ("t", " 使 "), ("m", r"F''(\xi)=0"), font_size=24, color=INK_BLACK)
        proof2 = VGroup(s1, warn_r, s2, s3).arrange(DOWN, aligned_edge=LEFT, buff=0.30)
        proof2.next_to(stem_p2, DOWN, buff=0.34).set_x(0.0)

        self.start_cue(
            "mv_05",
            "第二问要证明二阶导数有零点，考虑连续使用罗尔定理，因此先找三个函数值相等的点。由原题积分条件和 a 的定义，F(1)=F(-1)=F(0)=0，不需要第一问的正性结论。",
            "",
            pause_before_seconds=0.45,
            tts_text="第二问要证明二阶导数有零点，考虑连续使用罗尔定理，因此先找三个函数值相等的点。由原题积分条件和 a 的定义，F 一、F 负一和 F 零都等于零，不需要第一问的正性结论。",
        )
        self.play(Write(s1), FadeIn(warn_r), run_time=min(0.95, max(0.1, self.cue_time_left() * 0.50)))
        self.end_cue("mv_05")

        self.start_cue(
            "mv_06",
            "三个零点齐了！先在 [-1, 0] 和 [0, 1] 各用一次罗尔定理得到一阶导数的两个零点 ξ_1、ξ_2，再对 F'(x) 用一次罗尔定理，马上证出 F''(ξ)=0。",
            "",
            tts_text="三个零点齐了！先在负 1 到 0 和 0 到 1 各用一次罗尔定理得到一阶导数的两个零点 xi 1、xi 2，再对 F 撇 x 用一次罗尔定理，马上证出 F 两撇 xi 等于零。",
        )
        self.play(Write(s2), run_time=min(0.75, max(0.1, self.cue_time_left() * 0.42)))
        self.play(Write(s3), run_time=min(0.75, max(0.1, self.cue_time_left() * 0.42)))
        self.end_cue("mv_06")

        summary = aside_card(
            "方法与注意点总结",
            [("t", "1. 问间衔接：本题第二问使用原题积分条件及 a 的定义，不依赖第一问正性。")],
            [("t", "2. 高阶中值破局：见到 "), ("m", r"F''(\xi)=0"), ("t", " 可考虑找 "), ("m", r"3"), ("t", " 个相等函数值点，连用罗尔定理。")],
            [("t", "3. 条件：每次应用罗尔定理都须检查区间连续、内部可导和端点函数值相等。")],
            kind="summary",
            width=11.4,
            title_size=26,
            body_size=23,
            line_buff=0.22,
        )
        summary.next_to(stem_p2, DOWN, buff=0.45).set_x(0.0)

        self.start_cue(
            "mv_07",
            "本题用三个函数值相等的点，先在相邻区间各用一次罗尔定理，再对一阶导数使用罗尔定理；每次都要检查定理条件。",
            "",
            pause_before_seconds=0.50,
            tts_text="最后总结：二阶导数中值命题通常靠找 3 个函数零点连用两次罗尔；如果是带加减组合的二阶导数，思路一样，先配出可导原函数再找零点。",
        )
        self.play(FadeOut(proof2), run_time=min(0.28, max(0.05, self.cue_time_left() * 0.15)))
        self.play(FadeIn(summary), run_time=min(0.72, max(0.1, self.cue_time_left() * 0.45)))
        self.end_cue("mv_07")
```
