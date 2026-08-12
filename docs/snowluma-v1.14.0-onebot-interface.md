# SnowLuma v1.14.0 本地 OneBot 接口研究

> 研究日期：2026-08-07  
> 目标发行包：`SnowLuma-v1.14.0-win-x64`  
> 官方仓库：<https://github.com/SnowLuma/SnowLuma>  
> 官方发行页：<https://github.com/SnowLuma/SnowLuma/releases/tag/v1.14.0>

## 1. 结论摘要

Another Me 应优先连接 SnowLuma 的 **正向 WebSocket（SnowLuma 作服务端）**，默认地址为：

```text
ws://127.0.0.1:3001/
Authorization: Bearer <ONEBOT_ACCESS_TOKEN>
```

默认 WebSocket 节点角色为 `Universal`，一条连接即可同时：

- 接收 QQ 私聊、临时私聊和群聊的实时 OneBot 事件；
- 发送 `send_private_msg`、`send_group_msg` 等 OneBot Action；
- 用请求里的 `echo` 将异步 Action 响应与请求关联。

默认还提供 HTTP Action 服务 `http://127.0.0.1:3000/`，但它本身不推送消息事件。默认配置同时关闭 HTTP 内嵌 WebSocket、HTTP 事件上报客户端和反向 WebSocket 客户端。

最重要的产品约束是：**OneBot 事件是账号级消息流，不是 QQ 当前可见聊天窗口流。SnowLuma v1.14.0 没有可用的“当前打开聊天”接口，`get_recent_contact` 也是恒返空数组的占位实现。** 因此：

- 只选择“私聊模式”会收到该 QQ 账号的所有私聊事件；
- 只选择“群聊模式”会收到该 QQ 账号的所有群聊事件；
- 若只允许自动回复一个真实目标，必须另行绑定具体 `user_id` 或 `group_id`；
- “参考风格会话”与“真实 QQ 回复目标”应保持为两个独立概念，不能用前者替代后者。

来源：

- [`packages/onebot/src/config.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/config.ts)（默认网络节点、端口、角色、消息格式）
- [`packages/onebot/src/network/ws-server-connections.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-connections.ts)（同一连接上的事件与 Action）
- [`packages/onebot/src/actions/extended.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/extended.ts)（`get_recent_contact` 占位并恒返 `[]`）
- 官方 v1.14.0 发行包本地对应区段：`config-DSzgUF8v.js` 的 `../onebot/src/config.ts`、`index.mjs` 的 `../onebot/src/network/ws-server-connections.ts`、`config-DSzgUF8v.js` 的 `../onebot/src/actions/extended.ts`

## 2. 版本与启动方式

### 2.1 版本证据

发行包 `package.json` 声明：

```json
{
  "name": "@snowluma/runtime",
  "version": "1.14.0"
}
```

WebUI 和 OneBot `get_version_info` 也内嵌 `1.14.0`；后者返回 `app_name: "SnowLuma"`、`app_version: "1.14.0-node"`、`protocol_version: "v11"`。

来源：

- [官方仓库](https://github.com/SnowLuma/SnowLuma)
- [官方 v1.14.0 发行页](https://github.com/SnowLuma/SnowLuma/releases/tag/v1.14.0)
- [`packages/onebot/src/actions/info.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/info.ts)
- 发行包本地文件：`package.json`、`config-DSzgUF8v.js` 的 `../onebot/src/actions/info.ts`

### 2.2 Windows x64 启动流程

1. 先启动并登录 QQ NT。
2. 在 `SnowLuma-v1.14.0-win-x64` 目录双击 `launcher.bat`。
3. 启动脚本先运行 `check-node-version.cjs`，随后执行 `node ./index.mjs`。发行包自带 `node.exe`；版本检查要求 Node `^22.13.0 || >=23.4.0`。
4. WebUI 默认监听 `http://127.0.0.1:5099`。若 5099 已占用，它会从 5099 起向后寻找可用端口（最多 50 次），应以控制台最终打印的 `listening ...` 地址为准。
5. 第一次启动会在控制台打印 WebUI 初始 `admin` 密码；首次登录后需要同意 EULA/隐私协议并修改密码。**WebUI 密码与 OneBot access token 是两套不同凭据。**
6. 默认 `hookAutoLoad=false`，需在 WebUI 的进程页找到 QQ 进程并执行加载；也可在运行配置中显式启用自动加载。账号会话建立后，SnowLuma 创建该账号的 OneBot 实例并启动网络节点。

