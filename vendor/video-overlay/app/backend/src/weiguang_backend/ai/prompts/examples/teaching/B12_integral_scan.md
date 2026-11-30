# B12 integral_scan

参考片段（非独立可执行场景，变量需在 construct 中实际定义；尚未成片验证）。

tracker=ValueTracker(0.3); sweep=always_redraw(lambda:Line(axes.c2p(tracker.get_value(),tracker.get_value()**2),axes.c2p(tracker.get_value(),tracker.get_value()),color="#B91C1C"))。在 0≤x≤1 区域演示 y 从 x² 到 x，扫描线与上下界实际一致。

## 06.2 组合教学路径：绝对值二重积分与对称性
数学教学参考，非独立可执行场景，不要求照搬图像、布局、口播或幕数。仅在可信解析采用此路径时参考。
题目 \(I=\iint_D|x-y|\,\mathrm dx\mathrm dy\)，\(D=\{(x,y):x\ge0,y\ge0,x+y\le1\}\)。
读题后先解释：被积函数含绝对值，符号在 \(y=x\) 两侧变化，先划分区域，再判断对称性能否减少计算。
在同一坐标系画出三角形 \(D\) 与直线 \(y=x\)，按当前操作高亮两侧；令 \(D_1=D\cap\{x\ge y\}\)，\(D_2=D\cap\{x\le y\}\)，公共边界面积为零。完整说明绝对值正、负、零三种情况，得到主线
\(I=\iint_{D_1}(x-y)\,\mathrm dx\mathrm dy+\iint_{D_2}(y-x)\,\mathrm dx\mathrm dy\)。
随后解释交换 \(x,y\) 将两区域一一对应，Jacobian 绝对值为 1，并把第二项的被积函数变成第一项的被积函数。因此两项相等，而非仅凭区域对称就乘二。
保留区域与主线，按需要恢复相应图层；由 \(0\le y\le1/2,\ y\le x\le1-y\)，解释为何先对 \(x\) 积分无需再分段。
主线逐行计算
\(I=2\iint_{D_1}(x-y)\,\mathrm dx\mathrm dy
=2\int_0^{1/2}\mathrm dy\int_y^{1-y}(x-y)\,\mathrm dx
=\int_0^{1/2}(1-2y)^2\,\mathrm dy
=[y-2y^2+\frac43y^3]_0^{1/2}=1/6\)。
重点讲区域划分、对称性条件及积分次序，基础积分简明处理。总结三种方法的配合，不重复全部公式。路径转换不意味着切幕，不另开知识点课程。

## 06.8 图像参与换序推导
教学参考（非独立可执行场景，未成片验证）。设 \(f\) 在区域 \(D\) 上满足相应可积及换序条件（例如连续），交换 \(I=\int_0^1\mathrm dx\int_{x^2}^x f(x,y)\,\mathrm dy\) 的积分次序。
读题后先说明：换序不改变积分区域，须重新确定内外层变量的范围。由原积分限写 \(D=\{(x,y):0\le x\le1,\ x^2\le y\le x\}\)，在同一坐标系依次画出 \(y=x^2,y=x\)，解 \(x^2=x\) 得交点 \((0,0),(1,1)\)，再标记区域。
核心知识：换序时保持同一积分区域，在适用的可积及换序条件下重新表示区域。固定 \(y\in[0,1]\)，作水平扫描线，左端由 \(y=x\) 得 \(x=y\)，右端由 \(y=x^2\) 结合 \(x\ge0\) 得 \(x=\sqrt y\)。扫描线端点随 \(y\) 同步变化。Manim 局部参考（axes 已定义）：tracker=ValueTracker(0.3); sweep=always_redraw(lambda:Line(axes.c2p(tracker.get_value(),tracker.get_value()),axes.c2p(tracker.get_value()**0.5,tracker.get_value()),color="#B91C1C"))；扫描保持在有效区间，端点重合时按需隐去退化线段。
将图像关系转化为 \(D=\{(x,y):0\le y\le1,\ y\le x\le\sqrt y\}\)，故 \(I=\int_0^1\mathrm dy\int_y^{\sqrt y} f(x,y)\,\mathrm dx\)。不能只交换微分符号；重点讲边界与变量范围，不强制独立幕，不把图像当作换序定理的证明。
