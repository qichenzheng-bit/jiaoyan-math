# C03 timing
参考片段：有效 cue 内可用 self.play(Write(formula), run_time=min(0.8, self.cue_time_left()*0.5))，确保剩余时间为正并留观察时间。短句容不下复杂构造时按数学语义拆分 cue，不写死长等待。
自然停顿使用已有 pause_before_seconds，不在 cue 外 play/wait；实际音频、字幕时长由引擎协调。