注意：WebUI 端口能自动换端口，但 OneBot 的 3000/3001 节点不会自动换端口；端口占用会造成对应 adapter 启动失败/降级，应在 WebUI 连接状态或日志中处理。

来源：

- 发行包本地 `launcher.bat`、`check-node-version.cjs`、`index.mjs`
- [`packages/common/src/runtime.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/common/src/runtime.ts)（WebUI 默认 host/port、`hookAutoLoad` 默认值）
- [`packages/core/src/index.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/core/src/index.ts)（启动、HookManager、OneBotManager、WebUI）
- [`packages/core/src/webui/server.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/core/src/webui/server.ts)（WebUI 初始凭据与监听）
- [`packages/core/src/webui/port.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/core/src/webui/port.ts)（从指定端口开始递增探测）
- [`packages/onebot/src/manager.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/manager.ts)（账号会话开始时加载/持久化配置并创建实例）

## 3. OneBot 配置与本地接口发现

### 3.1 默认配置

SnowLuma 的每账号默认网络拓扑为：

| 类型 | 默认名称 | 默认地址 | 角色/行为 | 默认启用 |
|---|---|---|---|---|
| HTTP Server | `http-default` | `127.0.0.1:3000/` | Action API；`enableWebSocket=false` | 是 |
| WS Server | `ws-default` | `127.0.0.1:3001/` | `Universal`，事件 + Action | 是 |
| HTTP Client | — | — | 主动 POST 事件 | 否（空列表） |
| WS Client | — | — | 反向 WebSocket | 否（空列表） |

两个默认服务端节点各自生成独立 access token。token 由 32 字节随机数编码为 base64url，不应假定固定值，也不应把 HTTP token 当作 WS token。

所有节点默认：

- `messageFormat: "array"`；
- `reportSelfMessage: false`。

来源：

- [`packages/onebot/src/config.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/config.ts)
- 发行包本地 `config-DSzgUF8v.js` 的 `../onebot/src/config.ts`

### 3.2 配置文件作用域

配置目录位于 SnowLuma 工作目录下的 `config/`：

- 全局配置：`config/onebot.json`；
- 每账号配置：`config/onebot_<uin>.json`；
- 每账号配置可以是全局配置上的 overlay，也可以带 `mode: "snapshot"` 表示完整快照；
- 账号会话启动时使用 `loadOneBotConfig(uin, { persistDefaults: true })`，新账号会持久化默认配置。

Another Me 若自动发现接口，建议：

1. 只枚举 `onebot_<纯数字>.json` 文件名以发现账号候选；
2. 在内存中按 SnowLuma 的 global + per-UIN 规则合并配置；
3. 选择已启用、角色为 `Event` 或 `Universal` 的 WS Server；需要发送 Action 时优先 `Universal`；
4. 将服务端绑定地址 `0.0.0.0`、`::` 视为监听地址，客户端拨号时改用 `127.0.0.1`；
5. access token 只能作为内存凭据使用，禁止返回到浏览器、状态 API、日志或异常文本；
6. 连接后用 bootstrap `meta_event.self_id` 或 `get_login_info` 验证账号，而不是验证 QQ 窗口标题。

如果不希望程序读取配置凭据，可让用户在 Another Me 中单独粘贴 token；但这会增加配置负担。两种方式都不能把 token 写入普通操作日志。

来源：

- [`packages/onebot/src/config.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/config.ts)
- [`packages/onebot/src/manager.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/manager.ts)

### 3.3 多 QQ 账号

每个在线 QQ 账号拥有独立 OneBot 实例，但默认网络配置都想绑定 3000/3001。多账号同时在线时必须为各账号配置不同端口，否则后启动的同端口 adapter 会失败。Another Me 的事件、去重和请求关联都应把 `self_id` 纳入键空间。

来源：

- [`packages/onebot/src/manager.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/manager.ts)
- [`packages/onebot/src/network/network-manager.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/network-manager.ts)

## 4. HTTP 与 WebSocket 端点

### 4.1 推荐：正向 WebSocket Server

默认：

```text
ws://127.0.0.1:3001/
```

连接请求带：

```http
Authorization: Bearer <ONEBOT_ACCESS_TOKEN>
```

默认 `role=Universal`，可收事件也可发 Action。可配置角色：

- `Api`：只接受 Action；
- `Event`：只推送事件；
- `Universal`：二者都支持。

