# 需要重新开发的功能清单

> 判定标准：旧项目没有对应物，或对应物必须在新架构（Cordis 插件 + FastAPI + SQLite + React）下重建。可复用部分见《可复用功能清单》（reusable-modules.md）。

## A. 插件壳与运行时（全新）

| 项 | 内容 | 依据 |
|---|---|---|
| A1 Cordis 插件工程 | package.json（dsh.bundle.patch + dsh.client）+ 宿主半边（ESM apply(ctx)）+ 客户端半边（__ModuleLoader__ lazy-CJS bundle）+ 打包构建与 file: 安装链路 | 旧项目无插件形态 |
| A2 Python 子进程托管 | 用 Harness 官方 ctx.subprocess 服务启动/健康检查/崩溃恢复/卸载清理 | 旧项目靠 bat + 防僵尸补丁，无托管 |
| A3 后端生命周期状态机 | stopped→starting→ready→crashed→restarting；前端连接状态横幅 + 重启入口 | 全新 |
| A4 交付脚本 | scripts/install.ps1 / start.ps1 / stop.ps1 / doctor.ps1；venv 自动初始化 + requirements.txt 锁定（含 av==15.1.0） | 旧项目无 requirements.txt |

## B. 后端服务骨架（全新）

- B1 FastAPI + uvicorn，只绑 127.0.0.1（默认端口 8790，可配置，避开旧项目 8765/5555 与 DSH GUI 59863）。
- B2 `/api/health` 健康检查 + `/api/v1/*` 版本化路由。
- B3 统一错误码 / 响应包络 / 日志规范（敏感凭证脱敏）。
- B4 本机随机 Token 鉴权 + CORS 收敛到 DSH 同源。
- B5 SSE 任务状态实时流 + 轮询兜底。
- B6 Pydantic 契约模型 + OpenAPI 导出（shared/api-contracts，作为前后端单一事实源）。

## C. 数据层（全新）

- C1 SQLite + 轻量迁移器（PRAGMA user_version 递增；禁止启动覆盖数据；WAL 模式）。
- C2 九张表：app_settings / ai_providers / link_tasks / link_cache / knowledge_tasks / query_templates / pomodoro_sessions / task_logs / weather_cache。
- C3 敏感字段安全存储（DPAPI 加密或至少独立加密表），日志零凭证。

## D. 六大业务模块

| 模块 | 新开发内容 | 继承自旧项目 |
|---|---|---|
| D1 链接收藏（服务化） | 队列服务化（并发可配）、七阶段状态机、SSE 进度、失败重试/清理/批量处理、任务详情日志页 | 旧编排语义 + 六渠道抽取器 |
| D2 知识归纳 | 全新：输入（文本/文件 txt·md·pdf·docx/链接/拖拽）→ AI 结构化 → 双栏预览 → 确认写入；YAML 模板可配；AI Provider 抽象层 | llm.py 提示词/白名单/四级容错链 |
| D3 Dataview 可视化查询 | 全新：vault 元数据索引器、条件树（AND/OR/NOT 分组）、DQL 生成器（转义+语法校验）、TABLE/LIST/TASK/CALENDAR、查询模板库、结果预览 | 仅 vault 骨架/标签词典约定 |
| D4 番茄钟 | 全新：时间戳基准计时、专注/短休/长休循环、持久化恢复、系统通知/提示音、日/周/月统计图表 | 无 |
| D5 时间/天气 | 全新：时区/农历（cnlunar）/地区管理、Open-Meteo 五天预报 + 缓存降级 + 更新时间显示 | 2026-11-10 三功能扩展调研知识 |
| D6 设置中心 | 全新：七栏目设置页 + 各项连接测试 + 配置备份/恢复 + 缓存/日志管理 | 旧设置对话框语义 |

## E. 前端 UI（全新 React）

- E1 Fluent 2 令牌体系：**亮色默认 + 深色主题**（继承 design.md 深色 token，扩展亮色对照表），跟随 DSH --dsw-* 变量。
- E2 左侧导航六页：首页 / 链接收藏 / 知识归纳 / Dataview 查询 / 番茄时钟 / 设置。
- E3 首页 Dashboard：顶部时间条（日期/时间到秒/星期/农历/地区/五天天气）+ 中部双区卡片（链接收藏 + 知识归纳）+ 底部（Dataview 可视化 + 番茄钟）。
- E4 各模块完整操作页（队列管理、双栏归纳、条件构建器、计时器、统计）。
- E5 加载/成功/失败/空四态全覆盖；后端离线状态全局横幅。
- E6 16:9 桌面适配，防溢出防挤压。

## F. 已知缺陷修复（重写时顺带解决）

- F1 YouTube 补真三级降级（yt-dlp 字幕层落地）。
- F2 WhisperModel 全局缓存（旧代码每次新建）。
- F3 标题唯一性改 SQLite 唯一约束（替代内存集合 + MMDD 后缀补丁）。
- F4 进程生命周期统一托管（替代三处分散的 bat/防僵尸补丁）。
- F5 cache 清理路径修正（_douyin_tmp.mp4 实际位置）。
- F6 文档-代码强制同步铁律从项目第一天建立（沿用旧项目机制）。

## G. 测试体系（全新）

- G1 pytest 单测：抽取器 mock、DQL 生成黄金样本、任务状态机、CLI 分块回归。
- G2 契约测试：OpenAPI 与 TS 类型一致性校验脚本。
- G3 e2e：移植旧 e2e_test.py 并扩展至全部模块。
- G4 Phase 9 稳定性测试清单（总指令 §十三 Phase 9 的 12 项）。
