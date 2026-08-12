/*
 * Throwaway UI prototype: three structurally different Another Me workspaces,
 * switched with ?variant=A|B|C. All data and actions are intentionally in-memory.
 */

const iconPaths = {
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  archive: '<path d="M21 8v13H3V8"/><path d="M1 3h22v5H1z"/><path d="M10 12h4"/>',
  bot: '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2M20 14h2M9 13v2M15 13v2"/>',
  brain: '<path d="M9.5 4A2.5 2.5 0 0 0 7 6.5v.2A3 3 0 0 0 5 12a3 3 0 0 0 2 5.3v.2A2.5 2.5 0 0 0 11.5 20V4.5A2.5 2.5 0 0 0 9.5 2Z"/><path d="M14.5 4A2.5 2.5 0 0 1 17 6.5v.2a3 3 0 0 1 2 5.3 3 3 0 0 1-2 5.3v.2a2.5 2.5 0 0 1-4.5 2.5V4.5A2.5 2.5 0 0 1 14.5 2Z"/><path d="M7 9h4.5M12.5 15H17"/>',
  check: '<path d="m20 6-11 11-5-5"/>',
  chevronRight: '<path d="m9 18 6-6-6-6"/>',
  circlePause: '<circle cx="12" cy="12" r="10"/><path d="M10 9v6M14 9v6"/>',
  circlePlay: '<circle cx="12" cy="12" r="10"/><path d="m10 8 6 4-6 4Z"/>',
  code: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.7 4 3 9 3s9-1.3 9-3V5"/><path d="M3 12c0 1.7 4 3 9 3s9-1.3 9-3"/>',
  fileText: '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5Z"/><polyline points="14 2 14 8 20 8"/><path d="M8 13h8M8 17h8M8 9h2"/>',
  filter: '<path d="M4 5h16M7 12h10M10 19h4"/>',
  gauge: '<path d="m12 14 4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
  group: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l4 2"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  layers: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/><path d="m22 12.5-9.17 4.17a2 2 0 0 1-1.66 0L2 12.5M22 17.5l-9.17 4.17a2 2 0 0 1-1.66 0L2 17.5"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  message: '<path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z"/>',
  more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  pause: '<path d="M8 5v14M16 5v14"/>',
  play: '<path d="m5 3 14 9-14 9z"/>',
  quote: '<path d="M3 21c3 0 7-1 7-8V5c0-1.25-.75-2-2-2H4c-1.25 0-2 .75-2 1.97V11c0 1.25.75 2 2 2h3c0 4-1 5-4 5zM14 21c3 0 7-1 7-8V5c0-1.25-.75-2-2-2h-4c-1.25 0-2 .75-2 1.97V11c0 1.25.75 2 2 2h3c0 4-1 5-4 5z"/>',
  refresh: '<path d="M20 6v6h-6M4 18v-6h6"/><path d="M18.5 9a7 7 0 0 0-12-2L4 12M5.5 15a7 7 0 0 0 12 2L20 12"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  settings: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.38a2 2 0 0 0-.73-2.73l-.15-.09a2 2 0 0 1-1-1.74v-.51a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2Z"/><circle cx="12" cy="12" r="3"/>',
  shield: '<path d="M20 13c0 5-3.5 7.5-8 9-4.5-1.5-8-4-8-9V5l8-3 8 3z"/><path d="m9 12 2 2 4-4"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  sparkles: '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/>',
  square: '<rect width="18" height="18" x="3" y="3" rx="2"/>',
  terminal: '<polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/>',
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  zap: '<path d="M4 14a1 1 0 0 1-.78-1.63l9-11a.5.5 0 0 1 .87.43l-1.7 6.8A1 1 0 0 0 12.36 10H20a1 1 0 0 1 .78 1.63l-9 11a.5.5 0 0 1-.87-.43l1.7-6.8a1 1 0 0 0-.97-1.4z"/>'
};

function icon(name, extra = '') {
  return `<svg class="icon ${extra}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${iconPaths[name] || iconPaths.square}</svg>`;
}

const navItems = [
  ['auto', 'bot', '自动回复', '运行'],
  ['chat', 'message', '对话调试', '3'],
  ['persona', 'brain', '人格蒸馏', '12'],
  ['memory', 'database', '记忆检索', '8.6k'],
  ['trace', 'terminal', '模型轨迹', '24'],
  ['settings', 'settings', '系统设置', '']
];

const state = {
  variant: ['A', 'B', 'C'].includes(new URLSearchParams(location.search).get('variant'))
    ? new URLSearchParams(location.search).get('variant') : 'A',
  section: 'auto',
  auto: true,
  mode: 'group',
  target: '夜航茶话会',
  style: 'ICUing',
  period: '2025.11 - 至今',
  contextN: 36,
  maxSends: 4,
  deepThinking: true,
  inspectorTab: 'persona',
  traceTab: 'timeline',
  sidebarOpen: false,
  modal: null,
  distilling: false,
  distillProgress: 68,
  memoryQuery: '一起做项目时的沟通方式',
  messages: [
    { who: '霁', time: '16:01:14', text: '怎么一进来就咬我....！', self: false },
    { who: 'Aurelith_Mx', time: '16:01:39', text: '@霁 （咬）', self: false, atMe: false },
    { who: '霁', time: '16:02:06', text: '跟你说咬到我那你就咬到棉花了', self: false },
    { who: '墨白', time: '16:02:31', text: '那就抱着棉花不撒手了', self: true, generated: true },
    { who: 'SheltaKnight.缪言', time: '16:03:02', text: '这是什么新型碰瓷现场', self: false },
    { who: '霁', time: '16:03:18', text: '你们不要在我这里排队啊喂', self: false, reply: '那就抱着棉花不撒手了', atMe: true }
  ]
};