若某个 WS Server 配置没有显式 role，SnowLuma 会按请求路径末尾分类：`/api` 为 `Api`，`/event` 为 `Event`，其他路径为 `Universal`。默认独立 WS Server 已显式是 `Universal`。

来源：

- [`packages/onebot/src/network/ws-server-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-adapter.ts)
- [`packages/onebot/src/network/ws-server-connections.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-connections.ts)
- [`packages/onebot/src/config.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/config.ts)

### 4.2 HTTP Action Server

默认基础地址：

```text
http://127.0.0.1:3000/
```

支持：

- `GET /`：认证成功后返回基本在线响应；
- `GET /<action>?param=value`；
- `POST /<action>`，body 可为 JSON 或 form；
- `POST /`，body 使用统一 Action 封装：

```json
{
  "action": "send_private_msg",
  "params": {
    "user_id": 10001,
    "message": [{"type": "text", "data": {"text": "示例"}}]
  },
  "echo": "request-uuid"
}
```

HTTP 默认不推送事件。如将 HTTP Server 的 `enableWebSocket` 设为 `true`，同一 HTTP listener 可接受 WebSocket upgrade；该模式不是默认值。

来源：

- [`packages/onebot/src/network/http-server-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/http-server-adapter.ts)

### 4.3 HTTP 事件上报与反向 WebSocket

这两种模式默认未配置，但 SnowLuma 支持：

- HTTP Client：SnowLuma 将每个事件 POST 到配置的 URL；若有 token，增加 `X-Signature: sha1=<HMAC-SHA1(token, raw JSON body)>`，并发送 `X-Self-ID`；默认超时 5 秒。
- WS Client（反向 WS）：SnowLuma 主动连接远端 URL，带 `Authorization: Bearer ...`、`X-Self-ID`、`X-Client-Role`；默认重连间隔 5 秒，配置下限 1 秒。

对于本项目，正向 WS Server 更简单：Another Me 已经是长期运行的客户端，不必再开放本地回调端口。

来源：

- [`packages/onebot/src/network/http-post-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/http-post-adapter.ts)
- [`packages/onebot/src/network/ws-client-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-client-adapter.ts)

## 5. 鉴权语义

HTTP Server 和正向 WS Server 共用鉴权规则：

1. access token 为空时不鉴权；
2. 首选请求头严格匹配 `Authorization: Bearer <token>`；
3. 也接受 URL 查询参数 `access_token=<token>`。

应保留默认随机 token，禁止使用空 token。查询参数容易进入 URL、代理和错误日志，因此 Another Me 应只使用 Authorization header。

鉴权失败时：

- HTTP Action 返回 HTTP 401，OneBot body 为 `status: "failed"`、`retcode: 1401`、`wording: "unauthorized"`；
- WebSocket upgrade 会被拒绝；若已进入连接接受流程仍未通过，会以 close code `1008`、reason `invalid access token` 关闭；
- WS Server 配置热更新导致 token 改变时，现有连接以 `1008`、reason `access token changed` 断开。

来源：

- [`packages/onebot/src/network/utils.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/utils.ts)
- [`packages/onebot/src/network/http-server-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/http-server-adapter.ts)
- [`packages/onebot/src/network/ws-server-connections.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-connections.ts)

## 6. 接收 QQ 消息

### 6.1 WebSocket 帧分类

WebSocket 上会混合出现两类 JSON 文本帧：

- 事件：有 `post_type`；
- Action 响应：有 `status`、`retcode`，并在有效请求中回显 `echo`。

建议解析顺序：

1. JSON decode；
2. 若存在 `post_type`，进入事件处理；
3. 否则若存在 `echo`，交给 pending Action future；
4. 否则作为协议/错误帧记录脱敏摘要，不记录完整消息体。

来源：

- [`packages/onebot/src/api-handler.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/api-handler.ts)
- [`packages/onebot/src/network/ws-server-connections.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-connections.ts)

### 6.2 私聊消息事件

合成示例（所有 ID 均为虚构）：

```json
{
  "time": 1786000000,
  "self_id": 10000,
  "post_type": "message",
  "message_type": "private",
  "sub_type": "friend",
  "message_id": -123456789,
  "message_seq": 321,
  "user_id": 10001,
  "message": [
    {"type": "text", "data": {"text": "你好"}}
  ],
  "raw_message": "你好",
  "font": 0,
  "sender": {
    "user_id": 10001,
    "nickname": "示例昵称",
    "sex": "unknown",
    "age": 0
  }
}
```

字段语义：

- `self_id`：当前登录 QQ 账号；
- 收到的普通私聊中，`user_id` 是对方 QQ 号，也是会话 ID；
- `sub_type="friend"` 是好友私聊；群临时会话为 `sub_type="group"`，且 `sender.group_id` 指明来源群；
- `message_id` 是 OneBot 消息 ID，**可能为负数，只保证非 0 时有效**；
- `message_seq` 是 QQ 消息序号；
- `message` 默认是 segment 数组；`raw_message` 是字符串表示；
- 自己发送的私聊若启用了自消息上报，`post_type="message_sent"`，此时 `target_id` 才是对方会话 ID，`user_id` 是自己。

私聊会话键应规范化为：

```text
incoming:  (self_id, "private", user_id)
self-sent: (self_id, "private", target_id)
```

来源：

- [`packages/onebot/src/event-converter/envelope.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/envelope.ts)
- [`packages/onebot/src/event-converter/to-message.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/to-message.ts)
- [`packages/onebot/src/types.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/types.ts)

