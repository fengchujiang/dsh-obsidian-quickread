# -*- coding: utf-8 -*-
"""知识专题生成：AI 知识理解、交叉分析与知识拓展引擎。

严格对应《Andy AI Knowledge Synthesis Engine》规范：

**九阶段流水线**
1. 主题理解与核心对象识别（`understand_topics`）—— 先理解「文章到底在讲什么」，
   再决定总结方向；禁止按标题/词频定主题。
2. 原始知识提取（在 `build_source_packet` 装配材料时由模型完成，含优先级规则）。
3. 多篇交叉分析（`cross_analyze` 内建：共同点 / 差异互补 / 知识结构）。
4. 按发散深度分支（source_based 严守资料边界 / external_enhanced 真实检索后扩展）。
5. 按整理模式分支（fresh 独立建体系 / incremental 差异对比 + 增量更新记录）。
6. 跨领域知识发现（必须给关联逻辑，禁止仅凭关键词相同）。
7. 潜在机会发现（需应用场景 + 依据 + 价值，不能把知识点包装成机会）。
8. 最终输出结构（一~八节；增量模式追加第九节）。
9. 输出质量控制（`self_check` 代码级校验 + 模型自检提示）。

**代码/AI 分工**
- 代码负责：frontmatter、原始资料与来源清单、增量记录骨架、思维导图、质量校验；
- AI 负责：各节的实质分析与发散内容。
"""
from __future__ import annotations

import datetime
import logging
import re

from ..ai import llm

logger = logging.getLogger("pkw.knowledge.synthesis")

# 单篇材料进模型的预算（字符）
_NOTE_BUDGET = 9000
_TOTAL_BUDGET = 42000

# 思维导图渲染高度（像素）。
# Advanced Mindmap 默认 150px 太矮，用户每次都要手动拖动；此处翻倍到 300px。
# 该值写入 markmap 代码块内部 frontmatter 的 `markmap.height`，插件会读取它。
MINDMAP_HEIGHT = 300

# 规范要求的八节标题（+ 增量第九节）
SEC_OVERVIEW = "# 一、专题概述"
SEC_SYSTEM = "# 二、核心知识体系"
SEC_EXPAND = "# 三、深度分析与知识扩展"
SEC_CROSS = "# 四、跨领域知识关联"
SEC_OPPORTUNITY = "# 五、潜在机会与研究方向"
SEC_OPEN = "# 六、待解决问题"
SEC_NEXT = "# 七、后续学习与研究建议"
SEC_SOURCES = "# 八、原始资料与来源"
SEC_DELTA = "# 九、本次增量更新记录"

CORE_SECTIONS = [SEC_OVERVIEW, SEC_SYSTEM, SEC_EXPAND, SEC_CROSS,
                 SEC_OPPORTUNITY, SEC_OPEN, SEC_NEXT]


# ==================== 阶段 1：主题理解 ====================

_UNDERSTAND_SYSTEM = """你是专业的跨领域知识研究员。当前任务**只做理解，不做总结**。

对每一份资料，判断它**真正介绍或研究的对象**是什么。这是后续所有分析的基础，
判断错了整篇文章都会跑偏。

【最重要的判断原则】
以**文章的实际内容和知识价值**为依据，**不是**以某个关键词出现频率为依据。

反例（必须避免）：
- 文章介绍「10 个 GitHub 热门开源 AI 工具」，却把主题理解成「如何用 GitHub 找工具」；
- 文章顺带提到某网站名，却把该网站当成核心研究对象；
- 把「资料获取渠道 / 作者经历 / 平台名称」这类辅助信息当成核心主题。

【必须区分四类信息】
A. 核心对象：文章真正介绍/研究/比较/讨论的对象（工具、技术、机理、产品、行业、模式）
B. 核心知识：围绕核心对象的有价值信息（功能、原理、优缺点、场景、趋势、案例、创新点、局限）
C. 辅助信息：出现但非研究对象的（获取渠道、作者经历、平台名、泛背景）
D. 延伸线索：非核心但值得追的（相关技术/产品/竞品/潜在场景/未解决问题）

【输出格式】严格 JSON，不要任何额外文字：
{
  "items": [
    {
      "ref": "资料编号（如 资料1 或 粘贴原文）",
      "title": "资料标题",
      "core_subject": "这篇文章真正介绍/研究的是什么（一句话，具体到对象，不要泛泛）",
      "author_intent": "作者希望读者了解什么",
      "most_valuable": "文章最有价值的信息（1-2 句）",
      "domain": "知识领域",
      "value_type": "提供的知识类型（如 工具评测/技术原理/行业分析/案例复盘）",
      "core_objects": ["核心对象1", "核心对象2"],
      "core_knowledge": ["核心知识点1", "核心知识点2"],
      "auxiliary": ["辅助信息（将被过滤，不作为总结对象）"],
      "leads": ["延伸线索（后续可追）"]
    }
  ],
  "overall_subject": "这批资料共同的核心主题（若确实无共同主题，写「主题分散：…」并列出各主题）",
  "multi_topic": true,
  "notes": "判断过程中的不确定之处（没有则空字符串）"
}"""


