# 旧项目技术架构分析 — link_to_obsidian（链接收藏夹）

> Phase 1 交付物（只读尽调，2026-11-12）。结论全部来自实读代码，证据格式 `文件:行号`；config.json / storage_state 中一切凭证值以 *** 掩码。本分析未对旧项目做任何修改。

## 1. 定位与规模

- 一句话：粘贴链接或分享文案 → 六平台抓取 → DeepSeek JSON 模式整理 → 受控标签 → 官方 Obsidian CLI 写入 Vault 收件箱（📥 未读 → ✅ 已读生命周期）。
- 规模：自研 Python 约 2600 行（17 个 .py）+ 内联单页前端 361 行（web/index.html）+ `vendor/TikTokDownloader` 完整上游克隆（DouK-Downloader v5.8，GPL-3.0，commit f766a6e，git 工作树干净 = 未改动）。
- 运行形态：本机三进程——主服务 8765（server.py，stdlib ThreadingHTTPServer）、抖音旁路 5555（douyin_server.py 拉起 vendor APIServer）、Obsidian CLI 子进程（每次调用一次性）。前端为浏览器打开的静态单页。

## 2. 进程拓扑与数据流

```text
浏览器(127.0.0.1:8765 静态页) → server.py（ThreadingHTTPServer，每请求一线程）
  → queue.Queue 单 daemon worker 串行消费（并发=1，RLock 护 _jobs）
     [1] extractors 抓取 → 同构 JSON
     [2] 图片下载(common.py) + OCR(rapidocr)
     [3] llm.build_note → DeepSeek JSON
     [4] obsidian_cli.create(1000字符分块) + property:set → 00_Inbox/📥标题.md
     [5] 图片移入 vault/06_Attachments
douyin_server.py → vendor/TikTokDownloader APIServer(127.0.0.1:5555)
Obsidian.com vault=AI <cmd>（CREATE_NO_WINDOW；CLI 首命令自动拉起 Obsidian）
```

## 3. HTTP API 与任务模型（server.py, 488 行）

### 3.1 端点表

| 方法/路径 | 作用 | 证据 |
|---|---|---|
| GET / | 单页前端 | S:325-332 |
| GET /api/status | {cli_ok,cli_msg,api_key_set,sessdata_set,douyin_cookie_set,douyin_api_ok,xhs_cookie_set,vault,vault_path} | S:333-344 |
| GET /api/jobs | 最近 100 条倒序 | S:345-347 |
| POST /api/submit | {urls[]}→{added[],skipped}；每行正则抽 http 链接，支持分享文案 | S:352-375 |
| POST /api/read | {path}→{ok,path} 标为已读 | S:376-389 |
| POST /api/retry | {id}；进行中拒绝重试；manual 旧卡先删再排队 | S:390-413 |
| POST /api/clear | 清空队列 | S:414-418 |
| POST /api/clear-cache | →{freed,freed_text,details[:20]} | S:419-428 |
| POST /api/open | {path} 打开笔记 | S:429-435 |
| POST /api/settings | {api_key,sessdata,douyin_cookie,xiaohongshu_cookie} 覆写 config | S:436-444 |
| POST /api/check-cli | 强制刷新 CLI 健康探测 | S:445-447 |

### 3.2 任务对象（jobs.json 单条全字段）

`id, url, state, stage, created` + 可选 `title, note_path, tags, finished, error, manual, llm_error, images_error, images_count, read`（S:31,369-370,407-410,250-251,238,269,384-385）。

### 3.3 状态机

queued → running → done | duplicate | error；`manual=降级链接卡片`（done+manual 可重试）。服务重启时 queued/running → error「服务重启中断」（S:58-60）。重试仅允许 error 或 done+manual（S:401-411）。

### 3.4 去重三保险

