# C09 speech
参考片段（非独立可执行场景，尚未成片或真实TTS听辨验证）。仅展示口播字段，不是完整 cue 场景；实际须在 construct 顶层配对 end_cue。第三参数为空，默认自动字幕分段；纯读音微调只改 tts_text。

```python
self.start_cue("s01_ln","ln x 的导数是 x 的倒数。","",tts_text="lawn x 的导数是 x 的倒数。")
self.start_cue("s02_pi","圆的周长为 2πr。","",tts_text="圆的周长为二乘 pie 乘 r。")
self.start_cue("s03_sub","令 x_1=0，x_2=1。","",tts_text="令 x 1 等于零，x 2 等于一。")
self.start_cue("s04_frac","分式为 (x+1)/(x-1)。","",tts_text="分式为 x 减一，分之 x 加一。")
self.start_cue("s05_trig","sin^2 x 与 sin(x^2) 不同。","",tts_text="sine x 的整体平方，与 sine 括号内 x 平方不同。")
```
以上为独立口播字段示例，不可连续嵌套。pie/lawn 等发音候选须听辨，字幕保持 2πr、ln x 等数学记号。长句可按需用 caption_text，不截断分式、上下标及适用条件。
