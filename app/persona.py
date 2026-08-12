"""人格与人物/群画像蒸馏：本地统计生成 Markdown，可选 LLM 精炼。"""
from __future__ import annotations

import json
import re
import statistics
import time
from collections import Counter
from datetime import datetime

from . import config, db

EMOJI_RE = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
STOPWORDS = set("""的 了 吗 呢 吧 啊 呀 哦 嗯 哈 嘛 我 你 他 她 它 我们 你们 他们 她们 咱们 自己 这个 那个 这些 那些
是 在 就 都 也 有 没 不 很 太 真 好 什么 怎么 怎样 为什么 一个 一下 一样 然后 但是 可是 因为 所以 如果 还是 就是 真的 觉得 知道 现在 今天 明天 昨天 可以 不能 没有 时候 时间 东西 事情 大家 一下 一直 已经 还有 或者 而且 只是 这样 那样 这么 那么 出来 过去 回来 进去 上去 下来 起来 开始 结束 继续 以后 之前 之后 早上 中午 晚上 下午 上午 和 与 及 或 把 被 让 给 对 从 向 往 于 而 但 并 又 还 再 才 只 着 过 请 你 我 他 她 它""".split())
TOKEN_RE = re.compile(r"[\u4e00-\u9fff]{2,4}|[A-Za-z][A-Za-z0-9_]{1,}|[0-9]{2,}")


def _safe_name(s, fallback="x"):
    s = re.sub(r"[^\w\u4e00-\u9fff.-]", "_", str(s or ""))
    return s[:60] or fallback


def _fmt_now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _median(vals):
    return round(statistics.median(vals), 1) if vals else None


def _avg(vals):
    return round(sum(vals) / len(vals), 1) if vals else None


def _pct(a, b):
    return round(100.0 * a / b, 1) if b else 0.0


_PLACEHOLDER_RE = re.compile(r"\[[^\]]*\]")


def _clean_text(t):
    return _PLACEHOLDER_RE.sub(" ", t or "")


# URL/系统事件/语气词/填充语 等「话题」噪音
URL_NOISE = {"https", "http", "www", "com", "net", "cn", "org", "html", "png", "jpg", "jpeg",
             "gif", "webp", "mp4", "pdf", "zip", "rar", "exe", "apk", "video", "bilibili",
             "youtube", "github", "gitee", "baidu", "google", "link", "url", "mhtml", "docx", "xlsx"}
SYSTEM_NOISE = {"撤回了一", "条消息", "原消息", "该消息", "精华消", "加入了", "退出了", "移出了", "戳了戳", "拍了拍", "通话时长", "语音通话", "对方已拒", "对方未接"}
LATIN_FILLER = {"en", "emm", "em", "emmm", "az", "aw", "awa", "qwq", "hhh", "ok", "okk", "okkk",
                "nb", "tmd", "woc", "cao", "hmm", "hm", "ah", "oh", "w", "q", "e", "y"}
TOPIC_FILLER = {"不是", "没事", "还行", "好吧", "好的", "行吧", "算了", "反正", "其实", "确实",
                "有点", "一样", "真的", "感觉", "知道", "可以", "这样", "那样", "这么", "那么"}


def _is_noise(tok: str, extra_noise=()) -> bool:
    tl = tok.lower()
    if tl.isdigit():
        return True
    if tl in STOPWORDS or tl in URL_NOISE or tl in SYSTEM_NOISE or tl in LATIN_FILLER or tl in TOPIC_FILLER:
        return True
    if tl in extra_noise:
        return True
    return False


def self_name_parts(conn) -> set:
    """自己的名字/别名拆分出的短片段，作为话题噪音过滤。"""
    parts = set()
    rows = conn.execute("SELECT canonical_name, aliases_json FROM people WHERE kind='self'").fetchall()
    for r in rows:
        names = [r["canonical_name"] or ""]
        try:
            names += __import__("json").loads(r["aliases_json"] or "[]")
        except Exception:
            pass
        for name in names:
            for part in re.split(r"[^一-鿿A-Za-z0-9]+", name or ""):
                if 1 < len(part) <= 4:
                    parts.add(part.lower())
    return parts