function nav(active = state.section, compact = false) {
  return `<ul class="nav-list">${navItems.map(([id, ic, label, count]) => `
    <li><button class="nav-button ${active === id ? 'active' : ''}" data-action="nav" data-section="${id}" aria-current="${active === id ? 'page' : 'false'}" title="${compact ? label : ''}">
      ${icon(ic)}<span>${label}</span>${count ? `<span class="nav-count">${count}</span>` : ''}
    </button></li>`).join('')}</ul>`;
}

function header(kind = 'a') {
  const middle = kind === 'b'
    ? `<div class="dock-b">${navItems.slice(0, 5).map(([id, ic, label]) => `<button class="nav-button ${state.section === id ? 'active' : ''}" data-action="nav" data-section="${id}">${icon(ic)}<span>${label}</span></button>`).join('')}</div>`
    : `<div class="topbar-center"><div class="crumb"><strong>工作台</strong>&nbsp; / &nbsp;${navItems.find(x => x[0] === state.section)?.[2] || '自动回复'}</div></div>`;
  return `<header class="topbar">
    <button class="icon-button mobile-only" data-action="mobile-menu" aria-label="打开导航">${icon('menu')}</button>
    <div class="brand"><div class="brand-mark">${icon('sparkles', 'icon-sm')}</div><span class="brand-name">Another Me</span><span class="prototype-tag">Prototype</span></div>
    ${middle}
    <div class="topbar-actions">
      <div class="connection"><span class="status-dot"></span><span>SnowLuma 已连接</span></div>
      <button class="icon-button desktop-only" data-action="nav" data-section="trace" data-tooltip="打开模型轨迹" aria-label="打开模型轨迹">${icon('activity')}</button>
      <button class="icon-button" data-action="nav" data-section="settings" data-tooltip="系统设置" aria-label="系统设置">${icon('settings')}</button>
    </div>
  </header>`;
}

function switcher() {
  const labels = { A: '指挥台', B: '对话优先', C: '控制室' };
  return `<nav class="prototype-switcher" aria-label="原型方案切换">
    <span class="switcher-label">LAYOUT</span>
    ${['A','B','C'].map(v => `<button class="variant-button ${state.variant === v ? 'active' : ''}" data-action="variant" data-variant="${v}" aria-pressed="${state.variant === v}"><span class="variant-key">${v}</span>${labels[v]}</button>`).join('')}
  </nav>`;
}

function sidebar() {
  return `<aside class="sidebar ${state.sidebarOpen ? 'open' : ''}" aria-label="主要导航">
    ${nav()}
    <div class="sidebar-footer"><div class="model-brief">${icon('brain','icon-sm')}<div><span>当前模型</span><strong>deepseek-chat</strong></div><span class="status-dot"></span></div></div>
  </aside>`;
}

function statusStrip() {
  return `<section class="automation-strip ${state.auto ? '' : 'off'}" aria-label="自动回复状态">
    <div class="automation-state"><span class="pulse-ring"></span><div><strong>${state.auto ? '自动回复运行中' : '自动回复已停止'}</strong><small>${state.auto ? '正在监听新消息，由模型决定是否发送' : '目标和配置已保留，可手动重新开启'}</small></div></div>
    <div class="automation-route"><span class="route-chip">${state.target}</span><span class="arrow">${icon('chevronRight','icon-sm')}</span><span class="route-chip">参考 ${state.style}</span></div>
    <div class="automation-meta"><div class="mini-stat"><span>上下文</span><strong>${state.contextN} 条</strong></div><div class="mini-stat"><span>连续上限</span><strong>${state.maxSends} 次</strong></div><div class="mini-stat"><span>本轮延迟</span><strong>8.4 s</strong></div></div>
    <button class="btn ${state.auto ? 'btn-danger' : 'btn-primary'}" data-action="toggle-auto">${icon(state.auto ? 'pause' : 'play')}${state.auto ? '停止' : '开启'}</button>
  </section>`;
}

function targetControls(compact = false) {
  return `<div class="field">
      <span class="field-label">目标类型 <span class="field-hint">手动指定</span></span>
      <div class="segmented" role="group" aria-label="目标类型">
        <button class="segment ${state.mode === 'private' ? 'active' : ''}" data-action="mode" data-mode="private">私聊</button>
        <button class="segment ${state.mode === 'group' ? 'active' : ''}" data-action="mode" data-mode="group">群聊</button>
      </div>
    </div>
    <label class="field"><span class="field-label">实际 QQ 目标</span><select class="select" data-change="target">
      ${['夜航茶话会','ICUing','产品研究室','墨白の告知'].map(x => `<option ${x === state.target ? 'selected' : ''}>${x}</option>`).join('')}
    </select></label>
    <label class="field"><span class="field-label">参考风格会话 <span class="field-hint">与目标独立</span></span><select class="select" data-change="style">
      ${['ICUing','墨白の告知','Aurelith_Mx','去年项目群'].map(x => `<option ${x === state.style ? 'selected' : ''}>${x}</option>`).join('')}
    </select></label>
    ${compact ? '' : `<label class="field"><span class="field-label">人格时期</span><select class="select" data-change="period"><option>2025.11 - 至今</option><option>2024.03 - 2025.10</option><option>2022 - 2023</option></select></label>`}
    <div class="target-summary">
      <div class="target-summary-head"><div class="target-name"><span class="avatar">夜</span><span>${state.target}</span></div><span class="badge ${state.mode === 'group' ? 'amber' : 'green'}">${state.mode === 'group' ? '群聊' : '私聊'}</span></div>
      <div class="target-meta"><span>QQ 24799347</span><span>23 人在线</span></div>
    </div>`;
}

