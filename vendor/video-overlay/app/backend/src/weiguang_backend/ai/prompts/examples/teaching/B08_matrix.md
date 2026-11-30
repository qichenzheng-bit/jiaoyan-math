# B08 matrix

参考片段（非独立可执行场景，变量需在 construct 中实际定义；尚未成片验证）。

m1=MathTex(r"\left(\begin{array}{cc|cc}1&2&1&0\\3&4&0&1\end{array}\right)",color=BLACK); m2=MathTex(r"\left(\begin{array}{cc|cc}1&2&1&0\\0&-2&-3&1\end{array}\right)",color=BLACK)。标明 r_2\leftarrow r_2-3r_1，分步显示；求逆不能混列变换。

## 06.3 矩阵高次幂：由目标确定依赖顺序
数学板书与口播参考，非独立可执行场景；仅在可信解析采用对角化路径时参考。
题目 \(A=\begin{pmatrix}2&1\\1&2\end{pmatrix}\)，求 \(A^n\)，\(n\in\mathbb N^*\)。
读题后先说明：直接计算高次幂繁琐，对角矩阵的幂容易计算；若 \(A=P\Lambda P^{-1}\)，则 \(A^n=P\Lambda^nP^{-1}\)。为此需找到线性无关的特征向量及对应特征值，而不是一开始就计算特征多项式。
正式求解：\(A\) 是实对称矩阵，可对角化。
\(\det(\lambda E-A)=(\lambda-2)^2-1=(\lambda-1)(\lambda-3)\)；得 \(\lambda_1=1,\lambda_2=3\)。保留特征值。
由 \((A-E)\alpha_1=0\)，即 \(\begin{pmatrix}1&1\\1&1\end{pmatrix}\alpha_1=0\)，取 \(\alpha_1=(1,-1)^T\)；由 \((A-3E)\alpha_2=0\)，即 \(\begin{pmatrix}-1&1\\1&-1\end{pmatrix}\alpha_2=0\)，取 \(\alpha_2=(1,1)^T\)。逐步解释方程到向量的依据。
令 \(P=(\alpha_1,\alpha_2)=\begin{pmatrix}1&1\\-1&1\end{pmatrix}\)，\(\det P=2\ne0\)，\(\Lambda=\operatorname{diag}(1,3)\)，\(P^{-1}=\frac12\begin{pmatrix}1&-1\\1&1\end{pmatrix}\)。明确 \(AP=P\Lambda\)，故 \(A=P\Lambda P^{-1}\)。提示特征向量列与特征值顺序一致。
最后回归主线：
\(A^n=P\Lambda^nP^{-1}=\frac12\begin{pmatrix}1&1\\-1&1\end{pmatrix}\begin{pmatrix}1&0\\0&3^n\end{pmatrix}\begin{pmatrix}1&-1\\1&1\end{pmatrix}=\frac12\begin{pmatrix}1&3^n\\-1&3^n\end{pmatrix}\begin{pmatrix}1&-1\\1&1\end{pmatrix}=\frac12\begin{pmatrix}3^n+1&3^n-1\\3^n-1&3^n+1\end{pmatrix}\)。
按需保留或恢复特征值、特征向量及对角化关系；基础行列式和乘法简明讲解。逆向分析帮助寻找子目标，正式推导从已知出发，不把待求关系当成已经证明的事实。不固定显示任务标题或依赖图。
