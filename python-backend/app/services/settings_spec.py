"""设置键规范：每个键的类型、分类、是否敏感、默认值与校验规则。

这是设置页表单、后端读写校验、敏感字段脱敏的单一事实源。
新增设置项必须在此登记，前端表单按分类渲染。
"""
from __future__ import annotations

from typing import Any, Literal

# ---- 键类型 ----
SETTING_TYPES = ("string", "int", "float", "bool", "json")

# ---- 分类（对应设置页栏目） ----
CATEGORY_GENERAL = "general"
CATEGORY_OBSIDIAN = "obsidian"
CATEGORY_AI = "ai"
CATEGORY_LINKS = "links"
CATEGORY_WEATHER = "weather"
CATEGORY_POMODORO = "pomodoro"

# ---- 设置键规范：key -> dict ----
# sensitive=True 的键：GET 只返回 set/unset，绝不回传值；PUT 接受原值。
SETTINGS_SPEC: dict[str, dict[str, Any]] = {
    # 基础设置
    "general.theme": {"type": "string", "category": CATEGORY_GENERAL, "sensitive": False,
                      "default": "system", "options": ["system", "light", "dark"]},
    "general.language": {"type": "string", "category": CATEGORY_GENERAL, "sensitive": False,
                         "default": "zh"},
    "general.time_format": {"type": "string", "category": CATEGORY_GENERAL, "sensitive": False,
                            "default": "24h", "options": ["24h", "12h"]},
    "general.region": {"type": "string", "category": CATEGORY_GENERAL, "sensitive": False,
                       "default": ""},
    "general.timezone": {"type": "string", "category": CATEGORY_GENERAL, "sensitive": False,
                         "default": ""},

    # Obsidian 设置
    "obsidian.vault_path": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                            "default": ""},
    "obsidian.vault_name": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                            "default": ""},
    "obsidian.cli_path": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                          "default": ""},
    "obsidian.default_note_dir": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                                  "default": "00_Inbox"},
    "obsidian.knowledge_dir": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                               "default": "00_Inbox"},
    "obsidian.links_dir": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                           "default": "00_Inbox"},
    "obsidian.dataview_dir": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                              "default": "05_Dashboards"},
    "obsidian.summary_dir": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                             "default": "07_Summary"},
    "knowledge.mode": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                       "default": "incremental", "options": ["incremental", "fresh"],
                       "help": "整理模式。incremental（增量整理）：将本次新资料与已有知识体系对比，"
                               "识别新增价值并更新已有专题，输出「本次增量更新记录」，不重复旧内容；"
                               "fresh（全新整理）：不依赖历史，从本次资料独立建立完整知识体系。"},
    "knowledge.depth": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                        "default": "source_based", "options": ["source_based", "external_enhanced"],
                        "help": "发散深度。source_based（以原资料为主）：以原始资料为知识边界，"
                                "深化理解与交叉分析，所有结论可追溯，不引入无关外部知识；"
                                "external_enhanced（外部知识补充）：围绕核心主题真实检索外部资料"
                                "（保留来源链接与获取时间），扩展同类工具、技术路线、应用案例与研究机会。"},
    # 旧值兼容映射（0.13 用过 source_focus / external），读取时自动迁移
    "knowledge.depth.legacy_map": {"type": "json", "category": CATEGORY_OBSIDIAN,
                                   "sensitive": False, "internal": True,
                                   "default": {"source_focus": "source_based",
                                               "external": "external_enhanced"}},
    "obsidian.filename_rule": {"type": "string", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                               "default": "{date}_{title}"},
    "obsidian.raw_quotes": {"type": "bool", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                           "default": True},
    "obsidian.yaml_template": {"type": "json", "category": CATEGORY_OBSIDIAN, "sensitive": False,
                               "default": None},

    # AI 设置
    "ai.base_url": {"type": "string", "category": CATEGORY_AI, "sensitive": False,
                    "default": "https://api.deepseek.com"},
    "ai.api_key": {"type": "string", "category": CATEGORY_AI, "sensitive": True, "default": None},
    "ai.model": {"type": "string", "category": CATEGORY_AI, "sensitive": False,
                 "default": "deepseek-chat"},
    "ai.default_model": {"type": "string", "category": CATEGORY_AI, "sensitive": False,
                         "default": "deepseek-chat"},
    "ai.temperature": {"type": "float", "category": CATEGORY_AI, "sensitive": False,
                       "default": 1.0},
    "ai.max_tokens": {"type": "int", "category": CATEGORY_AI, "sensitive": False,
                      "default": 6000},

    # 链接收藏设置
    "links.sessdata": {"type": "string", "category": CATEGORY_LINKS, "sensitive": True,
                       "default": None},
    "links.douyin_cookie": {"type": "string", "category": CATEGORY_LINKS, "sensitive": True,
                            "default": None},
    "links.xhs_cookie": {"type": "string", "category": CATEGORY_LINKS, "sensitive": True,
                         "default": None},
    "links.default_dir": {"type": "string", "category": CATEGORY_LINKS, "sensitive": False,
                          "default": "00_Inbox"},
    "links.auto_process": {"type": "bool", "category": CATEGORY_LINKS, "sensitive": False,
                           "default": True},
    "links.douyin_ua": {"type": "string", "category": CATEGORY_LINKS, "sensitive": True,
                        "default": None},
    "links.douyin_api_url": {"type": "string", "category": CATEGORY_LINKS, "sensitive": False,
                             "default": "http://127.0.0.1:5560"},
    "links.xhs_ua": {"type": "string", "category": CATEGORY_LINKS, "sensitive": True,
                     "default": None},
    "links.youtube_proxy": {"type": "string", "category": CATEGORY_LINKS, "sensitive": False,
                            "default": None},
    "links.whisper_model": {"type": "string", "category": CATEGORY_LINKS, "sensitive": False,
                            "default": "small"},
    "links.ocr_enable": {"type": "bool", "category": CATEGORY_LINKS, "sensitive": False,
                         "default": True},
    "links.max_images": {"type": "int", "category": CATEGORY_LINKS, "sensitive": False,
                         "default": 60,
                         "help": "图片型公众号文章与小红书笔记最多下载多少张图（默认 60，够覆盖绝大多数图文笔记）"},
    "links.cli_bridge_url": {"type": "string", "category": CATEGORY_LINKS, "sensitive": False,
                             "default": "http://127.0.0.1:8795"},

    # 天气设置
    "weather.provider": {"type": "string", "category": CATEGORY_WEATHER, "sensitive": False,
                         "default": "open-meteo", "options": ["open-meteo"]},
    "weather.api_key": {"type": "string", "category": CATEGORY_WEATHER, "sensitive": True,
                        "default": None},
    "weather.location": {"type": "string", "category": CATEGORY_WEATHER, "sensitive": False,
                         "default": ""},
    "weather.city": {"type": "string", "category": CATEGORY_WEATHER, "sensitive": False,
                     "default": ""},
    "weather.unit": {"type": "string", "category": CATEGORY_WEATHER, "sensitive": False,
                     "default": "c", "options": ["c", "f"]},
    "weather.enabled": {"type": "bool", "category": CATEGORY_WEATHER, "sensitive": False,
                        "default": True},
    "weather.update_interval_min": {"type": "int", "category": CATEGORY_WEATHER, "sensitive": False,
                                     "default": 30},
    "weather.cache_minutes": {"type": "int", "category": CATEGORY_WEATHER, "sensitive": False,
                              "default": 30},

    # 番茄时钟设置
    "pomodoro.focus": {"type": "int", "category": CATEGORY_POMODORO, "sensitive": False,
                       "default": 25},
    "pomodoro.short": {"type": "int", "category": CATEGORY_POMODORO, "sensitive": False,
                       "default": 5},
    "pomodoro.long": {"type": "int", "category": CATEGORY_POMODORO, "sensitive": False,
                      "default": 15},
    "pomodoro.long_interval": {"type": "int", "category": CATEGORY_POMODORO, "sensitive": False,
                               "default": 4},
    "pomodoro.notify": {"type": "bool", "category": CATEGORY_POMODORO, "sensitive": False,
                        "default": True},
    "pomodoro.sound": {"type": "bool", "category": CATEGORY_POMODORO, "sensitive": False,
                       "default": True},
    # 内部状态：当前活动番茄会话 + 待开始指针（JSON，由 pomodoro/timer.py 维护，不进设置表单）
    "pomodoro.active_session": {"type": "json", "category": CATEGORY_POMODORO,
                                "sensitive": False, "default": None, "internal": True},
    "pomodoro.next_slot": {"type": "json", "category": CATEGORY_POMODORO,
                           "sensitive": False, "default": None, "internal": True},
}


