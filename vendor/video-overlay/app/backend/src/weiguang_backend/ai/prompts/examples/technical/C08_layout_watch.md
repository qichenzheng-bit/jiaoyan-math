# C08 layout_watch
在相关对象可见后 self.watch_layout("moving_label", label=label, other_label=other_label)，执行相应动画，结束后 self.stop_layout_watch("moving_label")。仅诊断独立对象，不是自动避让。

07.10：watch_layout 仅在正式执行时对指定独立可见对象进行诊断；标签与曲线的任意几何交叠并非都能精确检测。数学上有意相交的图形不作错误分离，结束动态段及时 stop_layout_watch；不强制逐帧审核、不试渲染、不据此新增静态质量门禁。