① 提交时 in-flight 原始 URL 查重（S:367）；② 处理时规范化 URL → OC.find_by_url 全库 search（S:209）+ 已完成 job 的 note_path（S:215-220）；③ 标题撞库加 MMDD 后缀（S:255-260）。

### 3.5 持久化与生命周期

每次状态变更全量重写 jobs.json、留 500 条（S:76-80）；date≠今天 → 清队列+落盘+后台线程清缓存（S:53-65）。CLI 健康检查 30s TTL（S:286-291）；抖音 /docs 实时探测（S:294-302）。

### 3.6 线程与健壮性

ThreadingHTTPServer 每请求一线程（S:469）+ 单 worker 串行（S:278-283,477）+ RLock（S:30,77）；防僵尸：8765 已有本服务则直接退出（S:453-461）；端口占用回退 8765..8784（S:465-476）。

## 4. 六渠道抽取层（extractors/）

统一契约：`fetch(url,…) → {url_type, url(规范化), title, author, publish_date, content|transcript(+_lang/_source), images[], needs_manual, reason}`；needs_manual=true 时服务端降级为链接卡片（#待整理）。

| 渠道 | 核心机制 | 鉴权 | 降级/限制 | 证据 |
|---|---|---|---|---|
| bilibili | wbi 签名（MIXIN_KEY_ENC_TAB+MD5）；元信息/章节 view_points/弹幕 dm/list.so(raw-deflate)/评论 | SESSDATA 可选（解锁 AI 字幕/官方总结/完整热评） | 匿名 reply/main 置顶+legacy x/v2/reply 热评；URL 剥跟踪参数防误判重 | bilibili.py:15-40,65-71,81-116,119-170,173-185,240-253,207-211 |
| weixin | SSR HTML；js_content 位置切分（起点→其后最近 `<script`） | 无需 | <50KB 验证页检测；图片 data-src 优先/mmbiz 过滤/svg 跳过/≤30 | weixin.py:30-39,69-73,42-61 |
| xiaohongshu | requests 读 `__INITIAL_STATE__` 快路径 → Playwright 渲染兜底（storage_state，水合轮询≤15s 实测 1s） | 扫码 Cookie+UA | 视频笔记 needs_manual；xsec_token 必须保留 | xiaohongshu.py:59-67,80-113,117-123,146-149 |
| douyin | 本地 TikTokDownloader API(5555)：/douyin/share 短链 → /douyin/detail(cookie 逐请求传) → playwm→play 去水印下载 → whisper 转写 | 扫码 Cookie+UA | 下载上限 200MB | douyin.py:47-61,76-77,93-103,105,64-74 |
| youtube | yt-dlp 元数据 → youtube-transcript-api(en→zh-Hans→any) → bestaudio+whisper | 无需（TUN 直连） | config.youtube_proxy 备用 | youtube.py:36-47,50-74,77-102 |
| webpage | 剥噪音→块切片→30 块滑窗文本密度 | 无需 | 失败降级 og:description | webpage.py:37-60,108-110 |

公共能力：图片 magic bytes 定扩展名、sha1 短 hash 命名、单张 10MB（common.py:59-101）；http_get gzip+瞬态错误指数退避重试；ASR faster-whisper CPU int8+VAD、HF 端点探测直连优先（asr.py:27-35）；OCR rapidocr。

## 5. Obsidian CLI 封装层（obsidian_cli.py, 347 行）