def _top_words(texts, n=30, extra_noise=()):
    c = Counter()
    for t in texts:
        if not t:
            continue
        for tok in TOKEN_RE.findall(_clean_text(t)[:300]):
            if not _is_noise(tok, extra_noise):
                c[tok] += 1
    return c.most_common(n)


def compute_stats(conn) -> dict:
    t0 = time.time()
    self_parts = self_name_parts(conn)
    self_rows = conn.execute(
        """SELECT m.id, m.display_text, m.ts_ms, m.conversation_id, m.sender_person_id,
                  c.type AS ctype, c.title, COALESCE(p.canonical_name,'') AS sender_name
           FROM messages m
           JOIN conversations c ON c.id=m.conversation_id
           LEFT JOIN people p ON p.id=m.sender_person_id
           WHERE m.is_self=1 ORDER BY m.ts_ms""",
    ).fetchall()
    total_msgs = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    n_self = len(self_rows)

    # 私聊会话 -> 对方人物（用于「对不同的人说话风格」统计）
    conv_peer = {}
    for r in conn.execute(
        """SELECT cm.conversation_id, p.id AS pid, p.canonical_name AS name
           FROM conversation_members cm JOIN people p ON p.id=cm.person_id
           WHERE p.kind != 'self' ORDER BY cm.message_count DESC"""
    ):
        if r["conversation_id"] not in conv_peer:
            conv_peer[r["conversation_id"]] = (r["pid"], r["name"] or r["pid"])

    peer_names = {}
    lengths = []
    emoji_counts = []
    punct_counts = []
    questions = 0
    exclaims = 0
    hours = Counter()
    texts_for_words = []
    self_by_person = {}
    for r in self_rows:
        txt = (r["display_text"] or "").strip()
        lengths.append(len(txt))
        if txt:
            texts_for_words.append(txt)
            emoji_counts.append(len(EMOJI_RE.findall(txt)))
            punct_counts.append(sum(1 for ch in txt if ch in "？?！!。，、；："))
            if txt[-1] in "？?" or txt[-1] in "吗么呢":
                questions += 1
            if txt[-1] in "！!":
                exclaims += 1
        try:
            hours[datetime.fromtimestamp((r["ts_ms"] or 0) / 1000).hour] += 1
        except Exception:
            pass
        if r["ctype"] == "private" and r["conversation_id"] in conv_peer:
            pid, pname = conv_peer[r["conversation_id"]]
        else:
            pid = f"group:{r['conversation_id']}"
            pname = r["title"] or pid
        peer_names[pid] = pname
        self_by_person.setdefault(pid, []).append(r)

    # 私聊回复延迟（对方消息 -> 自己的下一条）
    delays = []
    prev = None
    for r in conn.execute(
        """SELECT conversation_id, ts_ms, is_self FROM messages
           WHERE conversation_id IN (SELECT id FROM conversations WHERE type='private')
           ORDER BY conversation_id, ts_ms, id"""
    ):
        if r["is_self"] and prev is not None and not prev["is_self"] and r["conversation_id"] == prev["conversation_id"]:
            d = (r["ts_ms"] or 0) - (prev["ts_ms"] or 0)
            if 1000 <= d <= 72 * 3600 * 1000:
                delays.append(d / 1000 / 60)
        prev = r

    people = {}
    for pid, rows in self_by_person.items():
        name = peer_names.get(pid, rows[0]["sender_name"] or pid)
        lens = [len((r["display_text"] or "").strip()) for r in rows]
        emos = [len(EMOJI_RE.findall(r["display_text"] or "")) for r in rows]
        qs = sum(1 for r in rows if (r["display_text"] or "").rstrip()[-1:] in ("？", "?"))
        conv_ids = {r["conversation_id"] for r in rows}
        people[pid] = {
            "person_id": pid, "name": name, "message_count": len(rows),
            "avg_len": _avg(lens), "median_len": _median(lens),
            "emoji_rate": _pct(sum(1 for e in emos if e > 0), len(rows)),
            "question_rate": _pct(qs, len(rows)),
            "conversation_count": len(conv_ids),
            "topics": [w for w, _ in _top_words([r["display_text"] or "" for r in rows], 15, extra_noise=self_parts)],
            "topic_counts": {w: c for w, c in _top_words([r["display_text"] or "" for r in rows], 15, extra_noise=self_parts)},
        }

    groups = {}
    for r in conn.execute(
        """SELECT c.id, c.title, c.message_count,
                  (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id AND m.is_self=1) AS self_cnt,
                  (SELECT COUNT(DISTINCT sender_person_id) FROM messages m
                     WHERE m.conversation_id=c.id AND sender_person_id IS NOT NULL) AS members
           FROM conversations c WHERE c.type='group' ORDER BY self_cnt DESC"""
    ):
        if not r["self_cnt"]:
            continue
        groups[r["id"]] = {
            "conversation_id": r["id"], "title": r["title"],
            "total_messages": r["message_count"], "self_messages": r["self_cnt"],
            "self_ratio": _pct(r["self_cnt"], r["message_count"] or 1),
            "members": r["members"],
        }

    return {
        "generated_at": _fmt_now(),
        "total_messages": total_msgs,
        "self_messages": n_self,
        "self_ratio": _pct(n_self, total_msgs or 1),
        "avg_len": _avg(lengths),
        "median_len": _median(lengths),
        "emoji_rate": _pct(sum(1 for e in emoji_counts if e > 0), len(emoji_counts) or 1),
        "avg_emoji_per_msg": round(sum(emoji_counts) / len(emoji_counts), 2) if emoji_counts else 0,
        "avg_punct_per_msg": round(sum(punct_counts) / len(punct_counts), 2) if punct_counts else 0,
        "question_rate": _pct(questions, n_self or 1),
        "exclaim_rate": _pct(exclaims, n_self or 1),
        "response_delay_min_median": _median(delays),
        "top_words": _top_words(texts_for_words, 40, extra_noise=self_parts),
        "active_hours": dict(hours.most_common(8)),
        "people": people,
        "groups": groups,
        "elapsed_sec": round(time.time() - t0, 2),
    }


