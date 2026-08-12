"""提示词组装与回复解析/风险检查。"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime

from . import config, db

RISK_KEYWORDS = ["钱", "元", "转账", "借", "欠", "付款", "微信", "支付宝", "银行卡", "账号", "密码",
                 "合同", "签约", "辞职", "退学", "分手", "结婚", "体检", "医院", "药", "手术",
                 "工资", "工资条", "罚款", "报销", "身份证", "地址", "电话"]


def load_persona_text() -> dict:
    """读取人格 Markdown 的简要版本（用于系统提示词，不全部载入）。"""
    out = {}
    for name in ("llm_persona.md", "core_persona.md", "language_style.md",
                 "relationship_modes.md", "boundaries.md", "core_persona.llm.md"):
        p = config.PERSONA_DIR / name
        if p.exists():
            txt = p.read_text(encoding="utf-8")
            out[name] = txt[:5000]
    return out


def period_section(period: str | None) -> str:
    """从 profile.json 提取某一时期的人格片段（Chat2AI 时期切换）。"""
    if not period or period == "current":
        return ""
    profile_path = config.PERSONA_DIR / "profile.json"
    if not profile_path.exists():
        return ""
    try:
        import json as _json
        profile = _json.loads(profile_path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    for p in profile.get("period_personas") or []:
        if str(p.get("period", "")) == str(period):
            parts = [f"## 时期人格：{period}（{p.get('label', '')}）",
                     f"当时状态：{p.get('self_state', '')}",
                     f"看法：{'；'.join(str(x) for x in p.get('worldview') or [])}",
                     f"表达：{'；'.join(str(x) for x in p.get('voice_rules') or [])}",
                     f"情绪：{'；'.join(str(x) for x in p.get('emotional_pattern') or [])}",
                     f"关系姿态：{'；'.join(str(x) for x in p.get('social_posture') or [])}",
                     f"典型反应：{'；'.join(str(x) for x in p.get('typical_reactions') or [])}",
                     f"与现在不同：{'；'.join(str(x) for x in p.get('different_from_current') or [])}",
                     f"避免穿帮：{'；'.join(str(x) for x in p.get('avoid_anachronism') or [])}",
                     f"置信度：{p.get('confidence', '')}"]
            return "\n".join(x for x in parts if x and not x.endswith("："))
    return ""


def _fmt_dt(ts_ms):
    try:
        return datetime.fromtimestamp(ts_ms / 1000).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def _style_signature(messages: list[dict]) -> str:
    """只保留表达统计，不把风格来源会话的原文或人物事实交给模型。"""
    texts = [str(item.get("display_text") or "").strip() for item in messages if item.get("is_self")]
    texts = [text for text in texts if text]
    if not texts:
        return "（没有可用的本人风格样本）"
    lengths = [len(text) for text in texts]
    sample_count = len(texts)
    average = round(sum(lengths) / sample_count, 1)
    short_ratio = round(sum(length <= 12 for length in lengths) / sample_count, 2)
    question_ratio = round(sum("?" in text or "？" in text for text in texts) / sample_count, 2)
    exclaim_ratio = round(sum("!" in text or "！" in text for text in texts) / sample_count, 2)
    no_terminal_ratio = round(sum(text[-1] not in "。！？!?~～…" for text in texts) / sample_count, 2)
    newline_ratio = round(sum("\n" in text for text in texts) / sample_count, 2)
    normalized = [re.sub(r"\s+", " ", text).strip().casefold() for text in texts]
    repeated = sum(count for count in Counter(normalized).values() if count > 1)
    repeat_ratio = round(repeated / sample_count, 2)
    unique_ratio = round(len(set(normalized)) / sample_count, 2)
    return "\n".join([
        f"- 本人样本数：{sample_count}",
        f"- 句长：平均 {average} 字；最短 {min(lengths)} 字；最长 {max(lengths)} 字；12 字内占比 {short_ratio}",
        f"- 标点倾向：问号占比 {question_ratio}；感叹号占比 {exclaim_ratio}；无句末标点占比 {no_terminal_ratio}",
        f"- 分行消息占比：{newline_ratio}",
        f"- 回复多样性：去重后占比 {unique_ratio}；重复回复占比 {repeat_ratio}（仅作统计，不代表必须复用）",
    ])


def build_reply_prompt(conn, settings: dict, conversation_id: int, incoming: str,
                       reply_to_message_id: str | None = None,
                       period: str | None = None,
                       extra_context: list | None = None,
                       auto_mode: bool = False,
                       conversation_type_override: str | None = None,
                       reasoning_summary: bool = False,
                       avoid_replies: list[str] | None = None) -> dict:
    from . import retrieval
    ctx = retrieval.retrieve(conn, settings, conversation_id, incoming, period=period)
    conv = ctx["conversation"] or {}
    person = ctx["person"]
    recent = ctx["recent_messages"]
    episodes = ctx["episodes"]
    memories = ctx["memories"]
    persona = load_persona_text()

    ctype = conversation_type_override if conversation_type_override in {"private", "group"} else conv.get("type", "private")
    title = conv.get("title", "")
    if person:
        peer_name = person.get("canonical_name") or "对方"
    else:
        peer_name = title

    context_limit = max(1, min(int(settings.get(
        "chat_context_messages", settings.get("max_context_messages", 30)
    )), 200))

    # 自动模式的真实语境只来自当前 SnowLuma 聊天；来源历史在这里仅折叠为风格统计。
    if auto_mode:
        recent_block = _style_signature(recent[-context_limit:])
    else:
        recent_text = []
        for m in recent[-context_limit:]:
            who = "我" if m["is_self"] else (m.get("sender_name") or "对方")
            recent_text.append(f"{who}（{_fmt_dt(m['ts_ms'])}）：{m['display_text']}")
        recent_block = "\n".join(recent_text) if recent_text else "（暂无历史消息）"
    sim_block = ""
    if extra_context:
        lines = []
        for item in extra_context[-context_limit:]:
            who = "我" if item.get("speaker") == "self" else ("当前对方" if auto_mode else (peer_name or "对方"))
            identifiers = ""
            if auto_mode and ctype == "group":
                parts = []
                parts.append(f"sent_by_self={'true' if item.get('is_self') else 'false'}")
                if item.get("message_id"):
                    parts.append(f"message_id={item['message_id']}")
                if not item.get("is_self") and item.get("sender_id"):
                    parts.append(f"sender_id={item['sender_id']}")
                if item.get("mentions_self"):
                    parts.append("mentioned_self=true")
                elif item.get("mentions_all"):
                    parts.append("mentioned_all=true")
                elif item.get("mention_user_ids"):
                    parts.append("mentioned_self=false")
                identifiers = f" [{' '.join(parts)}]" if parts else ""
            lines.append(f"{who}{identifiers}：{item.get('content', '')}")
        if lines:
            heading = "# 当前 QQ 可见上下文" if auto_mode else "# 本轮模拟对话（之前的往来）"
            sim_block = "\n" + heading + "\n" + "\n".join(lines)

    runtime = {"conversation": None, "state": None}
    hierarchical = {"state": [], "conversation_period": [], "combined": []}
    if conn is not None:
        try:
            from . import conversation_persona as _conversation_persona
            state_context = list(extra_context or [])[-context_limit:] if auto_mode else [
                {"speaker": "self" if item.get("is_self") else "other",
                 "content": item.get("display_text") or item.get("plain_text") or ""}
                for item in recent[-context_limit:]
            ]
            state_context.append({"speaker": "other", "content": incoming})
            runtime = _conversation_persona.runtime_personas(
                conn, settings, conversation_id, period or "current", state_context
            )
            hierarchical = _conversation_persona.hierarchical_retrieve(
                conn, settings, conversation_id, period or "current", runtime.get("state"), incoming
            )
            if auto_mode:
                hierarchical = _conversation_persona.sanitize_references(
                    conn, conversation_id, hierarchical
                )
        except Exception:
            runtime = {"conversation": None, "state": None}
            hierarchical = {"state": [], "conversation_period": [], "combined": []}

    mem_block = []
    for i, m in enumerate(memories, 1):
        mem_block.append(f"[M{i}] ({m['memory_type']}) {m['content']}（重要度 {m['importance']}，置信度 {m['confidence']}）")
    mem_text = "\n".join(mem_block) if mem_block else "（暂无相关记忆）"

    if auto_mode:
        ep_text = "（自动模式不载入风格来源的情节原文，防止跨会话事实泄漏）"
    else:
        ep_block = []
        for i, e in enumerate(episodes[:4], 1):
            before = json.loads(e.get("context_before_json") or "[]")
            self_r = json.loads(e.get("self_response_json") or "[]")
            after = json.loads(e.get("context_after_json") or "[]")
            ep_block.append(
                f"[E{i}] {e['summary']}\n"
                f"  对方语境：{' / '.join(x['content'][:50] for x in before[:2]) or '—'}\n"
                f"  自己回复：{' / '.join(x['content'][:50] for x in self_r[:2]) or '—'}\n"
                f"  后续：{' / '.join(x['content'][:50] for x in after[:2]) or '—'}"
            )
        ep_text = "\n".join(ep_block) if ep_block else "（暂无相关片段）"

    system_parts = ["# 角色目标",
                    "你正在协助用户（TA）回复聊天消息。你的任务是模仿用户真实的表达方式，生成候选回复，"
                    "但不能替用户作出重大承诺，不能泄露其他会话中的私密信息。",
                    ""]
    core = persona.get("llm_persona.md") or persona.get("core_persona.llm.md") or persona.get("core_persona.md")
    if core:
        system_parts.append("# 用户人格（证据分层）\n" + core[:4500])
    if period:
        period_txt = period_section(period)
        if period_txt:
            system_parts.append("# 时期人格切换\n" + period_txt)
    if runtime.get("conversation") and runtime["conversation"].get("markdown"):
        system_parts.append("# 所选时期 · 当前聊天子人格\n"
                            + runtime["conversation"]["markdown"][:6000])
    if runtime.get("state") and runtime["state"].get("markdown"):
        system_parts.append(f"# 当前状态人格 · {runtime['state'].get('label', '')}\n"
                            + runtime["state"]["markdown"][:6000])
    if persona.get("language_style.md"):
        system_parts.append("# 语言风格摘要\n" + persona["language_style.md"][:1200])
    if persona.get("boundaries.md"):
        system_parts.append("# 边界\n" + persona["boundaries.md"][:1200])
    try:
        from . import distill as _distill
        corrections = _distill.load_corrections().get("corrections", [])
        if corrections:
            lines = [f"- 场景「{c.get('scene', '')}」：不该 {c.get('wrong', '')}，应该 {c.get('correct', '')}"
                     for c in corrections[:20] if c.get("scene")]
            if lines:
                system_parts.append("# 用户纠错（仅对应场景生效，优先级最高）\n" + "\n".join(lines))
    except Exception:
        pass
    if auto_mode:
        system_parts.append(
            "# 全自动回复规则\n"
            "你必须先判断要不要回复。私聊不要求每条都回；群聊应默认保持沉默，只有明确点到用户、"
            "直接延续用户刚参与的话题，或不回复会明显失礼时才回复。不要替用户做承诺、确认交易、"
            "提供敏感资料或处理医疗、法律、财务、身份凭证等高风险事项。\n"
            "所选历史会话仅用于模仿用户在该会话中的语气、句长、亲疏程度和表达习惯。当前 QQ 对方"
            "可能是完全不同的人；严禁把风格来源中的姓名、身份、关系事实、私事或长期记忆当成当前"
            "对方的信息，也不要在回复中提及风格来源。\n"
            "action=reply 表示应发送；action=ignore 表示本条无需处理；action=wait 表示等对方继续说，"
            "不要仅因为礼貌而发送空泛回复。delay_seconds 是从现在起等待多久，范围 0~120 秒。\n"
            "群聊时可以在确实有帮助时引用一条已列出的消息或 @ 一名已列出的成员；只能复制当前上下文"
            "提供的 message_id / sender_id，不能编造 ID。私聊不得使用这两个字段。\n"
            "群聊中只有结构化标记 mentioned_self=true 才表示这条消息明确 @ 了用户本人；"
            "mentioned_self=false 表示 @ 的是其他成员，mentioned_all=true 表示 @ 全体。正文里出现 @数字 时不得自行猜测该号码属于用户。\n"
            "每条群消息的 sent_by_self=true 表示该消息确由用户自己的 QQ 账号发出；"
            "sent_by_self=false 表示由其他成员发出。不得根据昵称、文本风格或消息位置反向猜测发送者。\n"
            "默认 repetition_mode=normal。只有当当前消息明确是在接梗、模仿、要求复读或进行节奏互动，"
            "且重复文本本身就是互动内容时，才可使用 repetition_mode=echo；不能仅因为人格资料里出现过某种表达就开启 echo。"
            "echo 也必须自然、克制，并接受服务端的连续次数上限；不确定时使用 normal。\n"
            "只输出 JSON，格式："
            '{"action":"reply|ignore|wait","delay_seconds":0,"text":"仅 reply 时填写",'
            '"confidence":0.0,"reason":"简短类别理由，不复述私密消息",'
            '"risk_level":"low|medium|high","repetition_mode":"normal|echo",'
            '"repetition_reason":"仅 echo 时填写", "quote_message_id":"群聊可选",'
            '"mention_user_id":"群聊可选"}'
        )
        if reasoning_summary:
            system_parts.append(
                "# 可审计决策摘要\n"
                "在 JSON 顶层增加 reasoning_summary 数组，用 2～6 条简短文字说明是否需要回复、"
                "采用了哪些当前语境与人格/状态规则，以及回复或沉默的主要取舍。只写可核查依据，"
                "不输出逐步私密思维过程，不补写输入中不存在的事实。"
            )
    else:
        system_parts.append("# 输出要求\n"
                            '只输出 JSON，格式：{"strategy": {"intent": "…", "tone": "…", "risk_level": "low|medium|high"}, '
                            '"candidates": [{"text": "候选回复", "explanation": "为什么这样回", '
                            '"used_memories": ["M1"], "risk_level": "low|medium|high"}]}')
        if reasoning_summary:
            system_parts.append(
                "# 可审计决策摘要\n"
                "在 JSON 顶层增加 reasoning_summary 数组，用 2～6 条简短文字说明使用了哪些当前语境、"
                "人格/状态规则和记忆依据，以及主要取舍与结论。只写可核查依据，不输出逐步私密思维过程，"
                "不要补写输入中不存在的事实。"
            )

    if auto_mode:
        source_type = conv.get("type", "private")
        user_parts = [
            f"# 当前 QQ\n- 类型：{'私聊' if ctype == 'private' else '群聊'}",
            "# 回复风格来源（只使用统计特征，不载入标题、人物或事实）\n"
            f"- 来源类型：{'私聊' if source_type == 'private' else '群聊'}",
        ]
    else:
        user_parts = [f"# 当前会话\n- 类型：{'私聊' if ctype == 'private' else '群聊'}\n- 会话：{title}"]
    if person and not auto_mode:
        user_parts.append(f"- 对方：{peer_name}")
    user_parts.append(f"- {'当前 QQ 最新消息' if auto_mode else '对方最新消息'}：{incoming}")
    if reply_to_message_id:
        user_parts.append(f"- 引用了消息：{reply_to_message_id}")
    history_heading = "# 风格来源统计特征" if auto_mode else "# 最近上下文（真实历史）"
    user_parts.append("\n" + history_heading + "\n" + recent_block)
    if sim_block:
        user_parts.append(sim_block)
    if hierarchical.get("combined"):
        state_lines = [f"[S{i}] {item['text']}（加权 {item['score']}）"
                       for i, item in enumerate(hierarchical.get("state") or [], 1)]
        period_lines = [f"[C{i}] {item['text']}（加权 {item['score']}）"
                        for i, item in enumerate(hierarchical.get("conversation_period") or [], 1)]
        user_parts.append(
            "\n# 分层记忆参考\n"
            "以下只作表达与相关背景参考；自动模式不得复用其中的身份、姓名、私事或把来源事实套到当前对象。\n"
            "## 当前状态范围（70%）\n" + ("\n".join(state_lines) or "（无匹配）")
            + "\n## 当前聊天与时期范围（30%）\n" + ("\n".join(period_lines) or "（无匹配）")
        )
    else:
        user_parts.append("\n# 风格参考片段（样本语境—自己回复—结果）\n" + ep_text
                          if auto_mode else "\n# 相关历史片段（对方语境—自己回复—结果）\n" + ep_text)
        if not auto_mode:
            user_parts.append("\n# 相关记忆\n" + mem_text)
    if auto_mode:
        user_parts.append(
            "\n# 任务\n根据最新可见消息和真实历史自行决定回复、忽略或等待。"
            "若选择回复，文本必须符合用户的人格与语言风格，长度贴近用户习惯（通常 1~3 句）；"
            "表达习惯只是可选素材，不是每轮必须复用的固定台词；回复应针对当前消息推进或回应新的含义。"
            "若是在玩梗复读，必须把 repetition_mode 设为 echo 并说明当前消息为何需要复读；否则保持 normal。"
            "群聊中必须确认这句话确实适合由用户接话。不要输出 JSON 之外的文字。"
            + ("同时在 reasoning_summary 中提供简明、可审计的决策摘要。" if reasoning_summary else "")
        )
        if avoid_replies:
            blocked = "\n".join(
                f"- {str(item).strip()[:500]}" for item in avoid_replies if str(item).strip()
            )
            if blocked:
                user_parts.append(
                    "\n# 最近已发送的自动回复（避免原样或高度相似复用）\n"
                    + blocked
                    + "\n除非当前消息确实要求重复确认，否则请换一种表达；无法自然变化时选择 wait 或 ignore。"
                )
    else:
        user_parts.append(f"\n# 任务\n生成 {settings.get('candidate_count', 3)} 个候选回复，覆盖：最贴近用户历史表达 / 更简洁 / 更温和。"
                          + (f"当前使用时期人格：{period}。" if period else "")
                          + " 所有候选都应符合用户的人格与语言风格，长度贴近用户习惯（通常 1~3 句），不要输出 JSON 之外的分析文字。"
                          + (" 同时在 reasoning_summary 中提供简明、可审计的决策摘要。" if reasoning_summary else ""))
    return {
        "system": "\n".join(system_parts),
        "user": "\n".join(user_parts),
        "meta": {"conversation_id": conversation_id, "peer_name": peer_name,
                 "memories": memories, "episodes": episodes,
                 "conversation_persona": runtime.get("conversation"),
                 "state_persona": runtime.get("state"),
                 "hierarchical_retrieval": hierarchical},
    }


def parse_reply_output(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except Exception:
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return {"error": f"模型输出无法解析: {raw[:300]}"}
        try:
            data = json.loads(m.group(0))
        except Exception:
            return {"error": f"模型输出无法解析: {raw[:300]}"}
    candidates = data.get("candidates") or []
    if isinstance(candidates, str):
        candidates = [{"text": candidates}]
    cleaned = []
    for c in candidates:
        if isinstance(c, str):
            c = {"text": c}
        if not isinstance(c, dict) or not c.get("text"):
            continue
        cleaned.append({
            "text": str(c["text"]).strip(),
            "explanation": c.get("explanation", ""),
            "used_memories": c.get("used_memories") or [],
            "risk_level": c.get("risk_level", "low"),
        })
    summary = data.get("reasoning_summary") or []
    if isinstance(summary, str):
        summary = [summary]
    elif isinstance(summary, dict):
        summary = [json.dumps(summary, ensure_ascii=False)]
    elif not isinstance(summary, list):
        summary = []
    summary = [str(item).strip()[:1000] for item in summary if str(item).strip()][:10]
    return {"strategy": data.get("strategy") or {}, "candidates": cleaned[:5],
            "reasoning_summary": summary}


def parse_auto_reply_output(raw: str) -> dict:
    raw = (raw or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except Exception:
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            raise ValueError("模型自动回复决策不是有效 JSON")
        try:
            data = json.loads(match.group(0))
        except Exception as exc:
            raise ValueError("模型自动回复决策不是有效 JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("模型自动回复决策格式错误")
    action = str(data.get("action") or "").strip().lower()
    if action not in {"reply", "ignore", "wait"}:
        raise ValueError("模型自动回复 action 无效")
    try:
        delay = max(0.0, min(float(data.get("delay_seconds") or 0), 120.0))
    except (TypeError, ValueError):
        delay = 0.0
    try:
        confidence = max(0.0, min(float(data.get("confidence") or 0), 1.0))
    except (TypeError, ValueError):
        confidence = 0.0
    text = str(data.get("text") or "").strip()
    if action == "reply" and not text:
        raise ValueError("模型选择回复但没有提供文本")
    risk_level = str(data.get("risk_level") or "low").strip().lower()
    if risk_level not in {"low", "medium", "high"}:
        risk_level = "medium"
    repetition_mode = str(data.get("repetition_mode") or "normal").strip().lower()
    if repetition_mode not in {"normal", "echo"}:
        repetition_mode = "normal"
    summary = data.get("reasoning_summary") or []
    if isinstance(summary, str):
        summary = [summary]
    elif isinstance(summary, dict):
        summary = [json.dumps(summary, ensure_ascii=False)]
    elif not isinstance(summary, list):
        summary = []
    summary = [str(item).strip()[:1000] for item in summary if str(item).strip()][:10]
    return {
        "action": action,
        "delay_seconds": delay,
        "text": text,
        "confidence": confidence,
        "reason": str(data.get("reason") or "").strip()[:160],
        "risk_level": risk_level,
        "repetition_mode": repetition_mode,
        "repetition_reason": str(data.get("repetition_reason") or "").strip()[:160],
        "quote_message_id": str(data.get("quote_message_id") or "").strip()[:80],
        "mention_user_id": str(data.get("mention_user_id") or "").strip()[:80],
        "reasoning_summary": summary,
    }


def risk_check(text: str) -> str:
    """规则级风险检查：命中高风险关键词 -> high。"""
    hits = [k for k in RISK_KEYWORDS if k in text]
    if hits:
        return "high"
    if len(text) > 120:
        return "medium"
    return "low"
