# 积分流水
- 官方消息流 total_credits 为当前 CLI 会话累计值。新会话直接读取；恢复会话先取官方 session 基线，再计算本轮增量，无法确认时显示未获取。绝不根据 Token、套餐余额或模型倍率估算，不把请求级 Credits 再加到会话累计值。
- 视频使用独立引擎 active_job() 归集首次生成、静态修复及重试调用；新微调使用新的 job ID。聊天按模型任务 ID，工作按业务 ID。录入类型根据实际录入工具调用分类；无法区分的任务保留工作分类。
- Worker 26 的 SQLite 文件位于服务账号 HOME/.jiaoyan-credit-ledger.sqlite3；不保存提示词、回答或凭据。任务ID唯一；重新轮询不重复记账。升级前的历史无法追溯。需要将此文件纳入后续独立 worker 状态备份，现阶段不会自动迁移旧账。
- 独立执行服务需从可信 main 检出后运行 sudo bash deploy/upgrade-qoder-usage.sh。视频适配器仍需正常发布/重启。已授权账号不需要重新登录。
- 真实扣费字段需要服务器实测验证；旧 SDK/CLI 不返回时显示未获取。失败或中断也可能有已返回 Credits，不默认当作免费。运行中的 AI 任务不是已完成视频。

- Worker 27 为视频调用保存官方 Result usage 中可用的 input_tokens/output_tokens；历史 SQLite 自动增列，旧任务未知。总 Tokens 为两字段之和，不额外叠加缓存；任一调用缺失则该任务对应合计未知。视频工作台执行记录按引擎任务 ID 查询同一账本，成片页保留日志入口。SDK 实际字段仍需部署验证。
