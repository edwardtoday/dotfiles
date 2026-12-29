# 计划任务与自动化偏好

由全局 `AGENTS.md` 在创建、修改或执行各宿主（Codex、Antigravity 等）定时任务、自动化、提醒或状态看护时显式引用；普通任务不需加载。文件名保持 `codex-scheduled-tasks.md` 以兼容已有 Codex 自动化提示词路径。

- **Codex**：创建计划任务前先判断类型：定期完成工作或交付成果用 Codex `cron`；只看护状态并在变化时通知用 `Heartbeat`；混合需求应拆分。`cron` 每次创建独立 Session，标题使用 `YYYY-MM-DD <任务名称>`，并动态调用最新版 Skill。
- **Antigravity（`/schedule` / `automation`）**：每次独立运行启动时将新会话标题更新为 `YYYY-MM-DD <任务名称>`（best-effort），动态读取最新版 Skill，并将跨轮次幂等状态保存在明确的状态文件中，不依赖会话记忆。
- **通用回读验收**：创建或修改任何宿主的计划任务后，回读确认类型、周期、状态和执行环境。