function deepToggle() {
  return `<div class="toggle-row"><div class="toggle-copy"><strong>深度思考</strong><span>展示完整请求、思考摘要与输出</span></div><label class="switch" aria-label="深度思考"><input type="checkbox" data-change="deep" ${state.deepThinking ? 'checked' : ''}><span class="switch-track"></span></label></div>
  <div class="toggle-row"><div class="toggle-copy"><strong>群聊引用与 @</strong><span>允许模型选择已知消息和成员</span></div><label class="switch" aria-label="群聊引用与 @"><input type="checkbox" checked><span class="switch-track"></span></label></div>
  <div class="toggle-row"><div class="toggle-copy"><strong>复读模式判断</strong><span>明确接梗时放行有限次重复</span></div><label class="switch" aria-label="复读模式判断"><input type="checkbox" checked><span class="switch-track"></span></label></div>`;
}

function messages() {
  return state.messages.map((m, index) => `<div class="message-group ${m.self ? 'self' : ''}">
    <div class="message-meta ${m.self ? 'self' : ''}"><span>${m.who}</span><time>${m.time}</time>${m.self ? '<span class="badge green">自己发送</span>' : ''}${m.atMe ? '<span class="badge amber">@ 我</span>' : ''}</div>
    <div class="message-bubble">${m.reply ? `<div class="message-reply">回复：${m.reply}</div>` : ''}${m.text}</div>
    ${index === 2 ? `<div class="decision-row"><span class="decision">${icon('brain','icon-sm')} 模型判断：回复 · 置信度 0.87 · 延迟 8.4 秒</span></div>` : ''}
  </div>`).join('');
}

function conversationPanel() {
  return `<section class="panel conversation-panel">
    <div class="panel-header"><div><h2>${state.target}</h2><div class="panel-subtitle">真实上下文 · 最近 ${state.contextN} 条 · 已识别自己与 @</div></div><div class="conversation-toolbar"><span class="badge green">实时</span><button class="icon-button" data-action="simulate" data-tooltip="模拟收到新消息" aria-label="模拟收到新消息">${icon('refresh')}</button><button class="icon-button" data-tooltip="更多操作" aria-label="更多操作">${icon('more')}</button></div></div>
    <div class="message-list" id="message-list">${messages()}</div>
    <div class="composer"><div class="composer-row"><textarea class="textarea" id="reply-draft" aria-label="回复草稿">是你自己撞进队伍里的，先给你发个号码牌</textarea><div class="composer-actions"><button class="icon-button" data-action="generate" data-tooltip="重新生成" aria-label="重新生成">${icon('refresh')}</button><button class="icon-button btn-primary" data-action="send" data-tooltip="发送草稿" aria-label="发送草稿">${icon('send')}</button></div></div><div class="context-note"><span>当前仅为界面模拟，不会发送到 QQ</span><span>预计 19 tokens</span></div></div>
  </section>`;
}

function personaInspector() {
  return `<div class="hierarchy">
    <button class="hierarchy-node" data-action="open-md" data-doc="global"><strong>总人格 · 当前版本</strong><span>稳定底色 / 表达引擎 / 决策偏好</span></button>
    <div class="tree-line"></div>
    <button class="hierarchy-node" data-action="open-md" data-doc="period"><strong>时期 · ${state.period}</strong><span>亲密关系更直接，项目沟通更精确</span></button>
    <div class="tree-line"></div>
    <button class="hierarchy-node" data-action="open-md" data-doc="conversation"><strong>子人格 · ${state.style}</strong><span>短句、轻微挑衅、动作描写克制</span></button>
    <div class="tree-line"></div>
    <button class="hierarchy-node active" data-action="open-md" data-doc="state"><strong>状态 · 群聊接梗 / 轻松</strong><span>匹配 0.86 · 状态片段 04</span></button>
  </div><div class="retrieval-split"><span class="section-label">本轮分层检索</span><div class="weight-row"><span>状态人格记忆 · 5 条</span><strong>70%</strong><div class="weight-bar"><div class="weight-fill" style="width:70%"></div></div></div><div class="weight-row"><span>聊天时期记忆 · 5 条</span><strong>30%</strong><div class="weight-bar"><div class="weight-fill secondary" style="width:30%"></div></div></div></div>`;
}

function traceTimeline() {
  return `<div class="trace-item"><span class="trace-icon">${icon('message','icon-sm')}</span><div class="trace-copy"><strong>接收 2 条新消息</strong><span>group_id 7458… · self_id 3211…</span></div><time class="trace-time">16:03:18</time></div>
  <div class="trace-item"><span class="trace-icon">${icon('layers','icon-sm')}</span><div class="trace-copy"><strong>路由至状态人格 04</strong><span>群聊接梗 / 轻松 · score 0.86</span></div><time class="trace-time">+ 92ms</time></div>
  <div class="trace-item"><span class="trace-icon">${icon('search','icon-sm')}</span><div class="trace-copy"><strong>完成分层记忆检索</strong><span>state 5 · period 5 · weight 70:30</span></div><time class="trace-time">+ 38ms</time></div>
  <div class="trace-item"><span class="trace-icon">${icon('brain','icon-sm')}</span><div class="trace-copy"><strong>模型决定回复</strong><span>reply · confidence .87 · risk low</span></div><time class="trace-time">+ 2.4s</time></div>`;
}