### 6.3 群聊消息事件

```json
{
  "time": 1786000000,
  "self_id": 10000,
  "post_type": "message",
  "message_type": "group",
  "sub_type": "normal",
  "message_id": 123456789,
  "message_seq": 654,
  "group_id": 20001,
  "group_name": "示例群",
  "user_id": 10001,
  "message": [
    {"type": "at", "data": {"qq": "10000"}},
    {"type": "text", "data": {"text": " 在吗"}}
  ],
  "raw_message": "[CQ:at,qq=10000] 在吗",
  "sender": {
    "user_id": 10001,
    "nickname": "示例昵称",
    "card": "示例群名片",
    "role": "member",
    "sex": "unknown",
    "age": 0
  },
  "anonymous": null
}
```

字段语义：

- `group_id`：真实群会话 ID；
- `user_id`：发言成员 QQ 号；
- `sender.card`：群名片；`sender.role` 常见为 `member/admin/owner`；
- 群会话键为 `(self_id, "group", group_id)`；
- 判断是否 @ 自己，应查 segment `type="at"` 且 `data.qq == String(self_id)`；`data.qq="all"` 表示 @全体；
- 不要只靠 `raw_message` 正则判断 @，segment 更可靠。

来源：

- [`packages/onebot/src/event-converter/to-message.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/to-message.ts)
- [`packages/onebot/src/event-converter/element-codecs.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/element-codecs.ts)

### 6.4 消息格式与自消息过滤

默认 `messageFormat="array"`。若某节点配置为 `"string"`，消息事件的 `message` 会被替换为 `raw_message` 字符串；Another Me 应兼容两种格式，但群聊的 @、引用和媒体判断最好要求/保持 array 格式。

默认 `reportSelfMessage=false`，`post_type="message_sent"` 的事件会在 adapter 层丢弃。这能防止自动回复把自己的发送再次当作输入。如果以后开启自消息上报，必须显式忽略 `message_sent` 作为触发消息，只把它用于发送确认或上下文。

来源：

- [`packages/onebot/src/event-filter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-filter.ts)
- [`packages/onebot/src/config.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/config.ts)

### 6.5 引用消息

引用以 segment 表示：

```json
{"type": "reply", "data": {"id": "<message_id>"}}
```

需要展开被引用内容时，可调用 `get_msg`，参数为该 `message_id`。`get_msg` 成功后返回保存的消息事件副本（去掉 `post_type/self_id`，增加 `real_id`）。

来源：

- [`packages/onebot/src/event-converter/element-codecs.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/element-codecs.ts)
- [`packages/onebot/src/actions/message.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/message.ts)

## 7. 真实目标选择与“当前聊天”限制

### 7.1 SnowLuma 能提供什么

可通过 Action 填充真实目标选择器：

- `get_friend_list` → `data` 为 `[{user_id, nickname, remark}, ...]`；
- `get_group_list` → `data` 为 `[{group_id, group_name, group_remark, member_count, ...}, ...]`；
- `get_login_info` → 当前账号 `{user_id, nickname}`。

来源：

