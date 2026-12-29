# 本机 Agent 环境复用

目标：独立 Agent 优先复用已有环境；新增工具或库兼容旧任务时更新原环境，不因需要安装依赖就另建副本。

## 使用前

恢复已有任务后，在首次执行依赖安装、构建或测试前重新读取本流程，并执行下列检查。已有兼容环境优先继续使用，通过 `agent-env` 协调后续运行与更新，不默认重建；缺少工具或库时先尝试兼容扩展。纯聊天或不涉及环境的操作不触发扫描。历史重复环境只有在确认无活跃依赖、无独有内容后，才另行评估合并或清理，不强行切换或删除。

1. 检查项目说明、锁文件、现有 `.venv` / `node_modules` 和 `~/.bin/agent-env status`，使用符合当前任务的环境。status 是已通过入口更新的环境登记，不是全机环境自动发现器。
2. 需要补依赖时，检查解释器、平台、现有依赖版本、安装脚本及项目精确锁定要求。新增包不等于不影响旧依赖；先查看包管理器安装计划。
3. 同一 Python 环境以 `.venv` 的规范路径作为锁对象；同一 Node 环境以包含 `node_modules` 的项目根目录作为锁对象。所有 Agent 必须使用同一对象，不要对它的父目录另建锁。

## 命令入口

```sh
~/.bin/agent-env status
~/.bin/agent-env exec --env /absolute/project/.venv -- /absolute/project/.venv/bin/python task.py
~/.bin/agent-env exec --env /absolute/project -- npm test
```

安装、修复及其他修改依赖目录的命令使用 `--update`。锁对象目录必须已存在；首次创建环境时先 `mkdir -p` 建空目录，再通过独占入口运行 `uv venv`。返回 75 表示环境忙，先推进其他工作或稍后重试；不要立即创建重复环境。原环境确实不兼容、需要严格隔离，或等待影响必须立即完成的任务时才建新环境。

Python 兼容扩展示例（先将绝对路径 `ENV_PATH` 和 `TASK_DIR` 通过 `export` 传给子进程）：

```sh
# 在一次独占操作中执行冻结、预演、安装、旧功能验证，避免检查与更新之间插入另一位更新者。
~/.bin/agent-env exec --update --env "$ENV_PATH" -- /bin/sh "$TASK_DIR/extend-environment.sh"
```

脚本中使用 `set -eu`，按顺序执行：

```sh
uv pip freeze --python "$ENV_PATH/bin/python" > "$TASK_DIR/before.txt"
uv pip install --python "$ENV_PATH/bin/python" --constraint "$TASK_DIR/before.txt" --dry-run '所需包及版本约束'
# 核查计划；自动执行时须有机器可核验的约束，不能只打印计划便声称已审查。
uv pip install --python "$ENV_PATH/bin/python" --constraint "$TASK_DIR/before.txt" '所需包及版本约束'
uv pip check --python "$ENV_PATH/bin/python"
# 追加旧任务关键检查和新工具检查；任一步失败则整次更新失败。
```

冻结约束能防止现有包被升级降级，但不证明所有行为兼容。额外包可能遮蔽模块或命令、触发插件发现。存在 editable、本地源、不同构建配置等情况时进一步核对，不机械套用。精确环境不得添加锁文件之外的包；不改包管理器、不擅改锁文件，也不使用 `uv sync` / `npm ci` 去更新需要保留额外依赖的共享环境。

Node 项目优先复用已满足锁文件的安装。项目依赖变更遵循项目锁文件流程；额外命令行工具优先使用独立但可复用的工具环境，避免改变项目的可复现依赖树。不要让多个任务并发运行安装命令。

## 缓存和边界

- 入口对子进程设置默认 uv、npm、Go、Yarn、pip 共享缓存，位于 `/Volumes/7100s/.codex-local/caches`，尊重已经显式设置的缓存变量。一般不另建 scratch 下载缓存；隔离测试可覆盖并说明原因。
- npm 使用 `caches/npm` 作为缓存根，其中 `_cacache` 链接到已有 `caches/npm-cacache`，复用现有内容而不嵌套创建第二份下载缓存。
- 外置卷未挂载时入口拒绝执行，不回退到内置盘。其他机器可显式配置 `AGENT_ENV_CACHE_ROOT`；状态位置可配置 `AGENT_ENV_STATE`。不迁移或删除现有缓存。
- 使用共享锁允许多个前台命令同时运行；更新锁排斥读取和更新。失败或中断的更新标记为待检查，普通运行会被阻止，修复并验证成功后才能恢复。
- 锁是协作约定，不能保护绕过入口的程序。首次接管既有环境必须检查旧进程；本入口不终止它们，也不自动证明无人使用。
- 所有依赖子进程必须保持前台并等待完成；禁止借入口启动脱离父进程的服务。异常杀死入口时需检查遗留子进程，不能只凭锁已释放就更新。
- 同一环境可以累积兼容工具，但不能据此把所有项目合并成一个全局环境。保护源码、任务产物和独有状态。未实现自动兼容性求解、环境迁移或自动清理。

## 生效与回退

`~/.bin` 已链接 dotfiles 的 `bin`，不需要改 shell 启动文件或重启服务。全局 AGENTS.md 指向本文件；新会话读取后使用，已运行的旧会话不会自动获得新指令，不能当作已经全部接入。

回退本次 AGENTS.md 新增段落并停止调用入口即可；不要整份覆盖已有用户修改。没有替换现有 Python、Node 或项目环境。运行记录位于 `~/.local/state/agent-env`，只记录路径、时间、状态和会话 ID，不记录命令参数或凭据。