- 定位链：`which("obsidian")` → `%LOCALAPPDATA%\Programs\Obsidian\Obsidian.com` → `C:\Program Files\Obsidian\Obsidian.com`（:22-25,51-58）；调用形态 `[exe, "vault=名", ...]`（:90）。
- 命令全集：create / append / read / delete / open newtab / rename / move / property:set / files(ext=md,folder) / search(query,format=json) / tags counts / folders / plugins:enabled / commands / plugin:install / plugin:enable / unresolved / orphans / deadends / version / audit（:151-333）。
- 转义：已有 \n\t 字面量的反斜杠先改 `/`（:121）；换行→\n 字面量（:122-123）；非 RAW_QUOTES 时 `"` → 弯引号（:124-125）。
- 分块：≤1000 字符、按换行边界切、禁孤立尾反斜杠（:129-146）。起因：CLI content>1500 字符时重定向器丢参 → Obsidian 弹模态 Error 窗卡死全部 IPC（1500 PASS / 2000 必炸，二分实测）。
- 防重名：create 前 `_exists()` 拦截 + 后复查（CLI 同名静默生成"名 1.md"）（:151-170）。
- 错误恢复："unable to find Obsidian" → sleep 8s 重试一次（:100-108）；全部调用 CREATE_NO_WINDOW（:67）；check_cli 先 tasklist 预检，防状态检查反复拉起用户关掉的 Obsidian（:336-347）。
- mark_read = property:set → 去 📥 前缀 → move 01_Notes（:203-217）；find_by_url 剥协议前缀再 search（:270-280）。

## 6. AI 生成层（llm.py, 391 行）

- API：`https://api.deepseek.com/chat/completions`，response_format=json_object，temperature 1.1、max_tokens 6000；429/5xx 指数退避重试 3 次（:11,34-47,48-74）。
- 输出契约：单 JSON `{title, summary, key_points, tags{domain,type,application}, related, expressions, body}`（SYSTEM :204-257）。
- 双重防线（代码不信任模型）：标签白名单三维度词表 + `FORBIDDEN_PREFIX="价值/"` 强制过滤，type 缺省补「类型/知识」（:14-21,315-327）；内链候选 = 已有标题清单注入 prompt，清单外 `[[..]]` 正则降级纯文本（:299-301,332-340）。
- 长文 map-reduce：>24000 字按 12000 分段、每段 1200 token 摘要（:81-91）。
- JSON 容错链：`_parse_llm_json` 四级（直接 loads → 正则截 {} → strict=False → json_repair 库）+ 外层 3 次降温度重试（1.1→0.8）（:260-279,302-311）。
- 英文逻辑：expressions≤10 条代码确定性渲染「## 英语表达」（:349-374）；transcript_lang 以 en 开头时程序追加「## 英文完整字幕」全文（零 token）（:376-384）。

## 7. 配置与凭证

config.json 16 键（值掩码）：`vault_name, vault_path, api_key, sessdata, douyin_cookie, xiaohongshu_cookie, youtube_proxy, whisper_model, ocr_enable, max_images, model, port, raw_quotes, xiaohongshu_ua, douyin_ua`。读写位置散布各模块（详见尽调底稿）。
扫码采集器（xhs_login.py 84 行 / douyin_login.py 82 行）：Playwright 有头 → 轮询关键 Cookie（web_session / sessionid，3s×40 次）→ 三件套落盘：Cookie 串 + 浏览器 UA + storage_state；UA 一致性是风控关键；复跑自动复用登录态。

## 8. 前端与设计规范

web/index.html（361 行，原生 JS 零构建）：多行提交、进度卡片（状态徽章/标题/标签/错误行/重试/打开/标为已读）、设置对话框（4 凭证 password，扫码渠道提示用 bat）、清空列表/缓存 destructive 按钮、toast 2.8s、Esc/遮罩关对话框、esc() 防 XSS。轮询：活跃 1800ms+闲时自停，status 恒 15s（:340-350）。

design.md（104 行）Fluent 2 规范**整套可直接继承**：:root token（深色蓝灰中性 + 通信蓝 #479ef5、三语义色各配 14% 底色）、4px 网格、4/12/pill 三级圆角、120/200ms + cubic-bezier(.33,0,.15,1)、Segoe UI 中文栈、Primary/Subtle/Toolbtn 三型按钮、pill 圆点徽章五态、Fluent Dialog/Toast、focus-visible 2px accent 焦点环、prefers-reduced-motion 降级。

## 9. 支撑脚本

