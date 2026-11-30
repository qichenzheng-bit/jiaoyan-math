# A01 极限：低阶抵消与泰勒展开（05专项）
用户确认的教学示例，完整代码为未成片验证的参考草稿。核心知识是泰勒展开阶数，易错点是抵消时的等价替换；不展开无关对数运算。实际生成应服从当前题源和真实布局，不机械复制代码、位置、时间或题目。

```python title=scene_01
from manim import *
from animation_engine.code.authored_scene import AuthoredScene
from animation_engine.code.board_kit import board_bounds, fit_stem, mixed_text

class A01Lesson(AuthoredScene):
    def construct(self):
        self.camera.background_color = WHITE
        bounds = board_bounds()
        stem = mixed_text(("t", "求极限 "), ("m", r"\lim_{x\to0}\frac{\ln(1+x)-x}{x^2}"), font_size=34, color=BLACK)
        stem.move_to(ORIGIN)
        self.start_cue("A01_read", "求 x 趋于零时，(ln(1+x)-x)/x^2 的极限。", "", tts_text="求 x 趋于零时，x 平方分之 lawn 括号内一加 x，再减 x 的整体的极限。")
        self.play(FadeIn(stem), run_time=min(0.6, self.cue_time_left()*0.3))
        self.end_cue("A01_read")
        self.start_cue("A01_guide", "分子的一阶项会抵消，因此考虑泰勒公式。", "")
        top = stem.copy()
        fit_stem(top, bounds)
        self.play(Transform(stem, top), run_time=min(0.5, self.cue_time_left()*0.25))
        self.end_cue("A01_guide")
        title = Text("核心知识点：泰勒公式", color="#0F766E", font_size=28)
        formula = MathTex(r"\ln(1+x)=x-\frac{x^2}{2}+o(x^2),\quad x\to0", color=BLACK, font_size=34)
        knowledge = VGroup(title, formula).arrange(DOWN, aligned_edge=LEFT, buff=0.30)
        knowledge.next_to(stem, DOWN, buff=0.36)
        knowledge.set_x(0)
        self.start_cue("A01_knowledge", "当 x 趋于零时，ln(1+x) 等于 x 减去二分之一 x 平方，再加上 x 平方的高阶无穷小。分母是 x 平方，这里展开到二阶即可。", "", tts_text="当 x 趋于零时，lawn 括号内一加 x，等于 x 减去二分之一 x 平方，再加上 x 平方的高阶无穷小。分母是 x 平方，这里展开到二阶即可。")
        self.play(FadeIn(title), run_time=min(0.4, self.cue_time_left()*0.15))
        self.play(Write(formula), run_time=min(1.1, self.cue_time_left()*0.4))
        self.check_layout("知识点", question=stem, pedagogy=knowledge)
        self.end_cue("A01_knowledge")
        warning = VGroup(
            mixed_text(("t", "易错点："), ("m", r"\ln(1+x)\sim x"), ("t", "不能在此直接替换"), color="#B91C1C", font_size=26),
            Text("一阶项抵消会丢失决定极限的二阶项", color="#B91C1C", font_size=25),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.22)
        warning.next_to(knowledge, DOWN, buff=0.35)
        self.start_cue("A01_warn", "虽然 ln(1+x) 与 x 等价，但不能在这里直接替换，否则决定极限的二阶项就丢掉了。", "", tts_text="虽然 lawn 括号内一加 x 与 x 等价，但不能在这里直接替换，否则决定极限的二阶项就丢掉了。")
        self.play(FadeIn(warning), run_time=min(0.65, self.cue_time_left()*0.25))
        self.check_layout("易错提醒", question=stem, pedagogy=VGroup(knowledge, warning))
        self.end_cue("A01_warn")
        row1 = MathTex(r"\lim_{x\to0}\frac{\ln(1+x)-x}{x^2}", "=", r"\lim_{x\to0}\frac{x-\frac12 x^2+o(x^2)-x}{x^2}", color=BLACK, font_size=34)
        row1.next_to(warning, DOWN, buff=0.35)
        row1.set_x(0)
        self.start_cue("A01_apply", "将泰勒展开式代入原式。", "", tts_text="将泰勒展开式代入原式。")
        self.play(Write(row1), run_time=min(1.2, self.cue_time_left()*0.45))
        self.check_layout("首次应用", question=stem, working=row1, pedagogy=VGroup(knowledge, warning))
        self.end_cue("A01_apply")
        self.start_cue("A01_cancel", "注意分子中的两个 x 相互抵消，决定极限的是二阶项。", "", tts_text="注意分子中的两个 x 相互抵消，决定极限的是二阶项。")
        self.play(Indicate(row1[2], color="#1D4ED8"), run_time=min(0.7, self.cue_time_left()*0.35))
        self.end_cue("A01_cancel")
        row1_target = row1.copy().next_to(stem, DOWN, buff=0.42).set_x(0)
        self.start_cue("A01_reduce", "分子分母同除以 x 平方，得到负二分之一加上一个趋于零的量。", "")
        self.play(FadeOut(VGroup(knowledge, warning)), run_time=min(0.35, self.cue_time_left()*0.15))
        self.play(Transform(row1, row1_target), run_time=min(0.45, self.cue_time_left()*0.2))
        row2 = MathTex("=", r"\lim_{x\to0}\left(-\frac12+o(1)\right)", color=BLACK, font_size=34)
        row2.next_to(row1, DOWN, buff=0.40)
        row2.shift((row1[1].get_x()-row2[0].get_x())*RIGHT)
        self.play(Write(row2), run_time=min(0.9, self.cue_time_left()*0.4))
        self.end_cue("A01_reduce")
        row3 = MathTex("=", r"-\frac12", color=BLACK, font_size=38)
        row3.next_to(row2, DOWN, buff=0.4)
        row3.shift((row2[0].get_x()-row3[0].get_x())*RIGHT)
        answer = SurroundingRectangle(row3[1], color="#0F766E", buff=0.12)
        self.start_cue("A01_result", "因此极限等于负二分之一。", "")
        self.play(Write(row3), run_time=min(0.6, self.cue_time_left()*0.35))
        self.play(Create(answer), run_time=min(0.35, self.cue_time_left()*0.25))
        self.check_layout("答案", question=stem, working=VGroup(row1,row2,row3,answer))
        self.end_cue("A01_result")
        summary = VGroup(Text("方法总结", color="#0F766E", font_size=30),
                         Text("低阶项抵消时，考虑泰勒展开", color=BLACK, font_size=30),
                         Text("依据分母与抵消情况确定展开阶数", color=BLACK, font_size=30)).arrange(DOWN, aligned_edge=LEFT, buff=0.35)
        summary.next_to(stem, DOWN, buff=0.45).set_x(0)
        self.start_cue("A01_summary", "遇到无穷小相减，尤其是低阶项抵消时，可以考虑泰勒展开，并根据分母及抵消情况确定展开阶数。", "")
        self.play(FadeOut(VGroup(row1,row2,row3,answer)), run_time=min(0.4, self.cue_time_left()*0.15))
        self.play(FadeIn(summary[0]), run_time=min(0.3, self.cue_time_left()*0.12))
        self.play(Write(summary[1]), run_time=min(0.7, self.cue_time_left()*0.22))
        self.play(Write(summary[2]), run_time=min(0.7, self.cue_time_left()*0.3))
        self.check_layout("总结", question=stem, pedagogy=summary)
        self.end_cue("A01_summary")
```
