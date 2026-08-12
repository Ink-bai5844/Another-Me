"""全局配置：路径、运行时设置（含 LLM API Key 占位）。"""
from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("ANOTHER_ME_DATA", PROJECT_ROOT / "data"))
RUNTIME_DIR = PROJECT_ROOT / "runtime"
MEMORY_DIR = PROJECT_ROOT / "memory"
WEB_DIR = PROJECT_ROOT / "prototype-ui"
LEGACY_WEB_DIR = PROJECT_ROOT / "web"
DB_PATH = RUNTIME_DIR / "another_me.db"
SETTINGS_PATH = RUNTIME_DIR / "settings.json"

PERSONA_DIR = MEMORY_DIR / "persona"
PEOPLE_DIR = MEMORY_DIR / "people"
GROUPS_DIR = MEMORY_DIR / "groups"
EPISODES_DIR = MEMORY_DIR / "episodes"
CONVERSATION_PERSONAS_DIR = MEMORY_DIR / "conversation_personas"

DEFAULT_SETTINGS = {
    "provider": "openai_compatible",   # openai_compatible / openai / deepseek / custom
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "",                     # 预留接口：由用户自行填写
    "chat_model": "deepseek-chat",
    "embedding_model": "text-embedding-3-small",
    "embedding_base_url": "",
    "embedding_api_key": "",
    "embedding_enabled": False,
    "embedding_mode": "off",   # off / local（本地哈希，零依赖）/ api（OpenAI 兼容 embedding）
    "max_context_messages": 30,
    "chat_context_messages": 30,
    "max_consecutive_auto_sends": 4,
    "max_auto_sends_per_10_minutes": 8,
    # Automatic-reply repetition guard.  These are language-agnostic controls:
    # no phrase dictionary is used.
    "auto_reply_repeat_history": 10,
    "auto_reply_repeat_similarity": 0.88,
    "auto_reply_repeat_retries": 1,
    "auto_reply_repetition_max_consecutive": 2,
    "auto_reply_frequency_penalty": 0.5,
    "auto_reply_presence_penalty": 0.2,
    "hierarchical_state_results": 5,
    "hierarchical_period_results": 5,
    "conversation_persona_api_concurrency": 4,
    "candidate_count": 3,
    "timezone": "Asia/Shanghai",
}


def ensure_dirs() -> None:
    for d in (RUNTIME_DIR, MEMORY_DIR, PERSONA_DIR, PEOPLE_DIR, GROUPS_DIR, EPISODES_DIR,
              CONVERSATION_PERSONAS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict:
    ensure_dirs()
    if SETTINGS_PATH.exists():
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_SETTINGS)
            merged.update(data)
            return merged
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)


def save_settings(settings: dict) -> dict:
    ensure_dirs()
    merged = dict(DEFAULT_SETTINGS)
    merged.update(settings)
    SETTINGS_PATH.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return key[:4] + "*" * (len(key) - 8) + key[-4:]