function inspectorPanel() {
  const body = state.inspectorTab === 'persona' ? personaInspector() : state.inspectorTab === 'trace' ? traceTimeline() : `<pre class="code-block">{
  "action": "reply",
  "delay_seconds": 8.4,
  "confidence": 0.87,
  "risk": "low",
  "repetition_mode": "normal",
  "reply_to_message_id": "88421",
  "at_user_id": null
}</pre>`;
  return `<section class="panel"><div class="panel-header"><div><h2>本轮依据</h2><div class="panel-subtitle">状态、检索与模型决策</div></div><button class="icon-button" data-action="open-trace" data-tooltip="完整详情" aria-label="打开完整调用详情">${icon('code')}</button></div><div class="tab-list" role="tablist"><button class="tab ${state.inspectorTab === 'persona' ? 'active' : ''}" data-action="inspector-tab" data-tab="persona">人格路由</button><button class="tab ${state.inspectorTab === 'trace' ? 'active' : ''}" data-action="inspector-tab" data-tab="trace">处理轨迹</button><button class="tab ${state.inspectorTab === 'output' ? 'active' : ''}" data-action="inspector-tab" data-tab="output">结构输出</button></div><div class="inspector-content">${body}</div></section>`;
}

function controlsPanel() {
  return `<section class="panel"><div class="panel-header"><div><h2>会话路由</h2><div class="panel-subtitle">目标和风格互不绑定</div></div>${icon('sliders')}</div><div class="panel-body">${targetControls()}<div style="height:1px;background:var(--line);margin:16px 0 6px"></div>${deepToggle()}</div></section>`;
}

function autoPageA() {
  return `<main id="main-content" class="main-with-sidebar"><div class="page"><div class="page-heading"><div><div class="eyebrow">Automation workspace</div><h1>自动回复指挥台</h1><p>SnowLuma 账号 3211… · 最后事件 16:03:18</p></div><button class="btn btn-ghost" data-action="simulate">${icon('refresh')}模拟新消息</button></div>${statusStrip()}<div class="dashboard-grid-a">${controlsPanel()}${conversationPanel()}${inspectorPanel()}</div></div></main>`;
}

function autoPageB() {
  return `<main id="main-content" class="layout-b"><section class="stage-b"><div class="page-heading"><div><div class="eyebrow">Conversation first</div><h1>${state.target}</h1><p>群聊 · 23 人在线 · 最近同步 16:03:18</p></div><button class="btn ${state.auto ? 'btn-danger' : 'btn-primary'}" data-action="toggle-auto">${icon(state.auto ? 'pause' : 'play')}${state.auto ? '停止自动回复' : '开启自动回复'}</button></div>${conversationPanel()}</section><aside class="context-b" aria-label="对话上下文控制"><div class="quick-control-b"><div><strong>${state.auto ? '自动回复运行中' : '自动回复已停止'}</strong><span>${state.auto ? '模型正在监听并自主决策' : '路由配置已保留'}</span></div><span class="badge ${state.auto ? 'green' : ''}">${state.auto ? '实时' : '停止'}</span></div><details class="context-section" open><summary>${icon('sliders')}会话路由</summary><div class="context-inner">${targetControls(true)}</div></details><details class="context-section" open><summary>${icon('brain')}人格与检索</summary><div class="context-inner">${personaInspector()}</div></details><details class="context-section"><summary>${icon('shield')}发送策略</summary><div class="context-inner">${deepToggle()}</div></details><details class="context-section"><summary>${icon('terminal')}本轮轨迹</summary><div class="context-inner">${traceTimeline()}</div></details></aside></main>`;
}

function chatListC() {
  const chats = [
    ['夜','夜航茶话会','你们不要在我这里排队啊喂','16:03'],
    ['IC','ICUing','不许涩涩','15:58'],
    ['墨','墨白の告知','项目状态更新了','14:26'],
    ['产','产品研究室','下个版本先收敛功能','昨天'],
    ['A','Aurelith_Mx','[图片]','周三']
  ];
  return `<ul class="chat-list-c">${chats.map(([a,n,p,t], i) => `<li><button class="chat-row-c ${i === 0 ? 'active' : ''}" data-action="choose-chat"><span class="avatar ${i === 1 ? 'amber' : i === 3 ? 'cyan' : ''}">${a}</span><span><strong>${n}</strong><span>${p}</span></span><time>${t}</time></button></li>`).join('')}</ul>`;
}

