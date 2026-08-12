"use strict";

// ============================ 工具 ============================
const $ = (s, el=document) => el.querySelector(s);
const $$ = (s, el=document) => [...el.querySelectorAll(s)];

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[c]));
}
function fmtTs(ms) {
  if (!ms) return "";
  const d = new Date(ms);
  const p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}
let toastTimer = null;
function toast(msg, isErr=false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = isErr ? "show err" : "show";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.className = "", 3200);
}
async function api(path, opts={}) {
  const res = await fetch(path, {
    method: opts.method || "GET",
    headers: opts.body ? {"Content-Type": "application/json"} : undefined,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch (e) { data = {}; }
  if (!res.ok) {
    const err = new Error(data.error || data.message || `HTTP ${res.status}`);
    err.code = data.code; err.data = data;
    throw err;
  }
  return data;
}
function debounce(fn, ms=300) {
  let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

// ============================ 状态 ============================
const S = {
  tab: "chat",
  simByConv: {},   // convId -> [{speaker:"other"|"self", content}] 本轮模拟对话缓冲
  convType: "",
  convQ: "",
  conversations: [],
  currentConv: null,
  settings: null,
  importTimer: null,
  memQ: {},
  peopleQ: "",
  snowlumaStatus: null,
  autoStatus: null,
  autoConversations: [],
  autoStyleConversationId: "",
  autoTargets: [],
  autoTargetType: "",
  autoTargetId: "",
  autoTargetsLoading: false,
  autoBusy: false,
  autoTraceSummaries: [],
  autoTraceId: null,
  autoTraceDetail: null,
  autoTraceTab: "overview",
  autoTraceRequest: 0,
  autoTraceLoadingId: null,
  personaConcurrencyInitialized: false,
  selectedConversationPersonaId: null,
  conversationPersonaDetail: null,
  conversationPersonaTab: "period",
  conversationPersonaView: "rendered",
  conversationPersonaRequest: 0,
  llmTraceData: null,
  llmTraceResult: null,
  llmTraceError: "",
  llmTraceTab: "overview",
  llmTraceDeepRequested: false,
};

// ============================ 标签页 ============================
function switchTab(name) {
  S.tab = name;
  $$("#tabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab").forEach(t => t.classList.toggle("active", t.id === "tab-" + name));
  if (name === "import") refreshImport();
  if (name === "memory") { loadMemories(); refreshEmbedStats(); }
  if (name === "people") loadPeople();
  if (name === "persona") { loadPersona(); loadConversationPersonas(); resumeConversationPersonaPolling(); }
  if (name === "settings") loadSettings();
  if (name === "chat" && !S.conversations.length) loadConversations();
  if (name === "qq") {
    loadAutoConversations();
    loadSnowLumaStatus();
    startSnowLumaPolling();
  }
}

// ============================ 顶部状态 ============================
async function refreshPeriods() {
  try {
    const d = await api("/api/persona/files");
    const byPeriod = new Map();
    (d.profile?.period_personas || []).forEach(item => {
      if (item?.period && item.period !== "current" && !byPeriod.has(String(item.period))) {
        byPeriod.set(String(item.period), item.label || "");
      }
    });
    const options = `<option value="current">current（全部历史 / 现在）</option>` +
      [...byPeriod].map(([period, label]) => `<option value="${esc(period)}">${esc(period)}（${esc(label)}）</option>`).join("");
    ["#period", "#auto-period", "#conversation-persona-period"].forEach(selector => {
      const select = $(selector);
      if (!select) return;
      const current = select.value || "current";
      select.innerHTML = options;
      if ([...select.options].some(option => option.value === current)) select.value = current;
    });
  } catch (e) {}
}
async function refreshTop() {
  try {
    const s = await api("/api/settings");
    S.settings = s;
    if (!S.personaConcurrencyInitialized && $("#conversation-persona-concurrency")) {
      $("#conversation-persona-concurrency").value = s.conversation_persona_api_concurrency || 4;
      S.personaConcurrencyInitialized = true;
    }
    const el = $("#api-status");
    if (s._has_api_key) { el.textContent = "API Key 已配置"; el.className = "badge ok"; }
    else { el.textContent = "未配置 API Key"; el.className = "badge warn"; }
  } catch (e) {}
  try {
    const st = await api("/api/import/status");
    updateImportBadge(st);
  } catch (e) {}
}

// ============================ 对话 ============================
async function loadConversations() {
  try {
    const q = S.convQ ? "&q=" + encodeURIComponent(S.convQ) : "";
    const rows = await api(`/api/conversations?type=${S.convType}${q}`);
    S.conversations = rows;
    renderConversations();
  } catch (e) { toast(e.message, true); }
}
function renderConversations() {
  const box = $("#conv-list");
  if (!S.conversations.length) { box.innerHTML = '<div class="empty">暂无会话，请先导入聊天记录</div>'; return; }
  box.innerHTML = S.conversations.map(c => `
    <div class="conv-item ${S.currentConv && S.currentConv.id === c.id ? "active" : ""}" data-id="${c.id}">
      <div class="t">
        <span class="title">${esc(c.title)}</span>
        <span class="tag ${c.type}">${c.type === "private" ? "私聊" : "群聊"}</span>
      </div>
      <div class="sub">
        <span>${esc(c.message_count || 0)} 条${c.self_messages ? ` · 自己 ${c.self_messages}` : ""}</span>
        <span>${fmtTs(c.last_ts_ms)}</span>
      </div>
    </div>`).join("");
  $$("#conv-list .conv-item").forEach(el => el.onclick = () => selectConversation(Number(el.dataset.id)));
}
async function selectConversation(id) {
  try {
    const c = await api(`/api/conversations/${id}`);
    S.currentConv = c;
    renderConversations();
    $("#chat-title").textContent = c.title;
    const sub = [];
    if (c.type === "private" && c.person) sub.push(`对方：${c.person.canonical_name}`);
    if (c.self_messages !== undefined) sub.push(`自己发言 ${c.self_messages} 条`);
    if (c.episode_count !== undefined) sub.push(`对话片段 ${c.episode_count} 个`);
    if (c.last_ts_ms) sub.push(`最近 ${fmtTs(c.last_ts_ms)}`);
    $("#chat-sub").textContent = sub.join(" · ");
    $("#candidates").innerHTML = "";
    resetLlmTrace();
    renderHistory(c.recent || []);
  } catch (e) { toast(e.message, true); }
}
function renderHistory(msgs) {
  const box = $("#chat-history");
  if (!msgs.length) { box.innerHTML = '<div class="empty">该会话暂无消息</div>'; return; }
  let html = msgs.map(m => {
    if (m.message_kind === "system_event") {
      return `<div class="msg system">${esc(m.display_text || m.plain_text || "")}</div>`;
    }
    const who = m.is_self ? "我" : (m.sender_name || "对方");
    const reply = m.reply_to_message_id ? `<div class="reply-quote">↩ 回复了 ${esc(m.reply_to_message_id)}</div>` : "";
    return `<div class="msg ${m.is_self ? "self" : "other"}">
      <div class="meta">${esc(who)} · ${fmtTs(m.ts_ms)}</div>
      ${reply}
      ${esc(m.display_text || m.plain_text || "")}
    </div>`;
  }).join("");
  // 本轮模拟对话
  const sim = S.simByConv[S.currentConv?.id] || [];
  if (sim.length) {
    html += `<div class="msg system">— 本轮模拟对话（${sim.length} 条，可清空）—</div>`;
    html += sim.map(m => `<div class="msg ${m.speaker === "self" ? "self" : "other"} sim">
      <div class="meta">${m.speaker === "self" ? "我（模拟回复）" : "对方（模拟输入）"}</div>
      ${esc(m.content)}
    </div>`).join("");
  }
  box.innerHTML = html;
  box.scrollTop = box.scrollHeight;
}
async function generateReply() {
  const incoming = $("#incoming").value.trim();
  if (!S.currentConv) { toast("请先选择会话", true); return; }
  if (!incoming) { toast("请输入对方消息", true); return; }
  const btn = $("#btn-generate");
  const deepThinking = $("#deep-thinking").checked;
  btn.disabled = true; btn.textContent = "生成中…";
  $("#deep-thinking").disabled = true;
  $("#candidates").innerHTML = '<div class="muted">正在调用模型，请稍候…</div>';
  beginLlmTrace(deepThinking);
  try {
    const data = await api("/api/reply/generate", { method: "POST", body: {
      conversation_id: S.currentConv.id, incoming,
      reply_to_message_id: null,
      period: $("#period").value,
      context_messages: S.simByConv[S.currentConv.id] || [],
      deep_thinking: deepThinking,
    }});
    renderCandidates(data);
    setLlmTrace(data.trace, data);
  } catch (e) {
    setLlmTrace(e.data?.trace || null, null, e.message);
    if (e.code === "NO_API_KEY") {
      $("#candidates").innerHTML = `<div class="cand"><div class="reason">⚠️ 尚未配置 API Key。请到「设置」页填写（预留接口），保存后再生成。</div></div>`;
    } else {
      $("#candidates").innerHTML = `<div class="cand"><div class="reason" style="color:var(--err)">${esc(e.message)}</div></div>`;
    }
  } finally {
    btn.disabled = false; btn.textContent = "生成候选回复";
    $("#deep-thinking").disabled = false;
  }
}
function renderCandidates(data) {
  const box = $("#candidates");
  const memMap = {};
  (data.meta?.memories || []).forEach(m => memMap["M" + (Object.keys(memMap).length + 1)] = m);
  // 更稳妥：按 used_memories 字符串找
  const memByIdx = {};
  (data.meta?.memories || []).forEach((m, i) => memByIdx["M" + (i+1)] = m);
  box.innerHTML = `<div class="muted">策略：${esc(data.strategy?.intent || "—")}（${esc(data.strategy?.tone || "—")}） · 风险 ${esc(data.strategy?.risk_level || "—")}</div>` +
    (data.candidates || []).map((c, i) => `
    <div class="cand">
      <div class="head">
        <strong>候选 ${i+1}</strong>
        ${c.risk_level && c.risk_level !== "low" ? `<span class="badge err">风险 ${esc(c.risk_level)}</span>` : ""}
        <span class="spacer" style="flex:1"></span>
        <button class="adopt" data-text="${esc(c.text)}">采用（续聊）</button>
        <button class="copy" data-text="${esc(c.text)}">复制</button>
        <button class="qqsend" data-text="${esc(c.text)}" style="color:#4ade80">发送到所选 QQ</button>
      </div>
      <div class="text">${esc(c.text)}</div>
      <div class="reason">${esc(c.explanation || "")}</div>
      <div class="mems">${(c.used_memories || []).map(m => {
        const mm = memByIdx[m];
        return `<span class="chip">${esc(m)}${mm ? " · " + esc((mm.content||"").slice(0,30)) : ""}</span>`;
      }).join("")}</div>
    </div>`).join("");
  $$("#candidates .copy").forEach(b => b.onclick = () => {
    navigator.clipboard?.writeText(b.dataset.text).then(() => toast("已复制")).catch(() => toast("复制失败", true));
  });
  $$("#candidates .adopt").forEach(b => b.onclick = () => adoptReply(b.dataset.text));
  $$("#candidates .qqsend").forEach(b => b.onclick = () => sendToQQ(b.dataset.text));
}

function resetLlmTrace() {
  S.llmTraceData = null;
  S.llmTraceResult = null;
  S.llmTraceError = "";
  S.llmTraceTab = "overview";
  S.llmTraceDeepRequested = false;
  const details = $("#llm-trace");
  if (!details) return;
  details.open = false;
  details.classList.add("hidden");
  $("#llm-trace-summary").textContent = "等待调用";
  $("#llm-trace-panel").innerHTML = "";
}

function beginLlmTrace(deepThinking) {
  S.llmTraceData = null;
  S.llmTraceResult = null;
  S.llmTraceError = "";
  S.llmTraceTab = "overview";
  S.llmTraceDeepRequested = !!deepThinking;
  const details = $("#llm-trace");
  details.classList.remove("hidden");
  details.open = !!deepThinking;
  $("#llm-trace-summary").textContent = `${deepThinking ? "深度思考" : "常规模式"} · 正在请求`;
  $("#llm-trace-panel").innerHTML = '<div class="empty compact">正在等待 API 响应…</div>';
  $$("#llm-trace-tabs [role=tab]").forEach(button => {
    button.disabled = true;
    button.setAttribute("aria-selected", button.dataset.traceTab === "overview" ? "true" : "false");
  });
  $("#btn-copy-llm-trace").disabled = true;
}

function prettyJson(value) {
  try { return JSON.stringify(value, null, 2); }
  catch (e) { return String(value ?? ""); }
}

function setLlmTrace(trace, result=null, error="") {
  S.llmTraceData = trace;
  S.llmTraceResult = result;
  S.llmTraceError = error || "";
  const details = $("#llm-trace");
  details.classList.remove("hidden");
  if (trace?.thinking?.requested || error) details.open = true;
  const usage = trace?.usage || {};
  const inputTokens = usage.prompt_tokens ?? usage.input_tokens;
  const outputTokens = usage.completion_tokens ?? usage.output_tokens;
  const requestedDeep = trace?.thinking?.requested ?? S.llmTraceDeepRequested;
  const parts = [requestedDeep ? "深度思考" : "常规模式"];
  if (trace?.duration_ms !== undefined) parts.push(`${(Number(trace.duration_ms) / 1000).toFixed(2)} 秒`);
  if (inputTokens !== undefined || outputTokens !== undefined) {
    parts.push(`token ${inputTokens ?? "—"} → ${outputTokens ?? "—"}`);
  }
  if (error) parts.push("调用失败");
  $("#llm-trace-summary").textContent = parts.join(" · ");
  $$("#llm-trace-tabs [role=tab]").forEach(button => button.disabled = false);
  $("#btn-copy-llm-trace").disabled = false;
  renderLlmTrace();
}

function llmTraceTabContent() {
  const trace = S.llmTraceData || {};
  const result = S.llmTraceResult || {};
  const payload = trace.request?.payload || {};
  const usage = trace.usage || {};
  const thinking = trace.thinking || {};
  if (S.llmTraceTab === "overview") {
    const status = S.llmTraceError ? "失败" : (trace.response ? "成功" : "未发出请求");
    const thinkingStatus = !(thinking.requested ?? S.llmTraceDeepRequested) ? "关闭"
      : thinking.applied ? (thinking.visible_reasoning ? "已开启并返回可见 reasoning" : "已开启，未返回可见 reasoning")
      : "已请求，但扩展参数未生效";
    const overview = {
      status,
      endpoint: trace.request?.url || "",
      model: payload.model || "",
      thinking: thinkingStatus,
      duration_ms: trace.duration_ms ?? null,
      usage,
      attempts: trace.attempts || [],
      warnings: trace.warnings || [],
      error: S.llmTraceError || "",
    };
    const stats = [
      ["状态", status],
      ["模型", payload.model || "未记录"],
      ["深度思考", thinkingStatus],
      ["耗时", trace.duration_ms !== undefined ? `${trace.duration_ms} ms` : "—"],
      ["输入 token", usage.prompt_tokens ?? usage.input_tokens ?? "—"],
      ["输出 token", usage.completion_tokens ?? usage.output_tokens ?? "—"],
      ["总 token", usage.total_tokens ?? "—"],
      ["请求次数", (trace.attempts || []).length || "—"],
    ];
    const warnings = [...(trace.warnings || [])];
    if (S.llmTraceError) warnings.push(S.llmTraceError);
    return {
      label: "调用概览",
      raw: prettyJson(overview),
      html: `<div class="trace-overview">${stats.map(([label, value]) => `
        <div class="trace-stat"><span class="label">${esc(label)}</span><span class="value">${esc(value)}</span></div>`).join("")}
        ${warnings.length ? `<div class="trace-warnings">${warnings.map(item => `<div>${esc(item)}</div>`).join("")}</div>` : ""}
      </div>`,
    };
  }
  if (S.llmTraceTab === "reasoning") {
    const providerReasoning = trace.reasoning;
    const reasoningText = providerReasoning === undefined || providerReasoning === null || providerReasoning === ""
      ? "" : (typeof providerReasoning === "string" ? providerReasoning : prettyJson(providerReasoning));
    const summary = result.reasoning_summary || [];
    const rawParts = [
      "# API 显式返回的 reasoning",
      reasoningText || "（服务商未返回可见 reasoning 内容）",
      "",
      "# 可审计决策摘要",
      summary.length ? summary.map((item, index) => `${index + 1}. ${item}`).join("\n") : "（模型未返回决策摘要）",
    ];
    return {
      label: "思考与摘要",
      raw: rawParts.join("\n"),
      html: `<div class="trace-reasoning">
        <h4>API 显式返回的 reasoning</h4>
        ${reasoningText ? `<pre>${esc(reasoningText)}</pre>` : '<p class="muted">服务商未返回可见 reasoning 内容。内部隐藏思维链无法从客户端读取。</p>'}
        <h4>可审计决策摘要</h4>
        ${summary.length ? `<ul>${summary.map(item => `<li>${esc(item)}</li>`).join("")}</ul>` : '<p class="muted">模型未返回决策摘要。</p>'}
      </div>`,
    };
  }
  if (S.llmTraceTab === "request") {
    const raw = prettyJson(trace.request || {});
    return {label: "完整 API 输入", raw, html: `<pre class="trace-code">${esc(raw)}</pre>`};
  }
  if (S.llmTraceTab === "response") {
    const response = trace.response ?? {response: null, attempts: trace.attempts || [], error: S.llmTraceError || ""};
    const raw = prettyJson(response);
    return {label: "API 原始输出", raw, html: `<pre class="trace-code">${esc(raw)}</pre>`};
  }
  const parsed = S.llmTraceResult ? {
    ok: result.ok,
    raw: result.raw,
    strategy: result.strategy,
    candidates: result.candidates,
    reasoning_summary: result.reasoning_summary,
    meta: result.meta,
  } : {error: S.llmTraceError || "没有可解析结果"};
  const raw = prettyJson(parsed);
  return {label: "解析结果", raw, html: `<pre class="trace-code">${esc(raw)}</pre>`};
}

function renderLlmTrace() {
  const content = llmTraceTabContent();
  const buttons = $$("#llm-trace-tabs [role=tab]");
  buttons.forEach(button => {
    const active = button.dataset.traceTab === S.llmTraceTab;
    button.setAttribute("aria-selected", active ? "true" : "false");
    button.setAttribute("tabindex", active ? "0" : "-1");
  });
  const panel = $("#llm-trace-panel");
  panel.setAttribute("aria-label", content.label);
  panel.innerHTML = content.html;
}

function selectLlmTraceTab(key) {
  S.llmTraceTab = key;
  renderLlmTrace();
}

async function copyLlmTraceTab() {
  const content = llmTraceTabContent();
  try {
    await navigator.clipboard.writeText(content.raw || "");
    toast(`已复制：${content.label}`);
  } catch (e) { toast("复制失败，请手动选择内容", true); }
}

function adoptReply(text) {
  if (!S.currentConv) return;
  const incoming = $("#incoming").value.trim();
  const key = S.currentConv.id;
  const buf = S.simByConv[key] || (S.simByConv[key] = []);
  if (incoming) {
    buf.push({ speaker: "other", content: incoming });
    $("#incoming").value = "";
  }
  buf.push({ speaker: "self", content: text });
  renderHistory(S.currentConv.recent || []);
  $("#candidates").innerHTML = "";
  toast("已加入模拟上下文，可继续输入对方下一句");
}
function clearSim() {
  if (!S.currentConv) return;
  delete S.simByConv[S.currentConv.id];
  renderHistory(S.currentConv.recent || []);
  toast("已清空本轮模拟上下文");
}

// ============================ 导入 ============================
async function refreshImport() {
  try {
    const st = await api("/api/stats");
    renderImportCards(st.db);
    updateImportBadge(st.import);
    const archives = await api("/api/import/archives");
    renderImportTable(archives);
    if (["importing","scanning","finalizing"].includes(st.import.phase)) {
      startImportPolling();
    }
  } catch (e) { toast(e.message, true); }
}
function renderImportCards(d) {
  const cards = [
    ["导入消息", d.messages], ["自己的消息", d.self_messages],
    ["会话数", d.conversations], ["人物", d.people],
    ["对话片段", d.episodes], ["记忆", d.memories],
    ["压缩包(含空)", d.archives_scanned], ["已导入压缩包", d.archives_done],
  ];
  $("#import-cards").innerHTML = cards.map(([l, n]) => `<div class="card"><div class="num">${n}</div><div class="lbl">${l}</div></div>`).join("");
}
function updateImportBadge(st) {
  const el = $("#import-status");
  if (!st || !st.phase || st.phase === "idle") {
    el.textContent = st && st.archives_total ? `已导入 ${st.archives_done}/${st.archives_total}` : "未导入";
    el.className = "badge";
  } else if (st.phase === "done") {
    el.textContent = `导入完成 · ${st.archives_done} 个包 · ${st.messages_done} 条`;
    el.className = "badge ok";
  } else {
    el.textContent = `${st.phase} · ${st.archives_done}/${st.archives_total} · ${st.messages_done}条`;
    el.className = "badge warn";
  }
}
function renderImportTable(rows) {
  const box = $("#import-table");
  if (!rows.length) { box.innerHTML = '<tr><td class="muted">尚未扫描，点击「扫描数据目录」</td></tr>'; return; }
  box.innerHTML = `<tr><th>文件名</th><th>类型</th><th>标题</th><th>总消息</th><th>已导入</th><th>状态</th><th>错误</th></tr>` +
    rows.map(r => `<tr>
      <td title="${esc(r.file_path)}">${esc(r.filename)}</td>
      <td>${esc(r.chat_type || "")}</td>
      <td>${esc(r.chat_name || "")}</td>
      <td>${esc(r.total_messages ?? "")}</td>
      <td>${esc(r.imported_messages ?? "")}</td>
      <td>${esc(r.status || "")}</td>
      <td style="color:var(--err)">${esc((r.error || "").slice(0,80))}</td>
    </tr>`).join("");
}
function startImportPolling() {
  if (S.importTimer) return;
  S.importTimer = setInterval(async () => {
    try {
      const st = await api("/api/import/status");
      updateImportBadge(st);
      if (st.phase === "importing" || st.phase === "finalizing" || st.phase === "scanning") {
        $("#import-fill").style.width = st.archives_total ? Math.round(100 * st.archives_done / st.archives_total) + "%" : "5%";
        $("#import-message").textContent = `${st.message || ""} ${st.current_archive || ""}`;
      } else {
        clearInterval(S.importTimer); S.importTimer = null;
        $("#import-message").textContent = st.message || "";
        refreshImport();
      }
    } catch (e) {}
  }, 1500);
}
async function scanData() {
  $("#import-message").textContent = "扫描中…";
  try {
    const r = await api("/api/scan");
    toast(`扫描完成：${r.archives} 个压缩包，其中非空 ${r.nonempty} 个，共 ${r.total_messages} 条消息`);
    refreshImport();
  } catch (e) { toast(e.message, true); }
}
async function startImport() {
  try {
    const r = await api("/api/import/start", { method: "POST", body: { finalize: $("#finalize").checked } });
    toast(r.started ? "导入已开始" : "导入正在进行中", !r.started);
    startImportPolling();
  } catch (e) { toast(e.message, true); }
}
async function cancelImport() {
  try { await api("/api/import/cancel", { method: "POST" }); toast("已请求取消"); }
  catch (e) { toast(e.message, true); }
}

// ============================ 记忆 ============================
async function loadMemories() {
  try {
    const q = new URLSearchParams();
    if (S.memQ.type) q.set("type", S.memQ.type);
    if (S.memQ.status) q.set("status", S.memQ.status);
    if (S.memQ.q) q.set("q", S.memQ.q);
    q.set("limit", "200");
    const rows = await api("/api/memories?" + q.toString());
    renderMemories(rows);
  } catch (e) { toast(e.message, true); }
}
function renderMemories(rows) {
  const box = $("#memory-list");
  if (!rows.length) { box.innerHTML = '<div class="empty">暂无记忆。可先「规则提取记忆」，或配置 API Key 后「LLM 蒸馏记忆」</div>'; return; }
  box.innerHTML = rows.map(m => `
    <div class="mem-item" data-id="${m.id}">
      <div class="head">
        <span class="type-badge ${esc(m.memory_type)}">${esc(m.memory_type)}</span>
        <span class="status-badge ${esc(m.review_status)}">${esc(m.review_status)}</span>
        <span class="muted">重要度 ${esc(m.importance)} · 置信度 ${esc(m.confidence)}</span>
        <span class="muted">${esc(m.source_summary || "")}</span>
        <span class="spacer" style="flex:1"></span>
        <span class="muted">#${m.id}</span>
      </div>
      <div class="content">${esc(m.content)}</div>
      <div class="actions">
        <button data-act="approve" class="ok">通过</button>
        <button data-act="reject">拒绝</button>
        <button data-act="edit">编辑</button>
        <button data-act="delete" style="color:var(--err)">删除</button>
        ${m.source_episode_id ? `<button data-act="episode">查看来源片段</button>` : ""}
      </div>
    </div>`).join("");
  $$("#memory-list .mem-item").forEach(el => {
    const id = Number(el.dataset.id);
    $$("button", el).forEach(b => b.onclick = () => memAction(id, b.dataset.act));
  });
}
async function memAction(id, act) {
  try {
    if (act === "approve") { await api(`/api/memories/${id}/review`, { method: "POST", body: { status: "approved" } }); toast("已通过"); }
    if (act === "reject") { await api(`/api/memories/${id}/review`, { method: "POST", body: { status: "rejected" } }); toast("已拒绝"); }
    if (act === "delete") { if (confirm("确定删除这条记忆？")) await api(`/api/memories/${id}`, { method: "DELETE" }); }
    if (act === "edit") { openMemoryModal(id); return; }
    if (act === "episode") { openEpisodeModal(id); return; }
    loadMemories();
  } catch (e) { toast(e.message, true); }
}
async function openMemoryModal(id) {
  const m = await api(`/api/memories/${id}`);
  openModal("编辑记忆", `
    <label>类型 <select id="mm-type">
      ${["episodic","person","group","self","strategy","fact"].map(t =>
        `<option ${t===m.memory_type?"selected":""}>${t}</option>`).join("")}
    </select></label>
    <label>内容 <textarea id="mm-content" rows="4">${esc(m.content)}</textarea></label>
    <label>重要度 <input id="mm-imp" type="number" step="0.05" min="0" max="1" value="${esc(m.importance)}"></label>
    <label>置信度 <input id="mm-conf" type="number" step="0.05" min="0" max="1" value="${esc(m.confidence)}"></label>
    <label>隐私等级 <select id="mm-priv"><option ${m.privacy_level==="private"?"selected":""}>private</option><option ${m.privacy_level==="public"?"selected":""}>public</option></select></label>
    <label>状态 <select id="mm-status">
      ${["auto","pending","approved","rejected","edited"].map(s => `<option ${s===m.review_status?"selected":""}>${s}</option>`).join("")}
    </select></label>
  `);
  $("#modal-ok").onclick = async () => {
    await api(`/api/memories/${id}`, { method: "PUT", body: {
      memory_type: $("#mm-type").value, content: $("#mm-content").value,
      importance: Number($("#mm-imp").value), confidence: Number($("#mm-conf").value),
      privacy_level: $("#mm-priv").value, review_status: $("#mm-status").value,
    }});
    closeModal(); loadMemories(); toast("已保存");
  };
}
async function openEpisodeModal(mid) {
  const m = await api(`/api/memories/${mid}`);
  if (!m.episode) { toast("没有来源片段"); return; }
  const ep = m.episode;
  const before = JSON.parse(ep.context_before_json || "[]");
  const selfR = JSON.parse(ep.self_response_json || "[]");
  const after = JSON.parse(ep.context_after_json || "[]");
  const block = arr => arr.map(x => `<div>${esc(x.speaker || (x.is_self ? "我" : "对方"))}：${esc(x.content)}</div>`).join("");
  openModal("来源片段 #" + ep.id, `
    <div class="muted">${esc(ep.summary)}</div>
    <h4>对方语境</h4><div>${block(before) || '<span class="muted">—</span>'}</div>
    <h4>自己回复</h4><div>${block(selfR) || '<span class="muted">—</span>'}</div>
    <h4>后续结果</h4><div>${block(after) || '<span class="muted">—</span>'}</div>
  `, false);
}
async function extractMemories() {
  try {
    const r = await api("/api/memories/extract", { method: "POST", body: { limit: 300 } });
    toast(`已从 ${r.episodes} 个片段提取 ${r.memories} 条候选记忆`);
    loadMemories();
  } catch (e) { toast(e.message, true); }
}
async function distillMemories() {
  try {
    const r = await api("/api/memories/distill", { method: "POST", body: { limit: Number($("#distill-limit").value || 20) } });
    toast(`LLM 蒸馏完成：${r.episodes} 个片段 → ${r.memories} 条记忆（错误 ${r.errors}）`);
    loadMemories();
  } catch (e) { toast(e.message, true); }
}

// ============================ 人物 ============================
async function loadPeople() {
  try {
    const rows = await api("/api/people?limit=300" + (S.peopleQ ? "&q=" + encodeURIComponent(S.peopleQ) : ""));
    $("#people-list").innerHTML = rows.map(p => `
      <div class="person-item" data-id="${esc(p.id)}">
        <div class="name">${esc(p.canonical_name || p.id)}</div>
        <div class="sub">${esc(p.kind)} · 发言 ${p.message_count} 条 · ${fmtTs(p.last_seen_ms)}</div>
      </div>`).join("");
    $$("#people-list .person-item").forEach(el => el.onclick = () => openPerson(el.dataset.id));
  } catch (e) { toast(e.message, true); }
}
async function openPerson(id) {
  try {
    const p = await api(`/api/people/${encodeURIComponent(id)}`);
    const md = p.profile_md ? renderMd(p.profile_md) : '<div class="empty">暂无画像（在「人格」页重新生成）</div>';
    $("#people-detail").innerHTML = `
      <h2>${esc(p.canonical_name || p.id)} <span class="muted" style="font-size:13px">${esc(p.kind)} · ${esc(p.id)}</span></h2>
      <div class="muted">别名：${esc((p.aliases_json || "[]"))} · 首次 ${fmtTs(p.first_seen_ms)} · 最近 ${fmtTs(p.last_seen_ms)}</div>
      <h3>相关会话</h3>
      <table><tr><th>会话</th><th>类型</th><th>发言数</th></tr>
      ${(p.conversations||[]).map(c => `<tr><td>${esc(c.title)}</td><td>${esc(c.type)}</td><td>${esc(c.message_count)}</td></tr>`).join("") || '<tr><td colspan="3" class="muted">—</td></tr>'}
      </table>
      <h3>人物画像</h3>
      <div class="md">${md}</div>`;
  } catch (e) { toast(e.message, true); }
}

// ============================ 人格 ============================
async function loadPersona() {
  try {
    const d = await api("/api/persona/files");
    // 时期下拉
    const periods = d.profile?.period_personas || [];
    const sel = $("#period");
    if (sel && periods.length) {
      const cur = sel.value || "current";
      sel.innerHTML = `<option value="current">current（现在）</option>` +
        periods.map(p => `<option value="${esc(p.period)}">${esc(p.period)}（${esc(p.label || "")}）</option>`).join("");
      sel.value = cur;
    }
    // 纠错编辑框
    const corrBox = $("#corrections-box");
    if (corrBox) {
      if (d.corrections?.corrections?.length) {
        corrBox.classList.remove("hidden");
        $("#corrections-text").value = JSON.stringify(d.corrections.corrections, null, 2);
      } else {
        corrBox.classList.remove("hidden");
        $("#corrections-text").value = "[]";
      }
    }
    if (!d.files.length) { $("#persona-content").innerHTML = '<div class="empty">尚未生成，点击「重新生成统计人格」</div>'; return; }
    const tabs = d.files.map((f, i) => `<button class="${i===0?"active":""}" data-i="${i}">${esc(f.name)}</button>`).join("");
    const stat = d.stats ? `<div class="cards">${[
      ["自发言", d.stats.self_messages], ["平均句长", d.stats.avg_len], ["表情率", d.stats.emoji_rate + "%"],
      ["提问率", d.stats.question_rate + "%"], ["延迟中位", d.stats.response_delay_min_median + " 分钟"]
    ].map(([l,n]) => `<div class="card"><div class="num">${n}</div><div class="lbl">${l}</div></div>`).join("")}</div>` : "";
    $("#persona-content").innerHTML = `
      <div class="file-tabs">${tabs}</div>
      ${stat}
      <div class="md" id="persona-md">${renderMd(d.files[0].content)}</div>`;
    $$("#persona-content .file-tabs button").forEach(b => b.onclick = () => {
      $$("#persona-content .file-tabs button").forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      $("#persona-md").innerHTML = renderMd(d.files[Number(b.dataset.i)].content);
    });
  } catch (e) { toast(e.message, true); }
}
async function rebuildPersona(llm) {
  try {
    const r = await api("/api/persona/rebuild", { method: "POST", body: { llm: !!llm } });
    toast(r.llm ? `LLM 精炼完成：${r.llm.message}` : `已生成 ${r.files.length} 个文件`);
    loadPersona();
  } catch (e) { toast(e.message, true); }
}

async function distillPersona() {
  try {
    const r = await api("/api/distill/persona", { method: "POST", body: { max_messages: 3000, max_chars: 240000, batch_chars: 24000 } });
    if (!r.started) { toast("蒸馏已在运行中", true); return; }
    startDistillPolling();
  } catch (e) { toast(e.message, true); }
}
let distillTimer = null;
function startDistillPolling() {
  $("#distill-progress").classList.remove("hidden");
  if (distillTimer) return;
  distillTimer = setInterval(async () => {
    try {
      const st = await api("/api/distill/status");
      $("#distill-message").textContent = st.message || "";
      if (["preparing","mapping","synthesizing"].includes(st.phase)) {
        const total = st.total || 1;
        $("#distill-fill").style.width = st.phase === "synthesizing" ? "92%" : Math.round(100 * st.current / total) + "%";
      } else {
        clearInterval(distillTimer); distillTimer = null;
        if (st.phase === "done") { $("#distill-fill").style.width = "100%"; toast(st.message || "蒸馏完成"); }
        else if (st.phase === "error") { $("#distill-fill").style.width = "0%"; toast("蒸馏失败：" + (st.error || st.message), true); }
        loadPersona();
      }
    } catch (e) {}
  }, 1500);
}

let conversationPersonaTimer = null;

async function startConversationPersonaDistill() {
  const scope = $("#conversation-persona-scope").value;
  if (scope === "current" && !S.currentConv) {
    toast("请先在对话页选择一个聊天，或把范围改为全部聊天", true);
    return;
  }
  const allPeriods = $("#conversation-persona-all-periods").checked;
  const concurrencyInput = $("#conversation-persona-concurrency");
  const concurrency = Math.max(1, Math.min(1000, Number(concurrencyInput.value) || 4));
  concurrencyInput.value = String(concurrency);
  if ((scope === "all" || allPeriods) && !confirm("这会调用多次 AI API，并可能产生较高费用。确定开始？")) return;
  try {
    const result = await api("/api/conversation-personas/distill", { method: "POST", body: {
      conversation_id: scope === "current" ? S.currentConv.id : null,
      all_conversations: scope === "all",
      period: $("#conversation-persona-period").value || "current",
      all_periods: allPeriods,
      api_concurrency: concurrency,
    }});
    if (!result.started) { toast("聊天人格蒸馏已在运行中", true); return; }
    $("#conversation-persona-progress").classList.remove("hidden");
    startConversationPersonaPolling();
  } catch (e) { toast(e.message, true); }
}

async function cancelConversationPersonaDistill() {
  try {
    await api("/api/conversation-personas/cancel", { method: "POST" });
    toast("已请求取消聊天人格蒸馏");
  } catch (e) { toast(e.message, true); }
}

function renderConversationPersonaStatus(status) {
  const running = ["preparing", "running"].includes(status.phase);
  if (running || ["done", "partial", "error", "cancelled"].includes(status.phase)) {
    $("#conversation-persona-progress").classList.remove("hidden");
  }
  const total = Number(status.total || 0);
  const current = Number(status.current || 0);
  let progress = total ? Math.round(100 * current / total) : (running ? 4 : 0);
  if (status.step_phase === "synthesizing_conversation" && total) {
    progress = Math.min(99, Math.round(100 * (current + 0.9) / total));
  } else if (status.segment && status.segments && total) {
    progress = Math.min(99, Math.round(100 * (current + status.segment / status.segments) / total));
  }
  if (status.phase === "done") progress = 100;
  $("#conversation-persona-fill").style.width = `${progress}%`;
  $("#conversation-persona-message").textContent = status.message || "";
  $("#btn-distill-conversation-persona").disabled = running;
  $("#btn-cancel-conversation-persona").disabled = !running;
  return running;
}

function startConversationPersonaPolling() {
  if (conversationPersonaTimer) return;
  conversationPersonaTimer = setInterval(async () => {
    try {
      const status = await api("/api/conversation-personas/status");
      if (!renderConversationPersonaStatus(status)) {
        clearInterval(conversationPersonaTimer);
        conversationPersonaTimer = null;
        if (status.phase === "done") toast(status.message || "聊天人格蒸馏完成");
        if (["partial", "error"].includes(status.phase)) toast(status.message || "聊天人格蒸馏有失败项", true);
        loadConversationPersonas();
      }
    } catch (e) {}
  }, 1200);
}

async function resumeConversationPersonaPolling() {
  try {
    const status = await api("/api/conversation-personas/status");
    if (renderConversationPersonaStatus(status)) startConversationPersonaPolling();
  } catch (e) {}
}

async function loadConversationPersonas() {
  try {
    const query = new URLSearchParams();
    if ($("#conversation-persona-scope")?.value === "current" && S.currentConv) {
      query.set("conversation_id", S.currentConv.id);
    }
    const rows = await api("/api/conversation-personas" + (query.toString() ? `?${query}` : ""));
    const visibleRows = rows;
    if (!visibleRows.some(row => Number(row.id) === Number(S.selectedConversationPersonaId))) {
      S.selectedConversationPersonaId = visibleRows[0]?.id ?? null;
      S.conversationPersonaTab = "period";
    }
    $("#conversation-persona-results").innerHTML = visibleRows.map(row => `
      <button type="button" class="conversation-persona-result${Number(row.id) === Number(S.selectedConversationPersonaId) ? " active" : ""}"
              data-id="${esc(row.id)}" aria-current="${Number(row.id) === Number(S.selectedConversationPersonaId) ? "true" : "false"}">
        <div class="head"><strong>${esc(row.conversation_title)}</strong><span class="tag ${esc(row.conversation_type)}">${row.conversation_type === "group" ? "群聊" : "私聊"}</span><span class="chip">${esc(row.period)}</span></div>
        <div class="muted">状态 ${row.segment_count || 0} 个 · 覆盖 ${row.covered_message_count || 0}/${row.source_message_count || 0} 条 · ${esc(row.updated_at || "")}</div>
      </button>`).join("") || '<div class="empty">尚未蒸馏聊天分层人格</div>';
    $$("#conversation-persona-results .conversation-persona-result").forEach(button => {
      button.onclick = () => openConversationPersonaDetail(Number(button.dataset.id));
    });
    if (S.selectedConversationPersonaId !== null) {
      await openConversationPersonaDetail(Number(S.selectedConversationPersonaId));
    } else {
      S.conversationPersonaDetail = null;
      $("#conversation-persona-detail").classList.add("hidden");
    }
  } catch (e) { $("#conversation-persona-results").innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}

function conversationPersonaTabs(data) {
  const structured = {
    id: data.id,
    conversation: data.conversation,
    period: data.period,
    source_message_count: data.source_message_count,
    covered_message_count: data.covered_message_count,
    segment_count: data.segment_count,
    model: data.model,
    created_at: data.created_at,
    updated_at: data.updated_at,
    period_persona: {
      title: data.period_persona?.title,
      period: data.period_persona?.period,
      source: data.period_persona?.source,
      profile: data.period_persona?.profile || {},
    },
    conversation_persona: data.conversation_persona?.profile || {},
    state_personas: (data.states || []).map(state => ({
      id: state.id,
      segment_index: state.segment_index,
      label: state.label,
      start_ts_ms: state.start_ts_ms,
      end_ts_ms: state.end_ts_ms,
      source_message_count: state.source_message_count,
      source_message_ids: state.source_message_ids || [],
      profile: state.profile || {},
      created_at: state.created_at,
      updated_at: state.updated_at,
    })),
  };
  return [
    {
      key: "period", label: "时期总人格", kind: "markdown",
      raw: data.period_persona?.markdown || "",
      meta: `来源：${data.period_persona?.source || "暂无"}`,
    },
    {
      key: "conversation", label: "聊天子人格", kind: "markdown",
      raw: data.conversation_persona?.markdown || "",
      meta: `模型：${data.model || "未记录"} · 覆盖 ${data.covered_message_count || 0}/${data.source_message_count || 0} 条消息`,
    },
    ...(data.states || []).map(state => ({
      key: `state-${state.id}`,
      label: `状态 ${String(state.segment_index || 0).padStart(2, "0")} · ${state.label || "未命名"}`,
      kind: "markdown",
      raw: state.markdown || "",
      meta: `${fmtTs(state.start_ts_ms) || "未知时间"} → ${fmtTs(state.end_ts_ms) || "未知时间"} · 连续 ${state.source_message_count || 0} 条消息`,
    })),
    {
      key: "manifest", label: "覆盖清单", kind: "json",
      raw: JSON.stringify(data.manifest || {}, null, 2),
      meta: "manifest.json：片段覆盖范围、采样方式与落盘文件清单",
    },
    {
      key: "structured", label: "全部结构化数据", kind: "json",
      raw: JSON.stringify(structured, null, 2),
      meta: "总人格、聊天子人格与全部状态人格的原始 profile JSON",
    },
  ];
}

async function openConversationPersonaDetail(id) {
  if (!Number.isFinite(id)) return;
  S.selectedConversationPersonaId = id;
  $$("#conversation-persona-results .conversation-persona-result").forEach(button => {
    const active = Number(button.dataset.id) === id;
    button.classList.toggle("active", active);
    button.setAttribute("aria-current", active ? "true" : "false");
  });
  const detail = $("#conversation-persona-detail");
  detail.classList.remove("hidden");
  $("#conversation-persona-detail-panel").innerHTML = '<div class="empty compact">正在载入完整结果…</div>';
  const request = ++S.conversationPersonaRequest;
  try {
    const data = await api(`/api/conversation-personas/${encodeURIComponent(id)}`);
    if (request !== S.conversationPersonaRequest || Number(S.selectedConversationPersonaId) !== id) return;
    S.conversationPersonaDetail = data;
    const tabs = conversationPersonaTabs(data);
    if (!tabs.some(tab => tab.key === S.conversationPersonaTab)) S.conversationPersonaTab = "period";
    renderConversationPersonaDetail();
  } catch (e) {
    if (request !== S.conversationPersonaRequest) return;
    S.conversationPersonaDetail = null;
    $("#conversation-persona-detail-panel").innerHTML = `<div class="empty compact">${esc(e.message)}</div>`;
    toast(e.message, true);
  }
}

function renderConversationPersonaDetail() {
  const data = S.conversationPersonaDetail;
  if (!data) return;
  const tabs = conversationPersonaTabs(data);
  let selected = tabs.find(tab => tab.key === S.conversationPersonaTab) || tabs[0];
  S.conversationPersonaTab = selected.key;
  const source = Number(data.source_message_count || 0);
  const covered = Number(data.covered_message_count || 0);
  const coverage = source ? `${Math.round(covered * 1000 / source) / 10}%` : "—";
  const conversationType = data.conversation?.type === "group" ? "group" : "private";
  $("#conversation-persona-detail-header").innerHTML = `
    <div>
      <h4 id="conversation-persona-detail-title">${esc(data.conversation?.title || "未命名聊天")}</h4>
      <div class="hierarchy-meta">
        <span class="tag ${conversationType}">${conversationType === "group" ? "群聊" : "私聊"}</span>
        <span class="chip">时期 ${esc(data.period || "current")}</span>
        <span>状态 ${data.segment_count || 0} 个</span>
        <span>覆盖率 ${coverage}</span>
        <span>更新 ${esc(data.updated_at || "未知")}</span>
      </div>
    </div>`;
  $("#conversation-persona-tabs").innerHTML = tabs.map(tab => {
    const active = tab.key === selected.key;
    return `<button type="button" id="persona-tab-${esc(tab.key)}" role="tab" data-key="${esc(tab.key)}"
                    aria-selected="${active ? "true" : "false"}" aria-controls="conversation-persona-detail-panel"
                    tabindex="${active ? "0" : "-1"}" class="${active ? "active" : ""}">${esc(tab.label)}</button>`;
  }).join("");
  const tabButtons = $$("#conversation-persona-tabs [role=tab]");
  tabButtons.forEach((button, index) => {
    button.onclick = () => selectConversationPersonaTab(button.dataset.key);
    button.onkeydown = event => {
      let next = null;
      if (["ArrowRight", "ArrowDown"].includes(event.key)) next = (index + 1) % tabButtons.length;
      if (["ArrowLeft", "ArrowUp"].includes(event.key)) next = (index - 1 + tabButtons.length) % tabButtons.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = tabButtons.length - 1;
      if (next !== null) {
        event.preventDefault();
        selectConversationPersonaTab(tabButtons[next].dataset.key);
        $(`#persona-tab-${CSS.escape(tabButtons[next].dataset.key)}`)?.focus();
      }
    };
  });
  const isMarkdown = selected.kind === "markdown";
  const rendered = isMarkdown && S.conversationPersonaView === "rendered";
  const renderedButton = $("#btn-persona-rendered");
  renderedButton.disabled = !isMarkdown;
  renderedButton.setAttribute("aria-pressed", rendered ? "true" : "false");
  $("#btn-persona-source").setAttribute("aria-pressed", rendered ? "false" : "true");
  const content = selected.raw
    ? (rendered
      ? `<div class="md hierarchy-markdown">${renderMd(selected.raw)}</div>`
      : `<pre class="hierarchy-source"><code>${esc(selected.raw)}</code></pre>`)
    : '<div class="empty compact">这部分结果暂无内容</div>';
  const panel = $("#conversation-persona-detail-panel");
  panel.setAttribute("aria-labelledby", `persona-tab-${selected.key}`);
  panel.innerHTML = `<div class="hierarchy-tab-meta">${esc(selected.meta || "")}</div>${content}`;
}

function selectConversationPersonaTab(key) {
  if (!S.conversationPersonaDetail) return;
  S.conversationPersonaTab = key;
  renderConversationPersonaDetail();
}

async function copyConversationPersonaContent() {
  if (!S.conversationPersonaDetail) return;
  const tab = conversationPersonaTabs(S.conversationPersonaDetail)
    .find(item => item.key === S.conversationPersonaTab);
  if (!tab) return;
  try {
    await navigator.clipboard.writeText(tab.raw || "");
    toast(`已复制：${tab.label}`);
  } catch (e) {
    toast("复制失败，请在“原文”视图中手动复制", true);
  }
}
async function saveCorrections() {
  try {
    const txt = $("#corrections-text").value.trim();
    let arr = [];
    if (txt) { try { arr = JSON.parse(txt); } catch (e) { $("#corrections-msg").textContent = "JSON 格式错误"; toast("JSON 格式错误", true); return; } }
    if (!Array.isArray(arr)) { $("#corrections-msg").textContent = "必须是 JSON 数组"; return; }
    const r = await api("/api/persona/corrections", { method: "POST", body: { corrections: arr } });
    $("#corrections-msg").textContent = `已保存 ${r.corrections.length} 条纠错`;
    toast("纠错已保存");
  } catch (e) { toast(e.message, true); }
}

// ============================ 设置 ============================
async function loadSettings() {
  try {
    const s = await api("/api/settings");
    S.settings = s;
    $("#set-provider").value = s.provider || "openai_compatible";
    $("#set-base").value = s.base_url || "";
    $("#set-key").value = s.api_key || "";
    $("#set-chat-model").value = s.chat_model || "";
    $("#set-emb-mode").value = s.embedding_mode || "off";
    $("#set-emb-base").value = s.embedding_base_url || "";
    $("#set-emb-key").value = s.embedding_api_key || "";
    $("#set-emb-model").value = s.embedding_model || "";
    $("#set-ctx").value = s.chat_context_messages || s.max_context_messages || 30;
    $("#set-auto-limit").value = s.max_consecutive_auto_sends || 4;
    $("#set-repeat-history").value = s.auto_reply_repeat_history || 10;
    $("#set-repeat-similarity").value = s.auto_reply_repeat_similarity ?? 0.88;
    $("#set-repeat-retries").value = s.auto_reply_repeat_retries ?? 1;
    $("#set-echo-max").value = s.auto_reply_repetition_max_consecutive ?? 2;
    $("#set-frequency-penalty").value = s.auto_reply_frequency_penalty ?? 0.5;
    $("#set-presence-penalty").value = s.auto_reply_presence_penalty ?? 0.2;
    $("#set-state-results").value = s.hierarchical_state_results || 5;
    $("#set-period-results").value = s.hierarchical_period_results || 5;
    $("#set-persona-concurrency").value = s.conversation_persona_api_concurrency || 4;
    $("#conversation-persona-concurrency").value = s.conversation_persona_api_concurrency || 4;
    S.personaConcurrencyInitialized = true;
    $("#set-cand").value = s.candidate_count || 3;
  } catch (e) { toast(e.message, true); }
}
async function saveSettings() {
  try {
    const r = await api("/api/settings", { method: "POST", body: {
      provider: $("#set-provider").value,
      base_url: $("#set-base").value.trim(),
      api_key: $("#set-key").value.trim(),
      chat_model: $("#set-chat-model").value.trim(),
      embedding_model: $("#set-emb-model").value.trim(),
      embedding_mode: $("#set-emb-mode").value,
      embedding_base_url: $("#set-emb-base").value.trim(),
      embedding_api_key: $("#set-emb-key").value.trim(),
      max_context_messages: Number($("#set-ctx").value) || 30,
      chat_context_messages: Number($("#set-ctx").value) || 30,
      max_consecutive_auto_sends: Number($("#set-auto-limit").value) || 4,
      auto_reply_repeat_history: Number($("#set-repeat-history").value) || 10,
      auto_reply_repeat_similarity: Number($("#set-repeat-similarity").value) || 0.88,
      auto_reply_repeat_retries: Number($("#set-repeat-retries").value) || 0,
      auto_reply_repetition_max_consecutive: Number($("#set-echo-max").value) || 0,
      auto_reply_frequency_penalty: Number($("#set-frequency-penalty").value) || 0,
      auto_reply_presence_penalty: Number($("#set-presence-penalty").value) || 0,
      hierarchical_state_results: Number($("#set-state-results").value) || 5,
      hierarchical_period_results: Number($("#set-period-results").value) || 5,
      conversation_persona_api_concurrency: Number($("#set-persona-concurrency").value) || 4,
      candidate_count: Number($("#set-cand").value) || 3,
    }});
    const savedConcurrency = r.settings?.conversation_persona_api_concurrency || 4;
    $("#set-persona-concurrency").value = savedConcurrency;
    $("#conversation-persona-concurrency").value = savedConcurrency;
    $("#settings-msg").textContent = "已保存 ✓";
    refreshTop();
  } catch (e) { toast(e.message, true); }
}
async function testSettings() {
  try {
    $("#settings-msg").textContent = "测试中…";
    const r = await api("/api/settings/test", { method: "POST", body: {
      base_url: $("#set-base").value.trim(),
      api_key: $("#set-key").value.trim(),
      chat_model: $("#set-chat-model").value.trim(),
    }});
    $("#settings-msg").textContent = r.message;
    if (!r.ok) toast(r.message, true);
  } catch (e) {
    $("#settings-msg").textContent = e.message;
    toast(e.message, true);
  }
}

async function testEmbedding() {
  try {
    $("#settings-msg").textContent = "测试向量接口中…";
    const r = await api("/api/embed/test", { method: "POST", body: {
      embedding_model: $("#set-emb-model").value.trim(),
      embedding_base_url: $("#set-emb-base").value.trim(),
      embedding_api_key: $("#set-emb-key").value.trim(),
    }});
    $("#settings-msg").textContent = r.message;
  } catch (e) {
    $("#settings-msg").textContent = e.message;
    toast(e.message, true);
  }
}

// ============================ 向量索引 ============================
async function refreshEmbedStats() {
  try {
    const rows = await api("/api/embed/stats");
    if (!rows.length) { $("#embed-stats").textContent = "未构建向量索引"; return; }
    $("#embed-stats").textContent = "向量：" + rows.map(r => `${r.object_type} ${r.count}（${r.model}）`).join(" · ");
  } catch (e) {}
}
async function buildEmbeddings() {
  try {
    const r = await api("/api/embed/build", { method: "POST", body: { object_types: ["episode", "memory"] } });
    if (!r.started) { toast("向量构建已在运行中", true); return; }
    startEmbedPolling();
  } catch (e) { toast(e.message, true); }
}
let embedTimer = null;
function startEmbedPolling() {
  $("#embed-progress").classList.remove("hidden");
  if (embedTimer) return;
  embedTimer = setInterval(async () => {
    try {
      const st = await api("/api/embed/status");
      $("#embed-message").textContent = st.message || "";
      if (st.phase === "building") {
        $("#embed-fill").style.width = st.total ? Math.round(100 * st.current / st.total) + "%" : "5%";
      } else {
        clearInterval(embedTimer); embedTimer = null;
        if (st.phase === "done") { $("#embed-fill").style.width = "100%"; toast(st.message || "向量索引构建完成"); }
        else if (st.phase === "error") { $("#embed-fill").style.width = "0%"; toast("向量构建失败：" + (st.error || st.message), true); }
        refreshEmbedStats();
      }
    } catch (e) {}
  }, 1500);
}
async function cancelEmbeddings() {
  try { await api("/api/embed/cancel", { method: "POST" }); toast("已请求取消"); }
  catch (e) { toast(e.message, true); }
}

// ============================ SnowLuma · QQ 接口 ============================
async function loadSnowLumaStatus() {
  const refresh = $("#btn-qq-refresh");
  refresh?.setAttribute("aria-busy", "true");
  try {
    const [st, auto, settings] = await Promise.all([
      api("/api/snowluma/status"),
      api("/api/auto-reply/status"),
      api("/api/settings"),
    ]);
    S.snowlumaStatus = st;
    S.autoStatus = auto;
    S.settings = settings;
    if (auto.enabled && auto.conversation?.target_type) {
      S.autoTargetType = auto.conversation.target_type;
      S.autoTargetId = String(auto.conversation.target_id || "");
      renderAutoTargetType();
    }
    if (auto.enabled && auto.conversation?.period && $("#auto-period")) {
      $("#auto-period").value = auto.conversation.period;
    }
    renderSnowLuma(st);
    renderAutoReply(auto);
    if (S.autoTargetType && !S.autoTargetsLoading && !S.autoTargets.length) {
      await loadAutoTargets(S.autoTargetId);
    }
  } catch (e) {
    $("#qq-msg").textContent = e.message;
    toast(e.message, true);
  } finally {
    refresh?.setAttribute("aria-busy", "false");
  }
}

let snowlumaTimer = null;
function renderSnowLuma(st) {
  const cards = [
    ["OneBot 配置", st.configured ? "已发现" : "未发现"],
    ["QQ 登录", st.online && st.good ? "在线" : "未就绪"],
    ["HTTP Action", st.online ? "可用" : "不可用"],
    ["实时事件流", st.connected ? "已连接" : "未连接"],
    ["已缓存目标", `${st.buffered_targets || 0} 个`],
    ["停机控制", "仅手动 / 故障保护"],
  ];
  $("#qq-cards").innerHTML = cards.map(([label, value]) =>
    `<div class="card"><div class="num" style="font-size:18px">${esc(value)}</div><div class="lbl">${esc(label)}</div></div>`
  ).join("");
  const ready = Boolean(st.configured && st.online && st.good && st.connected);
  $("#qq-msg").textContent = st.error || (ready ? "SnowLuma 已就绪" : "正在等待 SnowLuma 就绪");
  $("#qq-locked").innerHTML = `
    <h3>接口状态</h3>
    <p>${ready ? "SnowLuma HTTP 与 WebSocket 均已连接，可以读取历史消息、监听实时消息并发送。" : "请确认 SnowLuma 已启动、QQ 已登录，并已启用 OneBot HTTP Server 与 WebSocket Server。"}</p>
    <p class="muted">端口和访问令牌从本机 SnowLuma 配置自动读取；令牌不会返回给浏览器或写入操作日志。</p>
    ${st.connected_at ? `<p class="muted">本次事件流连接时间：${esc(fmtTs(st.connected_at * 1000))}</p>` : ""}
    ${st.error ? `<p style="color:var(--err)">${esc(st.error)}</p>` : ""}`;
  $("#qq-logs").innerHTML = (st.logs || []).map(log =>
    `<div class="mem-item"><span class="muted">${esc(log.time)}</span> [${esc(log.kind)}] ${esc(log.message)}</div>`
  ).join("") || '<div class="empty">暂无连接日志</div>';
  updateAutoControls();
}

async function loadAutoConversations() {
  try {
    const rows = await api("/api/conversations?limit=5000");
    S.autoConversations = rows;
    const select = $("#auto-conversation");
    const current = S.autoStyleConversationId || select.value ||
      (S.autoStatus?.enabled ? String(S.autoStatus?.conversation?.id || "") : "");
    const options = type => rows.filter(c => c.type === type).map(c =>
      `<option value="${c.id}" data-type="${esc(c.type)}" data-title="${esc(c.title)}">${esc(c.title)}</option>`
    ).join("");
    select.innerHTML = '<option value="">请选择风格来源</option>' +
      `<optgroup label="私聊">${options("private")}</optgroup>` +
      `<optgroup label="群聊">${options("group")}</optgroup>`;
    if (current && rows.some(c => String(c.id) === current)) select.value = current;
    if (select.value && rows.some(c => String(c.id) === select.value)) {
      S.autoStyleConversationId = String(select.value);
    } else {
      S.autoStyleConversationId = "";
    }
    renderAutoConversationType();
    updateAutoControls();
  } catch (e) {
    $("#auto-summary").textContent = e.message;
    $("#auto-summary").classList.add("error");
  }
}

function selectedAutoConversation() {
  const id = Number($("#auto-conversation").value || 0);
  return S.autoConversations.find(c => c.id === id) || null;
}

function selectedAutoTarget() {
  const id = String(S.autoTargetId || $("#auto-target")?.value || "");
  return S.autoTargets.find(target => String(target.id) === id) || null;
}

function renderAutoConversationType() {
  const conversation = selectedAutoConversation();
  const type = $("#auto-chat-type");
  type.textContent = conversation ? (conversation.type === "private" ? "私聊风格" : "群聊风格") : "未选择";
  type.className = `tag ${conversation?.type || ""}`;
}

function renderAutoTargetType() {
  $$("#auto-target-type button").forEach(button => {
    const active = button.dataset.type === S.autoTargetType;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
}

async function loadAutoTargets(preferredId = "") {
  const select = $("#auto-target");
  if (!S.autoTargetType) {
    S.autoTargets = [];
    S.autoTargetId = "";
    select.innerHTML = '<option value="">请先选择私聊或群聊</option>';
    updateAutoControls();
    return;
  }
  S.autoTargetsLoading = true;
  const requestedType = S.autoTargetType;
  select.disabled = true;
  select.innerHTML = '<option value="">正在读取 SnowLuma 目标…</option>';
  updateAutoControls();
  try {
    const result = await api(`/api/snowluma/targets?type=${encodeURIComponent(requestedType)}`);
    if (S.autoTargetType !== requestedType) return;
    S.autoTargets = result.targets || [];
    const wanted = String(preferredId || S.autoTargetId || "");
    select.innerHTML = '<option value="">请选择实际回复目标</option>' + S.autoTargets.map(target =>
      `<option value="${esc(target.id)}">${esc(target.name || "未命名目标")}</option>`
    ).join("");
    if (wanted && S.autoTargets.some(target => String(target.id) === wanted)) {
      select.value = wanted;
      S.autoTargetId = wanted;
    } else {
      S.autoTargetId = "";
    }
  } catch (e) {
    S.autoTargets = [];
    S.autoTargetId = "";
    select.innerHTML = '<option value="">目标读取失败</option>';
    toast(e.message, true);
  } finally {
    S.autoTargetsLoading = false;
    updateAutoControls();
  }
}

function setAutoTargetType(targetType) {
  if (S.autoStatus?.enabled) return;
  S.autoTargetType = ["private", "group"].includes(targetType) ? targetType : "";
  S.autoTargetId = "";
  S.autoTargets = [];
  renderAutoTargetType();
  $("#auto-probe").classList.add("hidden");
  loadAutoTargets();
}

function updateAutoControls() {
  const enabled = Boolean(S.autoStatus?.enabled);
  const styleSelected = Boolean($("#auto-conversation")?.value);
  const targetSelected = Boolean(S.autoTargetType && S.autoTargetId);
  const st = S.snowlumaStatus;
  const snowlumaReady = Boolean(st?.configured && st?.online && st?.good && st?.connected);
  const apiKeyReady = Boolean(S.settings?._has_api_key);
  $("#auto-conversation").disabled = enabled || S.autoBusy;
  $("#auto-period").disabled = enabled || S.autoBusy;
  $("#auto-deep-thinking").disabled = enabled || S.autoBusy;
  $$("#auto-target-type button").forEach(button => button.disabled = enabled || S.autoBusy || S.autoTargetsLoading);
  $("#auto-target").disabled = enabled || S.autoBusy || S.autoTargetsLoading || !S.autoTargetType;
  $("#btn-auto-target-refresh").disabled = enabled || S.autoBusy || S.autoTargetsLoading || !S.autoTargetType;
  $("#auto-enable").disabled = S.autoBusy || (!enabled && (!styleSelected || !targetSelected || !snowlumaReady || !apiKeyReady));
  $("#btn-auto-probe").disabled = S.autoBusy || !targetSelected || !snowlumaReady;
  $("#auto-enable").setAttribute("aria-busy", String(S.autoBusy));
}

const AUTO_TRACE_ACTION_LABELS = {
  evaluating: "处理中", reply: "回复", ignore: "不回复", wait: "等待",
  scheduled: "计划发送", sent: "已发送", blocked: "已拦截",
  cancelled: "已取消", error: "失败",
};

function syncAutoTraceSummaries(summaries, latestTraceId) {
  S.autoTraceSummaries = Array.isArray(summaries) ? summaries : [];
  const select = $("#auto-trace-select");
  if (!S.autoTraceSummaries.length) {
    S.autoTraceRequest += 1;
    S.autoTraceId = null;
    S.autoTraceDetail = null;
    S.autoTraceTab = "overview";
    S.autoTraceLoadingId = null;
    select.disabled = true;
    select.innerHTML = '<option value="">暂无调用</option>';
    $("#auto-trace-summary").textContent = "还没有模型调用";
    $("#btn-copy-auto-trace").disabled = true;
    $("#auto-trace-panel").innerHTML = '<div class="empty compact">收到新消息并完成模型判断后，这里会出现调用详情。</div>';
    return;
  }
  const wanted = S.autoTraceSummaries.some(item => Number(item.id) === Number(S.autoTraceId))
    ? Number(S.autoTraceId) : Number(latestTraceId || S.autoTraceSummaries.at(-1).id);
  select.disabled = false;
  select.innerHTML = [...S.autoTraceSummaries].reverse().map(item => {
    const modelAction = AUTO_TRACE_ACTION_LABELS[item.model_action] || item.model_action || "未知决定";
    const outcome = AUTO_TRACE_ACTION_LABELS[item.outcome_action] || item.outcome_action || "处理中";
    const mode = item.deep_thinking ? "深度" : "常规";
    return `<option value="${esc(item.id)}">${esc(item.time || "")}  · ${mode} · ${esc(modelAction)} → ${esc(outcome)} · ${esc(item.incoming_preview || "")}</option>`;
  }).join("");
  select.value = String(wanted);
  const selectedSummary = S.autoTraceSummaries.find(item => Number(item.id) === wanted);
  const selectedOutcome = selectedSummary?.outcome_action || "evaluating";
  const needsRefresh = Number(S.autoTraceId) !== wanted
    || !S.autoTraceDetail
    || S.autoTraceDetail.outcome?.action !== selectedOutcome;
  S.autoTraceId = wanted;
  const latest = S.autoTraceSummaries.at(-1);
  $("#auto-trace-summary").textContent = `${S.autoTraceSummaries.length} 次 · 最近${latest.deep_thinking ? "深度" : "常规"}调用 · ${AUTO_TRACE_ACTION_LABELS[latest.outcome_action] || latest.outcome_action || "处理中"}`;
  if (needsRefresh && Number(S.autoTraceLoadingId) !== wanted) loadAutoTraceDetail(wanted);
}

async function loadAutoTraceDetail(traceId) {
  const id = Number(traceId);
  if (!Number.isFinite(id)) return;
  S.autoTraceId = id;
  S.autoTraceLoadingId = id;
  $("#auto-trace-select").value = String(id);
  $("#auto-trace-panel").innerHTML = '<div class="empty compact">正在载入完整模型调用…</div>';
  $("#btn-copy-auto-trace").disabled = true;
  const request = ++S.autoTraceRequest;
  try {
    const detail = await api(`/api/auto-reply/traces/${encodeURIComponent(id)}`);
    if (request !== S.autoTraceRequest || Number(S.autoTraceId) !== id) return;
    S.autoTraceDetail = detail;
    renderAutoTraceDetail();
  } catch (e) {
    if (request !== S.autoTraceRequest) return;
    S.autoTraceDetail = null;
    $("#auto-trace-panel").innerHTML = `<div class="empty compact">${esc(e.message)}</div>`;
  } finally {
    if (request === S.autoTraceRequest) S.autoTraceLoadingId = null;
  }
}

function autoTraceTabContent() {
  const detail = S.autoTraceDetail || {};
  const trace = detail.trace || {};
  const decision = detail.decision || {};
  const outcome = detail.outcome || {};
  const payload = trace.request?.payload || {};
  const usage = trace.usage || {};
  const thinking = trace.thinking || {};
  if (S.autoTraceTab === "overview") {
    const thinkingStatus = !thinking.requested ? "关闭"
      : thinking.applied ? (thinking.visible_reasoning ? "已开启并返回可见 reasoning" : "已开启，未返回可见 reasoning")
      : "已请求，但扩展参数未生效";
    const modelAction = AUTO_TRACE_ACTION_LABELS[decision.action] || decision.action || "未知";
    const finalAction = AUTO_TRACE_ACTION_LABELS[outcome.action] || outcome.action || "处理中";
    const overview = {
      id: detail.id, time: detail.time, model: payload.model || "",
      thinking: thinkingStatus, duration_ms: trace.duration_ms,
      model_action: decision.action || "", final_outcome: outcome,
      usage, attempts: trace.attempts || [], warnings: trace.warnings || [],
    };
    const stats = [
      ["调用时间", detail.time || "—"],
      ["模型", payload.model || "未记录"],
      ["深度思考", thinkingStatus],
      ["模型决定", modelAction],
      ["最终结果", finalAction],
      ["耗时", trace.duration_ms !== undefined && trace.duration_ms !== null ? `${trace.duration_ms} ms` : "—"],
      ["输入 token", usage.prompt_tokens ?? usage.input_tokens ?? "—"],
      ["输出 token", usage.completion_tokens ?? usage.output_tokens ?? "—"],
    ];
    const warnings = [...(trace.warnings || [])];
    if (outcome.reason) warnings.push(`最终结果：${outcome.reason}`);
    return {
      label: "自动回复调用概览", raw: prettyJson(overview),
      html: `<div class="trace-overview">${stats.map(([label, value]) => `
        <div class="trace-stat"><span class="label">${esc(label)}</span><span class="value">${esc(value)}</span></div>`).join("")}
        ${warnings.length ? `<div class="trace-warnings">${warnings.map(item => `<div>${esc(item)}</div>`).join("")}</div>` : ""}
      </div>`,
    };
  }
  if (S.autoTraceTab === "reasoning") {
    const providerReasoning = trace.reasoning;
    const reasoningText = providerReasoning === undefined || providerReasoning === null || providerReasoning === ""
      ? "" : (typeof providerReasoning === "string" ? providerReasoning : prettyJson(providerReasoning));
    const summary = decision.reasoning_summary || [];
    const raw = [
      "# API 显式返回的 reasoning", reasoningText || "（服务商未返回可见 reasoning 内容）", "",
      "# 可审计决策摘要", summary.length ? summary.map((item, index) => `${index + 1}. ${item}`).join("\n") : "（模型未返回决策摘要）",
    ].join("\n");
    return {
      label: "自动回复思考与摘要", raw,
      html: `<div class="trace-reasoning">
        <h4>API 显式返回的 reasoning</h4>
        ${reasoningText ? `<pre>${esc(reasoningText)}</pre>` : '<p class="muted">服务商未返回可见 reasoning 内容。内部隐藏思维链无法从客户端读取。</p>'}
        <h4>可审计决策摘要</h4>
        ${summary.length ? `<ul>${summary.map(item => `<li>${esc(item)}</li>`).join("")}</ul>` : '<p class="muted">模型未返回决策摘要。</p>'}
      </div>`,
    };
  }
  if (S.autoTraceTab === "request") {
    const raw = prettyJson(trace.request || {});
    return {label: "自动回复完整 API 输入", raw, html: `<pre class="trace-code">${esc(raw)}</pre>`};
  }
  if (S.autoTraceTab === "response") {
    const raw = prettyJson(trace.response ?? {response: null, attempts: trace.attempts || []});
    return {label: "自动回复 API 原始输出", raw, html: `<pre class="trace-code">${esc(raw)}</pre>`};
  }
  const parsed = {
    incoming: detail.incoming || [],
    raw_model_content: trace.content || "",
    model_decision: decision,
    final_outcome: outcome,
  };
  const raw = prettyJson(parsed);
  return {label: "自动回复决策与最终结果", raw, html: `<pre class="trace-code">${esc(raw)}</pre>`};
}

function renderAutoTraceDetail() {
  if (!S.autoTraceDetail) return;
  const content = autoTraceTabContent();
  $$("#auto-trace-tabs [role=tab]").forEach(button => {
    const active = button.dataset.autoTraceTab === S.autoTraceTab;
    button.setAttribute("aria-selected", active ? "true" : "false");
    button.setAttribute("tabindex", active ? "0" : "-1");
  });
  const panel = $("#auto-trace-panel");
  panel.setAttribute("aria-label", content.label);
  panel.innerHTML = content.html;
  $("#btn-copy-auto-trace").disabled = false;
}

function selectAutoTraceTab(key) {
  S.autoTraceTab = key;
  renderAutoTraceDetail();
}

async function copyAutoTraceTab() {
  if (!S.autoTraceDetail) return;
  const content = autoTraceTabContent();
  try {
    await navigator.clipboard.writeText(content.raw || "");
    toast(`已复制：${content.label}`);
  } catch (e) { toast("复制失败，请手动选择内容", true); }
}

function renderAutoReply(st) {
  if (st.enabled && st.conversation?.id && S.autoConversations.length) {
    S.autoStyleConversationId = String(st.conversation.id);
    $("#auto-conversation").value = S.autoStyleConversationId;
    renderAutoConversationType();
  }
  if (st.enabled && st.conversation?.target_type) {
    S.autoTargetType = st.conversation.target_type;
    S.autoTargetId = String(st.conversation.target_id || S.autoTargetId || "");
    renderAutoTargetType();
    if ($("#auto-target") && S.autoTargetId) $("#auto-target").value = S.autoTargetId;
    $("#auto-deep-thinking").checked = Boolean(st.conversation.deep_thinking);
  }
  const stateLabels = {
    idle: "已关闭", monitoring: "监控中", deciding: "判断中", waiting: "等待发送",
    reconnecting: "等待重连", error: "已停止",
  };
  const badge = $("#auto-state");
  badge.textContent = stateLabels[st.phase] || st.phase || "已关闭";
  badge.className = `badge ${st.phase === "error" ? "err" : (st.enabled ? "ok" : "")}`;
  $("#auto-enable").checked = Boolean(st.enabled);

  const parts = [];
  if (st.error) parts.push(st.error);
  if (st.enabled && st.conversation) {
    parts.push(`参考风格：${st.conversation.title}`);
    parts.push(`参考时期：${st.conversation.period || "current"}`);
    const target = selectedAutoTarget();
    parts.push(`实际目标：${st.conversation.target_type === "group" ? "群聊" : "私聊"}${target ? ` · ${target.name}` : ""}`);
    parts.push(`深度思考：${st.conversation.deep_thinking ? "开启" : "关闭"}`);
    parts.push(`已识别新消息 ${st.observed_count || 0} 条`);
  }
  if (st.scheduled) parts.push(`将在 ${st.scheduled.due_in_seconds} 秒后发送 ${st.scheduled.char_count} 字`);
  if (st.last_decision) {
    const actionLabels = { sent: "已发送", scheduled: "计划回复", ignore: "不回复", wait: "等待后续", blocked: "已拦截" };
    parts.push(`最近决定：${actionLabels[st.last_decision.action] || st.last_decision.action} · ${st.last_decision.reason || "—"}`);
    if (st.last_decision.text_preview) parts.push(`回复：${st.last_decision.text_preview}`);
  }
  if (!parts.length) {
    if (!S.settings?._has_api_key) parts.push("请先在设置页配置 API Key");
    parts.push("连接 SnowLuma，并分别选择实际目标和参考风格后可启用");
  }
  const summary = $("#auto-summary");
  summary.textContent = parts.join(" ｜ ");
  summary.classList.toggle("error", Boolean(st.error));
  $("#auto-logs").innerHTML = (st.logs || []).slice(-6).reverse().map(log =>
    `<div class="auto-log"><span>${esc(log.time)}</span><span>${esc(log.kind)}</span><span>${esc(log.message)}</span></div>`
  ).join("");
  syncAutoTraceSummaries(st.trace_summaries || [], st.latest_trace_id);
  updateAutoControls();
}

async function toggleAutoReply() {
  const checkbox = $("#auto-enable");
  const shouldEnable = checkbox.checked;
  const conversation = selectedAutoConversation();
  if (shouldEnable && !conversation) {
    checkbox.checked = false;
    toast("请先选择参考风格会话", true);
    return;
  }
  if (shouldEnable && !S.autoTargetType) {
    checkbox.checked = false;
    toast("请手动选择实际目标是私聊还是群聊", true);
    return;
  }
  if (shouldEnable && !S.autoTargetId) {
    checkbox.checked = false;
    toast("请选择 SnowLuma 实际回复目标", true);
    return;
  }
  S.autoBusy = true;
  updateAutoControls();
  try {
    const result = await api(shouldEnable ? "/api/auto-reply/start" : "/api/auto-reply/stop", {
      method: "POST",
      body: shouldEnable ? {
        conversation_id: conversation.id,
        target_type: S.autoTargetType,
        target_id: S.autoTargetId,
        period: $("#auto-period").value || "current",
        deep_thinking: $("#auto-deep-thinking").checked,
      } : {},
    });
    toast(result.message, !result.ok);
    if (shouldEnable) startSnowLumaPolling();
  } catch (e) {
    checkbox.checked = !shouldEnable;
    toast(e.message, true);
  } finally {
    S.autoBusy = false;
    await loadSnowLumaStatus();
  }
}

async function probeAutoMessages() {
  if (!S.autoTargetType || !S.autoTargetId) return;
  const button = $("#btn-auto-probe");
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  try {
    const snap = await api(`/api/snowluma/snapshot?type=${encodeURIComponent(S.autoTargetType)}&target_id=${encodeURIComponent(S.autoTargetId)}`);
    const messages = snap.messages || [];
    const incoming = messages.filter(m => !m.is_self).length;
    const own = messages.length - incoming;
    $("#auto-probe").innerHTML = `<strong>SnowLuma 最近消息</strong> · ${snap.conversation_type === "group" ? "群聊" : "私聊"} · ` +
      `${messages.length} 条（对方 ${incoming} / 自己 ${own}）` +
      messages.slice(-8).map(m => `<div class="auto-probe-message"><span class="muted">${m.is_self ? "我" : esc(m.sender || "对方")}</span>：${esc(m.content)}</div>`).join("");
    $("#auto-probe").classList.remove("hidden");
  } catch (e) {
    $("#auto-probe").innerHTML = `<span style="color:var(--err)">${esc(e.message)}</span>`;
    $("#auto-probe").classList.remove("hidden");
  } finally {
    button.setAttribute("aria-busy", "false");
    updateAutoControls();
  }
}
function startSnowLumaPolling() {
  if (snowlumaTimer) return;
  snowlumaTimer = setInterval(() => loadSnowLumaStatus().catch(() => {}), 2500);
}

async function sendToQQ(text) {
  if (!S.autoTargetType || !S.autoTargetId) {
    toast("请先在 QQ 接口页选择实际发送目标", true);
    return;
  }
  try {
    const r = await api("/api/snowluma/send", {
      method: "POST",
      body: { target_type: S.autoTargetType, target_id: S.autoTargetId, text },
    });
    toast(r.message, !r.ok);
    loadSnowLumaStatus();
  } catch (e) { toast(e.message, true); }
}

// ============================ Modal ============================
function openModal(title, html, showOk=true) {
  $("#modal-title").textContent = title;
  $("#modal-body").innerHTML = html + (showOk ? `<div class="toolbar"><button id="modal-ok" class="primary">保存</button></div>` : "");
  $("#modal").classList.remove("hidden");
}
function closeModal() { $("#modal").classList.add("hidden"); }

// ============================ Markdown 渲染（轻量） ============================
function renderMd(src) {
  let lines = String(src || "").split("\n");
  let out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (/^\s*$/.test(line)) { i++; continue; }
    if (/^```/.test(line)) {
      const code = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) { code.push(esc(lines[i])); i++; }
      i++;
      out.push(`<pre>${code.join("\n")}</pre>`);
      continue;
    }
    if (line.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        const cells = lines[i].split("|").slice(1, -1).map(c => c.trim());
        if (!cells.every(c => /^:?-{2,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      if (rows.length) {
        out.push(`<table>${rows.map((r, idx) => `<tr>${r.map(c => `<${idx===0?"th":"td"}>${mdInline(c)}</${idx===0?"th":"td"}>`).join("")}</tr>`).join("")}</table>`);
      }
      continue;
    }
    if (/^#{1,4}\s/.test(line)) {
      const level = line.match(/^#+/)[0].length;
      out.push(`<h${level}>${mdInline(line.replace(/^#+\s*/, ""))}</h${level}>`);
      i++;
      continue;
    }
    if (/^[-*]\s/.test(line)) {
      const items = [];
      while (i < lines.length && /^[-*]\s/.test(lines[i])) { items.push(mdInline(lines[i].replace(/^[-*]\s/, ""))); i++; }
      out.push(`<ul>${items.map(x => `<li>${x}</li>`).join("")}</ul>`);
      continue;
    }
    if (/^\d+\.\s/.test(line)) {
      const items = [];
      while (i < lines.length && /^\d+\.\s/.test(lines[i])) { items.push(mdInline(lines[i].replace(/^\d+\.\s/, ""))); i++; }
      out.push(`<ol>${items.map(x => `<li>${x}</li>`).join("")}</ol>`);
      continue;
    }
    if (/^---+\s*$/.test(line)) { i++; continue; }
    out.push(`<p>${mdInline(line)}</p>`);
    i++;
  }
  return out.join("\n");
}
function mdInline(s) {
  let t = esc(s);
  t = t.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  t = t.replace(/`(.+?)`/g, "<code>$1</code>");
  t = t.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>');
  return t;
}

// ============================ 初始化 ============================
function init() {
  $$("#tabs button").forEach(b => b.onclick = () => switchTab(b.dataset.tab));
  $("#conv-search").addEventListener("input", debounce(e => { S.convQ = e.target.value; loadConversations(); }, 300));
  $$("#chat-sidebar .seg button").forEach(b => b.onclick = () => {
    $$("#chat-sidebar .seg button").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    S.convType = b.dataset.type;
    loadConversations();
  });
  $("#btn-generate").onclick = generateReply;
  $("#btn-clear-sim").onclick = clearSim;
  const traceTabs = $$("#llm-trace-tabs [role=tab]");
  traceTabs.forEach((button, index) => {
    button.onclick = () => selectLlmTraceTab(button.dataset.traceTab);
    button.onkeydown = event => {
      let next = null;
      if (["ArrowRight", "ArrowDown"].includes(event.key)) next = (index + 1) % traceTabs.length;
      if (["ArrowLeft", "ArrowUp"].includes(event.key)) next = (index - 1 + traceTabs.length) % traceTabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = traceTabs.length - 1;
      if (next !== null) {
        event.preventDefault();
        selectLlmTraceTab(traceTabs[next].dataset.traceTab);
        traceTabs[next].focus();
      }
    };
  });
  $("#btn-copy-llm-trace").onclick = copyLlmTraceTab;
  $("#btn-qq-refresh").onclick = loadSnowLumaStatus;
  $("#auto-conversation").onchange = () => {
    S.autoStyleConversationId = String($("#auto-conversation").value || "");
    renderAutoConversationType();
    $("#auto-probe").classList.add("hidden");
    updateAutoControls();
  };
  $$("#auto-target-type button").forEach(button => {
    button.onclick = () => setAutoTargetType(button.dataset.type);
  });
  $("#auto-target").onchange = event => {
    S.autoTargetId = String(event.target.value || "");
    $("#auto-probe").classList.add("hidden");
    updateAutoControls();
  };
  $("#btn-auto-target-refresh").onclick = () => loadAutoTargets(S.autoTargetId);
  $("#auto-enable").onchange = toggleAutoReply;
  $("#btn-auto-probe").onclick = probeAutoMessages;
  $("#auto-trace-select").onchange = event => loadAutoTraceDetail(Number(event.target.value));
  const autoTraceTabs = $$("#auto-trace-tabs [role=tab]");
  autoTraceTabs.forEach((button, index) => {
    button.onclick = () => selectAutoTraceTab(button.dataset.autoTraceTab);
    button.onkeydown = event => {
      let next = null;
      if (["ArrowRight", "ArrowDown"].includes(event.key)) next = (index + 1) % autoTraceTabs.length;
      if (["ArrowLeft", "ArrowUp"].includes(event.key)) next = (index - 1 + autoTraceTabs.length) % autoTraceTabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = autoTraceTabs.length - 1;
      if (next !== null) {
        event.preventDefault();
        selectAutoTraceTab(autoTraceTabs[next].dataset.autoTraceTab);
        autoTraceTabs[next].focus();
      }
    };
  });
  $("#btn-copy-auto-trace").onclick = copyAutoTraceTab;
  $("#btn-scan").onclick = scanData;
  $("#btn-import").onclick = startImport;
  $("#btn-cancel").onclick = cancelImport;
  $("#mem-type").onchange = e => { S.memQ.type = e.target.value; loadMemories(); };
  $("#mem-status").onchange = e => { S.memQ.status = e.target.value; loadMemories(); };
  $("#btn-mem-search").onclick = () => { S.memQ.q = $("#mem-search").value.trim(); loadMemories(); };
  $("#mem-search").addEventListener("keydown", e => { if (e.key === "Enter") { S.memQ.q = e.target.value.trim(); loadMemories(); } });
  $("#btn-extract").onclick = extractMemories;
  $("#btn-distill").onclick = distillMemories;
  $("#btn-embed").onclick = buildEmbeddings;
  $("#btn-embed-cancel").onclick = cancelEmbeddings;
  $("#people-search").addEventListener("input", debounce(e => { S.peopleQ = e.target.value; loadPeople(); }, 300));
  $("#btn-persona-rebuild").onclick = () => rebuildPersona(false);
  $("#btn-persona-llm").onclick = () => rebuildPersona(true);
  $("#btn-distill-persona").onclick = distillPersona;
  $("#btn-distill-conversation-persona").onclick = startConversationPersonaDistill;
  $("#btn-cancel-conversation-persona").onclick = cancelConversationPersonaDistill;
  $("#conversation-persona-scope").onchange = loadConversationPersonas;
  $("#btn-persona-rendered").onclick = () => {
    S.conversationPersonaView = "rendered";
    renderConversationPersonaDetail();
  };
  $("#btn-persona-source").onclick = () => {
    S.conversationPersonaView = "source";
    renderConversationPersonaDetail();
  };
  $("#btn-persona-copy").onclick = copyConversationPersonaContent;
  ["#conversation-persona-concurrency", "#set-persona-concurrency"].forEach(selector => {
    $(selector).addEventListener("blur", event => {
      event.target.value = String(Math.max(1, Math.min(1000, Number(event.target.value) || 4)));
    });
  });
  $("#btn-save-corrections").onclick = saveCorrections;
  $("#btn-save-settings").onclick = saveSettings;
  $("#btn-test").onclick = testSettings;
  $("#btn-test-emb").onclick = testEmbedding;
  $("#modal-close").onclick = closeModal;
  $("#modal").addEventListener("click", e => { if (e.target.id === "modal") closeModal(); });
  setInterval(refreshTop, 10000);
  refreshTop();
  refreshPeriods();
  loadConversations();
}
document.addEventListener("DOMContentLoaded", init);
