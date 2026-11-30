# B09 error_compare
参考片段（非独立可执行场景，尚未成片验证）。只有真实概念或方法风险才展开正误对照；简单符号错误不必单独做卡片。

矩阵示例（同阶方阵）：bad=MathTex(r"(A+B)^2=A^2+2AB+B^2",color="#B91C1C"); mark=Cross(bad,stroke_color="#B91C1C"); good=MathTex(r"(A+B)^2=A^2+AB+BA+B^2",color=BLACK)。明确标识一般情况下 bad 不成立；只有 AB=BA 才能合并，解释结束后擦除错误式。

极限示例：x趋于0时，ln(1+x)~x，但 lim (ln(1+x)-x)/x^2 不能直接将 ln(1+x) 换成 x，因为一阶项抵消。保留二阶项，ln(1+x)=x-x^2/2+o(x^2)，再代入得到 -1/2。不要误称所有加减一律不能等价替换。完整教学参考见 A01。