function autoPageC() {
  return `<main id="main-content" class="layout-c"><nav class="rail-c" aria-label="紧凑导航">${navItems.slice(0,5).map(([id,ic,label]) => `<button class="icon-button ${state.section === id ? 'active' : ''}" data-action="nav" data-section="${id}" data-tooltip="${label}" aria-label="${label}">${icon(ic)}</button>`).join('')}<button class="icon-button rail-bottom" data-action="nav" data-section="settings" data-tooltip="系统设置" aria-label="系统设置">${icon('settings')}</button></nav><div class="control-c"><section class="command-row-c"><div class="live-state-c"><span class="status-dot ${state.auto ? '' : 'amber'}"></span><div><strong>${state.auto ? '自动回复运行中' : '自动回复已停止'}</strong><span>${state.auto ? '等待新消息' : '手动停止'}</span></div></div><div class="route-c">${icon('group','icon-sm')}<span>${state.target}</span>${icon('chevronRight','icon-sm')}<span>风格 ${state.style}</span></div><span class="badge">${state.contextN} 条上下文</span><span class="badge ${state.deepThinking ? 'green' : ''}">深度思考 ${state.deepThinking ? '开' : '关'}</span><button class="btn ${state.auto ? 'btn-danger' : 'btn-primary'}" data-action="toggle-auto">${icon(state.auto ? 'pause' : 'play')}${state.auto ? '停止' : '开启'}</button></section><div class="columns-c"><section class="column-c"><div class="column-title"><strong>会话</strong><button class="icon-button btn-compact" aria-label="搜索会话">${icon('search','icon-sm')}</button></div>${chatListC()}<div class="column-body"><span class="section-label">当前路由</span>${targetControls(true)}</div></section><section class="column-c center-c"><div class="column-title"><strong>实时上下文</strong><span class="badge green">Live</span></div>${conversationPanel()}</section><section class="column-c"><div class="column-title"><strong>决策检查器</strong><button class="icon-button btn-compact" data-action="open-trace" aria-label="完整调用详情">${icon('code','icon-sm')}</button></div><div class="tab-list"><button class="tab ${state.inspectorTab === 'persona' ? 'active' : ''}" data-action="inspector-tab" data-tab="persona">人格</button><button class="tab ${state.inspectorTab === 'trace' ? 'active' : ''}" data-action="inspector-tab" data-tab="trace">轨迹</button><button class="tab ${state.inspectorTab === 'output' ? 'active' : ''}" data-action="inspector-tab" data-tab="output">输出</button></div><div class="column-body">${state.inspectorTab === 'persona' ? personaInspector() : state.inspectorTab === 'trace' ? traceTimeline() : `<pre class="code-block">action: reply\ndelay: 8.4s\nconfidence: 0.87\nrisk: low</pre>`}</div></section></div></div></main>`;
}

function personaPage() {
  const progress = state.distillProgress;
  return commonPage('人格蒸馏', '当前版本 2026.08.07 · 12 个聊天 · 37 个状态片段', `<section class="automation-strip"><div class="automation-state"><span class="pulse-ring"></span><div><strong>${state.distilling ? '正在并发蒸馏' : '人格资料已就绪'}</strong><small>${state.distilling ? `已完成 34 / 50 个状态片段` : '最后更新于今天 15:42'}</small></div></div><div style="flex:1"><div class="progress"><span style="width:${progress}%"></span></div></div><div class="mini-stat"><span>API 并发</span><strong>48</strong></div><button class="btn ${state.distilling ? 'btn-danger' : 'btn-primary'}" data-action="distill">${icon(state.distilling ? 'pause' : 'sparkles')}${state.distilling ? '暂停' : '开始蒸馏'}</button></section><div class="dashboard-grid-a"><section class="panel"><div class="panel-header"><h2>人格树</h2><span class="badge">4 层</span></div><div class="panel-body">${personaInspector()}</div></section><section class="panel"><div class="panel-header"><div><h2>Markdown 预览</h2><div class="panel-subtitle">状态人格 04 · 群聊接梗 / 轻松</div></div><button class="btn btn-compact" data-action="open-md" data-doc="state">${icon('fileText','icon-sm')}完整查看</button></div><div class="panel-body"><article class="markdown"><h1>状态人格：群聊接梗 / 轻松</h1><p>适用于多人快速接话、轻微互损和短句动作互动。核心不是追求每条都回复，而是在节奏出现明确落点时补上一句。</p><h2>表达边界</h2><p>优先承接对方刚刚建立的意象；避免连续复用同一种拟声或六字以内短句。识别为玩梗时可以短暂复读，但要保持参与者关系明确。</p><h2>发送策略</h2><p>群聊无明确指向时保持克制；出现 <code>at_me=true</code> 或回复自己的消息时，回复权重提高。</p></article></div></section><section class="panel"><div class="panel-header"><h2>蒸馏配置</h2>${icon('sliders')}</div><div class="panel-body"><label class="field"><span class="field-label">聊天范围</span><select class="select"><option>当前聊天 · ICUing</option><option>所有聊天</option></select></label><label class="field"><span class="field-label">时期</span><select class="select"><option>2025.11 - 至今</option><option>全部时期</option></select></label><label class="field"><span class="field-label">并发请求数 <span class="field-hint">1 - 1000</span></span><input class="input" type="number" min="1" max="1000" value="48"></label><div class="metric-line"><span>状态片段</span><strong>10</strong></div><div class="metric-line"><span>每段消息上限</span><strong>100</strong></div><div class="metric-line"><span>实际覆盖率</span><strong>82%</strong></div></div></section></div>`);
}

function memoryPage() {
  const items = [
    ['状态记忆 04','项目讨论中会先确认边界与最终交付，再决定实现细节。','0.92','状态 70%'],
    ['状态记忆 04','轻松群聊里偏好顺着意象往下接，而不是解释笑点。','0.88','状态 70%'],
    ['时期记忆','熟悉关系中可以用短句互损，但不会连续占据群聊。','0.81','时期 30%'],
    ['时期记忆','遇到不确定信息会直接说明依据和保留项。','0.77','时期 30%']
  ];
  return commonPage('记忆检索', '8,642 条已审核记忆 · 索引更新于 15:42', `<div class="panel"><div class="panel-body"><div style="display:flex;gap:8px"><label style="flex:1;position:relative"><span class="section-label">检索问题</span><input class="input" data-change="memory-query" value="${state.memoryQuery}"></label><label style="width:190px"><span class="section-label">范围</span><select class="select"><option>自动分层 · 70:30</option><option>仅当前状态</option><option>整个时期</option></select></label><button class="btn btn-primary" data-action="memory-search" style="align-self:end">${icon('search')}检索</button></div></div></div><div style="height:14px"></div><div class="panel"><div class="panel-header"><div><h2>检索结果</h2><div class="panel-subtitle">10 条参考 · 关键词与向量已融合</div></div><button class="btn btn-compact">${icon('filter','icon-sm')}筛选</button></div><div class="panel-body flush">${items.map((x,i) => `<div class="feature-row"><div><span class="badge ${i<2 ? 'green' : ''}">${x[0]}</span></div><strong>${x[1]}</strong><div><strong style="font-family:Fira Code">${x[2]}</strong><span style="display:block">${x[3]}</span></div></div>`).join('')}</div></div>`);
}

