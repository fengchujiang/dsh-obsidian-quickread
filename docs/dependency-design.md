# 新旧项目依赖关系设计

## 1. 总原则

1. **物理独立**：新项目根 = `default-workspace/personal-knowledge-workspace/`；旧项目 `link_to_obsidian/` 一个字节都不改。
2. **运行时零共享**：不共享进程、端口、配置文件、日志、临时目录。
3. **依赖方向单向**：新项目 →（只读借鉴/复制）→ 旧项目；禁止反向。
4. **代码搬运留痕**：抽取的文件头部注明「源自 link_to_obsidian@<文件>（只读抽取适配）」。

## 2. 依赖类型矩阵

| 类型 | 允许 | 内容 |
|---|---|---|
| 知识级 | ✅ | 行为规格、坑清单、提示词工程、Fluent 2 设计规范、架构决策史 |
| 代码级 | ✅ 复制后适配 | obsidian_cli.py / common.py / weixin.py / cache.py / 扫码登录脚本 / 测试三件套 / design.md token |
| 数据级 | ✅ 共享 Vault（约定） | 同一 Vault 的收件箱生命周期约定；查重走 CLI search 幂等；标签词典与目录骨架复用 |
| 凭证级 | ✅ 一次性导入 | 「从旧项目导入配置」脚本：只读旧 config.json → 写入新 SQLite → 用户确认后生效；旧文件不动 |
| 运行级 | ❌ | 不调用旧服务端口、不 spawn 旧脚本、不 import 旧模块、不共用 vendor 目录 |

## 3. 资源隔离规划

| 资源 | 旧项目 | 新项目 |
|---|---|---|
| 主服务端口 | 8765（回退 8766..8784） | 127.0.0.1:8790（可配置） |
| 抖音旁路端口 | 5555（vendor 写死） | 5560（参数化；vendor 独立重新克隆） |
| 任务存储 | jobs.json | SQLite（python-backend/data/） |
| 配置 | config.json | SQLite app_settings（敏感项独立加密存储） |
| 临时目录 | 项目根 _img_tmp 等 | python-backend/data/tmp，随任务清理 |
| Python 环境 | 系统 Python | python-backend/.venv 独立虚拟环境 |
| 日志 | stdout / douyin_server.log | python-backend/data/logs/ 滚动日志 |

## 4. Vault 共存策略（新旧项目可同时使用同一 Vault）

- 写入路径一致：双方都走官方 Obsidian CLI（vault=AI），都遵守 00_Inbox / 📥 前缀 / status / 标签词典约定 → 查重与生命周期天然兼容。
- 冲突面：并发 create 同名 → 双方都有 `_exists` 前置拦截 + 日期后缀兜底；图片 06_Attachments hash 命名天然去重。
- 新项目默认归档目录建议仍为 00_Inbox（与旧项目一致，保持生命周期统一），可在设置中改。

## 5. GPL-3.0 合规（vendor/TikTokDownloader）

- 新项目**不复制**旧 vendor 目录，改为重新克隆上游（记录 commit）放入 `python-backend/vendor/`，以独立子进程 + 127.0.0.1 HTTP 旁路集成（与旧项目同模式）。
- 独立进程 + 本机通信一般不构成衍生作品，主项目代码不受传染；若对外分发该 vendored 副本须附 GPL 文本与源码获取指引；个人自用无额外义务。

## 6. 破坏性风险检查表（每 Phase 收尾核验）

- [ ] 旧项目文件内容零变化（对照 git status / 文件哈希抽查）。
- [ ] 8765 / 5555 端口不被新项目占用。
- [ ] 旧 jobs.json / config.json / storage_state 不被新代码读写。
- [ ] Vault 中新旧行为互不污染（查重双保险沿用）。
- [ ] DSH 本体源码（asar）零修改。
