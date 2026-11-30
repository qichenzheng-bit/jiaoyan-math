# C11 native_plot

参考片段（非独立可执行场景，变量需在 construct 中实际定义；尚未成片验证）。

axes=Axes(x_range=[-2,2,1],y_range=[0,4,1],axis_config={"color":BLACK}); graph=axes.plot(lambda x:x*x,x_range=[-2,2],color="#1D4ED8"); dot=Dot(axes.c2p(1,1),color=BLACK)。参数与坐标用数学关系计算。

07.5–07.6 可独立控制的原生对象参考（axes 已定义）：graph=axes.plot(lambda x:x*x,x_range=[0,1],color=BLACK)；dot=Dot(axes.c2p(1,1),color=BLACK)；projection=DashedLine(axes.c2p(1,1),axes.c2p(1,0),color=GRAY)；label=MathTex(r"A(1,1)",color=BLACK).next_to(dot,UR,buff=0.16)。标签位置是候选，须结合实际图形调整。各对象独立添加或撤去，整体迁移可分组；图层顺序用实际 Manim 对象控制。动态图形可使用 ValueTracker 和 always_redraw 或 updater 按真实参数同步更新；避免将固定旧坐标写入动态标签。绘图必须遵循现有 AuthoredScene、cue、安全及接口契约，不引入额外绘图服务或自定义图引擎。

07.7–07.9：ValueTracker 统一参数；always_redraw 或 updater 从实际数学函数及 axes.c2p 获得位置。停止演示时先固定 tracker 当前值，再按需清除该动态对象自身的 updater，保留当前几何；隐藏前停止不需要的更新。继续动态演示时用当前参数重新绑定一次必要 updater，不重复注册；如用 always_redraw 可重建对应对象并替换静态对象。跨幕重新创建 tracker 和依赖对象，不能引用前一场景对象。移动图组时处理会覆盖位置的 updater，不依赖未验证的相机接口。