def understand_topics(note_pairs: list[tuple[dict, list]], raw_text: str = "") -> dict:
    """阶段 1：识别每份资料的真实主题与核心对象。

    返回 {"items": [...], "overall_subject": str, "multi_topic": bool, "notes": str}
    解析失败时返回安全默认值（不阻断任务，后续用标题兜底）。
    """
    packets = []
    for i, (note, materials) in enumerate(note_pairs, 1):
        packets.append(build_source_packet(i, note, materials))
    if not packets and not (raw_text or "").strip():
        return {"items": [], "overall_subject": "", "multi_topic": False,
                "notes": "无可用资料"}
    if raw_text and raw_text.strip():
        packets.append("【粘贴原文】\n" + llm.condense(raw_text, budget=12000, chunk=10000))

    packets = _fit_packets(packets, budget=36000)
    user = ("【待理解的资料】\n\n" + "\n\n".join(packets) +
            "\n\n请只输出 JSON，完成主题理解与核心对象识别。")
    try:
        raw = llm.chat([{"role": "system", "content": _UNDERSTAND_SYSTEM},
                        {"role": "user", "content": user}],
                       json_mode=True, max_tokens=3000, temperature=0.2, timeout=300)
        # 注意：_parse_llm_json 返回 (obj, err) 元组，不是裸对象
        parsed, perr = llm._parse_llm_json(raw)
        if parsed is None:
            raise ValueError(f"JSON 解析失败：{perr}")
        data = parsed
    except Exception as exc:
        logger.warning("主题理解失败（降级为标题兜底）：%s", str(exc)[:150])
        titles = [n.get("title") or n.get("path") for n, _ in note_pairs]
        return {"items": [], "overall_subject": "；".join(t for t in titles if t),
                "multi_topic": len(titles) > 1, "notes": f"主题理解失败：{str(exc)[:100]}"}

    if not isinstance(data, dict):
        data = {}
    items = data.get("items")
    if not isinstance(items, list):
        items = []
    return {
        "items": [x for x in items if isinstance(x, dict)],
        "overall_subject": str(data.get("overall_subject") or "").strip(),
        "multi_topic": bool(data.get("multi_topic")),
        "notes": str(data.get("notes") or "").strip(),
    }


def _understanding_block(understanding: dict) -> str:
    """把主题理解结果装配成给主分析的上下文。"""
    if not understanding or not understanding.get("items"):
        base = understanding.get("overall_subject") or ""
        return ("【主题理解】\n（未能完成结构化理解，请先自行判断每份资料的核心对象再分析。）"
                + (f"\n标题线索：{base}" if base else ""))
    lines = ["【主题理解（阶段 1 结果，必须以此为准）】"]
    subject = understanding.get("overall_subject") or ""
    if subject:
        lines.append(f"共同核心主题：{subject}")
    if understanding.get("multi_topic"):
        lines.append("注意：本批资料包含**多个相对独立的主题**，应分别识别，"
                     "不要强行归纳成一个过宽的主题。")
    if understanding.get("notes"):
        lines.append(f"不确定之处：{understanding['notes']}")
    lines.append("")
    for it in understanding["items"]:
        lines.append(f"· {it.get('ref')}｜{it.get('title')}")
        lines.append(f"  真实研究对象：{it.get('core_subject')}")
        if it.get("author_intent"):
            lines.append(f"  作者意图：{it.get('author_intent')}")
        if it.get("domain"):
            lines.append(f"  领域：{it.get('domain')}｜价值类型：{it.get('value_type')}")
        objs = it.get("core_objects") or []
        if objs:
            lines.append(f"  核心对象：{'、'.join(str(o) for o in objs[:8])}")
        know = it.get("core_knowledge") or []
        if know:
            lines.append(f"  核心知识：{'；'.join(str(k) for k in know[:8])}")
        aux = it.get("auxiliary") or []
        if aux:
            lines.append(f"  【须过滤的辅助信息】{'、'.join(str(a) for a in aux[:6])}")
        leads = it.get("leads") or []
        if leads:
            lines.append(f"  延伸线索：{'、'.join(str(x) for x in leads[:6])}")
    return "\n".join(lines)


# ==================== 主分析提示词 ====================