function tracePage() {
  const content = state.traceTab === 'timeline' ? traceTimeline() : state.traceTab === 'input' ? `<pre class="code-block">SYSTEM\n你是“墨白”的数字人格。当前目标是群聊“夜航茶话会”。\n\nPERSONA ROUTE\nperiod: 2025.11 - 至今\nconversation_style: ICUing\nstate: 群聊接梗 / 轻松\n\nCURRENT QQ CONTEXT\n[16:02:31] self=true 墨白: 那就抱着棉花不撒手了\n[16:03:18] at_me=true 霁: 你们不要在我这里排队啊喂\n\nRETRIEVAL\nstate_scope: 5 items, weight 0.70\nperiod_scope: 5 items, weight 0.30</pre>` : state.traceTab === 'thinking' ? `<article class="markdown"><h2>思考摘要</h2><p>对方明确回复了自己上一条消息，并用“排队”延续刚才的棉花梗。当前群聊节奏轻松，回复风险低，但不宜继续使用“咬”或“呜”等已经出现多次的表达。</p><p>候选方向：沿着“排队”意象给出一句短促回应。无需 @，引用上一条自己的话也没有额外信息价值。</p></article>` : `<pre class="code-block">{
  "action": "reply",
  "text": "是你自己撞进队伍里的，先给你发个号码牌",
  "delay_seconds": 8.4,
  "confidence": 0.87,
  "risk": "low",
  "reply_to_message_id": "88421",
  "at_user_id": null,
  "repetition_mode": "normal"
}</pre>`;
  return commonPage('模型轨迹', '最近 24 次调用 · 成功率 95.8% · 平均耗时 2.8s', `<div class="panel"><div class="panel-header"><div><h2>调用 #AR-20260807-160318</h2><div class="panel-subtitle">deepseek-chat · 2.4s · 1,842 / 44 tokens</div></div><span class="badge green">已完成</span></div><div class="tab-list"><button class="tab ${state.traceTab === 'timeline' ? 'active' : ''}" data-action="trace-tab" data-tab="timeline">时间线</button><button class="tab ${state.traceTab === 'input' ? 'active' : ''}" data-action="trace-tab" data-tab="input">完整输入</button><button class="tab ${state.traceTab === 'thinking' ? 'active' : ''}" data-action="trace-tab" data-tab="thinking">思考摘要</button><button class="tab ${state.traceTab === 'output' ? 'active' : ''}" data-action="trace-tab" data-tab="output">完整输出</button></div><div class="panel-body">${content}</div></div>`);
}

function chatPage() {
  return commonPage('对话调试', '群聊模拟 · 当前状态：群聊接梗 / 轻松', `<div style="display:grid;grid-template-columns:minmax(0,1fr) minmax(280px,340px);gap:14px"><div>${conversationPanel()}</div><div class="panel"><div class="panel-header"><h2>候选回复</h2><span class="badge">3 个</span></div><div class="panel-body"><div class="hierarchy"><button class="hierarchy-node active"><strong>是你自己撞进队伍里的，先给你发个号码牌</strong><span>自然度 0.91 · 重复风险低</span></button><button class="hierarchy-node"><strong>棉花摊今天限号，你已经是第三位了</strong><span>自然度 0.84 · 延续意象</span></button><button class="hierarchy-node"><strong>刚刚是谁说自己是棉花的</strong><span>自然度 0.79 · 轻度反问</span></button></div></div></div></div>`);
}

function settingsPage() {
  return commonPage('系统设置', '配置保存在本机 · 最近保存于 15:47', `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px"><section class="panel"><div class="panel-header"><h2>模型接口</h2><span class="badge green">已连接</span></div><div class="panel-body"><label class="field"><span class="field-label">Base URL</span><input class="input" value="https://api.deepseek.com/v1"></label><label class="field"><span class="field-label">聊天模型</span><input class="input" value="deepseek-chat"></label>${deepToggle()}<button class="btn btn-primary" data-action="save-settings">${icon('check')}保存设置</button></div></section><section class="panel"><div class="panel-header"><h2>自动回复边界</h2>${icon('shield')}</div><div class="panel-body"><label class="field"><span class="field-label">聊天内上下文 <strong>${state.contextN} 条</strong></span><input type="range" min="10" max="100" value="${state.contextN}" data-change="context"></label><label class="field"><span class="field-label">连续自动发送上限</span><input class="input" type="number" min="1" max="50" value="${state.maxSends}" data-change="max-sends"></label><label class="field"><span class="field-label">相似度拦截阈值</span><input class="input" type="number" step="0.01" value="0.88"></label><label class="field"><span class="field-label">接梗复读连续上限</span><input class="input" type="number" value="3"></label></div></section><section class="panel"><div class="panel-header"><h2>SnowLuma</h2><span class="badge green">HTTP + WS</span></div><div class="panel-body"><div class="metric-line"><span>账号</span><strong>3211…</strong></div><div class="metric-line"><span>HTTP</span><strong>3000</strong></div><div class="metric-line"><span>WebSocket</span><strong>3001</strong></div><div class="metric-line"><span>事件延迟</span><strong>42ms</strong></div><button class="btn btn-ghost" data-action="test-connection">${icon('refresh')}测试连接</button></div></section></div>`);
}

