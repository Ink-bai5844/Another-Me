"""LLM 客户端：OpenAI 兼容接口（DeepSeek / OpenAI / 通义 / 其他）。

API Key 通过设置页填写，保存到 runtime/settings.json（仅本地）。
"""
from __future__ import annotations

import json
import urllib.request
import time
import urllib.error


class LLMError(Exception):
    def __init__(self, message: str, *, trace: dict | None = None):
        super().__init__(message)
        self.trace = trace


def _normalize_base(base: str, kind: str) -> str:
    base = (base or "").strip().rstrip("/")
    if not base:
        raise LLMError("未配置 base_url")
    if base.endswith("/chat/completions") or base.endswith("/embeddings"):
        return base
    if "/v1" not in base:
        base = base + "/v1"
    if kind == "chat":
        return base + "/chat/completions"
    return base + "/embeddings"


def _post_json(url: str, payload: dict, api_key: str, timeout: int = 120) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        raise LLMError(f"HTTP {e.code}: {body or e.reason}")
    except urllib.error.URLError as e:
        raise LLMError(f"网络错误: {e.reason}")
    except Exception as e:
        raise LLMError(f"请求失败: {e}")


def chat(settings: dict, messages: list[dict], temperature: float = 0.7,
         max_tokens: int | None = None, timeout: int = 180,
         json_mode: bool = False, thinking: str = "disabled",
         return_trace: bool = False, frequency_penalty: float | None = None,
         presence_penalty: float | None = None) -> str | dict:
    """OpenAI 兼容 chat。

    json_mode：DeepSeek 等支持 response_format=json_object。
    thinking：disabled 可关闭推理链（省 token、更快、避免内容被截断）。
    return_trace：返回本次调用的完整无密钥请求、原始响应及供应商显式 reasoning。
    """
    if not settings.get("api_key"):
        raise LLMError("尚未配置 API Key，请在「设置」中填写")
    url = _normalize_base(settings.get("base_url", ""), "chat")
    api_key = settings.get("api_key", "")
    base_payload = {
        "model": settings.get("chat_model") or "deepseek-chat",
        "messages": messages,
        "temperature": temperature,
    }
    if frequency_penalty is not None:
        base_payload["frequency_penalty"] = float(frequency_penalty)
    if presence_penalty is not None:
        base_payload["presence_penalty"] = float(presence_penalty)
    if max_tokens:
        base_payload["max_tokens"] = max_tokens
    extras = {}
    if json_mode:
        extras["response_format"] = {"type": "json_object"}
    provider = str(settings.get("provider") or "openai_compatible").lower()
    thinking_requested = thinking == "enabled"
    if provider == "openai":
        if thinking_requested:
            extras["reasoning_effort"] = "high"
    else:
        extras["thinking"] = {"type": "enabled" if thinking_requested else "disabled"}

    started_at = time.perf_counter()
    trace = {
        "request": {"url": url, "payload": None},
        "response": None,
        "content": "",
        "reasoning": None,
        "usage": None,
        "duration_ms": 0,
        "attempts": [],
        "warnings": [],
        "thinking": {
            "requested": thinking_requested,
            "parameter": "reasoning_effort" if provider == "openai" and thinking_requested
                         else ("thinking" if provider != "openai" else ""),
            "applied": False,
            "visible_reasoning": False,
        },
    }

    last_error = None
    for attempt in range(4):
        payload = dict(base_payload)
        payload.update(extras)
        trace["request"]["payload"] = payload
        attempt_started = time.perf_counter()
        try:
            resp = _post_json(url, payload, api_key, timeout=timeout)
            trace["response"] = resp
            try:
                message = resp["choices"][0]["message"]
            except (KeyError, IndexError, TypeError) as exc:
                raise LLMError("模型响应格式异常，缺少 choices[0].message") from exc
            content = message.get("content")
            if not content:
                raise LLMError("模型返回空内容（可能推理链截断），重试中…")
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            reasoning = message.get("reasoning_content")
            if reasoning is None:
                reasoning = message.get("reasoning")
            trace["content"] = content
            trace["reasoning"] = reasoning
            trace["usage"] = resp.get("usage")
            trace["duration_ms"] = round((time.perf_counter() - started_at) * 1000)
            trace["thinking"]["applied"] = bool(
                payload.get("thinking", {}).get("type") == "enabled"
                or payload.get("reasoning_effort")
            )
            trace["thinking"]["visible_reasoning"] = reasoning not in (None, "", [], {})
            trace["attempts"].append({
                "attempt": attempt + 1,
                "status": "success",
                "duration_ms": round((time.perf_counter() - attempt_started) * 1000),
                "parameters": {key: value for key, value in payload.items() if key != "messages"},
            })
            return trace if return_trace else content
        except LLMError as e:
            last_error = e
            error_text = str(e)
            trace["attempts"].append({
                "attempt": attempt + 1,
                "status": "error",
                "duration_ms": round((time.perf_counter() - attempt_started) * 1000),
                "parameters": {key: value for key, value in payload.items() if key != "messages"},
                "error": error_text,
            })
            if "HTTP 400" in error_text:
                # 不同兼容服务支持的参数不同；按错误提示降级，并把降级过程保留在追踪中。
                rejected = []
                lowered = error_text.lower()
                for key in list(extras):
                    if key.lower() in lowered:
                        rejected.append(key)
                        extras.pop(key, None)
                if "temperature" in lowered and "temperature" in base_payload:
                    rejected.append("temperature")
                    base_payload.pop("temperature", None)
                for key in ("frequency_penalty", "presence_penalty"):
                    if key in lowered and key in base_payload:
                        rejected.append(key)
                        base_payload.pop(key, None)
                if "max_tokens" in lowered and "max_tokens" in base_payload:
                    value = base_payload.pop("max_tokens")
                    if provider == "openai" or "max_completion_tokens" in lowered:
                        base_payload["max_completion_tokens"] = value
                        rejected.append("max_tokens → max_completion_tokens")
                    else:
                        rejected.append("max_tokens")
                if not rejected and extras:
                    rejected = list(extras)
                    extras = {}
                if rejected:
                    trace["warnings"].append(
                        "服务商不支持参数 " + ", ".join(rejected) + "，已降级后重试"
                    )
                    continue
            if "HTTP 429" in error_text or "HTTP 5" in error_text:
                time.sleep(min(2 ** attempt, 8))
                continue
            if "空内容" in error_text:
                time.sleep(2)
                continue
            trace["duration_ms"] = round((time.perf_counter() - started_at) * 1000)
            trace["thinking"]["applied"] = bool(
                payload.get("thinking", {}).get("type") == "enabled"
                or payload.get("reasoning_effort")
            )
            raise LLMError(error_text, trace=trace) from e
    trace["duration_ms"] = round((time.perf_counter() - started_at) * 1000)
    raise LLMError(f"模型多次返回空内容/失败: {last_error}", trace=trace)


