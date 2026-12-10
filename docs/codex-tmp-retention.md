# Codex 临时目录保留与恢复

## 当前策略

用户于 2026-11-11 授权：普通临时文件闲置 30 天后进入 7 天隔离期，再自动删除；仍保留未保存代码和活跃任务。配置为 `~/.codex/tmp-lifecycle.json`，入口为用户 LaunchAgent `com.edwardtoday.codex-tmp-lifecycle`。

- 每五分钟运行一次。按持久游标轮转检查，单轮有项目数和耗时预算，阻塞项不会永远挡住后面的项目；一次大型 Git/指纹验证或删除可能超过软时间预算。
- 普通目录和根目录散落文件均覆盖。年龄看整棵树最新修改时间，结合进程命令、cwd/FD、租约和最近会话观察；不是只看目录名或根 mtime。目录任一文件近期改动会保留整个目录。读取不会可靠更新 mtime，因此仍需依赖进程和显式保留保护长期只读任务。
- 普通内容进入隔离区前重验 Git、进程、路径、inode 和完整指纹。未提交/未推送 Git、linked worktree、打开文件、有效 hold、恢复依赖异常或检查错误均保留并记录原因。旧 `active/keep` 标记本身不再永久豁免新策略；仍有效的限时 hold 继续生效。
- 可再生的未跟踪本地 `node_modules`、有 Cargo 标记的 `target` 在闲置 24 小时且工作区无进程使用时可直接清理。源文件 dirty 不保护这些输出；输出中被父仓跟踪的文件、嵌套仓库、纯符号链接 package farm 和 Git 元数据仍受保护。输出清理发生后，本轮不继续隔离整个目录。
- 隔离区位于 `~/.local/share/codex-tmp/quarantine`，与源目录同盘。隔离只移动文件，不释放磁盘空间。七天到期后再次验证内容、进程和 Git，下一维护轮次完成最终删除；内容变化会阻止删除。实际物理释放与“移出 tmp”分别统计。
- 符号链接顶层入口、隐藏入口、旧 compaction 事务和旧隔离对象不自动接管。散落文件的内部隐藏 staging 有日志和恢复流程；无法自动恢复时报告路径并保留。
- 不恢复旧 Codex hook 协议，不从聊天结束事件推断内容无价值。定时器独立运行；旧 CLI 仅保留兼容/修复能力。此变更不是旧设计中全部状态机的迁移或退役。

## 查看与恢复

```sh
~/.bin/codex-tmp status
~/.bin/codex-tmp maintenance --dry-run
~/.bin/codex-tmp restore <原目录名、原文件名或隔离ID>
```

`status` 显示真实 tmp/隔离区占用与最后进度；每项详细记录在 `~/.local/state/codex-tmp/retention.json`。观察记录带时间，表示最近一次检查结果，不代表所有目录刚刚同时被检查。恢复拒绝覆盖已有同名路径；同名有多个隔离版本时使用具体隔离 ID。恢复后的目录有 30 天保护期，恢复的散落文件更新时间以重新开始保留期。已过期且物理删除的普通文件无法通过此工具恢复。

需要临时延长某个已纳管目录的保留期时：

```sh
~/.bin/codex-tmp hold <目录名> --until <带时区的绝对时间> --reason <保留理由>
```

未纳管的重要产物优先移至正式落点；确需原址例外时可用兼容 `create <现有目录名>` 纳管后设置 hold。hold 最长 30 天；不要把整个临时目录变成长期档案。

## 运维、停止与回滚

```sh
launchctl print gui/$(id -u)/com.edwardtoday.codex-tmp-lifecycle
launchctl bootout gui/$(id -u)/com.edwardtoday.codex-tmp-lifecycle
launchctl disable gui/$(id -u)/com.edwardtoday.codex-tmp-lifecycle
```

停止后确认没有旧维护进程，再恢复脚本和配置。2026-11-11 启用前版本位于 `~/.local/state/codex-tmp/backups/20261111-retention/`。回滚定时器不会恢复已删除的可再生产物；七天内的隔离对象先用当前 restore 恢复，再切换旧版本。新策略的 file envelope 与完整指纹需使用当前版本恢复，不交给旧引擎 purge。

启用当前版本：

```sh
plutil -lint ~/Library/LaunchAgents/com.edwardtoday.codex-tmp-lifecycle.plist
launchctl enable gui/$(id -u)/com.edwardtoday.codex-tmp-lifecycle
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.edwardtoday.codex-tmp-lifecycle.plist
```

运行结果以 `retention.json` 的进度、自然调度 canary 的实际隔离、恢复校验和到期删除测试为准，不能仅凭 plist 存在或进程启动声称完成。日志是 `~/.local/state/codex-tmp/launchd.log`，1 MiB 轮转并仅留上一份。

## 验证入口

```sh
python3 -m unittest discover -s tests -p 'test_codex_tmp*.py'
```

回归覆盖完整指纹、普通文件/目录隔离与恢复、七天门槛及实际删除、隔离期间内容变化、真实打开文件、轮转公平性、dirty 源码与可再生产物分离、tracked 输出保护、Git 元数据剪枝、staging/restore 中断恢复、无关挂载警告与未知错误保护。

## 2026-11-11 启用验收

- 本轮全量 168 项测试通过；补充挂载类型限制后，16 项 retention 定向测试再次通过。
- 已启用 LaunchAgent，周期 300 秒；两轮自然运行均退出 0。第二轮记录的脚本 SHA-256 与安装源文件一致。
- 第二轮自然隔离专用 canary 后，通过正式 restore 恢复，SHA-256 一致；测试夹具已清理。
- 独立真实 CLI 演练完成文件和目录的隔离、恢复与到期物理删除；只对演练夹具加速时间，生产隔离对象保留完整七天窗口。
- 前两轮实际检查 27 项生产入口：8 项、397,852,672 allocated bytes 进入隔离；一项未跟踪依赖目录实际回收 237,572,096 allocated bytes。其余保留，后续游标继续推进，不能把这批结果当作全目录已清理。
- 运行证据和测试日志：`~/.local/state/codex-tmp/verification-20261111/`；启动前版本：`~/.local/state/codex-tmp/backups/20261111-retention/`。生产隔离对象七天后的自然删除尚未到期验证。