- [`packages/onebot/src/actions/friend.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/friend.ts)
- [`packages/onebot/src/actions/group-info.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/group-info.ts)
- [`packages/onebot/src/actions/info.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/info.ts)

### 7.2 SnowLuma 不能提供什么

v1.14.0 的 `get_recent_contact` 标明是占位实现，恒返回空数组。OneBot 消息事件也没有“QQ UI 当前激活会话”字段。因此不能从 SnowLuma 推断用户此刻在 QQ 窗口里点开了谁。

安全可行的 UX 有两种：

1. **显式真实目标下拉框（推荐）**：私聊模式加载 `get_friend_list`，群聊模式加载 `get_group_list`，选择一个 `user_id/group_id`；参考风格会话仍是另一独立下拉框。
2. **下一条消息锁定目标**：开启后忽略所有发送，等第一条符合私聊/群聊模式的 incoming event 到达，再将其会话 ID 锁为目标；UI 明确显示锁定结果，直到用户手动停止/重新锁定。

若完全不绑定 ID，则“私聊模式”或“群聊模式”事实上是**全账号该类型自动回复**，不是单聊天自动回复。

来源：

- [`packages/onebot/src/actions/extended.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/extended.ts)
- [`packages/onebot/src/event-converter/to-message.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/to-message.ts)

## 8. 获取之前的消息

SnowLuma 提供：

### 私聊历史

```json
{
  "action": "get_friend_msg_history",
  "params": {
    "user_id": 10001,
    "message_id": 0,
    "count": 20,
    "reverse_order": true
  },
  "echo": "history-private-uuid"
}
```

### 群聊历史

```json
{
  "action": "get_group_msg_history",
  "params": {
    "group_id": 20001,
    "message_id": 0,
    "count": 20,
    "reverse_order": true
  },
  "echo": "history-group-uuid"
}
```

成功均返回：

```json
{
  "status": "ok",
  "retcode": 0,
  "data": {"messages": ["<OneBot message event>"]},
  "echo": "..."
}
```

语义：

- `message_id=0` 表示无锚点，获取最近历史；默认 `count=20`；
- 有锚点时，`reverse_order=true` 返回锚点及更旧消息，`false` 返回锚点及更新消息；
- 私聊无锚点路径会从 QQ 服务端获取最新双向记录；服务端或身份解析失败时 Action 失败，而不是悄悄返回不完整本地缓存；
- 返回历史应用作 LLM 上下文与启动基线，**不能当作新消息触发自动回复**；
- 自动回复启动后，先拉历史、记录基线，再只响应 WS 上的新 incoming event；
- 断线重连后可重拉少量历史补上下文，但为防止迟到/重复发送，默认仍不应对补拉历史自动回复。

SnowLuma 的 `historySync`（默认关闭）是在登录后延迟 30 秒选择有限会话、拉取并持久化缺口；源码只调用持久化逻辑，不将这些历史重新广播到网络 adapter。因此它不是事件重放机制。

来源：

- [`packages/onebot/src/actions/extended.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/extended.ts)
- [`packages/onebot/src/history-sync.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/history-sync.ts)
- [`packages/onebot/src/config.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/config.ts)

## 9. 发送私聊和群聊消息

### 9.1 推荐消息载荷

LLM 生成的纯文本应使用显式 text segment，而不是未转义的 CQ 字符串：

```json
[
  {"type": "text", "data": {"text": "要发送的文本"}}
]
```

原因：字符串消息且 `auto_escape=false` 时会解析 `[CQ:...]`；显式 segment 可避免模型输出被意外解释为 CQ 指令。若一定使用字符串，纯文本应设 `auto_escape=true`。

来源：

- [`packages/onebot/src/message-parser.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/message-parser.ts)
- [`packages/onebot/src/action-kit.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/action-kit.ts)
- [`packages/onebot/src/event-converter/element-codecs.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-converter/element-codecs.ts)

### 9.2 私聊发送

WebSocket Action：

```json
{
  "action": "send_private_msg",
  "params": {
    "user_id": 10001,
    "message": [
      {"type": "text", "data": {"text": "你好"}}
    ],
    "auto_escape": false
  },
  "echo": "send-private-uuid"
}
```

`user_id` 必须为正整数。可选 `group_id` 用于群临时会话。

### 9.3 群聊发送

```json
{
  "action": "send_group_msg",
  "params": {
    "group_id": 20001,
    "message": [
      {"type": "text", "data": {"text": "你好"}}
    ],
    "auto_escape": false
  },
  "echo": "send-group-uuid"
}
```

若决定 @ 发言人，可发送：

```json
[
  {"type": "at", "data": {"qq": "10001"}},
  {"type": "text", "data": {"text": " 回复内容"}}
]
```

### 9.4 成功/失败响应

成功：

```json
{
  "status": "ok",
  "retcode": 0,
  "data": {"message_id": 123456789},
  "echo": "send-private-uuid"
}
```

失败：

```json
{
  "status": "failed",
  "retcode": 100,
  "data": null,
  "wording": "...",
  "echo": "send-private-uuid"
}
```

必须以 `status=="ok" && retcode==0` 判断成功，不能只看 WebSocket 是否仍连接，也不能只看 HTTP 200。

来源：

- [`packages/onebot/src/actions/message.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/message.ts)
- [`packages/onebot/src/types.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/types.ts)
- [`packages/onebot/src/api-handler.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/api-handler.ts)