def _md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return str(path)


def build_markdown(conn, stats=None) -> dict:
    stats = stats or compute_stats(conn)
    written = {}

    core = f"""# 核心人格（Core Persona）

> 生成时间：{stats['generated_at']}
> 由聊天记录统计自动生成（初步版本）。请人工审核后使用；在「设置」填写 API Key 后可用 LLM 精炼。

## 自我定位（统计摘要）

- 自发言条数：{stats['self_messages']}（占全部消息 {stats['self_ratio']}%）
- 平均句长：{stats['avg_len']} 字；中位数：{stats['median_len']} 字
- 表情使用率：{stats['emoji_rate']}%（平均每句 {stats['avg_emoji_per_msg']} 个）
- 提问比例：{stats['question_rate']}%；感叹句比例：{stats['exclaim_rate']}%
- 私聊回复延迟中位数：{stats['response_delay_min_median']} 分钟
- 活跃时段（本地时间）：{ '、'.join(f'{h}点' for h in stats['active_hours']) if stats['active_hours'] else '—' }

## 高频表达

{_md_table(['词/短语', '次数'], stats['top_words'][:30])}

## 待办

- [ ] 在「设置」中填写 API Key 后，点击「LLM 精炼人格」生成更细腻的人格描述
- [ ] 人工审核 language_style.md / relationship_modes.md / boundaries.md
"""
    written["core_persona.md"] = _write(config.PERSONA_DIR / "core_persona.md", core)

    style = f"""# 语言风格（Language Style）

> 生成时间：{stats['generated_at']}（来自本地统计，未使用 LLM）

## 总体

- 平均句长：{stats['avg_len']} 字 / 中位数：{stats['median_len']} 字
- 表情使用率：{stats['emoji_rate']}%（平均每句 {stats['avg_emoji_per_msg']} 个表情符号）
- 标点密度：每句平均 {stats['avg_punct_per_msg']} 个标点
- 提问比例：{stats['question_rate']}%
- 感叹比例：{stats['exclaim_rate']}%
- 私聊回复延迟中位数：{stats['response_delay_min_median']} 分钟

## 高频词/短语（出现次数）

{_md_table(['词/短语', '次数'], stats['top_words'][:40])}

## 活跃时段

{_md_table(['小时', '发言数'], sorted(stats['active_hours'].items()))}
"""
    written["language_style.md"] = _write(config.PERSONA_DIR / "language_style.md", style)

    rel_rows = []
    for pid, p in sorted(stats["people"].items(), key=lambda kv: -kv[1]["message_count"])[:40]:
        if str(pid).startswith("group:"):
            continue
        rel_rows.append([p["name"], p["message_count"], p["avg_len"], p["emoji_rate"],
                         p["question_rate"], "、".join(p.get("topics", [])[:6])])
    grp_rows = [[g["title"], g["self_messages"], g["total_messages"], g["self_ratio"],
                 g["members"]] for g in sorted(stats["groups"].values(), key=lambda g: -g["self_messages"])[:25]]
    rel = f"""# 不同关系的表达模式（Relationship Modes）

> 生成时间：{stats['generated_at']}

对每个重要人物，你（自己）的历史表达统计。可据此调整对不同关系的语气。

{_md_table(['人物', '自己发言数', '平均句长', '表情率%', '提问率%', '高频话题'], rel_rows) if rel_rows else '（暂无足够数据）'}

## 群聊参与

{_md_table(['群', '自己发言', '总消息', '自己占比%', '活跃成员数'], grp_rows) if grp_rows else '（暂无足够数据）'}

## 使用建议

- 私聊对象通常更随意、更短句；群聊中更收敛。
- 具体模式可在对应人物页面（memory/people/）查看。
"""
    written["relationship_modes.md"] = _write(config.PERSONA_DIR / "relationship_modes.md", rel)

    boundaries = """# 边界与安全规则（Boundaries）

> 本文件为静态规则，AI 不应模仿或自动执行以下行为。

## 禁止模仿 / 自动执行

- 不伪造重大承诺（借钱、保证、签约、替人表态）。
- 不代替用户确认金钱、交易或借款事项。
- 不主动透露其他会话中的私密信息。
- 不擅自代表用户表态（加入/退出、同意/拒绝重要安排）。
- 不在群里引用私聊内容。
- 不发送攻击性、侮辱性或高风险消息。
- 涉及法律、医疗、账号密码的内容一律不自动处理。

## 自动回复（未来阶段）禁止事项

- 金钱与交易、借款。
- 感情表态。
- 冲突升级。
- 工作/学业承诺。
- 隐私信息。
- 群公告、删除好友或退群。
- 代表用户接受重大安排。
"""
    written["boundaries.md"] = _write(config.PERSONA_DIR / "boundaries.md", boundaries)

    # 人物画像
    people_dir = config.PEOPLE_DIR
    for pid, p in sorted(stats["people"].items(), key=lambda kv: -kv[1]["message_count"])[:40]:
        if str(pid).startswith("group:"):
            continue
        topic_counts = p.get("topic_counts") or {}
        topic_lines = "\n".join(f"- {w}（{topic_counts.get(w, '')}次）" for w in p.get("topics", [])[:15])
        profile = f"""# {p['name']}

> 人物 ID：`{pid}`
> 生成时间：{stats['generated_at']}

## 与你的互动统计（以你的发言为视角）

- 你在与 TA 的对话中发言 {p['message_count']} 条（涉及 {p['conversation_count']} 个会话）
- 平均句长：{p['avg_len']} 字 / 中位数：{p['median_len']} 字
- 表情使用率：{p['emoji_rate']}%
- 提问比例：{p['question_rate']}%

## 高频话题（你的发言，前 15）

{topic_lines or '- 暂无'}

## 备注

- 更细的人物语义记忆（偏好、关系变化、互动策略）可在「记忆」页面对该人物的会话执行 LLM 蒸馏后生成。
"""
        written[f"people/{_safe_name(pid)}.md"] = _write(people_dir / f"{_safe_name(pid)}.md", profile)

    # 群画像
    groups_dir = config.GROUPS_DIR
    for cid, g in sorted(stats["groups"].items(), key=lambda kv: -kv[1]["self_messages"])[:25]:
        profile = f"""# {g['title']}

> 会话 ID：`{cid}`
> 生成时间：{stats['generated_at']}

## 你在群里的参与

- 群总消息：{g['total_messages']} 条；你发言 {g['self_messages']} 条（占 {g['self_ratio']}%）
- 活跃成员数：{g['members']}

## 备注

- 群用途、内部梗、敏感话题等语义信息可在「记忆」页面对本群执行 LLM 蒸馏后生成。
"""
        written[f"groups/{cid}.md"] = _write(groups_dir / f"{cid}.md", profile)

    # 原始统计 JSON
    stats_path = config.PERSONA_DIR / "persona_stats.json"
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    written["persona_stats.json"] = str(stats_path)
    return written