def all_keys() -> list[str]:
    return list(SETTINGS_SPEC.keys())


def get_spec(key: str) -> dict | None:
    return SETTINGS_SPEC.get(key)


def help_text(key: str) -> str:
    """字段帮助文案：优先用 spec 里显式写的 help，否则从 settings_help 表取。"""
    spec = SETTINGS_SPEC.get(key)
    if spec and spec.get("help"):
        return str(spec["help"])
    from .settings_help import help_for

    return help_for(key)


def category_of(key: str) -> str:
    spec = SETTINGS_SPEC.get(key)
    return spec["category"] if spec else "general"


def is_sensitive(key: str) -> bool:
    spec = SETTINGS_SPEC.get(key)
    return bool(spec and spec.get("sensitive"))


def coerce_value(key: str, raw: Any) -> Any:
    """按规范把原始值转换为目标类型；不合法则抛 ValueError。"""
    spec = SETTINGS_SPEC.get(key)
    if spec is None:
        raise ValueError(f"未知设置项：{key}")
    kind = spec["type"]
    if raw is None:
        return spec.get("default")
    if kind == "string":
        return str(raw)
    if kind == "int":
        return int(raw)
    if kind == "float":
        return float(raw)
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        if raw in ("true", "false", "1", "0"):
            return raw in ("true", "1")
        raise ValueError(f"{key} 需要布尔值")
    if kind == "json":
        import json

        if isinstance(raw, str):
            return json.loads(raw)
        return raw
    raise ValueError(f"{key} 类型不支持：{kind}")


def validate_options(key: str, value: Any) -> None:
    spec = SETTINGS_SPEC.get(key)
    if not spec:
        raise ValueError(f"未知设置项：{key}")
    options = spec.get("options")
    if options and value not in options:
        raise ValueError(f"{key} 取值必须为 {'/'.join(str(o) for o in options)}")


def default_map() -> dict[str, Any]:
    """全部键的默认值（未配置时使用）。"""
    out: dict[str, Any] = {}
    for key, spec in SETTINGS_SPEC.items():
        out[key] = spec.get("default")
    return out