## 10. 错误、心跳和重连语义

### 10.1 OneBot Action 错误码

| retcode | 含义 |
|---:|---|
| `0` | 成功 |
| `100` | Action 执行失败 |
| `1200` | 内部错误/实例关闭中 |
| `1400` | 参数或请求格式错误 |
| `1404` | 未知 Action |

HTTP 外层还有：

- 401 + retcode 1401：鉴权失败；
- 404 + retcode 1404：请求路径不属于配置的 base path；
- 400 + retcode 1400：无 action、JSON 错误、方法/content-type 不支持；
- 503：实例/服务正在关闭；
- 500 + retcode 1200：HTTP handler 未捕获异常。

普通 Action 自身失败通常仍以 HTTP 200 返回 OneBot `status="failed"` body。

来源：

- [`packages/onebot/src/types.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/types.ts)
- [`packages/onebot/src/api-handler.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/api-handler.ts)
- [`packages/onebot/src/network/http-server-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/http-server-adapter.ts)

### 10.2 连接后的 bootstrap 事件

事件能力为 `Event/Universal` 的 WS 客户端每次连接或重连成功后立即依次收到：

1. lifecycle `connect`；
2. lifecycle `enable`；
3. heartbeat。

结构：

```json
{
  "time": 1786000000,
  "self_id": 10000,
  "post_type": "meta_event",
  "meta_event_type": "lifecycle",
  "sub_type": "connect",
  "status": {"online": true, "good": true}
}
```

运行时应用层 heartbeat 每 30 秒发送一次，包含：

```json
{
  "post_type": "meta_event",
  "meta_event_type": "heartbeat",
  "status": {"online": true, "good": true},
  "interval": 30000
}
```

`online` 表示账号在线；`good` 只有在账号在线且 QQ 接收链路健康时为真。也可调用 `get_status` 获取同一状态。

来源：

- [`packages/onebot/src/network/adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/adapter.ts)
- [`packages/onebot/src/instance.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/instance.ts)
- [`packages/onebot/src/actions/info.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/actions/info.ts)

### 10.3 传输层 ping/pong

SnowLuma 的 WS Server 每 30 秒发送 transport ping；连续静默达到约 90 秒时视为半开连接并 terminate。任何 pong 或入站消息都会重置计数。正常 Python WebSocket 库应自动回复 ping。

应用应同时监控 OneBot heartbeat：若超过约 2～3 个 interval 未收到任何有效帧，即使 TCP 状态仍显示连接，也应主动断开重连。

来源：

- [`packages/onebot/src/network/utils.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/utils.ts)
- [`packages/onebot/src/network/ws-server-connections.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-connections.ts)

### 10.4 WebSocket close 处理

SnowLuma 源码使用的明确 close code：

| code | SnowLuma 场景 | Another Me 建议 |
|---:|---|---|
| `1000` | 正常关闭 | 自动回复仍为启用状态时低频重连，否则停止 |
| `1008` | token 无效或 token 已改变 | 重新加载本地配置凭据；禁止紧密重试 |
| `1012` | server closing | 视作服务重启，退避重连 |
| 无正常 close/transport error | 半开、进程退出、网络异常 | 指数退避 + jitter 重连 |

推荐退避：1、2、4、8、15、30 秒，上限 30 秒并加少量随机抖动；成功稳定连接后清零。不要因一次断线自动关闭用户的“全自动回复”开关，但 UI 要显示“重连中/离线”，且离线时绝不尝试发送。

来源：

- [`packages/onebot/src/network/ws-server-connections.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-server-connections.ts)
- [`packages/onebot/src/network/ws-client-adapter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/ws-client-adapter.ts)

