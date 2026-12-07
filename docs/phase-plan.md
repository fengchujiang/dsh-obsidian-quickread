# 开发阶段计划 — Personal Knowledge Workspace

> Phase 1 交付物（2026-11-12）。每阶段收尾必须：实际运行测试 → 修复 → 更新文档（文档-代码同步铁律）→ 向用户汇报（已完成功能 / 新增修改文件 / 技术方案 / 测试结果 / 存在问题 / 下阶段计划）。工时为粗估（净开发，不含等用户配置的时间）。

## Phase 2：新插件基础框架（估 12–16h）

任务：
1. 目录脚手架 + cordis-plugin/package.json + cordis.patch.yml + build.mjs（esbuild client / tsc host）。
2. 宿主半边：ctx.subprocess 托管 pythonw.exe、runtime.json Token 交换、webServer `/pkw` prefix 反代（GET/POST/SSE 透传）、/api/health 轮询状态机。
3. Python 后端：FastAPI 工厂 + lifespan、/api/health、runtime.json 写盘（0600）、Bearer 鉴权中间件、统一错误包络、滚动日志、SQLite 连接管理 + user_version 迁移器 + 首批迁移（9 表骨架）。
4. 客户端半边：conversation.view 主 Tab 注册 + 左侧导航壳骨架 + 全局状态横幅（ready/starting/offline/crashed + 重启按钮）+ api.ts 封装。
5. scripts/install.ps1（venv 创建 + 依赖安装）、start/stop.ps1、doctor.ps1；smoke 测试脚本。

交付：能正常启动/关闭/崩溃恢复的空插件。
验收门：① 插件反复启停 10 次，python 进程零残留；② 手杀后端进程 → 前端 3 秒内显示离线并可一键重启；③ 卸载插件 → 子进程与 Job Object 释放；④ `pytest tests/test_health.py` 通过。

## Phase 3：UI 框架（估 10–14h）

任务：Fluent 2 令牌体系（亮色默认+深色，继承旧 design.md 并扩展亮色对照）；左侧导航六页路由；首页静态骨架（时间条占位 + 四区卡片布局）；设置页框架（七栏目表单骨架 + 保存通道接通 app_settings）；加载/空/错误/成功四态组件。
验收门：六页导航可用；主题切换；16:9 无溢出；设置写入 SQLite 并回显。

## Phase 4：链接收藏迁移（估 24–30h）

任务：六渠道抽取器迁移（common/weixin 直接抽取；bilibili/xhs/youtube/douyin 参照重写 async 化；webpage 降级保留）；任务队列服务化（线程池 + 七阶段状态机 + SSE）；查重双保险（url_norm 唯一约束 + vault search）；降级链接卡片 + 重试/删除/批量/清空；图片下载 + OCR + 附件直写；抖音旁路（vendor 新克隆 + ctypes Job Object + 5560）；CLI 封装接入；队列管理页 + 任务详情日志页；import-legacy-config.ps1 凭证一次性导入。
验收门：六渠道各 1 条真实链接 E2E PASS（对照旧项目验收记录）；重复提交判重；重启后任务状态恢复；手杀后端中断任务可重试；旧项目目录零改动核验通过。

## Phase 5：知识归纳（估 12–16h）

任务：AI Provider 抽象（注册表 + deepseek 实现 + 连接测试）；输入管道（文本/文件 txt·md·pdf·docx/链接/拖拽）；AI 结构化整理（继承旧提示词工程 + 白名单 + 四级 JSON 修复链，扩展归纳型提示词）；YAML 模板可配；左右双栏预览（原始内容 | Markdown 预览）；确认写入（选目录/标题，成功显示路径）；防覆盖保护（AI 过程不写盘，确认后才写）。
验收门：TXT/MD/PDF/DOCX/链接五类输入各 1 例 PASS；生成的笔记 frontmatter/结构符合模板；写入路径回显正确。

## Phase 6：Dataview 可视化查询（估 20–26h）

任务：vault 只读索引器（frontmatter/正文/字数/链接/附件，增量刷新）；元数据词表接口；条件构建器 UI（标签/关键词/时间（创建|修改 × 8 种范围）/文件夹/类型/来源/状态/高级条件）；AND/OR/NOT 分组条件树（增删/调序/组嵌套）；DQL 生成器（TABLE/LIST/TASK/CALENDAR、转义、语法校验）；结果预览（点击打开笔记）；查询笔记生成（标题/说明/条件摘要/代码块/结果区）+ 模板库 CRUD。
验收门：总指令 §8.1 的示例组合查询（分组 AND/OR + 时间范围 + 文件夹）生成的 DQL 在 Obsidian 中真实可执行；黄金样本单测覆盖转义与边界。

## Phase 7：番茄时钟（估 10–14h）

任务：时间戳基准计时器（防休眠/切窗偏差）；专注/短休/长休循环 + 跳过/暂停/继续/重置；设置持久化；会话落库与中断恢复；系统通知 + 提示音（可关）；日/周/月统计图表 + 历史记录 + 中断次数/平均时长。
验收门：系统休眠唤醒后剩余时间正确；重开插件恢复进行中会话；统计与手算一致。

## Phase 8：首页时间天气（估 8–12h）

任务：本地时间（秒级实时、地区/时区可配、自动识别失败给选择入口）；农历（cnlunar）；Open-Meteo 五天预报 + geocoding 搜索 + 定时缓存更新 + 失败回读缓存 + 最后更新时间显示；首页四区卡片接真实数据。
验收门：断网显示缓存与降级标记；地区边界（跨日/跨年）农历正确；缓存龄显示。

## Phase 9：联调与稳定性测试（估 12–16h）

测试清单（总指令 §十三）：插件反复启停 / 后端崩溃恢复 / 网络断开 / AI API 超时 / Obsidian CLI 不可用 / Vault 路径不存在 / 任务重复执行 / 数据库异常 / 番茄钟中断恢复 / 天气接口异常 / 长时间运行（≥8h）/ 多任务并发提交。
交付：测试报告 + 修复清单；全量文档同步。

## 里程碑汇总

| 阶段 | 交付 | 粗估 |
|---|---|---|
| Phase 2 | 可启停的空插件（子进程托管闭环） | 12–16h |
| Phase 3 | Fluent 2 UI 框架 + 六页导航 | 10–14h |
| Phase 4 | 完整链接收藏（迁移完成） | 24–30h |
| Phase 5 | 知识归纳 | 12–16h |
| Phase 6 | Dataview 可视化查询 | 20–26h |
| Phase 7 | 番茄时钟 | 10–14h |
| Phase 8 | 首页时间天气 | 8–12h |
| Phase 9 | 稳定性测试报告 | 12–16h |
| **合计** | | **108–144h** |

依赖关系：2→3→4→5→6→7→8→9 严格顺序；4 与 5 可在 3 完成后并行推进（如需压缩周期）。

需用户提供/确认的时机（均不阻塞开发）：Phase 4 前——平台授权可用性确认（可先扫码采集器迁移后重扫）；Phase 5 前——AI API Key（可先实现配置入口）；全程——各阶段验收时真实链接/文件样例。