- cache.py（85 行）：清 `_douyin_tmp.mp4` / `_img_tmp/` 残留（跳过进行中任务）/ TEMP 的 yt_*、Playwright 残留 profile、vendor Log；保护 whisper 模型 / Chromium / config / 两 storage_state / vault / jobs.json。
- init_vault.py（324 行）：CLI 转义往返测试（含 RAW_QUOTES 探测写回 config）→ 8 目录骨架 + 标签词典/模板/Bases 阅读队列 → Templater 先 install→直写 data.json→再 enable → Buttons → 按钮链路端到端验证。
- fetch_link.py（67 行）：URL 路由 + CLI JSON 输出，独立调试入口；test_chunks.py / verify_button2.py / e2e_test.py：分块单测 / 按钮链路 / 端到端验收。

## 10. 依赖清单（import 重建；**无 requirements.txt**）

| 包 | 用途 | 重量/风险 |
|---|---|---|
| faster-whisper | 抖音/YouTube ASR | 重型（CTranslate2 + 模型 ~460MB 缓存） |
| av | whisper 依赖 | **隐性 pin 15.1.0**（仅 MEMORY.md 记载；19.x 签名变更即崩） |
| rapidocr-onnxruntime | 图片 OCR | 重型（onnxruntime） |
| playwright | 扫码采集 / 小红书兜底 | 重型（Chromium） |
| yt-dlp / youtube-transcript-api | YouTube 元数据/字幕 | 轻 |
| json_repair | LLM JSON 修复 | 轻 |
| （vendor 自带）fastapi/uvicorn/pydantic/aiosqlite/curl-cffi/lxml/rich | TikTokDownloader | 随 vendor 克隆 |

## 11. 文档与代码差异（以代码为准）

1. YouTube 实为**两级**降级——yt-dlp 字幕层未实现（youtube.py:113-116 直接落入音频转写；MEMORY 自注"未来可扩展"）。
2. AGENTS.md 写「Obsidian 1.15+」，obsidian_cli.py:5 写「1.12.7+」。
3. cache.py:57 清根目录 `_douyin_tmp.mp4`，但文件实际写在 extractors/ 下（douyin.py:92）→ 崩溃残留清不到（正常路径 finally 已删，无害）。
4. AGENTS「闲时降频」与实际 status 恒 15s 不符（web:350）。

## 12. 迁移到 FastAPI+SQLite 必须处理的坑

1. **全链路同步阻塞**（urllib/Playwright/whisper/CLI 子进程，单任务最长 180s×3 重试）→ 线程池执行，禁止 async 直调；WhisperModel 全局缓存（现状每次新建，asr.py:28）。
2. **模块级可变全局**（_jobs/_lock/_q、OC.RAW_QUOTES、ocr._engine、douyin 的 os.chdir）→ 并发>1 必坏，须实例化/隔离。
3. **Windows 细节**：CREATE_NO_WINDOW（否则闪窗）、pythonw stdout=None 陷阱、GBK 控制台（bat 为 GBK 编码、测试需 stdout.reconfigure utf-8）。
4. **三处分散的进程生命周期**（8765 防僵尸 / 5555 旁路 / bat 探测）→ 统一为托管子进程+健康检查+优雅退出；daemon 线程硬杀丢任务靠重启标记 error 兜底。
5. **jobs.json 全量重写写放大** + 500 条截断 + 内存集合查重 → SQLite 表 + 唯一约束顺带解决。
6. **5555 端口 vendor 写死无回退** → 新项目必须端口参数化。

## 13. GPL-3.0 合规评估（vendor/TikTokDownloader）

vendor 为上游完整克隆（未改动）。独立子进程 + localhost HTTP 通信一般不构成衍生作品，主项目代码不受传染；若随新项目分发该 vendored 副本须附 GPL 文本与源码获取指引；个人自用无额外义务。新项目沿用「子进程旁路服务」隔离模式。