function commonPage(title, description, content) {
  return `<main id="main-content" class="main-with-sidebar"><div class="page"><div class="page-heading"><div><div class="eyebrow">Another Me workspace</div><h1>${title}</h1><p>${description}</p></div></div>${content}</div></main>`;
}

function sectionPage() {
  if (state.section === 'persona') return personaPage();
  if (state.section === 'memory') return memoryPage();
  if (state.section === 'trace') return tracePage();
  if (state.section === 'chat') return chatPage();
  if (state.section === 'settings') return settingsPage();
  if (state.variant === 'B') return autoPageB();
  if (state.variant === 'C') return autoPageC();
  return autoPageA();
}

function renderModal() {
  const root = document.getElementById('overlay-root');
  if (!state.modal) { root.innerHTML = ''; return; }
  const docs = {
    global: ['总人格 · 当前版本', '<h1>总人格：墨白</h1><p>这是跨时期保持稳定的表达与决策底色。结论只来自跨场景重复证据，单一关系中的习惯不会被提升为全局规则。</p><h2>稳定底色</h2><p>重视信息密度与边界清晰；亲密表达更依赖具体语境而非固定口癖；遇到技术问题时倾向先确认可验证事实。</p><h2>表达引擎</h2><p>默认使用短到中等句长，直接回答当前问题。只有对方明确需要时才展开过程。</p>'],
    period: ['时期人格 · 2025.11 至今', '<h1>时期人格：2025.11 至今</h1><p>项目协作增多，表达更重视状态同步、下一步和可验证结果。熟悉关系中仍保留轻度调侃，但不会覆盖任务本身。</p><h2>变化</h2><p>相较前一时期，减少模糊承诺，更常明确指出仍未验证的部分。</p>'],
    conversation: ['聊天子人格 · ICUing', '<h1>聊天子人格：ICUing</h1><p>关系距离近，短句比例高。互动中存在动作括号与轻微互损，但需要根据当轮节奏决定，不能机械复用历史高频词。</p><h2>说话方式</h2><p>优先承接对方最后一句形成的意象；不解释已经成立的笑点；连续两轮相同节奏后主动变化句式。</p>'],
    state: ['状态人格 · 群聊接梗 / 轻松', '<h1>状态人格：群聊接梗 / 轻松</h1><p>该状态来自 83 条消息，覆盖 4 个不连续窗口。主要信号是多人快速接话、轻度互损、动作描写和短句回应。</p><h2>进入条件</h2><p>群内出现可延续的共同意象，且当前对象明确回复或 @ 自己。普通闲聊但没有明确落点时不必强行参与。</p><h2>表达约束</h2><p>回复控制在一到两句；避免解释笑点；最近已经出现的表达仅在模型明确判断为 <code>repetition_mode=echo</code> 时有限复用。</p><h2>退出条件</h2><p>话题转向项目、求助、冲突或隐私信息时，立即切换到更对应的状态人格。</p>']
  };
  if (state.modal === 'trace') {
    root.innerHTML = `<div class="modal-layer" data-action="close-modal"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title" data-modal-panel><header class="modal-header"><div><h2 id="modal-title">完整模型调用详情</h2><span class="panel-subtitle">#AR-20260807-160318 · 仅原型模拟</span></div><button class="icon-button" data-action="close-modal" aria-label="关闭">${icon('x')}</button></header><div class="tab-list"><button class="tab ${state.traceTab === 'input' ? 'active' : ''}" data-action="trace-tab" data-tab="input">完整输入</button><button class="tab ${state.traceTab === 'thinking' ? 'active' : ''}" data-action="trace-tab" data-tab="thinking">思考摘要</button><button class="tab ${state.traceTab === 'output' ? 'active' : ''}" data-action="trace-tab" data-tab="output">完整输出</button></div><div class="modal-content">${state.traceTab === 'thinking' ? '<article class="markdown"><h2>思考摘要</h2><p>消息明确回复自己，并延续群聊共同意象。当前状态匹配“群聊接梗 / 轻松”，回复风险低；最近回复没有与候选文本构成高相似重复。</p><p>不需要额外 @。引用可以增强指向，但当前消息已经存在回复关系，因此不重复添加。</p></article>' : state.traceTab === 'output' ? '<pre class="code-block">{\n  "action": "reply",\n  "text": "是你自己撞进队伍里的，先给你发个号码牌",\n  "delay_seconds": 8.4,\n  "confidence": 0.87,\n  "risk": "low"\n}</pre>' : '<pre class="code-block">SYSTEM\n你是墨白的数字人格。必须根据当前真实 QQ 上下文决定 reply / ignore / wait。\n\nROUTE\n时期: 2025.11 - 至今\n参考风格: ICUing\n状态: 群聊接梗 / 轻松\n\nCONTEXT\n[16:02:31] self=true: 那就抱着棉花不撒手了\n[16:03:18] at_me=true reply_to_self=true: 你们不要在我这里排队啊喂</pre>'}</div></section></div>`;
    return;
  }
  const [title, content] = docs[state.modal] || docs.state;
  root.innerHTML = `<div class="modal-layer" data-action="close-modal"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title" data-modal-panel><header class="modal-header"><div><h2 id="modal-title">${title}</h2><span class="panel-subtitle">Markdown · 自动蒸馏结果</span></div><button class="icon-button" data-action="close-modal" aria-label="关闭">${icon('x')}</button></header><div class="modal-content"><article class="markdown">${content}</article></div></section></div>`;
}

