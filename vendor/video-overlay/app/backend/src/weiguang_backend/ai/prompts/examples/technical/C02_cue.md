# C02 cue

参考片段（非独立可执行场景，变量需在 construct 中实际定义；尚未成片验证）。

self.start_cue("s01_step","将 x 的平方写出来。","",tts_text="将 x 的平方写出来。")
self.play(Write(formula),run_time=min(0.8,self.cue_time_left()*0.5))
self.end_cue("s01_step")。仅在 construct 顶层成对出现，跨场景 cue_id 唯一。

08.4：一个 cue 对应局部教学意图而非一个标点或一个动画。简单思维引导可仅口播并保持题干可见；连续基础运算可在同一 cue 顺序书写；复杂操作可拆分为引入依据、构造及应用等自然语义单元，不强制每类独立幕。end_cue 后保留仍需引用的对象，所有动态动作在有效 cue 内执行。字幕由引擎另行分段。
