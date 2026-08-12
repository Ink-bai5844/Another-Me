"use strict";

const iconPaths = {
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  archive: '<path d="M21 8v13H3V8"/><path d="M1 3h22v5H1z"/><path d="M10 12h4"/>',
  bot: '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2M20 14h2M9 13v2M15 13v2"/>',
  brain: '<path d="M9.5 4A2.5 2.5 0 0 0 7 6.5v.2A3 3 0 0 0 5 12a3 3 0 0 0 2 5.3v.2A2.5 2.5 0 0 0 11.5 20V4.5A2.5 2.5 0 0 0 9.5 2Z"/><path d="M14.5 4A2.5 2.5 0 0 1 17 6.5v.2a3 3 0 0 1 2 5.3 3 3 0 0 1-2 5.3v.2a2.5 2.5 0 0 1-4.5 2.5V4.5A2.5 2.5 0 0 1 14.5 2Z"/>',
  check: '<path d="m20 6-11 11-5-5"/>',
  chevronRight: '<path d="m9 18 6-6-6-6"/>',
  code: '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.7 4 3 9 3s9-1.3 9-3V5M3 12c0 1.7 4 3 9 3s9-1.3 9-3"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  fileText: '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
  filter: '<path d="M4 5h16M7 12h10M10 19h4"/>',
  group: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
  import: '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 21h14"/>',
  layers: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/><path d="m22 12.5-9.17 4.17a2 2 0 0 1-1.66 0L2 12.5M22 17.5l-9.17 4.17a2 2 0 0 1-1.66 0L2 17.5"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  message: '<path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z"/>',
  more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  pause: '<path d="M8 5v14M16 5v14"/>',
  play: '<path d="m5 3 14 9-14 9z"/>',
  refresh: '<path d="M20 6v6h-6M4 18v-6h6"/><path d="M18.5 9a7 7 0 0 0-12-2L4 12M5.5 15a7 7 0 0 0 12 2L20 12"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  settings: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.38a2 2 0 0 0-.73-2.73l-.15-.09a2 2 0 0 1-1-1.74v-.51a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2Z"/><circle cx="12" cy="12" r="3"/>',
  shield: '<path d="M20 13c0 5-3.5 7.5-8 9-4.5-1.5-8-4-8-9V5l8-3 8 3z"/><path d="m9 12 2 2 4-4"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  sparkles: '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/>',
  terminal: '<path d="m4 17 6-6-6-6M12 19h8"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v5M14 11v5"/>',
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>'
};

function icon(name, extra = "") {
  return `<svg class="icon ${extra}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${iconPaths[name] || iconPaths.fileText}</svg>`;
}

const navItems = [
  ["auto", "bot", "自动回复"],
  ["chat", "message", "对话调试"],
  ["persona", "brain", "人格蒸馏"],
  ["memory", "database", "记忆检索"],
  ["trace", "terminal", "模型轨迹"],
  ["import", "import", "数据导入"],
  ["people", "users", "人物档案"],
  ["settings", "settings", "系统设置"]
];

const persisted = (() => {
  try { return JSON.parse(localStorage.getItem("another-me-ui") || "{}"); }
  catch (_) { return {}; }
})();