### 10.5 不存在 exactly-once 与事件重放

SnowLuma 网络层只把事件发给当时活跃的 adapter，没有给断线 WS 客户端保留待重放队列。登录 history sync 也只持久化，不重新广播。因此：

- 断线期间的实时事件可能丢失；
- 重连后 bootstrap 事件不代表历史已补发；
- 重连后应重拉少量 history 作为上下文/基线；
- 任何在断线瞬间“已发出但未收到响应”的发送请求，结果是不确定的；**不可盲目自动重试 `send_*_msg`**，否则可能重复发送；
- 可以在重新连接后查询历史确认文本/时间/目标，或启用并过滤 `message_sent` 作为辅助证据，但仍需本地幂等策略。

来源：

- [`packages/onebot/src/network/network-manager.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/network/network-manager.ts)
- [`packages/onebot/src/history-sync.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/history-sync.ts)
- [`packages/onebot/src/event-filter.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-filter.ts)

### 10.6 去重与顺序建议

事件 pipeline 对各桥接事件启动独立异步转换，并未建立客户端可依赖的全局 FIFO。客户端应：

- 用 `(self_id, message_id)` 做主去重键；
- 对极端的 `message_id=0` 再用 `(self_id, message_type, session_id, message_seq, user_id, time)` 做退化键；
- 每个会话独立排序/批处理，不跨会话假设全局顺序；
- 将 `message_id` 作为有符号整数处理；
- 只让 `post_type="message"` 的 incoming event 触发回复；
- Action pending map 使用唯一 `echo`，超时后将发送结果记为 `unknown` 而不是失败后立即重试。

来源：

- [`packages/onebot/src/event-pipeline.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/event-pipeline.ts)
- [`packages/onebot/src/types.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/types.ts)
- [`packages/onebot/src/api-handler.ts`](https://github.com/SnowLuma/SnowLuma/blob/v1.14.0/packages/onebot/src/api-handler.ts)

## 11. 建议给 Another Me 的接入契约

建议把 SnowLuma 封装为一个独立 adapter，而不是让自动回复管理器直接操作 WebSocket：

```text
SnowLumaClient
  start(account/config) -> connection state
  stop()
  call(action, params, timeout) -> OneBot response
  subscribe_message(callback)
  list_friends()
  list_groups()
  get_history(mode, target_id, count)
  send_text(mode, target_id, text)
  status() -> disconnected/connecting/online/degraded
```

自动回复模块只消费规范化事件：

```text
NormalizedMessage
  account_id = self_id
  mode = private | group
  conversation_id = incoming private user_id | group group_id
  sender_id = user_id
  message_id
  message_seq
  timestamp
  plain_text
  segments
  mentioned_self
  is_self
```

推荐启动顺序：

1. 用户选择参考风格会话；
2. 用户手动选私聊/群聊模式；
3. 从 SnowLuma 加载好友/群列表并绑定真实 `user_id/group_id`，或明确进入“下一条消息锁定”状态；
4. 拉最近历史作为上下文和基线；
5. 用户手动启用全自动回复；
6. 只处理绑定目标的新 incoming event；
7. LLM 决策后使用显式 text segment 发送；
8. 用户手动停止；连接故障只进入重连状态，不擅自改变用户的启用选择。

此结构完全替换 QQ 桌面视觉读取和键盘发送，同时保留“启停由用户控制”的现有产品要求。

## 12. 来源与核查说明

本笔记只使用以下第一方材料：

1. SnowLuma 官方仓库与 v1.14.0 官方发行链接；
2. 用户提供的官方 `SnowLuma-v1.14.0-win-x64` 自包含发行包；
3. 发行包 bundle 中保留的 `//#region ../onebot/src/...`、`../common/src/...`、`src/webui/...` 原始源码路径。

当前环境的浏览器安全策略阻止了在线打开 GitHub 页面，因此未依赖任何第三方文章、搜索摘要或非官方 OneBot 实现。本地发行包中实际核对的文件为：

- `package.json`
- `launcher.bat`
- `check-node-version.cjs`
- `config-DSzgUF8v.js`
- `index.mjs`
- `server-DesIcC06.js`

研究过程中未读取：

- `config/onebot_<uin>.json` 的实际内容；
- 任何 access token、WebUI 密码或其他 API key；
- `data/` 下的消息数据库；
- 日志中的聊天消息或私人身份数据。

