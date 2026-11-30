# B04 knowledge_classification

参考片段（非独立可执行场景，变量需在 construct 中实际定义；尚未成片验证）。

absolute = MathTex(r"|x|=\begin{cases}x,&x>0\\0,&x=0\\-x,&x<0\end{cases}", color=BLACK, font_size=34)。完整展示三类，再逐个高亮；结合本题条件，不只讲负数。

## 06.5 分类讨论与多约束教学参考
以下为数学板书及讲法，不是独立可执行场景；仅按实际可信解析参考，不固定分支数量和画面。

### 含参极限
\(a\in\mathbb R\)，求 \(\lim_{x\to0}(e^{ax}-1-x)/x^2\)。
读题后先说明分母为二阶，泰勒展开可判断低阶项是否抵消，临界条件由一次项系数决定。对固定 \(a\)，先统一推导
\(\lim_{x\to0}\frac{e^{ax}-1-x}{x^2}=\lim_{x\to0}[\frac{a-1}{x}+\frac{a^2}{2}+o(1)]\)（此处仅为等价的极限问题，不预设极限存在）。
当 \(a=1\) 时极限为 \(1/2\)；当 \(a\ne1\) 时左右分别向相反方向发散。可按 \(a>1\)、\(a<1\) 分别说明符号，也可合并论证，最终统一写 \(a=1\) 时为 \(1/2\)，\(a\ne1\) 时不存在。双侧极限不能仅凭某一侧发散方向判断。保留公共展开式，不重复泰勒计算。

### 定义域
\(f(x)=\ln(x+1)/\sqrt{4-x^2}\)。思维引导：对数真数为正且分母根式必须严格为正，两条件同时满足。正式写 \(\begin{cases}x+1>0\\4-x^2>0\end{cases}\Longleftrightarrow\begin{cases}x>-1\\-2<x<2\end{cases}\)，取交集得 \((-1,2)\)。端点不含，数轴可选；简单题不展开完整对数或根式知识课。

### 实对称矩阵正定
\(A=\begin{pmatrix}a&1\\1&a+2\end{pmatrix}\)，求正定的实参数范围。先说明实对称矩阵可用 Sylvester 判别法，正定等价于各阶顺序主子式均严格为正。
\(\begin{cases}a>0\\a(a+2)-1>0\end{cases}\Longleftrightarrow a>0\ \text{且}\ (a<-1-\sqrt2\ \text{或}\ a>-1+\sqrt2)\Longleftrightarrow a>\sqrt2-1\)。
明确“且”与“或”关系及严格边界；仅行列式为正不能推出正定。不机械分幕，不把多个约束全部取并集或交集。