const S = {
  variant: ["A", "B", "C"].includes(new URLSearchParams(location.search).get("variant")) ? new URLSearchParams(location.search).get("variant") : (persisted.variant || "A"),
  section: persisted.section || "auto",
  loading: true,
  busy: "",
  sidebarOpen: false,
  targetType: persisted.targetType || "group",
  targetId: persisted.targetId || "",
  styleConversationId: Number(persisted.styleConversationId || 0),
  period: persisted.period || "current",
  deepThinking: persisted.deepThinking !== false,
  settings: {},
  stats: {db:{}},
  conversations: [],
  currentConversation: null,
  chatQuery: "",
  chatType: "",
  candidates: [],
  candidateTrace: null,
  snowluma: {configured:false, connected:false, online:false, good:false, logs:[]},
  targets: [],
  snapshot: {messages:[]},
  autoStatus: {enabled:false, phase:"idle", logs:[], trace_summaries:[]},
  traceDetail: null,
  traceTab: "overview",
  inspectorTab: "persona",
  personaFiles: {files:[], profile:null, corrections:[]},
  personaRows: [],
  personaDetail: null,
  personaStatus: {phase:"idle",current:0,total:0},
  globalDistillStatus: {phase:"idle",current:0,total:0},
  memories: [],
  memoryQuery: "",
  memoryType: "",
  memoryStatus: "",
  hierarchical: null,
  people: [],
  personDetail: null,
  importStatus: {phase:"idle",current:0,total:0},
  archives: [],
  embedStatus: {phase:"idle",current:0,total:0},
  embedStats: {},
  modal: null,
  errors: {},
  loaded: new Set(),
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

function fmtNumber(value) { return Number(value || 0).toLocaleString("zh-CN"); }
function fmtTime(value) {
  if (!value) return "—";
  const date = new Date(Number(value) < 1e12 ? Number(value) * 1000 : Number(value));
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("zh-CN", {month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"});
}
function percent(current, total) { return total ? Math.min(100, Math.round(100 * Number(current || 0) / Number(total))) : 0; }
function selectedTarget() { return S.targets.find(item => String(item.id) === String(S.targetId)) || null; }
function selectedStyle() { return S.conversations.find(item => Number(item.id) === Number(S.styleConversationId)) || null; }

function persist() {
  localStorage.setItem("another-me-ui", JSON.stringify({
    variant:S.variant, section:S.section, targetType:S.targetType, targetId:S.targetId,
    styleConversationId:S.styleConversationId, period:S.period, deepThinking:S.deepThinking
  }));
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    method: options.method || "GET",
    headers: options.body ? {"Content-Type":"application/json"} : undefined,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  let data = {};
  try { data = await response.json(); } catch (_) {}
  if (!response.ok) {
    const error = new Error(data.error || data.message || `HTTP ${response.status}`);
    error.code = data.code;
    error.data = data;
    throw error;
  }
  return data;
}

async function withBusy(key, task, success) {
  if (S.busy) return;
  S.busy = key;
  render();
  try {
    const result = await task();
    if (success) toast(typeof success === "function" ? success(result) : success);
    return result;
  } catch (error) {
    toast(error.message, true);
    throw error;
  } finally {
    S.busy = "";
    render();
  }
}

function toast(message, isError = false) {
  const root = document.getElementById("toast-root");
  const item = document.createElement("div");
  item.className = `toast ${isError ? "toast-error" : ""}`;
  item.innerHTML = `${icon(isError ? "x" : "check")}<div><strong>${isError ? "操作失败" : "已完成"}</strong><span>${esc(message)}</span></div>`;
  root.appendChild(item);
  setTimeout(() => item.remove(), 3800);
}

function nav(active = S.section) {
  const counts = {trace:(S.autoStatus.trace_summaries || []).length, memory:S.stats.db?.memories, people:S.stats.db?.people};
  return `<ul class="nav-list">${navItems.map(([id,ic,label]) => `<li><button class="nav-button ${active === id ? "active" : ""}" data-action="nav" data-section="${id}" aria-current="${active === id ? "page" : "false"}">${icon(ic)}<span>${label}</span>${counts[id] ? `<span class="nav-count">${fmtNumber(counts[id])}</span>` : ""}</button></li>`).join("")}</ul>`;
}

function header(kind = "a") {
  const connected = S.snowluma.connected && S.snowluma.online && S.snowluma.good;
  const middle = kind === "b" ? `<div class="dock-b">${navItems.slice(0,5).map(([id,ic,label]) => `<button class="nav-button ${S.section === id ? "active" : ""}" data-action="nav" data-section="${id}">${icon(ic)}<span>${label}</span></button>`).join("")}</div>` : `<div class="topbar-center"><div class="crumb"><strong>工作台</strong>&nbsp; / &nbsp;${navItems.find(item => item[0] === S.section)?.[2] || "自动回复"}</div></div>`;
  return `<header class="topbar"><button class="icon-button mobile-only" data-action="mobile-menu" aria-label="打开导航">${icon("menu")}</button><div class="brand"><div class="brand-mark">${icon("sparkles","icon-sm")}</div><span class="brand-name">Another Me</span><span class="prototype-tag">Live</span></div>${middle}<div class="topbar-actions"><div class="connection"><span class="status-dot ${connected ? "" : "amber"}"></span><span>${connected ? "SnowLuma 已连接" : (S.snowluma.error || "SnowLuma 未就绪")}</span></div><button class="icon-button desktop-only" data-action="refresh" data-tooltip="刷新数据" aria-label="刷新数据">${icon("refresh")}</button><button class="icon-button" data-action="nav" data-section="settings" data-tooltip="系统设置" aria-label="系统设置">${icon("settings")}</button></div></header>`;
}

function sidebar() {
  return `<aside class="sidebar ${S.sidebarOpen ? "open" : ""}" aria-label="主要导航">${nav()}<div class="sidebar-footer"><div class="model-brief">${icon("brain","icon-sm")}<div><span>当前模型</span><strong>${esc(S.settings.chat_model || "未配置")}</strong></div><span class="status-dot ${S.settings._has_api_key ? "" : "amber"}"></span></div></div></aside>`;
}

function switcher() {
  const labels = {A:"指挥台",B:"对话优先",C:"控制室"};
  return `<nav class="prototype-switcher" aria-label="布局切换"><span class="switcher-label">LAYOUT</span>${["A","B","C"].map(value => `<button class="variant-button ${S.variant === value ? "active" : ""}" data-action="variant" data-variant="${value}" aria-pressed="${S.variant === value}"><span class="variant-key">${value}</span>${labels[value]}</button>`).join("")}</nav>`;
}

function fieldSelect(label, name, options, value, hint = "") {
  return `<label class="field"><span class="field-label">${label}${hint ? `<span class="field-hint">${hint}</span>` : ""}</span><select class="select" data-change="${name}">${options.map(item => `<option value="${esc(item.value)}" ${String(item.value) === String(value) ? "selected" : ""}>${esc(item.label)}</option>`).join("")}</select></label>`;
}

function targetControls(compact = false) {
  const targetOptions = [{value:"",label:S.targets.length ? "请选择目标" : "暂无可用目标"}, ...S.targets.map(item => ({value:item.id,label:`${item.name} · ${item.id}`}))];
  const styleOptions = [{value:"",label:"请选择参考风格会话"}, ...S.conversations.map(item => ({value:item.id,label:`${item.type === "group" ? "群" : "私"} · ${item.title} · ${fmtNumber(item.message_count)} 条`}))];
  return `<div class="field"><span class="field-label">目标类型<span class="field-hint">手动指定</span></span><div class="segmented" role="group" aria-label="目标类型"><button class="segment ${S.targetType === "private" ? "active" : ""}" data-action="target-type" data-value="private">私聊</button><button class="segment ${S.targetType === "group" ? "active" : ""}" data-action="target-type" data-value="group">群聊</button></div></div>${fieldSelect("实际 QQ 目标","target",targetOptions,S.targetId,"SnowLuma")}${fieldSelect("参考风格会话","style",styleOptions,S.styleConversationId,"独立于目标")}${compact ? "" : fieldSelect("人格时期","period",periodOptions(),S.period)}${selectedTarget() ? `<div class="target-summary"><div class="target-summary-head"><div class="target-name"><span class="avatar">${esc((selectedTarget().name || "Q").slice(0,1))}</span><span>${esc(selectedTarget().name)}</span></div><span class="badge ${S.targetType === "group" ? "amber" : "green"}">${S.targetType === "group" ? "群聊" : "私聊"}</span></div><div class="target-meta"><span>${esc(selectedTarget().id)}</span>${selectedTarget().member_count ? `<span>${fmtNumber(selectedTarget().member_count)} 名成员</span>` : ""}</div></div>` : ""}`;
}

function periodOptions() {
  const values = new Set(["current"]);
  (S.personaFiles.profile?.period_personas || []).forEach(item => item?.period && values.add(String(item.period)));
  S.personaRows.forEach(item => item.period && values.add(String(item.period)));
  return [...values].map(value => ({value,label:value === "current" ? "current · 现在" : value}));
}

function deepToggle() {
  return `<div class="toggle-row"><div class="toggle-copy"><strong>深度思考</strong><span>记录服务商返回的 reasoning 与决策摘要</span></div><label class="switch" aria-label="深度思考"><input type="checkbox" data-change="deep" ${S.deepThinking ? "checked" : ""}><span class="switch-track"></span></label></div>`;
}

function statusStrip() {
  const st = S.autoStatus;
  const style = selectedStyle();
  const target = selectedTarget();
  const sendWindow = st.ten_minute_send_limit || {sent:0,limit:Number(S.settings.max_auto_sends_per_10_minutes || 8)};
  const phaseLabels = {idle:"已停止",monitoring:"监听中",deciding:"模型判断中",delaying:"等待发送",sending:"发送中",reconnecting:"等待重连",error:"错误"};
  return `<section class="automation-strip ${st.enabled ? "" : "off"}"><div class="automation-state"><span class="pulse-ring"></span><div><strong>${st.enabled ? "自动回复运行中" : "自动回复已停止"}</strong><small>${esc(phaseLabels[st.phase] || st.phase || "未启动")}${st.error ? ` · ${esc(st.error)}` : ""}</small></div></div><div class="automation-route"><span class="route-chip">${esc(target?.name || "未选择 QQ 目标")}</span><span class="arrow">${icon("chevronRight","icon-sm")}</span><span class="route-chip">参考 ${esc(style?.title || "未选择")}</span></div><div class="automation-meta"><div class="mini-stat"><span>上下文</span><strong>${Number(S.settings.chat_context_messages || 30)} 条</strong></div><div class="mini-stat"><span>连续上限</span><strong>${Number(st.max_consecutive_sends || S.settings.max_consecutive_auto_sends || 4)} 次</strong></div><div class="mini-stat"><span>10 分钟发送</span><strong>${Number(sendWindow.sent || 0)}/${Number(sendWindow.limit || 8)}</strong></div><div class="mini-stat"><span>本轮延迟</span><strong>${st.scheduled ? `${st.scheduled.due_in_seconds}s` : "—"}</strong></div></div><button class="btn ${st.enabled ? "btn-danger" : "btn-primary"}" data-action="toggle-auto" ${S.busy ? "disabled" : ""}>${icon(st.enabled ? "pause" : "play")}${S.busy === "auto" ? "处理中" : st.enabled ? "停止" : "开启"}</button></section>`;
}

function messageList() {
  const max = Number(S.settings.chat_context_messages || 30);
  const messages = (S.snapshot.messages || []).slice(-max);
  if (!S.targetId) return `<div class="empty-state">${icon("message","icon-lg")}<strong>请选择实际 QQ 目标</strong><span>选择后读取 SnowLuma 最近消息</span></div>`;
  if (S.errors.snapshot) return `<div class="empty-state error-state">${icon("x","icon-lg")}<strong>无法读取消息</strong><span>${esc(S.errors.snapshot)}</span><button class="btn btn-compact" data-action="load-snapshot">重试</button></div>`;
  if (!messages.length) return `<div class="empty-state">${icon("message","icon-lg")}<strong>暂无消息</strong><span>SnowLuma 缓冲区暂时为空</span></div>`;
  return messages.map(item => `<div class="message-group ${item.is_self ? "self" : ""}"><div class="message-meta ${item.is_self ? "self" : ""}"><span>${esc(item.is_self ? "我" : (item.sender || item.sender_id || "对方"))}</span><time>${fmtTime(item.time)}</time>${item.is_self ? '<span class="badge green">自己发送</span>' : ""}${item.mentions_self ? '<span class="badge amber">@ 我</span>' : ""}</div><div class="message-bubble">${esc(item.content)}</div></div>`).join("");
}

function conversationPanel() {
  const target = selectedTarget();
  return `<section class="panel conversation-panel"><div class="panel-header"><div><h2>${esc(target?.name || "SnowLuma 消息")}</h2><div class="panel-subtitle">真实上下文 · 最近 ${Number(S.settings.chat_context_messages || 30)} 条 · 自己与 @ 标记来自账号 ID</div></div><div class="conversation-toolbar"><span class="badge ${S.snowluma.connected ? "green" : "amber"}">${S.snowluma.connected ? "实时" : "离线"}</span><button class="icon-button" data-action="load-snapshot" data-tooltip="刷新消息" aria-label="刷新消息">${icon("refresh")}</button></div></div><div class="message-list" id="message-list">${messageList()}</div><div class="composer"><div class="composer-row"><textarea class="textarea" id="reply-draft" aria-label="发送内容" placeholder="输入要发送到所选 QQ 目标的消息…"></textarea><div class="composer-actions"><button class="icon-button btn-primary" data-action="send-qq" data-tooltip="通过 SnowLuma 发送" aria-label="发送" ${!S.targetId || S.busy ? "disabled" : ""}>${icon("send")}</button></div></div><div class="context-note"><span>发送目标：${esc(target?.name || "未选择")}</span><span>${S.targetType === "group" ? "群聊" : "私聊"}</span></div></div></section>`;
}

function activePersonaRow() {
  return S.personaRows.find(item => Number(item.conversation_id) === Number(S.styleConversationId) && String(item.period) === String(S.period)) || S.personaRows.find(item => Number(item.conversation_id) === Number(S.styleConversationId)) || null;
}

function personaInspector() {
  const row = activePersonaRow();
  const detail = S.personaDetail && Number(S.personaDetail.id) === Number(row?.id) ? S.personaDetail : null;
  const activeState = detail?.states?.[0];
  return `<div class="hierarchy"><button class="hierarchy-node" data-action="persona-global"><strong>总人格 · ${S.personaFiles.files?.length || 0} 个文件</strong><span>${S.personaFiles.profile ? "结构化档案已载入" : "尚未生成 profile.json"}</span></button><div class="tree-line"></div><button class="hierarchy-node"><strong>时期 · ${esc(S.period)}</strong><span>${detail?.period_persona?.title ? esc(detail.period_persona.title) : "等待匹配时期人格"}</span></button><div class="tree-line"></div><button class="hierarchy-node ${row ? "active" : ""}" data-action="persona-row" data-id="${row?.id || ""}"><strong>子人格 · ${esc(selectedStyle()?.title || "未选择参考会话")}</strong><span>${row ? `${row.segment_count || 0} 个状态 · 覆盖 ${row.covered_message_count || 0}/${row.source_message_count || 0}` : "该会话尚无蒸馏结果"}</span></button>${activeState ? `<div class="tree-line"></div><button class="hierarchy-node active" data-action="persona-state" data-index="0"><strong>状态 · ${esc(activeState.label)}</strong><span>片段 ${Number(activeState.segment_index || 0)+1} · ${activeState.source_message_count || 0} 条消息</span></button>` : ""}</div><div class="retrieval-split"><span class="section-label">分层检索配置</span><div class="weight-row"><span>状态人格范围 · ${Number(S.settings.hierarchical_state_results || 5)} 条</span><strong>70%</strong><div class="weight-bar"><div class="weight-fill" style="width:70%"></div></div></div><div class="weight-row"><span>聊天时期范围 · ${Number(S.settings.hierarchical_period_results || 5)} 条</span><strong>30%</strong><div class="weight-bar"><div class="weight-fill secondary" style="width:30%"></div></div></div></div>`;
}

function traceTimeline() {
  const summaries = [...(S.autoStatus.trace_summaries || [])].reverse();
  if (!summaries.length) return `<div class="empty-state compact"><strong>暂无自动回复调用</strong><span>开启自动回复并收到新消息后会记录轨迹</span></div>`;
  return summaries.slice(0,6).map(item => `<button class="trace-item trace-button" data-action="trace-detail" data-id="${item.id}"><span class="trace-icon">${icon(item.outcome_action === "sent" ? "send" : "brain","icon-sm")}</span><span class="trace-copy"><strong>${esc(item.outcome_action || item.model_action || "判断")}</strong><span>${esc(item.incoming_preview || item.outcome_reason || "")}</span></span><time class="trace-time">${esc(item.time || "")}</time></button>`).join("");
}

function inspectorPanel() {
  const decision = S.autoStatus.last_decision;
  const output = `<pre class="code-block">${esc(JSON.stringify(decision || {message:"尚无模型决策"}, null, 2))}</pre>`;
  return `<section class="panel"><div class="panel-header"><div><h2>本轮依据</h2><div class="panel-subtitle">状态、检索与模型决策</div></div><button class="icon-button" data-action="latest-trace" data-tooltip="完整详情" aria-label="完整详情">${icon("code")}</button></div><div class="tab-list"><button class="tab ${S.inspectorTab === "persona" ? "active" : ""}" data-action="inspector-tab" data-value="persona">人格路由</button><button class="tab ${S.inspectorTab === "trace" ? "active" : ""}" data-action="inspector-tab" data-value="trace">处理轨迹</button><button class="tab ${S.inspectorTab === "output" ? "active" : ""}" data-action="inspector-tab" data-value="output">结构输出</button></div><div class="inspector-content">${S.inspectorTab === "persona" ? personaInspector() : S.inspectorTab === "trace" ? traceTimeline() : output}</div></section>`;
}

function controlsPanel() {
  return `<section class="panel"><div class="panel-header"><div><h2>会话路由</h2><div class="panel-subtitle">目标和参考风格互不绑定</div></div>${icon("sliders")}</div><div class="panel-body">${targetControls()}<div class="section-divider"></div>${deepToggle()}</div></section>`;
}

function autoPageA() {
  return `<main id="main-content" class="main-with-sidebar"><div class="page"><div class="page-heading"><div><div class="eyebrow">Automation workspace</div><h1>自动回复指挥台</h1><p>账号 ${esc(S.snowluma.self_id || "未识别")} · 已观察 ${Number(S.autoStatus.observed_count || 0)} 条新消息</p></div><button class="btn btn-ghost" data-action="refresh">${icon("refresh")}刷新状态</button></div>${statusStrip()}<div class="dashboard-grid-a">${controlsPanel()}${conversationPanel()}${inspectorPanel()}</div></div></main>`;
}

function autoPageB() {
  return `<main id="main-content" class="layout-b"><section class="stage-b"><div class="page-heading"><div><div class="eyebrow">Conversation first</div><h1>${esc(selectedTarget()?.name || "未选择 QQ 目标")}</h1><p>${S.targetType === "group" ? "群聊" : "私聊"} · ${S.snapshot.messages?.length || 0} 条已加载 · ${S.snowluma.connected ? "实时" : "离线"}</p></div><button class="btn ${S.autoStatus.enabled ? "btn-danger" : "btn-primary"}" data-action="toggle-auto">${icon(S.autoStatus.enabled ? "pause" : "play")}${S.autoStatus.enabled ? "停止自动回复" : "开启自动回复"}</button></div>${conversationPanel()}</section><aside class="context-b"><div class="quick-control-b"><div><strong>${S.autoStatus.enabled ? "自动回复运行中" : "自动回复已停止"}</strong><span>${esc(S.autoStatus.phase || "idle")}</span></div><span class="badge ${S.autoStatus.enabled ? "green" : ""}">${S.autoStatus.enabled ? "实时" : "停止"}</span></div><details class="context-section" open><summary>${icon("sliders")}会话路由</summary><div class="context-inner">${targetControls(true)}</div></details><details class="context-section" open><summary>${icon("brain")}人格与检索</summary><div class="context-inner">${personaInspector()}</div></details><details class="context-section"><summary>${icon("terminal")}最近轨迹</summary><div class="context-inner">${traceTimeline()}</div></details></aside></main>`;
}

function autoPageC() {
  return `<main id="main-content" class="layout-c"><nav class="rail-c">${navItems.slice(0,5).map(([id,ic,label]) => `<button class="icon-button ${S.section === id ? "active" : ""}" data-action="nav" data-section="${id}" data-tooltip="${label}" aria-label="${label}">${icon(ic)}</button>`).join("")}<button class="icon-button rail-bottom" data-action="nav" data-section="settings" aria-label="系统设置">${icon("settings")}</button></nav><div class="control-c"><section class="command-row-c"><div class="live-state-c"><span class="status-dot ${S.autoStatus.enabled ? "" : "amber"}"></span><div><strong>${S.autoStatus.enabled ? "自动回复运行中" : "自动回复已停止"}</strong><span>${esc(S.autoStatus.phase || "idle")}</span></div></div><div class="route-c">${icon("group","icon-sm")}<span>${esc(selectedTarget()?.name || "未选择")}</span>${icon("chevronRight","icon-sm")}<span>风格 ${esc(selectedStyle()?.title || "未选择")}</span></div><span class="badge">${Number(S.settings.chat_context_messages || 30)} 条上下文</span><span class="badge ${S.deepThinking ? "green" : ""}">深度思考 ${S.deepThinking ? "开" : "关"}</span><button class="btn ${S.autoStatus.enabled ? "btn-danger" : "btn-primary"}" data-action="toggle-auto">${icon(S.autoStatus.enabled ? "pause" : "play")}${S.autoStatus.enabled ? "停止" : "开启"}</button></section><div class="columns-c"><section class="column-c"><div class="column-title"><strong>路由</strong><button class="icon-button btn-compact" data-action="load-targets" aria-label="刷新目标">${icon("refresh","icon-sm")}</button></div><div class="column-body">${targetControls(true)}</div></section><section class="column-c center-c"><div class="column-title"><strong>实时上下文</strong><span class="badge ${S.snowluma.connected ? "green" : "amber"}">${S.snowluma.connected ? "Live" : "Offline"}</span></div>${conversationPanel()}</section><section class="column-c"><div class="column-title"><strong>决策检查器</strong><button class="icon-button btn-compact" data-action="latest-trace" aria-label="完整详情">${icon("code","icon-sm")}</button></div><div class="tab-list"><button class="tab ${S.inspectorTab === "persona" ? "active" : ""}" data-action="inspector-tab" data-value="persona">人格</button><button class="tab ${S.inspectorTab === "trace" ? "active" : ""}" data-action="inspector-tab" data-value="trace">轨迹</button><button class="tab ${S.inspectorTab === "output" ? "active" : ""}" data-action="inspector-tab" data-value="output">输出</button></div><div class="column-body">${S.inspectorTab === "persona" ? personaInspector() : S.inspectorTab === "trace" ? traceTimeline() : `<pre class="code-block">${esc(JSON.stringify(S.autoStatus.last_decision || {},null,2))}</pre>`}</div></section></div></div></main>`;
}

function commonPage(title, meta, content, actions = "") {
  return `<main id="main-content" class="main-with-sidebar"><div class="page"><div class="page-heading"><div><div class="eyebrow">Another Me workspace</div><h1>${title}</h1><p>${meta}</p></div>${actions}</div>${content}</div></main>`;
}

function loadingBlock(label = "正在读取数据") {
  return `<div class="loading-block" role="status"><span class="loading-spinner"></span><span>${esc(label)}</span></div>`;
}

function markdown(source) {
  const lines = String(source || "").split(/\r?\n/);
  const output = [];
  let listOpen = false;
  let codeOpen = false;
  const inline = value => esc(value).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  for (const raw of lines) {
    if (raw.startsWith("```")) {
      if (listOpen) { output.push("</ul>"); listOpen = false; }
      output.push(codeOpen ? "</code></pre>" : "<pre class=\"code-block\"><code>");
      codeOpen = !codeOpen;
      continue;
    }
    if (codeOpen) { output.push(`${esc(raw)}\n`); continue; }
    const heading = raw.match(/^(#{1,4})\s+(.+)/);
    if (heading) {
      if (listOpen) { output.push("</ul>"); listOpen = false; }
      const level = Math.min(4, heading[1].length);
      output.push(`<h${level}>${inline(heading[2])}</h${level}>`);
      continue;
    }
    const list = raw.match(/^\s*[-*]\s+(.+)/);
    if (list) {
      if (!listOpen) { output.push("<ul>"); listOpen = true; }
      output.push(`<li>${inline(list[1])}</li>`);
      continue;
    }
    if (listOpen) { output.push("</ul>"); listOpen = false; }
    if (raw.trim()) output.push(`<p>${inline(raw)}</p>`);
  }
  if (listOpen) output.push("</ul>");
  if (codeOpen) output.push("</code></pre>");
  return output.join("");
}

function conversationRows() {
  const query = S.chatQuery.trim().toLowerCase();
  const rows = S.conversations.filter(item => (!S.chatType || item.type === S.chatType) && (!query || String(item.title || "").toLowerCase().includes(query)));
  if (!rows.length) return `<div class="empty-state compact"><strong>没有匹配会话</strong></div>`;
  return rows.slice(0,300).map(item => `<button class="entity-row ${Number(S.currentConversation?.id) === Number(item.id) ? "active" : ""}" data-action="conversation" data-id="${item.id}"><span class="avatar ${item.type === "group" ? "amber" : "cyan"}">${esc((item.title || "?").slice(0,1))}</span><span class="entity-copy"><strong>${esc(item.title)}</strong><span>${item.type === "group" ? "群聊" : "私聊"} · ${fmtNumber(item.message_count)} 条 · ${fmtTime(item.last_ts_ms)}</span></span></button>`).join("");
}

function historyMessages() {
  const rows = S.currentConversation?.recent || [];
  if (!rows.length) return `<div class="empty-state"><strong>请选择一个会话</strong><span>加载历史语境后生成候选回复</span></div>`;
  return rows.map(item => `<div class="message-group ${item.is_self ? "self" : ""}"><div class="message-meta ${item.is_self ? "self" : ""}"><span>${esc(item.is_self ? "我" : (item.sender_name || "对方"))}</span><time>${fmtTime(item.ts_ms)}</time>${item.is_self ? '<span class="badge green">自己发送</span>' : ""}</div><div class="message-bubble">${esc(item.display_text || item.plain_text || "")}</div></div>`).join("");
}

function candidateList() {
  if (S.busy === "reply") return loadingBlock("模型正在生成候选回复");
  if (!S.candidates.length) return `<div class="empty-state compact"><strong>尚未生成候选</strong><span>输入对方最新消息后调用当前模型</span></div>`;
  return S.candidates.map((item,index) => `<article class="candidate"><header><strong>候选 ${index+1}</strong><span class="badge ${item.risk_level && item.risk_level !== "low" ? "coral" : "green"}">风险 ${esc(item.risk_level || "low")}</span></header><p>${esc(item.text)}</p><span>${esc(item.explanation || "")}</span><footer><button class="btn btn-compact" data-action="candidate-draft" data-index="${index}">放入输入框</button><button class="btn btn-compact btn-primary" data-action="candidate-send" data-index="${index}" ${!S.targetId ? "disabled" : ""}>${icon("send","icon-sm")}发送到 QQ</button></footer></article>`).join("");
}

function chatPage() {
  const current = S.currentConversation;
  return commonPage("对话调试", `${fmtNumber(S.conversations.length)} 个会话 · ${current ? esc(current.title) : "未选择会话"}`, `<div class="live-split"><aside class="panel list-pane"><div class="panel-header"><h2>参考会话</h2><span class="badge">${fmtNumber(S.conversations.length)}</span></div><div class="list-tools"><input class="input" data-input="chat-query" value="${esc(S.chatQuery)}" placeholder="搜索会话"><div class="segmented thirds"><button class="segment ${S.chatType === "" ? "active" : ""}" data-action="chat-type" data-value="">全部</button><button class="segment ${S.chatType === "private" ? "active" : ""}" data-action="chat-type" data-value="private">私聊</button><button class="segment ${S.chatType === "group" ? "active" : ""}" data-action="chat-type" data-value="group">群聊</button></div></div><div class="entity-list">${conversationRows()}</div></aside><section class="panel chat-workspace"><div class="panel-header"><div><h2>${esc(current?.title || "请选择会话")}</h2><div class="panel-subtitle">${current ? `${current.type === "group" ? "群聊" : "私聊"} · 自己 ${fmtNumber(current.self_messages)} 条 · ${fmtNumber(current.episode_count)} 个片段` : ""}</div></div>${current ? `<button class="btn btn-compact" data-action="use-as-style">设为自动回复风格</button>` : ""}</div><div class="message-list chat-history">${historyMessages()}</div><div class="composer"><div class="form-row"><textarea class="textarea" id="incoming-message" placeholder="输入对方发来的最新消息…"></textarea><div class="composer-stack">${fieldSelect("时期","chat-period",periodOptions(),S.period)}<label class="check-control"><input type="checkbox" data-change="deep" ${S.deepThinking ? "checked" : ""}>深度思考</label><button class="btn btn-primary" data-action="generate-reply" ${!current || S.busy ? "disabled" : ""}>${icon("sparkles")}生成候选</button></div></div><div class="candidate-grid">${candidateList()}</div>${S.candidateTrace ? `<button class="btn btn-compact btn-ghost" data-action="candidate-trace">${icon("code","icon-sm")}查看本次完整调用</button>` : ""}</div></section></div>`);
}

function personaProgress() {
  const status = S.personaStatus;
  const running = ["preparing","running"].includes(status.phase);
  return `<section class="automation-strip ${running ? "" : "off"}"><div class="automation-state"><span class="pulse-ring"></span><div><strong>${running ? "正在蒸馏聊天分层人格" : "聊天分层人格任务"}</strong><small>${esc(status.message || status.phase || "idle")}</small></div></div><div class="progress-wrap"><div class="progress"><span style="width:${status.phase === "done" ? 100 : percent(status.current,status.total)}%"></span></div></div><div class="mini-stat"><span>进度</span><strong>${Number(status.current || 0)}/${Number(status.total || 0)}</strong></div><button class="btn ${running ? "btn-danger" : "btn-primary"}" data-action="persona-distill" ${S.busy ? "disabled" : ""}>${icon(running ? "pause" : "sparkles")}${running ? "取消" : "开始蒸馏"}</button></section>`;
}

function personaResultRows() {
  if (!S.personaRows.length) return `<div class="empty-state compact"><strong>暂无聊天分层人格</strong><span>选择会话和时期后开始蒸馏</span></div>`;
  return S.personaRows.map(item => `<button class="entity-row persona-result ${Number(S.personaDetail?.id) === Number(item.id) ? "active" : ""}" data-action="persona-row" data-id="${item.id}"><span class="avatar ${item.conversation_type === "group" ? "amber" : "cyan"}">${esc((item.conversation_title || "?").slice(0,1))}</span><span class="entity-copy"><strong>${esc(item.conversation_title)}</strong><span>${esc(item.period)} · ${item.segment_count || 0} 个状态 · ${item.covered_message_count || 0}/${item.source_message_count || 0} 条</span></span><time>${esc(item.updated_at || "")}</time></button>`).join("");
}

function personaDetailView() {
  const detail = S.personaDetail;
  if (!detail) return `<div class="empty-state"><strong>选择一条蒸馏结果</strong><span>查看时期人格、聊天子人格和全部状态人格 Markdown</span></div>`;
  const tabs = [
    {key:"period",label:"时期总人格",content:detail.period_persona?.markdown},
    {key:"conversation",label:"聊天子人格",content:detail.conversation_persona?.markdown},
    ...(detail.states || []).map((item,index) => ({key:`state-${index}`,label:`${index+1}. ${item.label}`,content:item.markdown}))
  ];
  const activeKey = S.personaDocKey || tabs[0]?.key;
  const active = tabs.find(item => item.key === activeKey) || tabs[0];
  return `<div class="persona-detail-head"><div><strong>${esc(detail.conversation?.title)}</strong><span>${esc(detail.period)} · ${detail.segment_count || 0} 个状态 · 模型 ${esc(detail.model || "")}</span></div><span class="badge green">覆盖 ${detail.source_message_count ? Math.round(100*(detail.covered_message_count || 0)/detail.source_message_count) : 0}%</span></div><div class="tab-list scroll-tabs">${tabs.map(item => `<button class="tab ${item.key === active?.key ? "active" : ""}" data-action="persona-doc" data-value="${esc(item.key)}">${esc(item.label)}</button>`).join("")}</div><article class="markdown persona-markdown">${active?.content ? markdown(active.content) : '<div class="empty-state compact"><strong>该部分暂无 Markdown</strong></div>'}</article>`;
}

function personaPage() {
  const conversationOptions = [{value:"",label:"请选择聊天"}, ...S.conversations.map(item => ({value:item.id,label:`${item.type === "group" ? "群" : "私"} · ${item.title}`}))];
  return commonPage("人格蒸馏", `${fmtNumber(S.personaRows.length)} 个聊天时期结果 · 总人格文件 ${S.personaFiles.files?.length || 0} 个`, `${personaProgress()}<div class="persona-layout"><section class="panel"><div class="panel-header"><h2>蒸馏配置</h2>${icon("sliders")}</div><div class="panel-body">${fieldSelect("聊天范围","persona-conversation",conversationOptions,S.styleConversationId)}${fieldSelect("时期","persona-period",periodOptions(),S.period)}<label class="field"><span class="field-label">API 并发数<span class="field-hint">1–1000</span></span><input class="input" id="persona-concurrency" type="number" min="1" max="1000" value="${Number(S.settings.conversation_persona_api_concurrency || 4)}"></label><label class="check-control"><input id="persona-all" type="checkbox">全部聊天</label><label class="check-control"><input id="persona-all-periods" type="checkbox">全部时期</label><div class="button-stack"><button class="btn" data-action="persona-rebuild">重新生成统计人格</button><button class="btn" data-action="global-distill">AI 蒸馏总人格</button><button class="btn" data-action="persona-global">查看总人格 Markdown</button></div></div><div class="panel-header"><h2>已蒸馏结果</h2><button class="icon-button btn-compact" data-action="load-personas" aria-label="刷新">${icon("refresh","icon-sm")}</button></div><div class="entity-list persona-list">${personaResultRows()}</div></section><section class="panel persona-document"><div class="panel-header"><div><h2>Markdown 详情</h2><div class="panel-subtitle">完整蒸馏结果</div></div></div>${personaDetailView()}</section></div>`);
}

function memoryRows() {
  if (!S.memories.length) return `<div class="empty-state"><strong>没有匹配记忆</strong><span>调整搜索条件或提取新的记忆</span></div>`;
  return S.memories.map(item => `<article class="memory-row"><div class="memory-main"><div class="memory-meta"><span class="badge ${item.review_status === "approved" ? "green" : item.review_status === "rejected" ? "coral" : ""}">${esc(item.review_status || "auto")}</span><span class="badge">${esc(item.memory_type)}</span><span>可信度 ${Number(item.confidence || 0).toFixed(2)}</span><span>重要度 ${Number(item.importance || 0).toFixed(2)}</span></div><p>${esc(item.content)}</p></div><div class="memory-actions"><button class="icon-button btn-compact" data-action="memory-edit" data-id="${item.id}" aria-label="编辑记忆">${icon("fileText","icon-sm")}</button><button class="icon-button btn-compact" data-action="memory-review" data-id="${item.id}" data-status="approved" aria-label="通过">${icon("check","icon-sm")}</button><button class="icon-button btn-compact" data-action="memory-review" data-id="${item.id}" data-status="rejected" aria-label="拒绝">${icon("x","icon-sm")}</button><button class="icon-button btn-compact danger-icon" data-action="memory-delete" data-id="${item.id}" aria-label="删除">${icon("trash","icon-sm")}</button></div></article>`).join("");
}

function hierarchicalResults() {
  if (S.busy === "hierarchical") return loadingBlock("正在执行状态人格与时期范围检索");
  if (!S.hierarchical) return `<div class="empty-state compact"><strong>尚未执行分层检索</strong><span>需要选择参考会话并输入检索问题</span></div>`;
  const refs = S.hierarchical.references || {};
  const groups = [["状态人格范围 · 70%",refs.state || [],"green"],["聊天时期范围 · 30%",refs.conversation_period || [],"cyan"]];
  return `<div class="retrieval-route"><strong>状态：${esc(S.hierarchical.state?.label || "未匹配")}</strong><span>会话时期：${esc(S.period)}</span></div>${groups.map(([label,items,color]) => `<section class="retrieval-group"><header><strong>${label}</strong><span>${items.length} 条</span></header>${items.length ? items.map(item => `<article><span class="badge ${color}">${esc(item.kind)}</span><p>${esc(item.text)}</p><strong>${Number(item.score || 0).toFixed(3)}</strong></article>`).join("") : '<div class="empty-state compact"><span>该范围无命中</span></div>'}</section>`).join("")}`;
}

function memoryPage() {
  const typeOptions = ["","episodic","person","group","self","strategy","fact"].map(value => ({value,label:value || "全部类型"}));
  const statusOptions = ["","auto","pending","approved","rejected","edited"].map(value => ({value,label:value || "全部状态"}));
  return commonPage("记忆与检索", `${fmtNumber(S.stats.db?.memories)} 条记忆 · 向量模式 ${esc(S.settings.embedding_mode || "off")}`, `<section class="panel"><div class="panel-body"><div class="search-grid"><label class="field"><span class="field-label">搜索记忆</span><input class="input" id="memory-query" value="${esc(S.memoryQuery)}" placeholder="关键词或问题"></label>${fieldSelect("类型","memory-type",typeOptions,S.memoryType)}${fieldSelect("审核状态","memory-status",statusOptions,S.memoryStatus)}<button class="btn btn-primary align-end" data-action="memory-search">${icon("search")}搜索</button></div><div class="toolbar-row"><button class="btn btn-compact" data-action="memory-extract">规则提取</button><button class="btn btn-compact" data-action="memory-distill">LLM 蒸馏</button><button class="btn btn-compact" data-action="embed-build">构建向量索引</button><span>${esc(S.embedStatus.message || "")}</span></div></div></section><div class="memory-layout"><section class="panel"><div class="panel-header"><h2>记忆库</h2><span class="badge">${S.memories.length} 条</span></div><div class="memory-list">${memoryRows()}</div></section><section class="panel"><div class="panel-header"><div><h2>70:30 分层检索</h2><div class="panel-subtitle">状态范围优先，再检索聊天时期</div></div></div><div class="panel-body"><label class="field"><span class="field-label">检索问题</span><textarea class="textarea" id="hierarchical-query" placeholder="输入当前语境或想查找的内容">${esc(S.hierarchicalQuery || S.memoryQuery)}</textarea></label><button class="btn btn-primary" data-action="hierarchical-search" ${!S.styleConversationId || S.busy ? "disabled" : ""}>${icon("search")}执行分层检索</button><div class="hierarchical-results">${hierarchicalResults()}</div></div></section></div>`);
}

function traceDetailContent() {
  const detail = S.traceDetail;
  if (!detail) return `<div class="empty-state"><strong>选择一条调用记录</strong><span>查看完整输入、服务商 reasoning、原始输出和解析决策</span></div>`;
  const trace = detail.trace || detail;
  const request = trace.request || {};
  const response = trace.response || {};
  const thinking = trace.thinking || {};
  if (S.traceTab === "request") return `<pre class="code-block trace-code">${esc(JSON.stringify(request,null,2))}</pre>`;
  if (S.traceTab === "reasoning") return `<div class="trace-reasoning">${trace.reasoning ? `<pre class="code-block trace-code">${esc(String(trace.reasoning))}</pre>` : '<div class="empty-state"><strong>服务商未返回可见 reasoning</strong><span>内部隐藏思维链无法读取；这里只显示接口明确返回的字段。</span></div>'}<h3>可审计决策</h3><pre class="code-block">${esc(JSON.stringify(detail.decision || {},null,2))}</pre></div>`;
  if (S.traceTab === "response") return `<pre class="code-block trace-code">${esc(JSON.stringify(response,null,2))}</pre>`;
  if (S.traceTab === "parsed") return `<pre class="code-block trace-code">${esc(JSON.stringify({decision:detail.decision || S.candidateResult,outcome:detail.outcome},null,2))}</pre>`;
  const usage = trace.usage || {};
  return `<div class="metric-grid"><div><span>状态</span><strong>${esc(detail.outcome?.action || (response ? "完成" : "未知"))}</strong></div><div><span>模型</span><strong>${esc(request.payload?.model || S.settings.chat_model || "")}</strong></div><div><span>耗时</span><strong>${trace.duration_ms ? `${trace.duration_ms}ms` : "—"}</strong></div><div><span>输入 token</span><strong>${fmtNumber(usage.prompt_tokens ?? usage.input_tokens)}</strong></div><div><span>输出 token</span><strong>${fmtNumber(usage.completion_tokens ?? usage.output_tokens)}</strong></div><div><span>深度思考</span><strong>${thinking.requested ? "已请求" : "关闭"}</strong></div></div><h3>结果</h3><pre class="code-block">${esc(JSON.stringify(detail.outcome || detail.decision || {},null,2))}</pre>`;
}

function tracePage() {
  const rows = [...(S.autoStatus.trace_summaries || [])].reverse();
  return commonPage("模型轨迹", `自动回复 ${rows.length} 条内存记录 · 模型 ${esc(S.settings.chat_model || "未配置")}`, `<div class="trace-layout"><section class="panel"><div class="panel-header"><h2>调用记录</h2><button class="icon-button btn-compact" data-action="refresh-auto" aria-label="刷新">${icon("refresh","icon-sm")}</button></div><div class="entity-list">${rows.length ? rows.map(item => `<button class="entity-row ${Number(S.traceDetail?.id) === Number(item.id) ? "active" : ""}" data-action="trace-detail" data-id="${item.id}"><span class="trace-icon">${icon("activity","icon-sm")}</span><span class="entity-copy"><strong>${esc(item.outcome_action || item.model_action || "判断")}</strong><span>${esc(item.incoming_preview || item.outcome_reason || "")}</span></span><time>${esc(item.time || "")}</time></button>`).join("") : '<div class="empty-state"><strong>暂无自动回复调用</strong></div>'}</div></section><section class="panel trace-document"><div class="panel-header"><div><h2>${S.traceDetail ? `调用 #${S.traceDetail.id}` : "调用详情"}</h2><div class="panel-subtitle">完整输入输出仅在本机显示</div></div></div><div class="tab-list"><button class="tab ${S.traceTab === "overview" ? "active" : ""}" data-action="trace-tab" data-value="overview">概览</button><button class="tab ${S.traceTab === "reasoning" ? "active" : ""}" data-action="trace-tab" data-value="reasoning">思考与摘要</button><button class="tab ${S.traceTab === "request" ? "active" : ""}" data-action="trace-tab" data-value="request">完整输入</button><button class="tab ${S.traceTab === "response" ? "active" : ""}" data-action="trace-tab" data-value="response">原始输出</button><button class="tab ${S.traceTab === "parsed" ? "active" : ""}" data-action="trace-tab" data-value="parsed">解析结果</button></div><div class="panel-body trace-body">${traceDetailContent()}</div></section></div>`);
}

function importPage() {
  const st = S.importStatus;
  const running = ["scanning","importing","finalizing","running"].includes(st.phase);
  return commonPage("数据导入", `${fmtNumber(S.stats.db?.messages)} 条消息 · ${fmtNumber(S.stats.db?.conversations)} 个会话 · ${fmtNumber(S.stats.db?.episodes)} 个片段`, `<section class="automation-strip ${running ? "" : "off"}"><div class="automation-state"><span class="pulse-ring"></span><div><strong>${running ? "导入任务运行中" : "导入任务空闲"}</strong><small>${esc(st.message || st.phase || "idle")}</small></div></div><div class="progress-wrap"><div class="progress"><span style="width:${percent(st.current,st.total)}%"></span></div></div><div class="mini-stat"><span>进度</span><strong>${Number(st.current || 0)}/${Number(st.total || 0)}</strong></div><button class="btn ${running ? "btn-danger" : "btn-primary"}" data-action="${running ? "import-cancel" : "import-start"}" ${S.busy ? "disabled" : ""}>${icon(running ? "pause" : "import")}${running ? "取消" : "开始导入"}</button></section><div class="metric-grid import-metrics"><div><span>原始消息</span><strong>${fmtNumber(S.stats.db?.raw_messages)}</strong></div><div><span>自己的消息</span><strong>${fmtNumber(S.stats.db?.self_messages)}</strong></div><div><span>已完成压缩包</span><strong>${fmtNumber(S.stats.db?.archives_done)}</strong></div><div><span>空压缩包</span><strong>${fmtNumber(S.stats.db?.archives_empty)}</strong></div></div><section class="panel"><div class="panel-header"><div><h2>数据压缩包</h2><div class="panel-subtitle">data/ 目录扫描结果</div></div><button class="btn btn-compact" data-action="import-scan">${icon("search","icon-sm")}重新扫描</button></div><div class="table-wrap"><table class="data-table"><thead><tr><th>文件</th><th>状态</th><th>消息</th><th>会话</th><th>更新时间</th></tr></thead><tbody>${S.archives.slice(0,300).map(item => `<tr><td>${esc(item.filename || item.path || "")}</td><td><span class="badge ${item.status === "done" ? "green" : item.status === "error" ? "coral" : ""}">${esc(item.status || "")}</span></td><td>${fmtNumber(item.message_count || item.total_messages)}</td><td>${esc(item.conversation_title || "—")}</td><td>${esc(item.updated_at || "")}</td></tr>`).join("") || '<tr><td colspan="5">暂无扫描结果</td></tr>'}</tbody></table></div></section>`);
}

function peoplePage() {
  return commonPage("人物档案", `${fmtNumber(S.stats.db?.people)} 个人物 · 当前显示 ${S.people.length} 个`, `<div class="live-split people-layout"><section class="panel list-pane"><div class="panel-header"><h2>人物</h2><span class="badge">${S.people.length}</span></div><div class="list-tools"><input class="input" id="people-query" value="${esc(S.peopleQuery || "")}" placeholder="搜索人物"><button class="btn btn-compact" data-action="people-search">${icon("search","icon-sm")}搜索</button></div><div class="entity-list">${S.people.map(item => `<button class="entity-row ${S.personDetail?.id === item.id ? "active" : ""}" data-action="person" data-id="${encodeURIComponent(item.id)}"><span class="avatar cyan">${esc((item.canonical_name || "?").slice(0,1))}</span><span class="entity-copy"><strong>${esc(item.canonical_name || item.id)}</strong><span>${fmtNumber(item.message_count)} 条 · ${item.kind === "self" ? "自己" : "联系人"}</span></span></button>`).join("") || '<div class="empty-state"><strong>暂无人物</strong></div>'}</div></section><section class="panel person-document"><div class="panel-header"><div><h2>${esc(S.personDetail?.canonical_name || "人物详情")}</h2><div class="panel-subtitle">${S.personDetail ? `${fmtNumber(S.personDetail.message_count)} 条消息` : "选择人物查看画像"}</div></div></div><div class="panel-body">${S.personDetail ? `<div class="metric-grid"><div><span>人物 ID</span><strong>${esc(S.personDetail.id)}</strong></div><div><span>参与会话</span><strong>${S.personDetail.conversations?.length || 0}</strong></div><div><span>消息数</span><strong>${fmtNumber(S.personDetail.message_count)}</strong></div></div><article class="markdown">${S.personDetail.profile_md ? markdown(S.personDetail.profile_md) : '<div class="empty-state"><strong>尚未生成人物画像</strong></div>'}</article>` : '<div class="empty-state"><strong>选择一个人物</strong><span>查看画像 Markdown 与相关会话</span></div>'}</div></section></div>`);
}

function settingsPage() {
  const s = S.settings;
  return commonPage("系统设置", `配置保存在本机 · API Key ${s._has_api_key ? "已配置" : "未配置"}`, `<form id="settings-form" class="settings-grid"><section class="panel"><div class="panel-header"><h2>模型接口</h2><span class="badge ${s._has_api_key ? "green" : "amber"}">${s._has_api_key ? "已配置" : "缺少 Key"}</span></div><div class="panel-body">${fieldSelect("服务商","provider",[{value:"openai_compatible",label:"OpenAI 兼容"},{value:"deepseek",label:"DeepSeek"},{value:"custom",label:"自定义"}],s.provider)}<label class="field"><span class="field-label">Base URL</span><input class="input" name="base_url" value="${esc(s.base_url || "")}"></label><label class="field"><span class="field-label">API Key</span><input class="input" name="api_key" type="password" value="${esc(s.api_key || "")}" autocomplete="off"></label><label class="field"><span class="field-label">聊天模型</span><input class="input" name="chat_model" value="${esc(s.chat_model || "")}"></label><div class="toolbar-row"><button type="button" class="btn" data-action="settings-test">测试连接</button><button class="btn btn-primary" type="submit">${icon("check")}保存</button></div></div></section><section class="panel"><div class="panel-header"><h2>自动回复边界</h2>${icon("shield")}</div><div class="panel-body"><label class="field"><span class="field-label">聊天内上下文</span><input class="input" name="chat_context_messages" type="number" min="1" max="200" value="${Number(s.chat_context_messages || 30)}"></label><label class="field"><span class="field-label">连续自动发送上限</span><input class="input" name="max_consecutive_auto_sends" type="number" min="1" max="100" value="${Number(s.max_consecutive_auto_sends || 4)}"></label><label class="field"><span class="field-label">10 分钟自动发送上限</span><input class="input" name="max_auto_sends_per_10_minutes" type="number" min="1" max="1000" value="${Number(s.max_auto_sends_per_10_minutes || 8)}"></label><label class="field"><span class="field-label">重复历史窗口</span><input class="input" name="auto_reply_repeat_history" type="number" min="1" max="50" value="${Number(s.auto_reply_repeat_history || 10)}"></label><label class="field"><span class="field-label">相似度阈值</span><input class="input" name="auto_reply_repeat_similarity" type="number" min="0.5" max="1" step="0.01" value="${Number(s.auto_reply_repeat_similarity ?? .88)}"></label><label class="field"><span class="field-label">接梗复读连续上限</span><input class="input" name="auto_reply_repetition_max_consecutive" type="number" min="0" max="10" value="${Number(s.auto_reply_repetition_max_consecutive ?? 2)}"></label></div></section><section class="panel"><div class="panel-header"><h2>人格与检索</h2>${icon("layers")}</div><div class="panel-body"><label class="field"><span class="field-label">状态范围结果数</span><input class="input" name="hierarchical_state_results" type="number" min="1" max="20" value="${Number(s.hierarchical_state_results || 5)}"></label><label class="field"><span class="field-label">时期范围结果数</span><input class="input" name="hierarchical_period_results" type="number" min="1" max="20" value="${Number(s.hierarchical_period_results || 5)}"></label><label class="field"><span class="field-label">人格蒸馏并发数</span><input class="input" name="conversation_persona_api_concurrency" type="number" min="1" max="1000" value="${Number(s.conversation_persona_api_concurrency || 4)}"></label>${fieldSelect("向量模式","embedding_mode",[{value:"off",label:"关闭"},{value:"local",label:"本地哈希"},{value:"api",label:"API embedding"}],s.embedding_mode)}<div class="metric-line"><span>向量对象</span><strong>${fmtNumber((S.embedStats.episode || 0)+(S.embedStats.memory || 0))}</strong></div><button type="button" class="btn" data-action="embed-build">${icon("database")}构建索引</button></div></section><section class="panel"><div class="panel-header"><h2>SnowLuma</h2><span class="badge ${S.snowluma.connected ? "green" : "amber"}">${S.snowluma.connected ? "已连接" : "未连接"}</span></div><div class="panel-body"><div class="metric-line"><span>账号</span><strong>${esc(S.snowluma.self_id || "—")}</strong></div><div class="metric-line"><span>WebSocket</span><strong>${S.snowluma.connected ? "Connected" : "Disconnected"}</strong></div><div class="metric-line"><span>账号在线</span><strong>${S.snowluma.online ? "Online" : "Offline"}</strong></div><div class="metric-line"><span>缓冲会话</span><strong>${Number(S.snowluma.buffered_targets || 0)}</strong></div><button type="button" class="btn" data-action="refresh">${icon("refresh")}刷新状态</button><a class="btn btn-ghost legacy-link" href="/legacy/">打开旧版回退界面</a></div></section></form>`);
}

function sectionPage() {
  if (S.section === "chat") return chatPage();
  if (S.section === "persona") return personaPage();
  if (S.section === "memory") return memoryPage();
  if (S.section === "trace") return tracePage();
  if (S.section === "import") return importPage();
  if (S.section === "people") return peoplePage();
  if (S.section === "settings") return settingsPage();
  if (S.variant === "B") return autoPageB();
  if (S.variant === "C") return autoPageC();
  return autoPageA();
}

function modalContent() {
  if (!S.modal) return "";
  if (S.modal.type === "persona-global") {
    const files = S.personaFiles.files || [];
    const selected = files.find(item => item.name === S.globalFileName) || files.find(item => item.name === "llm_persona.md") || files[0];
    return `<div class="modal-wide"><div class="modal-side-tabs">${files.map(item => `<button class="entity-row ${item.name === selected?.name ? "active" : ""}" data-action="global-file" data-value="${esc(item.name)}"><span class="trace-icon">${icon("fileText","icon-sm")}</span><span class="entity-copy"><strong>${esc(item.name)}</strong><span>${fmtNumber((item.content || "").length)} 字符</span></span></button>`).join("") || '<div class="empty-state compact">暂无人格文件</div>'}</div><article class="markdown modal-markdown">${selected?.content ? markdown(selected.content) : '<div class="empty-state"><strong>文件无内容</strong></div>'}</article></div>`;
  }
  if (S.modal.type === "memory") {
    const item = S.modal.item;
    return `<form id="memory-form"><label class="field"><span class="field-label">记忆内容</span><textarea class="textarea memory-editor" name="content">${esc(item.content || "")}</textarea></label><div class="form-grid"><label class="field"><span class="field-label">类型</span><input class="input" name="memory_type" value="${esc(item.memory_type || "")}"></label><label class="field"><span class="field-label">审核状态</span><select class="select" name="review_status">${["auto","pending","approved","rejected","edited"].map(value => `<option ${value === item.review_status ? "selected" : ""}>${value}</option>`).join("")}</select></label><label class="field"><span class="field-label">重要度</span><input class="input" name="importance" type="number" min="0" max="1" step="0.01" value="${Number(item.importance || 0)}"></label><label class="field"><span class="field-label">可信度</span><input class="input" name="confidence" type="number" min="0" max="1" step="0.01" value="${Number(item.confidence || 0)}"></label></div><div class="toolbar-row"><button class="btn btn-primary" type="submit">${icon("check")}保存记忆</button></div></form>`;
  }
  if (S.modal.type === "trace") {
    return `<div class="tab-list"><button class="tab ${S.traceTab === "overview" ? "active" : ""}" data-action="trace-tab" data-value="overview">概览</button><button class="tab ${S.traceTab === "reasoning" ? "active" : ""}" data-action="trace-tab" data-value="reasoning">思考与摘要</button><button class="tab ${S.traceTab === "request" ? "active" : ""}" data-action="trace-tab" data-value="request">完整输入</button><button class="tab ${S.traceTab === "response" ? "active" : ""}" data-action="trace-tab" data-value="response">原始输出</button><button class="tab ${S.traceTab === "parsed" ? "active" : ""}" data-action="trace-tab" data-value="parsed">解析结果</button></div><div class="modal-content trace-body">${traceDetailContent()}</div>`;
  }
  return "";
}

function renderModal() {
  const root = document.getElementById("overlay-root");
  if (!S.modal) { root.innerHTML = ""; return; }
  const title = S.modal.type === "persona-global" ? "总人格 Markdown" : S.modal.type === "memory" ? `编辑记忆 #${S.modal.item.id}` : "模型调用详情";
  root.innerHTML = `<div class="modal-layer" data-action="close-modal"><section class="modal ${S.modal.type === "persona-global" ? "modal-large" : ""}" role="dialog" aria-modal="true" aria-labelledby="modal-title" data-modal-panel><header class="modal-header"><div><h2 id="modal-title">${title}</h2><span class="panel-subtitle">真实后端数据 · 仅在本机显示</span></div><button class="icon-button" data-action="close-modal" aria-label="关闭">${icon("x")}</button></header><div class="modal-content-root">${modalContent()}</div></section></div>`;
}

function nodePath(node, root) {
  const path = [];
  let current = node;
  while (current && current !== root) {
    const parent = current.parentElement;
    const index = parent ? Array.prototype.indexOf.call(parent.children, current) : -1;
    if (index < 0) return null;
    path.unshift(index);
    current = parent;
  }
  return current === root ? path : null;
}

function nodeAtPath(root, path) {
  return path.reduce((parent, index) => parent?.children?.[index] || null, root);
}

function captureRootViewState(root) {
  const nodes = [root, ...root.querySelectorAll("*")];
  const entry = node => ({path:nodePath(node, root), node});
  return {
    root,
    scroll: nodes
      .filter(node => node.scrollTop || node.scrollLeft || node.scrollHeight > node.clientHeight || node.scrollWidth > node.clientWidth)
      .map(entry)
      .filter(item => item.path)
      .map(({path,node}) => ({path, top:node.scrollTop, left:node.scrollLeft})),
    details: [...root.querySelectorAll("details")]
      .map(entry)
      .filter(item => item.path)
      .map(({path,node}) => ({path, open:node.open})),
    fields: [...root.querySelectorAll("input, select, textarea")]
      .filter(node => node.type !== "file")
      .map(node => ({...entry(node), dirty: ["INPUT", "TEXTAREA"].includes(node.tagName) && node.value !== node.defaultValue || node.dataset?.preserveValue === "true"}))
      .filter(item => item.path && item.dirty)
      .map(({path,node}) => ({path, value:node.value, checked:node.checked, indeterminate:node.indeterminate})),
  };
}

function captureViewState() {
  const roots = [document.getElementById("app"), document.getElementById("overlay-root")].filter(Boolean);
  return {
    page: {left:window.scrollX || window.pageXOffset || 0, top:window.scrollY || window.pageYOffset || 0},
    roots: roots.map(captureRootViewState),
  };
}

function restoreViewState(state) {
  state.roots.forEach(saved => {
    saved.scroll.forEach(item => {
      const node = nodeAtPath(saved.root, item.path);
      if (node) { node.scrollTop = item.top; node.scrollLeft = item.left; }
    });
    saved.details.forEach(item => {
      const node = nodeAtPath(saved.root, item.path);
      if (node) node.open = item.open;
    });
    saved.fields.forEach(item => {
      const node = nodeAtPath(saved.root, item.path);
      if (!node) return;
      node.value = item.value;
      if (typeof item.checked === "boolean") node.checked = item.checked;
      if (typeof item.indeterminate === "boolean") node.indeterminate = item.indeterminate;
    });
  });
  if (typeof window.scrollTo === "function") window.scrollTo(state.page.left, state.page.top);
}

function render({preserveView = false} = {}) {
  const viewState = preserveView ? captureViewState() : null;
  const variantClass = `variant-${S.variant.toLowerCase()}`;
  const needsSidebar = S.variant === "A" || S.section !== "auto";
  document.getElementById("app").innerHTML = `<div class="prototype-shell ${variantClass}"><div class="workspace">${header(S.variant === "B" && S.section === "auto" ? "b" : "a")}${needsSidebar ? sidebar() : ""}${S.loading ? `<main id="main-content" class="${needsSidebar ? "main-with-sidebar" : ""}">${loadingBlock("正在连接 Another Me 后端")}</main>` : sectionPage()}</div>${switcher()}</div>`;
  renderModal();
  if (viewState) restoreViewState(viewState);
  requestAnimationFrame(() => {
    if (viewState) {
      restoreViewState(viewState);
    } else {
      const list = document.getElementById("message-list");
      if (list) list.scrollTop = list.scrollHeight;
    }
  });
}

async function loadSettings() {
  S.settings = await api("/api/settings");
}

async function loadStats() {
  S.stats = await api("/api/stats");
}

async function loadConversations() {
  S.conversations = await api("/api/conversations?limit=5000");
  if (!S.styleConversationId || !S.conversations.some(item => Number(item.id) === Number(S.styleConversationId))) {
    S.styleConversationId = Number(S.conversations[0]?.id || 0);
  }
}

async function loadSnowLuma() {
  try {
    S.snowluma = await api("/api/snowluma/status");
    delete S.errors.snowluma;
  } catch (error) {
    S.errors.snowluma = error.message;
    S.snowluma = {...S.snowluma,connected:false,online:false,error:error.message};
  }
}

async function loadAutoStatus() {
  try {
    S.autoStatus = await api("/api/auto-reply/status");
    const active = S.autoStatus.conversation;
    if (S.autoStatus.enabled && active) {
      S.targetType = active.target_type || S.targetType;
      S.targetId = String(active.target_id || S.targetId);
      S.styleConversationId = Number(active.id || S.styleConversationId);
      S.period = active.period || S.period;
      S.deepThinking = Boolean(active.deep_thinking);
    }
  } catch (error) { S.errors.auto = error.message; }
}

async function loadTargets() {
  S.targets = [];
  try {
    const result = await api(`/api/snowluma/targets?type=${encodeURIComponent(S.targetType)}`);
    S.targets = result.targets || [];
    if (S.targetId && !S.targets.some(item => String(item.id) === String(S.targetId))) S.targetId = "";
    delete S.errors.targets;
  } catch (error) {
    S.errors.targets = error.message;
  }
}

async function loadSnapshot() {
  if (!S.targetId) { S.snapshot = {messages:[]}; return; }
  try {
    S.snapshot = await api(`/api/snowluma/snapshot?type=${encodeURIComponent(S.targetType)}&target_id=${encodeURIComponent(S.targetId)}`);
    delete S.errors.snapshot;
  } catch (error) {
    S.errors.snapshot = error.message;
  }
}

async function loadPersonaFiles() {
  try { S.personaFiles = await api("/api/persona/files"); }
  catch (error) { S.errors.personaFiles = error.message; }
}

async function loadPersonaRows() {
  try {
    S.personaRows = await api("/api/conversation-personas");
    const row = activePersonaRow();
    if (row && Number(S.personaDetail?.id) !== Number(row.id)) await loadPersonaDetail(row.id, false);
  } catch (error) { S.errors.personas = error.message; }
}

async function loadPersonaDetail(id, repaint = true) {
  if (!id) return;
  try {
    S.personaDetail = await api(`/api/conversation-personas/${encodeURIComponent(id)}`);
    S.personaDocKey = "conversation";
    if (repaint) render();
  } catch (error) { toast(error.message, true); }
}

async function loadPersonaStatuses() {
  const [conversationStatus, globalStatus] = await Promise.allSettled([
    api("/api/conversation-personas/status"), api("/api/distill/status")
  ]);
  if (conversationStatus.status === "fulfilled") S.personaStatus = conversationStatus.value;
  if (globalStatus.status === "fulfilled") S.globalDistillStatus = globalStatus.value;
}

async function loadMemories() {
  const params = new URLSearchParams({limit:"200"});
  if (S.memoryQuery) params.set("q",S.memoryQuery);
  if (S.memoryType) params.set("type",S.memoryType);
  if (S.memoryStatus) params.set("status",S.memoryStatus);
  S.memories = await api(`/api/memories?${params}`);
}

async function loadPeople() {
  const query = S.peopleQuery ? `&q=${encodeURIComponent(S.peopleQuery)}` : "";
  S.people = await api(`/api/people?limit=300${query}`);
}

async function loadImport() {
  const results = await Promise.allSettled([api("/api/import/status"),api("/api/import/archives")]);
  if (results[0].status === "fulfilled") S.importStatus = results[0].value;
  if (results[1].status === "fulfilled") S.archives = results[1].value;
}

async function loadEmbedding() {
  const results = await Promise.allSettled([api("/api/embed/status"),api("/api/embed/stats")]);
  if (results[0].status === "fulfilled") S.embedStatus = results[0].value;
  if (results[1].status === "fulfilled") S.embedStats = results[1].value;
}

async function loadSection(section) {
  S.section = section;
  S.sidebarOpen = false;
  persist();
  render();
  try {
    if (section === "chat" && !S.currentConversation && S.styleConversationId) {
      S.currentConversation = await api(`/api/conversations/${S.styleConversationId}`);
    }
    if (section === "persona") await Promise.all([loadPersonaFiles(),loadPersonaRows(),loadPersonaStatuses()]);
    if (section === "memory") await Promise.all([loadMemories(),loadEmbedding()]);
    if (section === "trace") await loadAutoStatus();
    if (section === "import") await loadImport();
    if (section === "people" && !S.people.length) await loadPeople();
    if (section === "settings") await Promise.all([loadSettings(),loadEmbedding(),loadSnowLuma()]);
    if (section === "auto") await Promise.all([loadAutoStatus(),loadSnapshot(),loadPersonaRows()]);
  } catch (error) { toast(error.message, true); }
  render();
}

async function refreshAll() {
  const results = await Promise.allSettled([loadSettings(),loadStats(),loadSnowLuma(),loadAutoStatus(),loadConversations(),loadPersonaFiles()]);
  const failure = results.find(item => item.status === "rejected");
  await loadTargets();
  if (S.targetId) await loadSnapshot();
  await loadPersonaRows();
  if (failure) toast(failure.reason?.message || "部分数据刷新失败", true);
  persist();
  render();
}

async function boot() {
  render();
  await refreshAll();
  S.loading = false;
  render();
  if (S.section !== "auto") await loadSection(S.section);
}

async function toggleAuto() {
  if (S.autoStatus.enabled) {
    await withBusy("auto", () => api("/api/auto-reply/stop",{method:"POST",body:{}}), result => result.message || "自动回复已停止");
  } else {
    if (!S.styleConversationId) throw new Error("请选择参考风格会话");
    if (!S.targetId) throw new Error("请选择实际 QQ 目标");
    await withBusy("auto", () => api("/api/auto-reply/start",{method:"POST",body:{conversation_id:S.styleConversationId,target_type:S.targetType,target_id:S.targetId,period:S.period,deep_thinking:S.deepThinking}}), result => result.message || "自动回复已开启");
  }
  await loadAutoStatus();
  render();
}

async function sendQQ(text) {
  const value = String(text || "").trim();
  if (!S.targetId) throw new Error("请选择实际 QQ 目标");
  if (!value) throw new Error("发送内容为空");
  await withBusy("send",() => api("/api/snowluma/send",{method:"POST",body:{target_type:S.targetType,target_id:S.targetId,text:value}}),result => result.message || "已发送");
  await loadSnapshot();
  render();
}

async function openTrace(id) {
  if (!id) return;
  S.traceDetail = await api(`/api/auto-reply/traces/${encodeURIComponent(id)}`);
  S.traceTab = "overview";
  if (S.section === "trace") render();
  else { S.modal = {type:"trace"}; renderModal(); }
}

async function generateReply() {
  const incoming = document.getElementById("incoming-message")?.value.trim();
  if (!S.currentConversation) throw new Error("请选择参考会话");
  if (!incoming) throw new Error("请输入对方最新消息");
  S.busy = "reply";
  S.candidates = [];
  render();
  try {
    const result = await api("/api/reply/generate",{method:"POST",body:{conversation_id:S.currentConversation.id,incoming,period:S.period,context_messages:[],deep_thinking:S.deepThinking}});
    S.candidates = result.candidates || [];
    S.candidateTrace = result.trace || null;
    S.candidateResult = result;
  } catch (error) {
    if (error.data?.trace) S.candidateTrace = error.data.trace;
    toast(error.message,true);
  } finally {
    S.busy = "";
    render();
  }
}

async function startPersonaDistill() {
  const running = ["preparing","running"].includes(S.personaStatus.phase);
  if (running) {
    await api("/api/conversation-personas/cancel",{method:"POST",body:{}});
    toast("已请求取消聊天人格蒸馏");
  } else {
    const all = document.getElementById("persona-all")?.checked;
    const allPeriods = document.getElementById("persona-all-periods")?.checked;
    const concurrency = Math.max(1,Math.min(1000,Number(document.getElementById("persona-concurrency")?.value || 4)));
    if (!all && !S.styleConversationId) throw new Error("请选择一个聊天，或启用全部聊天");
    const result = await api("/api/conversation-personas/distill",{method:"POST",body:{conversation_id:all?null:S.styleConversationId,all_conversations:Boolean(all),period:S.period,all_periods:Boolean(allPeriods),api_concurrency:concurrency}});
    toast(result.started ? "聊天人格蒸馏已开始" : "已有蒸馏任务正在运行",!result.started);
  }
  await loadPersonaStatuses();
  render();
}

async function hierarchicalSearch() {
  const query = document.getElementById("hierarchical-query")?.value.trim();
  if (!query) throw new Error("请输入检索问题");
  if (!S.styleConversationId) throw new Error("请选择参考风格会话");
  S.hierarchicalQuery = query;
  S.busy = "hierarchical";
  render();
  try {
    S.hierarchical = await api("/api/retrieval/hierarchical",{method:"POST",body:{conversation_id:S.styleConversationId,period:S.period,query,live_context:S.snapshot.messages || []}});
  } finally { S.busy = ""; render(); }
}

async function saveSettings(form) {
  const formData = new FormData(form);
  const numeric = new Set(["chat_context_messages","max_consecutive_auto_sends","max_auto_sends_per_10_minutes","auto_reply_repeat_history","auto_reply_repeat_similarity","auto_reply_repetition_max_consecutive","hierarchical_state_results","hierarchical_period_results","conversation_persona_api_concurrency"]);
  const body = {...S.settings};
  for (const [key,value] of formData.entries()) body[key] = numeric.has(key) ? Number(value) : value;
  body.provider = form.querySelector('[data-change="provider"]')?.value || S.settings.provider;
  body.embedding_mode = form.querySelector('[data-change="embedding_mode"]')?.value || S.settings.embedding_mode;
  const result = await api("/api/settings",{method:"POST",body});
  S.settings = {...result.settings,_has_api_key:Boolean(body.api_key && !String(body.api_key).includes("*")) || S.settings._has_api_key};
  toast("设置已保存");
  render();
}

document.addEventListener("click", async event => {
  if (event.target.closest("[data-modal-panel]") && !event.target.closest('[data-action="close-modal"]')) event.stopPropagation();
  const element = event.target.closest("[data-action]");
  if (!element) return;
  const action = element.dataset.action;
  try {
    if (action === "variant") {
      S.variant = element.dataset.variant;
      const url = new URL(location.href); url.searchParams.set("variant",S.variant); history.pushState({},"",url); persist(); render();
    } else if (action === "nav") await loadSection(element.dataset.section);
    else if (action === "mobile-menu") { S.sidebarOpen = !S.sidebarOpen; render(); }
    else if (action === "refresh") await refreshAll();
    else if (action === "target-type") { S.targetType = element.dataset.value; S.targetId = ""; persist(); await loadTargets(); render(); }
    else if (action === "load-targets") { await loadTargets(); render(); }
    else if (action === "load-snapshot") { await loadSnapshot(); render(); }
    else if (action === "toggle-auto") await toggleAuto();
    else if (action === "send-qq") await sendQQ(document.getElementById("reply-draft")?.value);
    else if (action === "inspector-tab") { S.inspectorTab = element.dataset.value; render(); }
    else if (action === "trace-detail") await openTrace(element.dataset.id);
    else if (action === "latest-trace") await openTrace(S.autoStatus.latest_trace_id);
    else if (action === "trace-tab") { S.traceTab = element.dataset.value; render(); }
    else if (action === "close-modal") { S.modal = null; renderModal(); }
    else if (action === "conversation") { S.currentConversation = await api(`/api/conversations/${element.dataset.id}`); S.candidates=[]; S.candidateTrace=null; render(); }
    else if (action === "chat-type") { S.chatType = element.dataset.value; render(); }
    else if (action === "use-as-style") { S.styleConversationId = Number(S.currentConversation.id); persist(); await loadPersonaRows(); toast("已设为自动回复参考风格"); render(); }
    else if (action === "generate-reply") await generateReply();
    else if (action === "candidate-draft") { const item=S.candidates[Number(element.dataset.index)]; const box=document.getElementById("reply-draft")||document.getElementById("incoming-message"); if(box) box.value=item?.text||""; }
    else if (action === "candidate-send") await sendQQ(S.candidates[Number(element.dataset.index)]?.text);
    else if (action === "candidate-trace") { S.traceDetail={id:"manual",trace:S.candidateTrace,decision:S.candidateResult}; S.traceTab="overview"; S.modal={type:"trace"}; renderModal(); }
    else if (action === "persona-row") await loadPersonaDetail(element.dataset.id);
    else if (action === "persona-doc") { S.personaDocKey=element.dataset.value; render(); }
    else if (action === "persona-global") { S.modal={type:"persona-global"}; renderModal(); }
    else if (action === "global-file") { S.globalFileName=element.dataset.value; renderModal(); }
    else if (action === "persona-distill") await startPersonaDistill();
    else if (action === "load-personas") { await Promise.all([loadPersonaRows(),loadPersonaStatuses()]); render(); }
    else if (action === "persona-rebuild") { await withBusy("persona",()=>api("/api/persona/rebuild",{method:"POST",body:{llm:false}}),"统计人格已重新生成"); await loadPersonaFiles(); render(); }
    else if (action === "global-distill") { await withBusy("persona",()=>api("/api/distill/persona",{method:"POST",body:{max_messages:3000,max_chars:240000,batch_chars:24000}}),result=>result.started?"总人格蒸馏已开始":"任务已在运行"); await loadPersonaStatuses(); render(); }
    else if (action === "memory-search") { S.memoryQuery=document.getElementById("memory-query")?.value.trim()||""; await loadMemories(); render(); }
    else if (action === "hierarchical-search") await hierarchicalSearch();
    else if (action === "memory-review") { await api(`/api/memories/${element.dataset.id}/review`,{method:"POST",body:{status:element.dataset.status}}); await loadMemories(); toast("审核状态已更新"); render(); }
    else if (action === "memory-edit") { const item=await api(`/api/memories/${element.dataset.id}`); S.modal={type:"memory",item}; renderModal(); }
    else if (action === "memory-delete") { if(confirm("确定删除这条记忆？此操作无法撤销。")){await api(`/api/memories/${element.dataset.id}`,{method:"DELETE"});await loadMemories();toast("记忆已删除");render();} }
    else if (action === "memory-extract") { await withBusy("memory",()=>api("/api/memories/extract",{method:"POST",body:{limit:300}}),result=>`已从 ${result.episodes} 个片段提取 ${result.memories} 条记忆`); await loadMemories(); render(); }
    else if (action === "memory-distill") { await withBusy("memory",()=>api("/api/memories/distill",{method:"POST",body:{conversation_id:S.styleConversationId||null,limit:20}}),result=>`已生成 ${result.memories||0} 条记忆`); await loadMemories(); render(); }
    else if (action === "embed-build") { await withBusy("embed",()=>api("/api/embed/build",{method:"POST",body:{object_types:["episode","memory"]}}),result=>result.started?"向量索引任务已开始":"任务已在运行"); await loadEmbedding(); render(); }
    else if (action === "refresh-auto") { await loadAutoStatus(); render(); }
    else if (action === "import-scan") { await withBusy("import",()=>api("/api/scan"),result=>`发现 ${result.archives} 个压缩包`); await Promise.all([loadStats(),loadImport()]); render(); }
    else if (action === "import-start") { await withBusy("import",()=>api("/api/import/start",{method:"POST",body:{finalize:true}}),result=>result.started?"导入任务已开始":"任务已在运行"); await loadImport(); render(); }
    else if (action === "import-cancel") { await api("/api/import/cancel",{method:"POST",body:{}}); toast("已请求取消导入"); await loadImport(); render(); }
    else if (action === "people-search") { S.peopleQuery=document.getElementById("people-query")?.value.trim()||""; await loadPeople(); render(); }
    else if (action === "person") { S.personDetail=await api(`/api/people/${element.dataset.id}`); render(); }
    else if (action === "settings-test") { const form=document.getElementById("settings-form"); const fd=new FormData(form); await withBusy("settings",()=>api("/api/settings/test",{method:"POST",body:{base_url:fd.get("base_url"),api_key:fd.get("api_key"),chat_model:fd.get("chat_model")}}),result=>result.message||"连接成功"); }
  } catch (error) { toast(error.message,true); }
});

document.addEventListener("change", async event => {
  const type = event.target.dataset.change;
  if (!type) return;
  try {
    if (type === "target") { S.targetId=event.target.value; persist(); await loadSnapshot(); }
    else if (["style","persona-conversation"].includes(type)) { S.styleConversationId=Number(event.target.value||0); persist(); await loadPersonaRows(); }
    else if (["period","chat-period","persona-period"].includes(type)) { S.period=event.target.value; persist(); await loadPersonaRows(); }
    else if (type === "deep") { S.deepThinking=event.target.checked; persist(); }
    else if (type === "memory-type") S.memoryType=event.target.value;
    else if (type === "memory-status") S.memoryStatus=event.target.value;
    render();
  } catch (error) { toast(error.message,true); }
});

document.addEventListener("input", event => {
  if (event.target.dataset.input === "chat-query") {
    S.chatQuery = event.target.value;
    const list = document.querySelector(".entity-list");
    if (list) list.innerHTML = conversationRows();
  }
});

document.addEventListener("submit", async event => {
  event.preventDefault();
  try {
    if (event.target.id === "settings-form") await saveSettings(event.target);
    if (event.target.id === "memory-form") {
      const data=Object.fromEntries(new FormData(event.target));
      data.importance=Number(data.importance); data.confidence=Number(data.confidence);
      await api(`/api/memories/${S.modal.item.id}`,{method:"PUT",body:data});
      S.modal=null; await loadMemories(); toast("记忆已保存"); render();
    }
  } catch (error) { toast(error.message,true); }
});

document.addEventListener("keydown", event => {
  if (event.key === "Escape" && S.modal) { S.modal=null; renderModal(); }
  if (event.altKey && ["ArrowLeft","ArrowRight"].includes(event.key)) {
    event.preventDefault(); const variants=["A","B","C"]; const delta=event.key === "ArrowRight" ? 1 : -1;
    S.variant=variants[(variants.indexOf(S.variant)+delta+variants.length)%variants.length]; persist(); render();
  }
});

window.addEventListener("popstate",()=>{const variant=new URLSearchParams(location.search).get("variant");if(["A","B","C"].includes(variant))S.variant=variant;render();});

function hasActiveFormInteraction() {
  const active = document.activeElement;
  return Boolean(active && (["SELECT", "INPUT", "TEXTAREA"].includes(active.tagName) || active.isContentEditable));
}

let pollBusy = false;
setInterval(async () => {
  if (pollBusy || document.hidden || S.loading) return;
  pollBusy = true;
  try {
    await Promise.allSettled([loadAutoStatus(),loadSnowLuma()]);
    if (S.section === "auto" && S.targetId) await loadSnapshot();
    if (["preparing","running"].includes(S.personaStatus.phase)) await loadPersonaStatuses();
    if (["scanning","importing","finalizing","running"].includes(S.importStatus.phase)) await loadImport();
    if (["running","preparing"].includes(S.embedStatus.phase)) await loadEmbedding();
    if (!hasActiveFormInteraction()) render({preserveView:true});
  } finally { pollBusy = false; }
},2500);

boot().catch(error => {
  S.loading=false;
  S.errors.boot=error.message;
  render();
  toast(error.message,true);
});