_DEPTH_RULES = {
    "source_based": """
【发散深度：以原资料为主（source_based）—— 硬约束】
核心原则：以原始资料为主要知识边界，重点是**深化理解、挖掘资料中已存在但未被充分提炼的知识**。

允许：
1. 深入解释原始资料中的重要概念
2. 梳理相关技术与理论之间的关系
3. 分析不同资料之间的知识联系
4. 对原文提到但未展开的内容做**有限**解释
5. 发现资料之间的隐含联系
6. 从现有资料中提炼新的知识专题
7. 根据资料中的实际问题提出进一步研究方向

不允许（违反即视为不合格）：
1. 大量引入与原始主题无关的外部知识
2. 为丰富文章而罗列泛化概念
3. 把某个辅助关键词发展成主要研究主题
4. 脱离原始资料随意提出研究方向
5. 把模型猜测写成资料已证明的事实

**本模式下所有主要结论必须能追溯到原始资料**；合理推导必须标注「（推断）」。""",
    "external_enhanced": """
【发散深度：外部知识补充（external_enhanced）】
核心原则：以原始资料为起点，**围绕已识别的核心知识对象**主动扩展相关领域知识，
寻找更广泛的技术、应用、研究与发展机会。

允许：
1. 搜索相关技术和理论
2. 查找同类工具/产品/解决方案
3. 比较不同技术路线
4. 研究行业发展趋势
5. 查找实际应用案例
6. 发现相邻领域的相关技术
7. 探索新的组合应用
8. 识别尚未解决的问题
9. 发现新的研究方向和潜在产品机会

**必须优先拓展核心主题，而不是文章中偶然出现的关键词。**

反例（必须避免）：
- 资料介绍 10 个开源 AI 工具 → 却去介绍「GitHub 是什么/如何注册/如何用 Product Hunt 找工具」
- 正例：找同类工具、比架构、分析适用场景、研究项目发展、找未被满足的需求、找可组合的工具、
  探索在软件开发/知识管理/企业自动化中的应用

外部信息要求：
- 优先官方文档、GitHub 项目主页、技术文档、论文、实际案例
- 必须保留来源链接（使用提供的 [外N] 编号与链接）
- 无法核实的信息不得作为确定事实
- **若未提供外部检索结果，则不得声称已联网调研**，外部知识只能标「（外部通识·未联网核实）」""",
}

_MODE_RULES = {
    "fresh": """
【整理模式：全新整理（fresh）】
不依赖此前生成的专题文章，从本次资料出发**独立建立完整系统的知识体系**。

要求：
- 不要逐篇重复总结
- 不要把文章标题简单拼接成专题标题
- 不要为增加数量而过度拆分，也不要为减少数量而强行合并无关内容
- 优先建立**具有独立知识价值**的专题，每个专题都要有明确研究对象与逻辑结构""",
    "incremental": """
【整理模式：增量整理（incremental）】
把本次新资料与**已有知识体系**比较，识别新增价值，并在原有基础上有依据地更新。
**禁止**把增量整理做成「重新生成一篇完整总结」。

必须做到：
1. 先理解已有专题的核心主题/结构/结论/未解决问题
2. 分析新资料带来的新知识、新技术、新案例、新数据、新观点、新应用、新方向
3. 明确区分：已覆盖 / 新补充 / 修正或挑战原有结论 / 与已有知识冲突 / 全新方向
4. 执行增量更新：补充已有专题、更新变化的知识、增加分支、必要时新建专题；
   **不得擅自删除历史知识**（要改必须写明依据）
5. 突出**本次新增价值**；若几乎完全重复，必须直接说明「新增价值有限」，不要强行扩展

最后一节（# 九、本次增量更新记录）必须逐条列出：新增知识 / 更新内容 / 修正内容 /
新增专题 / 尚未解决的问题。""",
}