function render() {
  const app = document.getElementById('app');
  const variantClass = `variant-${state.variant.toLowerCase()}`;
  app.innerHTML = `<div class="prototype-shell ${variantClass}"><div class="workspace">${header(state.variant === 'B' ? 'b' : 'a')}${state.variant === 'A' || state.section !== 'auto' ? sidebar() : ''}${sectionPage()}</div>${switcher()}</div>`;
  renderModal();
  requestAnimationFrame(() => {
    const list = document.getElementById('message-list');
    if (list) list.scrollTop = list.scrollHeight;
  });
}

function toast(title, detail = '') {
  const root = document.getElementById('toast-root');
  const node = document.createElement('div');
  node.className = 'toast';
  node.innerHTML = `${icon('check')}<div><strong>${title}</strong>${detail ? `<span>${detail}</span>` : ''}</div>`;
  root.appendChild(node);
  setTimeout(() => node.remove(), 3200);
}

document.addEventListener('click', (event) => {
  if (event.target.closest('[data-modal-panel]') && !event.target.closest('[data-action="close-modal"]')) event.stopPropagation();
  const el = event.target.closest('[data-action]');
  if (!el) return;
  const action = el.dataset.action;
  if (action === 'variant') {
    state.variant = el.dataset.variant;
    const url = new URL(location.href);
    url.searchParams.set('variant', state.variant);
    history.pushState({}, '', url);
    render();
  } else if (action === 'nav') {
    state.section = el.dataset.section;
    state.sidebarOpen = false;
    render();
  } else if (action === 'mobile-menu') {
    state.sidebarOpen = !state.sidebarOpen;
    render();
  } else if (action === 'toggle-auto') {
    state.auto = !state.auto;
    render();
    toast(state.auto ? '自动回复已开启' : '自动回复已停止', state.auto ? '现有消息作为基线，仅处理后续新消息' : '目标和路由配置已保留');
  } else if (action === 'mode') {
    state.mode = el.dataset.mode;
    render();
  } else if (action === 'inspector-tab') {
    state.inspectorTab = el.dataset.tab;
    render();
  } else if (action === 'trace-tab') {
    state.traceTab = el.dataset.tab;
    render();
  } else if (action === 'open-md') {
    state.modal = el.dataset.doc;
    renderModal();
    requestAnimationFrame(() => document.querySelector('.modal .icon-button')?.focus());
  } else if (action === 'open-trace') {
    state.modal = 'trace';
    state.traceTab = 'input';
    renderModal();
    requestAnimationFrame(() => document.querySelector('.modal .icon-button')?.focus());
  } else if (action === 'close-modal') {
    state.modal = null;
    renderModal();
  } else if (action === 'simulate') {
    const now = new Date();
    state.messages.push({ who: '霁', time: now.toLocaleTimeString('zh-CN', {hour12:false, hour:'2-digit', minute:'2-digit', second:'2-digit'}), text: '号码牌可以插队吗？', self: false, atMe: true, reply: '是你自己撞进队伍里的，先给你发个号码牌' });
    render();
    toast('收到一条模拟消息', '仅更新原型内存，不会读取 QQ');
  } else if (action === 'send') {
    const draft = document.getElementById('reply-draft')?.value.trim();
    if (draft) state.messages.push({ who: '墨白', time: new Date().toLocaleTimeString('zh-CN', {hour12:false, hour:'2-digit', minute:'2-digit', second:'2-digit'}), text: draft, self: true, generated: true });
    render();
    toast('已模拟发送', '原型没有连接 SnowLuma');
  } else if (action === 'generate') {
    const draft = document.getElementById('reply-draft');
    if (draft) draft.value = '插队要交一团棉花当手续费';
    toast('候选已刷新', '基于当前模拟上下文');
  } else if (action === 'distill') {
    state.distilling = !state.distilling;
    state.distillProgress = state.distilling ? 68 : state.distillProgress;
    render();
    toast(state.distilling ? '蒸馏任务已开始' : '蒸馏任务已暂停', '原型不会调用模型 API');
  } else if (action === 'memory-search') {
    toast('检索完成', '状态范围 5 条 + 时期范围 5 条');
  } else if (action === 'save-settings') {
    toast('设置已暂存', '刷新页面后会恢复原型默认值');
  } else if (action === 'test-connection') {
    toast('连接测试通过', '42ms · 此结果为原型模拟');
  } else if (action === 'choose-chat') {
    toast('会话选择已更新', '控制室方案的紧凑会话浏览');
  }
});

document.addEventListener('change', (event) => {
  const kind = event.target.dataset.change;
  if (!kind) return;
  if (kind === 'target') state.target = event.target.value;
  if (kind === 'style') state.style = event.target.value;
  if (kind === 'period') state.period = event.target.value;
  if (kind === 'deep') state.deepThinking = event.target.checked;
  if (kind === 'context') state.contextN = Number(event.target.value);
  if (kind === 'max-sends') state.maxSends = Number(event.target.value);
  if (kind === 'memory-query') state.memoryQuery = event.target.value;
  render();
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && state.modal) {
    state.modal = null;
    renderModal();
  }
  if (event.altKey && ['ArrowLeft', 'ArrowRight'].includes(event.key)) {
    event.preventDefault();
    const variants = ['A', 'B', 'C'];
    const delta = event.key === 'ArrowRight' ? 1 : -1;
    state.variant = variants[(variants.indexOf(state.variant) + delta + variants.length) % variants.length];
    const url = new URL(location.href);
    url.searchParams.set('variant', state.variant);
    history.pushState({}, '', url);
    render();
  }
});

window.addEventListener('popstate', () => {
  const variant = new URLSearchParams(location.search).get('variant');
  if (['A','B','C'].includes(variant)) state.variant = variant;
  render();
});

render();