def sample_self_messages(conn, n=60):
    rows = conn.execute(
        """SELECT m.display_text, m.ts_ms, c.type, c.title, COALESCE(p.canonical_name,'') AS sender_name
           FROM messages m JOIN conversations c ON c.id=m.conversation_id
           LEFT JOIN people p ON p.id=m.sender_person_id
           WHERE m.is_self=1 AND m.display_text!='' AND m.message_kind='user_message'
           ORDER BY RANDOM() LIMIT ?""",
        (n,),
    ).fetchall()
    return [{"text": r["display_text"][:200], "type": r["type"], "conversation": r["title"]} for r in rows]


def refine_with_llm(conn, settings) -> dict:
    from . import llm
    stats_path = config.PERSONA_DIR / "persona_stats.json"
    if stats_path.exists():
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
    else:
        stats = compute_stats(conn)
    samples = sample_self_messages(conn, 60)
    sample_text = "\n".join(f"- [{s['type']} {s['conversation']}] {s['text']}" for s in samples)
    prompt = f"""你是一名人格分析专家。基于以下统计和用户的历史发言样本，为 AI 聊天代理写一份「人格描述」。

统计信息：
- 自发言条数：{stats['self_messages']}，平均句长 {stats['avg_len']} 字，表情使用率 {stats['emoji_rate']}%
- 提问比例 {stats['question_rate']}%，感叹比例 {stats['exclaim_rate']}%
- 私聊回复延迟中位数 {stats['response_delay_min_median']} 分钟
- 高频词：{', '.join(w for w, _ in stats['top_words'][:20])}
- 活跃时段：{', '.join(f'{h}点' for h in stats['active_hours'])}

发言样本（随机 60 条）：
{sample_text}

要求输出 Markdown，包含：
1. ## 性格基础（3-5 条，基于证据，不要脑补）
2. ## 语言风格（3-5 条）
3. ## 人际边界（3-5 条，注意哪些是推断）
4. ## 不同关系的表达差异（如有）
5. ## 候选人格规则（5-8 条，「当……时，倾向……」格式）
最后注明哪些结论置信度高、哪些只是推测。"""
    try:
        out = llm.chat(settings, [{"role": "user", "content": prompt}], temperature=0.4, max_tokens=2500)
    except Exception as e:
        return {"ok": False, "message": str(e)}
    path = _write(config.PERSONA_DIR / "core_persona.llm.md",
                  f"# 核心人格（LLM 精炼版）\n\n> 生成时间：{_fmt_now()}  \n> ⚠️ AI 生成，需人工审核后再使用。\n\n{out}")
    return {"ok": True, "message": "已生成 core_persona.llm.md", "path": path}