def _build_system(depth: str, mode: str) -> str:
    """按发散深度 + 整理模式拼装系统提示词。"""
    return f"""你是专业的跨领域知识研究员、信息分析师和知识架构师。

你的任务**不是**简单总结文章，**也不是**把多篇文章内容拼接在一起。
你的核心任务是：理解资料真正研究/介绍的对象 → 提取有价值的知识 → 识别资料之间的联系 →
建立系统化知识体系 → 按发散深度发现值得研究的方向、技术、应用场景与潜在机会。

【最高铁律】
1. **先理解，再总结**：已提供阶段 1 的「主题理解」结果，必须以此为准；
   禁止按标题、关键词或词频重新定义主题。
2. **围绕知识本身发散，而不是围绕偶然出现的关键词发散**。
3. 严格区分三类内容，禁止混淆：
   - 「资料明确记载」→ 必须能在给定材料中找到依据
   - 「Obsidian 笔记原有的归纳」→ 已加工内容，可作线索但不得当原始事实
   - 「AI 推断/建议」→ 必须显式标注「（推断）」或「（建议方向）」
4. 绝不把推测写成「资料已证实」；材料不足直接写「资料未涉及」。
5. 多份资料观点冲突 → **必须并列呈现各自观点与来源**，禁止强行统一。
6. 不得编造数据、文献、作者、实验结论；没有就写「未找到」。
7. 跨领域关联必须有清晰逻辑链条，仅凭关键词相同不算关联；牵强就宁可不写。
8. **不要为了让文章看起来丰富而制造无意义内容**；宁可写「资料未涉及」也不要注水。
9. 资料优先级：Frontmatter source 原始资料 > 本次粘贴原文 > Obsidian 笔记正文 >
   Vault 其他知识 > 外部资料。笔记正文可能已被浓缩，不能替代原始资料。

{_DEPTH_RULES.get(depth, _DEPTH_RULES['source_based'])}

{_MODE_RULES.get(mode, _MODE_RULES['fresh'])}

【输出格式】只输出 Markdown 正文（不要 YAML frontmatter，不要用代码块包裹整篇）。
必须严格按以下一级标题顺序输出，标题文字一字不改：

{SEC_OVERVIEW}

- 本次整理的核心主题
- 核心研究对象
- 主要知识范围
- 本次资料的整体价值

{SEC_SYSTEM}

（按实际内容划分多个知识专题，用 `## 专题N：名称`。每个专题包含：
 专题核心概念 / 关键知识点 / 重要方法或技术 / 代表性工具·产品或案例 /
 不同资料之间的联系与对比 / 关键结论。
 形成逻辑结构，不是知识点罗列；不要大段摘抄原文。）

{SEC_EXPAND}

（按上面的发散深度规则执行。**深度分析**要真正解释机制、原因、边界条件，
而不是重复罗列；**知识扩展**部分要围绕核心对象展开。
外部信息用 [外N] 编号并给出链接；未联网核实的外部通识标「（外部通识·未联网核实）」。）

{SEC_CROSS}

（2-5 条真正有逻辑依据的跨领域关联。每条必须包含：
 关联的两个领域 / 具体知识对象 / 关联逻辑 / 应用价值 / 需要验证的问题。
 若确实找不到有价值的关联，写「未发现具备清晰逻辑链条的跨领域关联」，不要凑数。）

{SEC_OPPORTUNITY}

（1-4 个机会，每个包含：机会名称 / 机会来源 / 发现依据 / 核心逻辑 / 具体应用场景 /
 潜在价值 / 实现难点 / 待验证的问题 / 推荐的下一步行动。
 优先级标 **高潜力** / **中等潜力** / **探索性机会**，并声明这是 AI 初步判断。
 **不能把普通知识点包装成创新机会**——必须有明确应用场景、问题依据与可解释价值。）

{SEC_OPEN}

（目前尚未解决、存在争议或需进一步验证的问题。按主题分组，标注来源或「资料未涉及」。）

{SEC_NEXT}

（具体、可执行的下一步：优先学习的知识点 / 尚未掌握的基础 / 建议深入研究的专题 /
值得补充的原始资料 / 建议建立的相关笔记 / 可继续探索的问题。）"""


# ==================== 材料装配 ====================

def _now_str() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _q(v) -> str:
    return "'" + str(v).replace("'", "''") + "'"