def embed(settings: dict, texts: list[str], timeout: int = 120) -> list[list[float]]:
    if not texts:
        return []
    url = _normalize_base(settings.get("embedding_base_url") or settings.get("base_url", ""), "embedding")
    key = settings.get("embedding_api_key") or settings.get("api_key", "")
    payload = {"model": settings.get("embedding_model") or "text-embedding-3-small", "input": texts}
    resp = _post_json(url, payload, key, timeout=timeout)
    try:
        items = sorted(resp["data"], key=lambda x: x.get("index", 0))
        return [it["embedding"] for it in items]
    except (KeyError, IndexError, TypeError):
        raise LLMError(f"embedding 响应格式异常: {json.dumps(resp, ensure_ascii=False)[:300]}")


def test_connection(settings: dict) -> dict:
    if not settings.get("api_key"):
        return {"ok": False, "message": "API Key 为空，请先填写"}
    try:
        out = chat(settings, [{"role": "user", "content": "ping"}], temperature=0, max_tokens=8)
        return {"ok": True, "message": f"连接成功，模型返回: {out[:40]}"}
    except LLMError as e:
        return {"ok": False, "message": str(e)}


def cosine(a: list[float], b: list[float]) -> float:
    n = len(a)
    dot = 0.0
    na = 0.0
    nb = 0.0
    for i in range(n):
        dot += a[i] * b[i]
        na += a[i] * a[i]
        nb += b[i] * b[i]
    if na == 0 or nb == 0:
        return 0.0
    return dot / ((na ** 0.5) * (nb ** 0.5))
