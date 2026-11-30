# C06 safe_region

参考片段（非独立可执行场景，变量需在 construct 中实际定义；尚未成片验证）。

bounds=board_bounds(watermark_safe_region_px=watermark_region,caption_safe_region_px=caption_region)；fit_stem(stem,bounds) 按实际安全区避让。watermark_region 与 caption_region 必须使用系统传入的真实字面量，不引用未定义变量。

07.10：固定渲染参数和安全区由系统提供，不改 config 或相机尺寸以腾空间；完整长题按语义换行、调整字号和 fit_stem 的实际 max_height，板书区依据题干真实底边确定。若现有辅助函数无法容纳，先重新组织内容而非反复缩小或删减题干。