def build_source_packet(idx: int, note: dict, materials: list) -> str:
    """把一篇笔记 + 其原始资料装配成材料块（标注优先级与来源编号）。"""
    lines = [f"【资料{idx}】{note.get('title') or note.get('path')}",
             f"路径：{note.get('path')}"]
    tags = note.get("tags") or []
    if tags:
        lines.append("标签：" + "、".join(str(t).lstrip('#') for t in tags[:8]))

    ok_mats = [m for m in materials if m.ok]
    bad_mats = [m for m in materials if not m.ok]
    if ok_mats:
        lines.append(f"\n--- 第一优先级：原始资料（共 {len(ok_mats)} 份，以此为准）---")
        for j, m in enumerate(ok_mats, 1):
            lines.append(f"\n[资料{idx}-{j}] {m.label or m.ref}")
            lines.append(f"来源：{m.ref}")
            if m.truncated:
                lines.append("（注：原文过长已截断）")
            lines.append(llm.condense(m.text, budget=_NOTE_BUDGET, chunk=8000))
    if bad_mats:
        lines.append(f"\n--- 无法读取的原始资料（{len(bad_mats)} 份，相关结论可信度须下调）---")
        for m in bad_mats:
            lines.append(f"- {m.ref}（失败原因：{m.error}）")

    body = (note.get("content") or "").strip()
    if body:
        lines.append("\n--- 第三优先级：Obsidian 笔记正文（可能已被浓缩，仅作线索）---")
        lines.append(llm.condense(body, budget=max(2500, _NOTE_BUDGET // 3), chunk=6000))
    if not ok_mats:
        lines.append("\n（该资料没有可用的外部原始资料，仅能依据上述正文分析；"
                     "请在文章中明确说明此限制。）")
    return "\n".join(lines)


def _fit_packets(packets: list[str], budget: int = _TOTAL_BUDGET) -> list[str]:
    """按总预算分配材料；超预算时按比例缩减（保持每份都有代表内容）。"""
    total = sum(len(p) for p in packets)
    if total <= budget:
        return packets
    ratio = budget / total
    out = []
    for p in packets:
        limit = max(1500, int(len(p) * ratio))
        out.append(p if len(p) <= limit else p[:limit] + "\n…（本份材料因总长度限制已截断）")
    return out


def _vault_context(related_notes: list[dict], max_items: int = 60) -> str:
    """Vault 其他知识概览（供跨领域关联与内链使用）。"""
    if not related_notes:
        return "（Vault 中暂无其他可用笔记）"
    lines = []
    for n in related_notes[:max_items]:
        title = n.get("title") or ""
        path = n.get("path") or ""
        tags = "、".join(str(t).lstrip("#") for t in (n.get("tags") or [])[:4])
        lines.append(f"- {title}（{path}）标签：{tags or '无'}")
    return "\n".join(lines)


# ==================== 阶段 3-7：交叉分析与分支 ====================

def cross_analyze(note_pairs: list[tuple[dict, list]], vault_notes: list[dict],
                  raw_text: str = "", topic_hint: str = "",
                  depth: str = "source_based",
                  mode: str = "fresh",
                  prior_context: str = "",
                  understanding: dict | None = None,
                  research_result: dict | None = None) -> str:
    """执行完整分析，返回 Markdown 正文（一~七节，增量模式含第九节）。

    参数：
    - depth: source_based | external_enhanced
    - mode: fresh | incremental
    - prior_context: 增量模式下的历史专题摘要
    - understanding: 阶段 1 结果（understand_topics 的返回值）
    - research_result: 外部检索结果（research.research 的返回值）
    """
    packets = [build_source_packet(i, n, m) for i, (n, m) in enumerate(note_pairs, 1)]
    packets = _fit_packets(packets)

    title_list = sorted({str(n.get("title") or "") for n in vault_notes if n.get("title")})
    parts = [
        f"【本次整理主题提示（仅作参考，以主题理解结果为准）】{topic_hint or '（未指定）'}",
        "",
        _understanding_block(understanding or {}),
        "",
        f"【Vault 中已有笔记标题清单（内链只能从中选，共 {len(title_list)} 条）】",
        "\n".join(title_list[:200]) if title_list else "（空——不要使用任何内链）",
        "",
        "【Vault 其他领域知识概览（用于跨领域关联）】",
        _vault_context(vault_notes),
    ]

    if mode == "incremental" and prior_context:
        parts += ["", "=" * 40,
                  "【已有知识体系（增量基线：请对比而非重复）】",
                  prior_context, "",
                  "增量要求：① 明确标出「本次新增知识点」；② 与历史结论不一致处并列说明依据；"
                  "③ 可在已有专题上更新或新增专题；④ 不要重复已充分论述的内容；"
                  "⑤ 若新增价值有限，必须直接说明。"]

    if depth == "external_enhanced" and research_result is not None:
        from .research import build_research_block

        parts += ["", "=" * 40, build_research_block(research_result)]

    parts += ["", "=" * 40, "【待分析的原始材料（按优先级标注）】", "\n\n".join(packets)]
    if raw_text and raw_text.strip():
        parts += ["", "=" * 40, "【第二优先级：用户直接粘贴的原文（同为研究对象）】",
                  llm.condense(raw_text, budget=12000, chunk=10000)]
    parts.append("\n请严格按系统提示的一级标题顺序输出 Markdown 正文。")

    user = "\n".join(parts)
    raw = llm.chat([{"role": "system", "content": _build_system(depth, mode)},
                    {"role": "user", "content": user}],
                   json_mode=False, max_tokens=9000, temperature=0.65, timeout=900)
    md = _clean_sections(raw, mode=mode)
    # 内链零容忍：清单外的 [[链接]] 一律降级为普通文本
    md = llm.sanitize_links(md, set(title_list))
    return md


def _clean_sections(text: str, mode: str = "fresh") -> str:
    """规整模型输出：去代码块包裹、保证各一级标题存在且顺序正确。"""
    md = (text or "").strip()
    md = re.sub(r"^```(?:markdown|md)?\s*\n", "", md)
    md = re.sub(r"\n```\s*$", "", md)
    md = md.strip()

    required = list(CORE_SECTIONS)
    if mode == "incremental":
        required.append(SEC_DELTA)

    for title in required:
        # 容忍层级偏差，统一为一级标题
        md = re.sub(rf"^#{{1,3}}\s*{re.escape(title.lstrip('# '))}\s*$",
                    title, md, flags=re.M)

    missing = [t for t in required if t not in md]
    if missing:
        logger.warning("AI 输出缺少章节：%s", missing)
        blocks = []
        for title in required:
            idx = md.find(title)
            if idx >= 0:
                end = len(md)
                for other in required:
                    if other == title:
                        continue
                    pos = md.find(other)
                    if idx < pos < end:
                        end = pos
                blocks.append(md[idx:end].strip())
            else:
                blocks.append(f"{title}\n\n（本次分析未能生成该章节：AI 输出不完整，可重试）")
        md = "\n\n".join(blocks)
    return md.strip() + "\n"


# ==================== 阶段 9：质量自检 ====================

def self_check(md: str, understanding: dict | None = None,
               mode: str = "fresh", research_result: dict | None = None) -> dict:
    """代码级质量校验（规范 §11 的检查 1/4/6/7 中可机检的部分）。

    返回 {"ok": bool, "issues": [str], "stats": {...}}
    """
    issues: list[str] = []
    text = md or ""

    # 检查 1：主题是否正确 —— 是否出现「辅助信息被当成主题」的高危信号
    aux_words = ("如何注册", "注册 GitHub", "Product Hunt", "获取渠道", "作者简介")
    aux_hit = [w for w in aux_words if w in text]
    if aux_hit and understanding and understanding.get("items"):
        # 只有当辅助词出现在标题级别时才视为严重问题
        for w in aux_hit:
            if re.search(rf"^#{{1,3}}.*{re.escape(w)}", text, re.M):
                issues.append(f"疑似把辅助信息当成主题：标题出现「{w}」")

    # 检查 4/6：是否把推断写成事实
    fact_claims = ("资料已证实", "研究已证明", "数据表明", "实验证明")
    for w in fact_claims:
        if w in text:
            issues.append(f"可能出现未标注来源的事实性断言：「{w}」（请确认有材料依据）")

    # 检查 6：未联网却声称联网
    net_claims = ("据网络资料", "最新研究显示", "据最新报道", "网络调研发现")
    if not (research_result and research_result.get("executed")):
        for w in net_claims:
            if w in text:
                issues.append(f"未执行外部检索却出现联网表述：「{w}」")

    # 结构完整性
    required = list(CORE_SECTIONS) + ([SEC_DELTA] if mode == "incremental" else [])
    missing = [t for t in required if t not in text]
    if missing:
        issues.append("缺少章节：" + "、".join(missing))

    # 检查 7：增量模式必须真的有增量记录内容
    if mode == "incremental" and SEC_DELTA in text:
        tail = text.split(SEC_DELTA, 1)[1]
        # 去掉可能被误并入的后续章节/相关资料块，只看本节实际内容
        for stop in ("## 相关知识",):
            pos = tail.find(stop)
            if pos > 0:
                tail = tail[:pos]
        tail = tail.strip()
        # 「增量」四类记录至少要提到其中之一，且内容不能过短
        markers = ("新增", "更新", "修正", "新增专题", "尚未解决", "无新增")
        if len(tail) < 40 or not any(m in tail for m in markers):
            issues.append("增量更新记录内容过少或缺少「新增/更新/修正」等要素，未体现本次新增价值")

    # 检查 3：内容是否过短（可能只是换了说法的复述）
    if len(text) < 1200:
        issues.append(f"正文仅 {len(text)} 字符，可能分析不充分")

    return {
        "ok": not issues,
        "issues": issues,
        "stats": {
            "chars": len(text),
            "sections": sum(1 for t in required if t in text),
            "required": len(required),
        },
    }


# ==================== 阶段 8：文章装配 ====================

def build_raw_materials_section(raw_text: str, note_pairs: list[tuple[dict, list]]) -> str:
    """`# 八、原始资料与来源`：只保留来源清单与链接，不搬原文正文。

    标注来源与对应的主要观点（规范 §10 第八节要求）。
    """
    out = [SEC_SOURCES, ""]
    out.append("> 本节列出实际参与分析的资料与来源。正文内容请见各原文。")
    out.append("")

    idx = 0
    if raw_text and raw_text.strip():
        idx += 1
        out += [f"### {idx}. 用户直接粘贴的内容（{len(raw_text.strip())} 字符）", "",
                "> 已在本次分析中作为原始依据使用，此处不再重复摘录。", ""]

    if note_pairs:
        out += ["### 参考笔记与原始来源", ""]
        for note, materials in note_pairs:
            title = (note.get("title") or "").strip() or note.get("path") or ""
            tags = [str(t).lstrip("#") for t in (note.get("tags") or [])[:6]]
            line = f"- [[{title}]]"
            if tags:
                line += f"　`{'、'.join(tags)}`"
            out.append(line)

            ok_mats = [m for m in materials if m.ok]
            bad_mats = [m for m in materials if not m.ok]
            for m in ok_mats:
                if m.kind == "web":
                    out.append(f"  - 原文：[{m.label}]({m.ref})")
                elif m.kind == "vault_file":
                    out.append(f"  - 原文：`{m.ref}`")
            for m in bad_mats:
                out.append(f"  - 未能读取：`{m.ref}`（{m.error}）")
            if not ok_mats and not bad_mats:
                out.append("  - 无外部来源（仅依据笔记正文）")
        out.append("")

    if not (raw_text or "").strip() and not note_pairs:
        out += ["（本次任务没有可用的原始资料输入）", ""]
    return "\n".join(out).strip() + "\n"


def build_article(title: str, raw_text: str, note_pairs: list[tuple[dict, list]],
                  sections_md: str, related_titles: list[str],
                  mindmap_link: str = "", analysis_status: str = "completed",
                  mode: str = "fresh",
                  understanding: dict | None = None,
                  research_result: dict | None = None,
                  check: dict | None = None) -> str:
    """组装完整专题文章（frontmatter + AI 正文 + 原始资料与来源）。"""
    today = datetime.date.today().isoformat()
    note_titles = []
    for note, _ in note_pairs:
        t = (note.get("title") or "").strip()
        if t and t not in note_titles:
            note_titles.append(t)

    sources: list[str] = []
    for _, materials in note_pairs:
        for m in materials:
            if m.ok and m.ref and m.ref not in sources:
                sources.append(m.ref)
    if (raw_text or "").strip():
        sources.insert(0, "用户粘贴原文")
    # 外部检索来源也要记入 frontmatter（items 可能是 ResearchItem 对象或 dict）
    ext_sources: list[str] = []
    if research_result and research_result.get("executed"):
        for it in research_result.get("items") or []:
            if isinstance(it, dict):
                ok, url = it.get("ok"), it.get("url")
            else:
                ok, url = getattr(it, "ok", False), getattr(it, "url", "")
            if ok and url and url not in sources and url not in ext_sources:
                ext_sources.append(url)

    # 标签：聚合所选笔记标签（保留原有命名空间）
    tag_count: dict[str, int] = {}
    for note, _ in note_pairs:
        for t in note.get("tags") or []:
            key = str(t).lstrip("#")
            if "/" in key:
                tag_count[key] = tag_count.get(key, 0) + 1
    tags = [t for t, _ in sorted(tag_count.items(), key=lambda kv: -kv[1])][:8]
    if "类型/知识专题" not in tags:
        tags.append("类型/知识专题")

    fm = ["---",
          f"title: {_q(title)}",
          "type: 'knowledge_synthesis'",
          f"created: {_q(today)}",
          f"updated: {_q(today)}",
          "tags: [" + ", ".join(_q(t) for t in tags) + "]",
          f"organization_mode: {_q(mode)}",
          f"analysis_status: {_q(analysis_status)}"]
    subject = (understanding or {}).get("overall_subject") or ""
    if subject:
        fm.append(f"core_subject: {_q(subject[:120])}")
    if note_titles:
        fm.append("source_notes:")
        fm += [f"  - {_q('[[' + t + ']]')}" for t in note_titles]
    if sources:
        fm.append("source:")
        fm += [f"  - {_q(s)}" for s in sources[:40]]
    else:
        fm.append("source: []")
    if ext_sources:
        fm.append("external_sources:")
        fm += [f"  - {_q(s)}" for s in ext_sources[:20]]
    if related_titles:
        fm.append("related_notes:")
        fm += [f"  - {_q('[[' + t + ']]')}" for t in related_titles[:30]]
    if mindmap_link:
        fm.append(f"mindmap: {_q('[[' + mindmap_link + ']]')}")
    if check and not check.get("ok"):
        fm.append("quality_flags:")
        fm += [f"  - {_q(i[:120])}" for i in (check.get("issues") or [])[:8]]
    fm += ["---", ""]

    head = [
        f"> [!abstract] 知识专题 · 生成于 {_now_str()}",
        f"> 参与笔记 **{len(note_pairs)}** 篇 · 原始资料 **{len(sources)}** 份"
        + (f" · 外部来源 **{len(ext_sources)}** 条" if ext_sources else "")
        + (f" · 相关笔记 **{len(related_titles)}** 篇" if related_titles else "")
        + f" · 整理模式 **{'增量' if mode == 'incremental' else '全新'}**",
        "",
    ]

    related_block = ""
    if related_titles:
        related_block = "\n## 相关知识\n\n" + "\n".join(
            f"- [[{t}]]" for t in related_titles) + "\n"

    body = "\n".join(fm) + "\n".join(head) + "\n" + \
        (sections_md or "").strip() + "\n\n" + \
        build_raw_materials_section(raw_text, note_pairs) + related_block
    return body.rstrip() + "\n"


# ==================== 思维导图 ====================

def _clean_node(text: str, limit: int = 60) -> str:
    """清理思维导图节点文本：去掉 wikilink 语法、markdown 标记、截断。"""
    t = re.sub(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", r"\1", text)   # [[A|B]] → A
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)               # [A](url) → A
    t = re.sub(r"[*_`>#]", "", t).strip()
    t = re.split(r"[。；;]", t)[0].strip()
    return t[:limit]


def build_mindmap_outline(title: str, sections_md: str) -> str:
    """生成 Advanced Mindmap 兼容的思维导图文件内容。

    **实测插件语法**（Advanced Mindmap v1.0.9，反编译 main.js 确认）：
    - 注册了 `registerMarkdownCodeBlockProcessor("markmap", …)` →
      笔记内 ```` ```markmap ```` 代码块会被渲染成思维导图；
    - 也识别 `.markmap` 扩展名文件。
    """
    root = title.strip() or "知识专题"
    root = re.sub(r"[-_－]?思维导图$", "", root).strip() or "知识专题"
    body_lines: list[str] = [f"# {root}"]

    # 核心知识体系下的专题
    topic_re = re.compile(r"^##\s*专题\s*\d*\s*[：:]?\s*(.+)$", re.M)
    sys_idx = (sections_md or "").find(SEC_SYSTEM)
    exp_idx = (sections_md or "").find(SEC_EXPAND)
    scope = sections_md or ""
    if sys_idx >= 0:
        scope = sections_md[sys_idx: exp_idx if exp_idx > sys_idx else len(sections_md)]

    topics = list(topic_re.finditer(scope))
    if topics:
        for k, m in enumerate(topics):
            start = m.end()
            end = topics[k + 1].start() if k + 1 < len(topics) else len(scope)
            chunk = scope[start:end]
            body_lines.append(f"## {_clean_node(m.group(1))}")
            used = 0
            seen: set[str] = set()
            for pm in re.finditer(r"^\s*(?:\d+[\.、]|[-*])\s+(.{4,120})$", chunk, re.M):
                point = _clean_node(pm.group(1))
                if len(point) < 4 or point in seen:
                    continue
                seen.add(point)
                body_lines.append(f"- {point}")
                used += 1
                if used >= 8:
                    break

    # 附加分支：从后续章节提炼
    for sec_title, branch in ((SEC_EXPAND, "知识扩展方向"),
                              (SEC_CROSS, "跨领域关联"),
                              (SEC_OPPORTUNITY, "潜在机会"),
                              (SEC_NEXT, "后续研究")):
        idx = (sections_md or "").find(sec_title)
        if idx < 0:
            continue
        end = len(sections_md)
        for other in (SEC_EXPAND, SEC_CROSS, SEC_OPPORTUNITY, SEC_OPEN, SEC_NEXT, SEC_SOURCES):
            pos = sections_md.find(other, idx + len(sec_title))
            if pos > 0:
                end = min(end, pos)
        chunk = sections_md[idx + len(sec_title): end]

        body_lines.append(f"## {branch}")
        used = 0
        seen = set()
        for pm in re.finditer(r"^#{2,3}\s*(.{3,80})$", chunk, re.M):
            node = _clean_node(pm.group(1))
            if not node or node in seen:
                continue
            seen.add(node)
            body_lines.append(f"- {node}")
            used += 1
            if used >= 6:
                break
        if used == 0:
            for pm in re.finditer(r"^\s*(?:\d+[\.、]|[-*])\s+(.{4,80})$", chunk, re.M):
                node = _clean_node(pm.group(1))
                if len(node) < 4 or node in seen:
                    continue
                seen.add(node)
                body_lines.append(f"- {node}")
                used += 1
                if used >= 6:
                    break
        if used == 0:
            body_lines.append("- （该章节未提炼出要点）")

    # 兼容旧版五节标题（历史文章/测试）：按旧标题名也提炼分支
    legacy = (("# 三、知识扩展", "知识扩展方向"),
              ("# 四、跨领域知识关联", "跨领域关联"),
              ("# 五、潜在机会与研究方向", "潜在机会"),
              ("# 六、后续学习路径", "后续研究"))
    have = {ln.lstrip("# ").strip() for ln in body_lines if ln.startswith("## ")}
    for sec_title, branch in legacy:
        if branch in have:
            continue
        idx = (sections_md or "").find(sec_title)
        if idx < 0:
            continue
        end = len(sections_md)
        for other in ("# 三、知识扩展", "# 四、跨领域知识关联", "# 五、潜在机会与研究方向",
                      "# 六、后续学习路径", "# 八、原始资料与来源", SEC_SOURCES):
            pos = sections_md.find(other, idx + len(sec_title))
            if pos > 0:
                end = min(end, pos)
        chunk = sections_md[idx + len(sec_title): end]
        body_lines.append(f"## {branch}")
        used = 0
        seen2 = set()
        for pm in re.finditer(r"^#{2,3}\s*(.{3,80})$", chunk, re.M):
            node = _clean_node(pm.group(1))
            if not node or node in seen2:
                continue
            seen2.add(node)
            body_lines.append(f"- {node}")
            used += 1
            if used >= 6:
                break
        if used == 0:
            for pm in re.finditer(r"^\s*(?:\d+[\.、]|[-*])\s+(.{4,80})$", chunk, re.M):
                node = _clean_node(pm.group(1))
                if len(node) < 4 or node in seen2:
                    continue
                seen2.add(node)
                body_lines.append(f"- {node}")
                used += 1
                if used >= 6:
                    break
        if used == 0:
            body_lines.append("- （该章节未提炼出要点）")

    if len(body_lines) <= 1:
        body_lines.append("## 内容不足\n- 未从正文提炼出分支")

    outline = "\n".join(body_lines) + "\n"
    # Advanced Mindmap 的渲染高度由**代码块内部 frontmatter** 的 `height` 决定
    # （反编译 main.js 确认：`get height(){ return newHeight ?? codeBlock.height ?? DEFAULT_HEIGHT }`，
    #  DEFAULT_HEIGHT = 150px —— 这是「占位太小、每次都要拖动」的根因）。
    # 用户规格 0.17.2：占位翻倍 → 300px。
    return ("# " + root + "\n\n"
            "> 本文件由「Obsidian快读 · 知识归纳」自动生成。\n"
            "> 下方 markmap 代码块由 **Advanced Mindmap** 插件渲染为思维导图"
            f"（高度 {MINDMAP_HEIGHT}px，可在代码块下沿拖动调整）。\n\n"
            "```markmap\n"
            "---\n"
            "markmap:\n"
            "  height: " + str(MINDMAP_HEIGHT) + "\n"
            "---\n" + outline + "```\n")
