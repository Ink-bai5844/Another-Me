# Another Me

基于真实聊天记录构建时期人格、会话子人格、状态人格与可检索记忆，并通过 SnowLuma 接入 QQ 的本地优先数字人格系统。

Another Me 可以导入 [QQ Chat Exporter](https://github.com/shuakami/qq-chat-exporter) 导出的聊天记录，在本地完成解析、统计、分段和检索；配置 OpenAI 兼容模型接口后，可以进一步蒸馏人格与长期记忆、生成候选回复，并对一个明确选择的 QQ 私聊或群聊目标执行全自动回复。

> [!WARNING]
> 本项目仍处于实验阶段。自动回复会代表你的 QQ 账号向真实联系人或群聊发送消息。首次使用请先完成数据检查和人格蒸馏，在「对话调试」中验证输出，并设置保守的发送上限。涉及转账、账号、医疗、合同等高风险内容时，不应依赖自动回复代替本人判断。

## 目录

- [核心能力](#核心能力)
- [系统如何工作](#系统如何工作)
- [环境要求](#环境要求)
- [安装与启动](#安装与启动)
- [导入聊天记录](#导入聊天记录)
- [配置模型接口](#配置模型接口)
- [构建人格与记忆](#构建人格与记忆)
- [对话调试](#对话调试)
- [接入 SnowLuma](#接入-snowluma)
- [全自动回复](#全自动回复)
- [深度思考与模型轨迹](#深度思考与模型轨迹)
- [配置参考](#配置参考)
- [数据与目录结构](#数据与目录结构)
- [REST API](#rest-api)
- [测试](#测试)
- [隐私与安全](#隐私与安全)
- [常见问题](#常见问题)
- [已知限制](#已知限制)
- [参与开发](#参与开发)
- [许可证与致谢](#许可证与致谢)

## 核心能力

| 领域 | 能力 | 状态 |
| --- | --- | --- |
| 数据导入 | 解析 QQ Chat Exporter 的 `manifest`、分块数据和消息 HTML | 可用 |
| 消息结构 | 识别私聊、群聊、自己、对方、群成员与系统事件 | 可用 |
| 富消息 | 解析文本、回复、@、图片、表情、文件、视频、转发、戳一戳、撤回等片段 | 可用 |
| 对话建模 | 将消息组织为“对方语境 → 自己回复 → 后续结果”的对话片段 | 可用 |
| 本地检索 | SQLite FTS5 / LIKE 关键词检索，支持中文 | 可用 |
| 向量检索 | 本地哈希向量或 OpenAI 兼容 Embedding API | 可用 |
| 总人格 | 本地统计人格，以及 AI 证据分层人格蒸馏 | 可用 |
| 时期人格 | 从历史变化中提取不同年份或阶段的人格，并支持手动选择 | 可用 |
| 会话人格 | 为“某一聊天 × 某一时期”蒸馏独立的会话子人格 | 可用 |
| 状态人格 | 自动把一个聊天时期分成多个状态，生成更精细的状态人格 Markdown | 可用 |
| 记忆 | 规则提取、LLM 蒸馏、来源追溯和人工审核 | 可用 |
| 回复生成 | 按时期、会话风格、当前状态、最新上下文和检索结果生成候选回复 | 可用 |
| QQ 接口 | 通过 SnowLuma OneBot HTTP + WebSocket 读取历史、监听事件和发送消息 | 可用 |
| 自动回复 | 单目标监听、模型自主 `reply / ignore / wait`、延迟发送和发送风控 | 可用 |
| 群聊动作 | 模型可在已知消息和成员范围内选择引用或 @ | 可用 |
| 可观测性 | 展示人格 Markdown、完整模型输入/输出、显式推理内容和调用轨迹 | 可用 |
| 多模态理解 | 对图片、语音和表情的内容进行视觉或语音理解 | 未实现 |

## 系统如何工作

```mermaid
flowchart LR
    A["QQ Chat Exporter ZIP"] --> B["导入与消息标准化"]
    B --> C[("SQLite / FTS5")]
    C --> D["对话片段与长期记忆"]
    C --> E["总人格与时期人格"]
    C --> F["会话子人格与状态人格"]
    D --> G["关键词 / 向量检索"]
    E --> H["提示词路由"]
    F --> H
    G --> H
    I["所选 QQ 最新 N 条消息"] --> H
    H --> J["OpenAI 兼容模型"]
    J --> K["候选回复或 reply / ignore / wait"]
    K --> L["重复、风险、频率与置信度检查"]
    L --> M["SnowLuma OneBot 发送"]
```

一次最终回复会按下面的顺序组织上下文：

1. 读取手动选择的时期人格，确定该阶段的总体性格和表达边界。
2. 读取手动选择的参考风格会话。它只决定“像在哪个聊天里说话”，不决定消息实际发给谁。
3. 加载该会话在所选时期的会话子人格。
4. 根据真实 QQ 目标的最新 N 条消息判断当前最接近的状态人格。
5. 加载匹配的状态人格，并进行两层检索：状态范围权重 `70%`，会话时期范围权重 `30%`。
6. 将检索结果、当前语境与安全要求交给模型，生成候选回复或自动回复决策。

默认每层尽量检索 5 条参考内容。状态层回答“此刻处于什么互动状态”，会话时期层提供更稳定的关系与表达背景。

## 环境要求

### 基础运行

- Python 3.10 或更高版本。
- 支持现代 JavaScript 的浏览器。
- Windows、macOS 或 Linux 均可运行导入、人格、记忆和网页对话功能。
- SQLite 需要支持 FTS5；官方 Python Windows 安装通常已包含。

核心 HTTP 服务、QQ 导出解析、SQLite 数据层和 LLM HTTP 客户端只使用 Python 标准库，因此克隆后可直接启动。仓库中的 `requirements.txt` 提供 `requests` 和 `numpy` 作为可选增强，其中 `numpy` 可加速较大向量索引的相似度计算。

### QQ 实时功能

- 当前 QQ 实时接入以 Windows 版 SnowLuma 为主要测试环境。
- 需要 QQ NT、一个已登录账号，以及单独下载并运行的 SnowLuma。
- SnowLuma 不随本仓库分发，也不是 Python 依赖。

### 模型能力

人格蒸馏、记忆蒸馏、候选回复和自动回复决策需要一个支持 `/chat/completions` 的 OpenAI 兼容 API。向量检索可以选择离线本地哈希模式，不强制使用 Embedding API。

## 安装与启动

### Windows PowerShell

```powershell
git clone https://github.com/Ink-bai5844/Another-Me.git
Set-Location .\Another-Me

# 核心功能可直接启动
python run.py
```

启动后默认打开 [http://127.0.0.1:8730](http://127.0.0.1:8730)。也可以在资源管理器中双击 `run.bat`。

如需可选性能依赖或桌面窗口：

```powershell
# 可选：requests、numpy
python -m pip install -r requirements.txt

# 可选：pywebview 桌面窗口
python -m pip install -r requirements-optional.txt
python run.py --desktop
```

### macOS / Linux

```bash
git clone https://github.com/Ink-bai5844/Another-Me.git
cd Another-Me
python3 run.py
```

macOS / Linux 可以使用数据导入、人格、记忆与网页调试功能；仓库中保留的 Windows UI Automation 兼容代码和 Windows SnowLuma 发行版不适用于这些平台。

### 启动参数

```text
python run.py [--host HOST] [--port PORT] [--no-browser] [--data DIR] [--desktop]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--host` | `127.0.0.1` | HTTP 服务监听地址 |
| `--port` | `8730` | 首选端口；占用时会继续尝试后续端口 |
| `--no-browser` | 关闭 | 启动后不自动打开浏览器 |
| `--data DIR` | `./data` | 本次运行使用的聊天导出目录 |
| `--desktop` | 关闭 | 尝试使用 `pywebview` 打开桌面窗口，失败时回退到浏览器 |

常见示例：

```powershell
python run.py --no-browser
python run.py --port 9000
python run.py --data "E:\QQ Exports"
python run.py --desktop
```

主界面来自 `prototype-ui/`。旧版界面仍保留在 [http://127.0.0.1:8730/legacy/](http://127.0.0.1:8730/legacy/)，便于兼容和问题对照。主界面还保留三种布局，可用 `?variant=A`、`?variant=B` 或 `?variant=C` 切换。

## 导入聊天记录

### 1. 从 QQ Chat Exporter 导出

使用 QQ Chat Exporter 将私聊或群聊导出为 ZIP。Another Me 读取压缩包内的 `data/manifest.json` 与消息分块文件，不执行压缩包中的 JavaScript。

### 2. 放置导出文件

默认数据目录是项目根目录下的 `data/`。扫描是递归进行的，因此可以按自己的方式分类，例如：

```text
data/
├── friend/
│   ├── Alice.zip
│   └── Bob.zip
└── group/
    ├── Project-Team.zip
    └── Friends.zip
```

也可以通过命令行参数或环境变量使用项目外部目录：

```powershell
python run.py --data "E:\QQ Exports"

# 对当前 PowerShell 会话生效
$env:ANOTHER_ME_DATA = "E:\QQ Exports"
python run.py
```

### 3. 在网页中导入

1. 打开「数据导入」。
2. 点击「扫描数据目录」。
3. 检查识别到的压缩包和消息总数。
4. 点击「开始导入」。
5. 等待导入和最终分段完成。

导入器会按消息 ID 去重，因此可重复导入更新后的导出文件。原始 HTML 保存在 `raw_messages`，标准化后的文本、消息片段、回复关系、附件信息和人物关系分别保存到结构化表中。`parser_version` 会被记录，便于未来重新解析。

首次导入大量记录可能持续数分钟。页面会显示扫描、导入、最终处理和错误状态；不要在导入中途强制结束 Python 进程。

### 命令行导入

不启动网页也可以执行全量导入：

```powershell
python import_all.py
python import_all.py --data "E:\QQ Exports"
python import_all.py --no-finalize
```

`--no-finalize` 只导入消息，不立即生成对话片段；通常只用于调试或分阶段处理。

## 配置模型接口

打开「系统设置」，填写：

- `Provider`：`openai_compatible`、`openai`、`deepseek` 或自定义兼容服务。
- `Base URL`：例如 `https://api.deepseek.com/v1`。
- `API Key`：模型服务商提供的密钥。
- `聊天模型`：例如 `deepseek-chat`。

点击「测试连接」，成功后再保存。程序会自动把只包含服务根路径的 Base URL 补全到 `/v1/chat/completions`；如果已经填写完整的 `/chat/completions` 地址，则直接使用。

设置保存在本机的 `runtime/settings.json`。API Key 返回给网页时会被掩码，SnowLuma access token 不会返回给网页。

> [!CAUTION]
> `runtime/settings.json` 包含明文 API Key。该目录已被 `.gitignore` 排除，但仍应限制本机账户和备份软件对它的访问。不要把该文件粘贴到 Issue、日志或公开仓库。

### 支持范围

项目使用常见的 OpenAI Chat Completions 请求格式，但不同兼容服务对 `thinking`、`response_format`、`frequency_penalty` 等参数的支持并不一致。服务返回 HTTP 400 且明确指出不支持某个参数时，客户端会记录警告、移除对应参数并重试。

未配置 API Key 时仍可完成：

- 扫描和导入聊天记录；
- 本地消息分段；
- 统计人格 Markdown；
- 规则记忆提取；
- 关键词检索；
- 本地哈希向量索引。

未配置 API Key 时不能完成人格/记忆的 AI 蒸馏、候选回复或自动回复决策。

## 构建人格与记忆

### 总人格：本地统计

进入「人格蒸馏」，点击「重新生成统计人格」。此过程不调用外部 API，会统计句长、常用词、标点、提问率、表情、回复节奏和不同关系中的表达差异，并把 Markdown 写入 `memory/persona/`。

### 总人格：AI 证据分层蒸馏

配置模型后，可以启动总人格 AI 蒸馏。流程参考 Chat2AI 的证据分层思路：

1. **反应配对**：把每条本人发言与 7 天内最近两条对方发言配对，只分析本人的反应，对方内容仅作为语境。
2. **脱敏**：替换 URL、邮箱、手机号、IP、文件路径、@ 提及、长 ID 和引用头中的昵称。可在 `memory/persona/redact_terms.txt` 增加自定义敏感词。
3. **近期分层采样**：按近期、中期和更早年份分配样本，并对重复内容去重和按时间衰减加权。
4. **MAP 观察**：分批提取表达、情绪、社交、推理、冲突、关心和情境特征，同时保留反例。
5. **SYNTHESIS 综合**：把观察、本地统计和用户纠错合并为结构化人格档案。
6. **结果校验**：再次过滤敏感信息和大段原句泄漏。

证据等级用于控制结论强度：

| 等级 | 含义 | 用法 |
| --- | --- | --- |
| T1 | 近 90 天、跨场景重复出现 | 可影响当前硬规则 |
| T2 | 一年内或跨年度稳定出现 | 作为稳定底色 |
| T3 | 只出现在单一时期或情境 | 仅作为情境规则 |
| T4 | 模型推断 | 必须保留不确定性 |

主要输出包括：

```text
memory/persona/
├── llm_persona.md
├── profile.json
├── style_stats.json
├── corrections.json
├── redact_terms.txt
└── history/
```

旧版结果会归档到 `history/`。总人格、结构化档案、纠错以及其他人格 Markdown 都可以直接在网页中查看。

### 时期人格

总人格蒸馏会在 `profile.json` 中生成 `period_personas`。在对话和自动回复页面选择 `current` 或某个历史时期后，系统只注入对应时期的表达、情绪、关系姿态和避免时代错位的规则，避免把现在的口癖直接套到过去。

### 会话子人格与状态人格

「聊天分层人格」针对“参考风格会话 × 时期”执行：

- 每个聊天时期自动切成 `1–10` 个状态片段。
- 每个片段最多连续 `100` 条消息。
- 当一个时期超过 `1000` 条消息时，使用均匀分布的窗口覆盖整个时期，并记录实际覆盖数量。
- 每个片段由模型根据真实对话自行命名和分类，例如项目协作、严肃讨论、轻松接梗、亲密互动等；类别不写死。
- 片段结果综合为该聊天时期的会话子人格，同时保留每个状态人格的独立 Markdown 和结构化 JSON。

可以只蒸馏当前聊天，也可以批量蒸馏全部聊天和全部时期。API 并发可设置为 `1–1000`，但实际并发还受任务数量限制：单个聊天最多只有 10 个状态片段，高并发主要用于批量任务。设置过高可能触发服务商限流、快速消耗额度或占满本机连接。

结果保存在 `memory/conversation_personas/`，元数据同时写入 SQLite。网页「人格蒸馏」页面可查看：

- 所选时期的总人格信息；
- 会话子人格完整 Markdown；
- 每个状态人格的 Markdown 与 JSON；
- 来源消息数量、覆盖数量和时间范围；
- 当前蒸馏任务进度与错误。

### 记忆

「记忆检索」页面提供两条生成路径：

- **规则提取记忆**：从对话片段中离线提取候选记忆。
- **LLM 蒸馏记忆**：调用模型把对话片段压缩成长期记忆。

每条记忆保留来源对话片段和消息引用，可人工通过、拒绝、编辑或删除。生成式记忆可能出错，建议在用于真实自动回复前审核高重要度内容。

### 检索模式

| 模式 | 联网 | 特点 |
| --- | --- | --- |
| 关键词 | 否 | 使用 FTS5，必要时回退到 LIKE；直接、可解释 |
| 本地哈希向量 | 否 | 512 维、无需模型服务，适合离线语义近似 |
| API Embedding | 是 | 使用配置的 Embedding 模型，通常语义质量更高 |

启用向量模式后，需要在「记忆检索」中构建索引。索引对象默认包括对话片段和记忆；修改模式或模型后应重新构建。

## 对话调试

「对话调试」不会自动发送 QQ 消息，适合先检查人格路由和输出：

1. 选择参考风格会话。
2. 选择时期。
3. 输入对方刚发来的内容；也可以提供额外上下文。
4. 选择是否开启深度思考。
5. 生成候选回复。
6. 查看引用的人格、记忆、对话片段和模型轨迹。
7. 确认无误后，可手动发送到当前明确选择的 SnowLuma 目标。

候选数量默认为 3，可配置为 `1–5`。参考风格会话与 SnowLuma 实际发送目标是两个独立选择，系统不会验证两者是否一致，因此可以故意使用另一个聊天的说话风格。

## 接入 SnowLuma

[SnowLuma](https://github.com/SnowLuma/SnowLuma) 是独立第三方项目。Another Me 不通过截图或视觉识别判断 QQ 界面，而是读取 SnowLuma 的 OneBot HTTP API 和 WebSocket 事件流。

### 1. 安装并启动 SnowLuma

1. 从 [SnowLuma Releases](https://github.com/SnowLuma/SnowLuma/releases) 下载适合系统的发行版。
2. 启动并登录 QQ NT。
3. 解压 SnowLuma，在其目录运行 `launcher.bat`。
4. 按 SnowLuma WebUI 的提示加载 QQ 进程和账号。
5. 确认该账号同时启用了 OneBot HTTP Server 与 WS Server。

常见默认地址为：

```text
HTTP  http://127.0.0.1:3000/
WS    ws://127.0.0.1:3001/
```

端口、路径和 access token 以 SnowLuma 的 `config/onebot_*.json` 为准。Another Me 会读取配置，不需要在网页重复填写 token。

### 2. 让 Another Me 找到 SnowLuma

发现顺序如下：

1. 环境变量 `SNOWLUMA_DIR` 指向的目录。
2. 项目根目录下名称匹配 `SnowLuma-v*-win-x64` 的最新目录。
3. 兼容默认路径 `SnowLuma-v1.14.0-win-x64`。

推荐把 SnowLuma 放在项目外，并用环境变量指定：

```powershell
$env:SNOWLUMA_DIR = "D:\Tools\SnowLuma-v1.14.0-win-x64"
python run.py
```

如果 SnowLuma 目录中有多个 `onebot_<账号>.json`，默认读取文件名排序后的第一个。可显式选择账号：

```powershell
$env:SNOWLUMA_DIR = "D:\Tools\SnowLuma-v1.14.0-win-x64"
$env:SNOWLUMA_ACCOUNT = "123456789"
python run.py
```

`SNOWLUMA_ACCOUNT` 只填写账号数字，不包含 `onebot_` 前缀或 `.json` 后缀。

### 3. 验证连接

打开「系统设置」或「自动回复」，检查：

- SnowLuma 配置已发现；
- HTTP Action 接口可用；
- WebSocket 事件流已连接；
- QQ 账号处于就绪状态；
- 好友列表或群列表能够加载。

更完整的接口依据、配置格式和 SnowLuma v1.14.0 行为见 [SnowLuma OneBot 接口研究](docs/snowluma-v1.14.0-onebot-interface.md)。

## 全自动回复

### 开启前的选择

在「自动回复」页面必须手动选择：

1. **目标类型**：私聊或群聊。程序不会自动猜测。
2. **实际 QQ 目标**：SnowLuma 好友列表中的一个用户，或群列表中的一个群。
3. **参考风格会话**：从导入记录中选择一个聊天，用于人格和说话方式。
4. **时期**：当前人格或某个历史时期。
5. **深度思考**：是否向模型请求更强推理模式。

SnowLuma 提供的是账号级消息流，不提供可靠的“QQ 桌面当前打开聊天”接口。因此 Another Me 不检测聊天栏是否切换，也不会因判断聊天栏切换而自动停止。自动回复何时停止由用户手动控制；它始终只监听和发送到网页中明确选择的目标。

### 决策流程

启用后，程序先拉取所选目标的最近历史并建立基线。基线中的旧消息只用于上下文，不会触发补回。之后每次收到该目标的新消息时：

1. 读取目标聊天最新可配置的 N 条真实消息。
2. 标记哪些消息由当前 QQ 账号发出。
3. 在群聊中解析 OneBot `at` 消息段，识别是否明确 @ 当前账号。
4. 根据所选时期、参考会话、状态人格和分层检索结果构建输入。
5. 让模型选择 `reply`、`ignore` 或 `wait`，并给出文本、延迟、置信度与风险等级。
6. 执行置信度、内容长度、风险、重复、连续发送和十分钟窗口检查。
7. 等待计划延迟，再次检查连接、频率、重复和风险，然后发送。

在群聊中，模型还可以返回 `quote_message_id` 或 `mention_user_id`。只有当前已知上下文中的消息 ID 和非本人发送者 ID 会被接受，模型虚构或越界的 ID 会被丢弃。这样可以主动引用某人的消息或 @ 某人，同时限制错误指向。

### 延迟期间收到新消息

- **私聊**：取消尚未发送的计划，合并新消息后重新判断。
- **群聊**：保留原发送计划，不因群内持续出现新消息而反复改判。

这是有意的模式差异：私聊的新消息通常直接改变对方意图，而群聊中的后续消息可能来自其他成员。

### 重复抑制与接梗复读

重复抑制不使用“呜、嗯、好”等固定中文短句表，也不针对六字以内文本写死冷却。系统采用与语言无关的文本标准化和相似度比较：

- 比较最近若干条自动回复；
- 完全重复或达到相似度阈值时，要求模型换一种表达；
- 重试后仍重复，则本轮等待；
- 发送前再次复核，防止延迟期间状态变化造成重复。

当当前语境确实在玩复读、模仿或固定节奏梗时，模型可以明确返回 `repetition_mode=echo` 和原因，在配置的连续次数内允许重复。没有上下文理由的普通重复不能借此绕过拦截。

### 默认安全边界

| 边界 | 私聊 | 群聊 |
| --- | ---: | ---: |
| 回复置信度下限 | `0.52` | `0.74` |
| 两次自动发送最小间隔 | `12 秒` | `25 秒` |
| 单次回复最大长度 | `500 字符` | `500 字符` |
| 模型可请求的最长延迟 | `120 秒` | `120 秒` |

此外默认连续自动发送上限为 4 次，十分钟滑动窗口上限为 8 次。两项都可在设置中修改。对方再次发言后，连续自动发送计数会回到新的互动轮次；十分钟滑动窗口只统计成功发送。

命中高风险输入或输出时，本轮会被拦截。发送失败或发送前风险复核失败等严重错误可能停止自动回复；SnowLuma 暂时断线时则进入等待重连，不会离线发送。

## 深度思考与模型轨迹

「对话调试」和「自动回复」都提供深度思考开关：

- `provider=openai` 时，请求使用 `reasoning_effort=high`。
- 其他兼容服务尝试发送 `thinking: {"type": "enabled"}`。
- 服务商不支持该参数时，客户端会降级并在轨迹中记录警告。

模型轨迹页面可查看：

- 去除 API Key 后的完整请求 URL 与请求体；
- 完整系统输入和用户输入；
- 服务商原始 JSON 响应；
- 最终可见输出；
- 服务商显式返回的 `reasoning_content` 或 `reasoning`；
- Token 用量、耗时、重试和降级警告；
- 自动回复的决策、置信度、风险、计划延迟及最终状态。

> [!NOTE]
> “深度思考”是否真正启用、以及是否返回可见推理内容，取决于模型和服务商。项目只能展示接口实际返回的数据，不能恢复服务商未返回的隐藏思维链。完整输入、输出和显式推理可能包含私人聊天内容，请勿公开截图或日志。

自动回复轨迹保存在当前进程内用于界面检查，重启服务后不应将其视为长期审计记录。

## 配置参考

配置保存在 `runtime/settings.json`，通常应通过网页修改。下面列出当前主要字段、默认值与后端允许范围。

### 模型与检索

| 字段 | 默认值 | 范围/说明 |
| --- | --- | --- |
| `provider` | `openai_compatible` | `openai` 会使用 OpenAI 推理参数；其他值按兼容接口处理 |
| `base_url` | `https://api.deepseek.com/v1` | Chat Completions 服务地址 |
| `api_key` | 空 | 聊天模型密钥，明文保存在本机 |
| `chat_model` | `deepseek-chat` | 聊天与蒸馏模型名称 |
| `candidate_count` | `3` | 候选回复数量，`1–5` |
| `max_context_messages` | `30` | 通用提示词历史消息上限，`1–200` |
| `chat_context_messages` | `30` | 实时聊天语境最新 N 条，`1–200` |
| `embedding_mode` | `off` | `off`、`local` 或 `api` |
| `embedding_enabled` | `false` | 旧配置兼容字段；新配置优先读取 `embedding_mode` |
| `embedding_model` | `text-embedding-3-small` | API Embedding 模型或索引模型标识 |
| `embedding_base_url` | 空 | 留空时使用 `base_url` |
| `embedding_api_key` | 空 | 留空时使用 `api_key` |
| `hierarchical_state_results` | `5` | 状态人格范围检索条数，`1–20` |
| `hierarchical_period_results` | `5` | 会话时期范围检索条数，`1–20` |

### 人格蒸馏

| 字段 | 默认值 | 范围/说明 |
| --- | --- | --- |
| `conversation_persona_api_concurrency` | `4` | 会话与状态人格蒸馏共享并发，`1–1000` |
| `timezone` | `Asia/Shanghai` | 当前保留的时区设置 |

### 自动回复

| 字段 | 默认值 | 范围/说明 |
| --- | ---: | --- |
| `max_consecutive_auto_sends` | `4` | 连续自动发送上限，`1–100` |
| `max_auto_sends_per_10_minutes` | `8` | 十分钟滑动窗口内成功发送上限，`1–1000` |
| `auto_reply_repeat_history` | `10` | 重复检查读取的最近自动回复数，`1–50` |
| `auto_reply_repeat_similarity` | `0.88` | 相似重复阈值，`0.5–1.0` |
| `auto_reply_repeat_retries` | `1` | 检测到重复后要求模型改写的次数，`0–3` |
| `auto_reply_repetition_max_consecutive` | `2` | 明确接梗复读允许的连续次数，`0–10` |
| `auto_reply_frequency_penalty` | `0.5` | 传给支持该参数的模型，`0.0–2.0` |
| `auto_reply_presence_penalty` | `0.2` | 传给支持该参数的模型，`0.0–2.0` |

### 环境变量

| 变量 | 用途 |
| --- | --- |
| `ANOTHER_ME_DATA` | 指定聊天导出目录；`--data` 可在单次启动时覆盖 |
| `SNOWLUMA_DIR` | 指定 SnowLuma 安装目录 |
| `SNOWLUMA_ACCOUNT` | 在多个 `onebot_<账号>.json` 中选择账号 |

直接编辑 `settings.json` 后应重启服务或在网页重新保存设置，避免当前运行中的任务仍使用旧值。

## 数据与目录结构

```text
Another-Me/
├── run.py                       # 服务启动入口
├── run.bat                      # Windows 快速启动
├── import_all.py                # 命令行全量导入
├── app/
│   ├── api.py                   # REST API 路由与业务编排
│   ├── auto_reply.py            # 自动回复状态机、延迟、限流和风控
│   ├── config.py                # 路径、默认设置与本地配置
│   ├── conversation_persona.py  # 会话/状态人格蒸馏与 70:30 检索
│   ├── db.py                    # SQLite schema 与数据访问
│   ├── distill.py               # 总人格证据分层蒸馏
│   ├── importer.py              # QQ 导出导入器
│   ├── indexer.py               # FTS、哈希向量和 API 向量索引
│   ├── llm.py                   # OpenAI 兼容 LLM 客户端与调用轨迹
│   ├── memory.py                # 记忆提取、蒸馏与审核
│   ├── persona.py               # 本地人格统计和 Markdown 生成
│   ├── prompt.py                # 人格路由、提示词、输出解析与风险检查
│   ├── retrieval.py             # 最近上下文和混合检索
│   ├── segmenter.py             # 对话片段生成
│   ├── snowluma.py              # SnowLuma OneBot HTTP / WebSocket 适配器
│   └── qce/                     # QQ Chat Exporter 格式解析
├── prototype-ui/                # 当前主网页界面
├── web/                         # 旧版网页界面，对应 /legacy/
├── docs/                        # 接口研究与扩展文档
├── tests/                       # Python 与前端回归测试
├── vendor/                      # Windows 旧版 UI Automation 兼容依赖
├── data/                        # 私密聊天导出，不进入 Git
├── memory/                      # 生成的人格与记忆，不进入 Git
└── runtime/                     # 数据库、设置和运行状态，不进入 Git
```

### 可删除与不可随意删除的数据

- `runtime/another_me.db`：主数据库。删除后需要重新导入、分段、提取记忆和构建索引。
- `runtime/settings.json`：模型配置和 API Key。删除后恢复默认设置。
- `memory/`：生成的人格、人物、群组和会话人格 Markdown。可重新生成，但 AI 蒸馏会再次消耗额度。
- `data/`：原始导出。数据库重建需要它，建议单独加密备份。

运行时写入 SQLite WAL 文件属于正常现象。复制数据库备份前应先停止 Another Me，以避免只复制主文件而遗漏尚未合并的 WAL 数据。

## REST API

HTTP 服务同时托管静态前端和 JSON API。所有 API 都位于 `/api/`，目前面向本地界面使用，尚未承诺稳定的公共版本兼容性。

### 系统与设置

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/health` | 健康检查和版本 |
| `GET` | `/api/stats` | 数据库与导入统计 |
| `GET` | `/api/settings` | 获取掩码后的设置 |
| `POST` | `/api/settings` | 保存设置 |
| `POST` | `/api/settings/test` | 测试聊天模型连接 |

### 导入与会话

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/scan` | 扫描数据目录 |
| `POST` | `/api/import/start` | 启动导入 |
| `POST` | `/api/import/cancel` | 请求取消导入 |
| `GET` | `/api/import/status` | 导入进度 |
| `GET` | `/api/import/archives` | 导出压缩包列表 |
| `GET` | `/api/conversations` | 搜索/列出会话 |
| `GET` | `/api/conversations/{id}` | 会话详情 |
| `GET` | `/api/conversations/{id}/messages` | 分页读取消息 |
| `POST` | `/api/conversations/{id}/segment` | 重新生成对话片段 |

### 回复、人格与记忆

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `POST` | `/api/reply/generate` | 生成候选回复和模型轨迹 |
| `GET` | `/api/persona/files` | 读取总人格 Markdown/JSON |
| `POST` | `/api/persona/rebuild` | 重建统计人格或 LLM 精炼人格 |
| `GET/POST` | `/api/persona/corrections` | 读取或保存人工纠错 |
| `POST` | `/api/distill/persona` | 启动总人格证据分层蒸馏 |
| `GET` | `/api/distill/status` | 总人格蒸馏进度 |
| `GET` | `/api/conversation-personas` | 列出会话时期人格 |
| `GET` | `/api/conversation-personas/{id}` | 获取会话/状态人格完整详情 |
| `POST` | `/api/conversation-personas/distill` | 启动会话分层人格蒸馏 |
| `POST` | `/api/retrieval/hierarchical` | 执行状态 70% + 时期 30% 检索 |
| `GET` | `/api/memories` | 搜索/筛选记忆 |
| `GET/PUT/DELETE` | `/api/memories/{id}` | 读取、修改或删除记忆 |
| `POST` | `/api/memories/{id}/review` | 审核记忆 |
| `POST` | `/api/memories/extract` | 规则提取记忆 |
| `POST` | `/api/memories/distill` | LLM 蒸馏记忆 |

### SnowLuma、自动回复与向量

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/snowluma/status` | SnowLuma 配置和连接状态 |
| `GET` | `/api/snowluma/targets?type=private|group` | 获取好友或群列表 |
| `GET` | `/api/snowluma/snapshot` | 获取明确目标的消息快照 |
| `POST` | `/api/snowluma/send` | 向明确目标手动发送 |
| `POST` | `/api/auto-reply/start` | 启动单目标自动回复 |
| `POST` | `/api/auto-reply/stop` | 手动停止自动回复 |
| `GET` | `/api/auto-reply/status` | 自动回复状态和轨迹摘要 |
| `GET` | `/api/auto-reply/traces/{id}` | 单次模型调用完整详情 |
| `POST` | `/api/embed/test` | 测试向量配置 |
| `POST` | `/api/embed/build` | 构建向量索引 |
| `GET` | `/api/embed/status` | 索引任务进度 |
| `GET` | `/api/embed/stats` | 索引数量和模型统计 |

示例：

```powershell
Invoke-RestMethod http://127.0.0.1:8730/api/health

Invoke-RestMethod `
  -Method Post `
  -Uri http://127.0.0.1:8730/api/retrieval/hierarchical `
  -ContentType 'application/json' `
  -Body '{"conversation_id": 1, "period": "current", "query": "现在该怎么回复"}'
```

服务默认仅监听 `127.0.0.1`，没有登录、权限或 CSRF 保护。不要在不受信任的局域网或公网直接暴露；如需远程访问，应在前面增加认证、TLS 和访问控制。

## 测试

运行 Python 测试：

```powershell
python -m unittest discover -s tests -p 'test_*.py' -v
```

运行前端轮询回归测试和 JavaScript 语法检查：

```powershell
node tests/test_live_ui_polling.js
node --check prototype-ui/live-app.js
```

测试会覆盖自动回复状态机、私聊延迟重判、群聊延迟行为、重复抑制、十分钟限流、SnowLuma 消息转换、@ 本人识别、会话人格拆分/检索、LLM 参数降级和前端轮询状态保持等关键路径。

## 隐私与安全

这是一个处理高度敏感聊天数据的本地应用。请先理解数据流：

- 导入、SQLite 存储、统计人格、规则记忆和本地检索在本机完成。
- 启动服务本身不会把聊天记录上传到项目作者的服务器。
- 使用模型 API 时，必要的脱敏样本、人格、检索内容和当前上下文会发送给你配置的模型服务商。
- 开启 QQ 自动回复后，所选目标最新 N 条必要消息会进入模型输入。
- 使用 API Embedding 时，待向量化文本会发送给 Embedding 服务商；本地哈希模式不会。

公开仓库的 `.gitignore` 已排除：

```text
runtime/       # 数据库、设置、API Key
data/          # 原始聊天导出
memory/        # 生成的人格和记忆
*.db / *.zip / *.log
SnowLuma*/     # 本地发行包、账号配置和 token
.env* / *.key / *.secret
```

仍建议在提交前执行：

```powershell
git status --short
git diff --cached --stat
git ls-files runtime data memory
```

最后一条命令正常情况下不应列出任何文件。`.gitignore` 不能移除已经被 Git 跟踪的敏感文件，也不能保护聊天内容不被模型服务商处理；提交与调用 API 前都应自行复核。

自动回复的风险关键词和阈值只是最后一道保护，不是完整的内容安全系统。不要把项目用于金融承诺、身份验证、医疗决策、合同确认、隐私授权或其他不可逆操作。

## 常见问题

### 启动后不是 8730 端口

`run.py` 会从首选端口开始查找可用端口，最多继续尝试 49 个端口。以终端打印的“控制台地址”为准，或先关闭占用进程再重新启动。

### 页面能打开，但模型提示没有 API Key

进入「系统设置」填写 Base URL、API Key 和模型名，先测试连接再保存。确认 `runtime/settings.json` 已创建，并检查当前 Windows 用户是否对项目目录有写权限。

### API 返回 HTTP 400 或模型不支持 thinking

查看「模型轨迹」中的响应和降级警告。某些兼容服务不支持 JSON mode、`thinking`、惩罚参数或 `max_tokens`；客户端会对可识别的不兼容参数尝试降级，但无法修复模型名、额度、区域或服务商协议错误。

### SnowLuma 显示未配置

检查：

1. `SNOWLUMA_DIR` 是否指向包含 `config/` 的发行版根目录。
2. `config/onebot_<账号>.json` 是否存在。
3. `SNOWLUMA_ACCOUNT` 是否只包含账号数字，并与文件名一致。
4. OneBot HTTP Server 和 WS Server 是否都已启用。

### SnowLuma 已启动，但无法连接

- 确认 QQ NT 已登录并已被 SnowLuma 加载。
- 检查 SnowLuma 控制台/WebUI 的实际端口和错误。
- 检查 3000/3001 是否被其他程序占用。
- 不要混用 HTTP 和 WebSocket 的 access token；Another Me 会分别从配置读取。
- 若修改过 OneBot 配置，重启 SnowLuma 和 Another Me。

### 自动回复开启后没有回复旧消息

这是预期行为。开启时读取到的已有消息会成为历史基线，不会触发补回；只有之后收到的新消息才进入自动决策。

### 自动回复决定不发送

在「模型轨迹」中检查具体原因，常见情况包括：

- 模型选择了 `ignore` 或 `wait`；
- 置信度低于私聊 `0.52` 或群聊 `0.74`；
- 输入或输出命中高风险规则；
- 回复为空、超过 500 字符或与近期自动回复过于相似；
- 连续发送上限或十分钟滑动窗口已满；
- SnowLuma 暂时不可用，正在等待重连。

### 群聊里的 @ 显示 QQ 号，系统知道是不是 @ 自己吗

知道。系统使用 SnowLuma 当前账号 ID 和 OneBot `at` 消息段判断 `@我`、`@其他成员` 或 `@全体`，并单独标记每条消息是否由自己发出。它不依赖昵称、消息在界面左右的位置，也不会只凭正文中的 `@数字` 猜测。

### 切换参考风格会话后又变回去了

当前主界面会把参考风格会话、时期、目标类型、目标 ID 和深度思考选择保存在浏览器 `localStorage`，后台轮询只更新实时状态，不应覆盖用户正在操作的下拉框。若仍出现重置，先硬刷新页面并清除该站点旧缓存，再附上浏览器版本和复现步骤提交 Issue。

### 下拉框或 Markdown 阅读位置被自动刷新重置

主界面将轮询数据与交互状态分离，打开的下拉框、输入内容和滚动位置不会因常规定时状态更新而整页重建。若使用的是旧版 `/legacy/`，请先切回根路径的主界面确认。

### 人格蒸馏并发设为 1000，为什么没有 1000 个请求

该值是共享上限，不是强制请求数。单个聊天时期最多拆成 10 个状态片段；只有同时蒸馏大量聊天/时期时才可能使用更高并发，还会受到实际任务数、网络和服务商限流影响。

### 中文检索没有结果

先确认导入已完成并生成对话片段。SQLite 不支持 FTS5 trigram 时，代码会在部分路径回退到 LIKE，但检索质量和速度可能下降。向量模式开启后还必须先构建索引。

### 如何完整备份

停止 Another Me 后，备份 `data/`、`memory/` 和 `runtime/`。这三部分分别包含原始导出、蒸馏结果和数据库/设置。备份中包含私密信息与密钥，建议使用加密存储。

## 已知限制

- 当前只支持一个明确的 SnowLuma 自动回复目标，不支持同时运行多个目标或多个 QQ 账号。
- 不检测 QQ 桌面当前打开的聊天，也不会在聊天栏切换时自动停止。
- 图片、语音、视频和表情会被结构化记录，但模型尚不能理解其中的视觉或音频内容。
- 群聊是否值得插话仍依赖模型判断和固定置信度阈值，不能保证完全符合人的社交判断。
- 人格和记忆蒸馏会受到导出记录完整度、模型能力、采样覆盖和提示词的影响。
- OpenAI 兼容服务并不完全兼容，深度思考和显式推理展示因供应商而异。
- REST API 当前没有身份验证，也没有稳定版本承诺，只应在受信任本机使用。
- Windows UI Automation 控制器仍作为旧兼容模块保留，但当前自动回复主路径使用 SnowLuma，不依赖视觉识别或桌面控件。

后续方向包括多模态消息理解、多账号/多目标编排、记忆矛盾与过期管理、更细粒度的隐私策略以及稳定的 API 版本化。

## 参与开发

欢迎提交 Issue 和 Pull Request。建议流程：

```powershell
git clone https://github.com/Ink-bai5844/Another-Me.git
Set-Location .\Another-Me
git switch -c feature/your-change

python -m unittest discover -s tests -p 'test_*.py' -v
node tests/test_live_ui_polling.js
node --check prototype-ui/live-app.js
```

提交前请遵守以下约束：

- 不提交真实聊天记录、数据库、人格/记忆结果、API Key、SnowLuma 配置或 access token。
- 修复解析和自动回复逻辑时补充最小可复现测试，测试数据使用虚构身份和内容。
- 保持核心路径尽量使用标准库；新增必需依赖时说明体积、平台和维护成本。
- 修改 API 或设置字段时同步更新 README 和前端。
- 不在日志或异常信息中输出完整私聊正文和密钥。

## 许可证与致谢

本项目使用 [MIT License](LICENSE) 发布。

相关第三方项目：

- [QQ Chat Exporter](https://github.com/shuakami/qq-chat-exporter)：聊天记录导出格式来源。
- [SnowLuma](https://github.com/SnowLuma/SnowLuma)：QQ NT 接入与 OneBot 11 实现。SnowLuma 是独立项目，使用时应遵守其许可证、EULA、隐私政策和平台规则。

本项目与腾讯 QQ、QQ Chat Exporter、SnowLuma 及模型服务商均无官方隶属关系。使用者应自行承担账号安全、API 费用、数据合规和自动发送行为带来的责任。
