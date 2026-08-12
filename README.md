# Another Me · 基于聊天记录蒸馏的人格与记忆聊天系统

> 初步实现（MVP）：导入 QQ Chat Exporter 聊天记录 → 生成人格与记忆 → 网页窗口里和你对话。
> 当前版本通过本机 SnowLuma 提供手动发送与单目标全自动回复；不使用截图、视觉识别或 QQ 桌面控件。

本项目以 MIT License 发布，详见 [`LICENSE`](LICENSE)。公开仓库只包含源码、文档和测试；聊天导出、生成的人格/记忆、运行数据库、API Key、日志以及 SnowLuma 本地发行包均被 `.gitignore` 排除，不应提交到公开仓库。

## 功能一览

| 模块 | 状态 |
| --- | --- |
| QQ Chat Exporter 压缩包解析（manifest / chunks / HTML 结构） | ✅ |
| 私聊 / 群聊 / 自己 / 对方 / 群成员 / 系统事件识别 | ✅ |
| 消息分段（reply、@、图片、表情、文件、视频、转发、戳一戳、撤回） | ✅ |
| 对话分段（对方语境—自己回复—后续结果） | ✅ |
| 关键词检索（SQLite FTS5 / LIKE，支持中文） | ✅ |
| 向量检索（本地哈希 / OpenAI 兼容 embedding） | ✅ |
| 人格统计蒸馏（句长、高频词、表情、提问率、回复延迟、人物差异） | ✅ |
| 人格 / 人物 / 群画像 Markdown | ✅ |
| AI 证据分层人格蒸馏（Chat2AI 结构：配对/分层采样/MAP+SYNTHESIS） | ✅ |
| 时期人格切换（current / 历史年份） | ✅ |
| 聊天子人格 / 状态人格 AI 蒸馏与 70:30 分层检索 | ✅ |
| 纠错机制（corrections.json，对应场景优先） | ✅ |
| LLM 记忆蒸馏（历史片段 → 长期记忆） | ⏳ 预留 |
| 记忆人工审核（通过 / 拒绝 / 编辑 / 删除） | ✅ |
| 网页对话窗口（生成 3 个候选回复 + 记忆引用） | ✅ |
| SnowLuma QQ 接口（HTTP Action + WebSocket 实时事件） | ✅ |
| SnowLuma 单目标全自动回复（历史基线 / 是否回复 / 延迟 / 风控） | ✅ |

## 快速开始

```bash
# 1. 进入项目目录
cd "D:\Code\Python\Another Me"

# 2. 单独下载并启动 SnowLuma（见下方“SnowLuma QQ 接口”）

# 3. 启动 Another Me（零第三方依赖，Python 3.10+ 即可）
python run.py

# 4. 浏览器会自动打开 http://127.0.0.1:8730
```

也可以双击 `run.bat`。

### 第一步：导入聊天记录

聊天记录放在 `data/` 目录（`friend/`、`group/` 下的 zip）。
打开网页后进入「导入」页 → 点「扫描数据目录」→「开始导入」。

- 支持增量导入（按消息 ID 去重，重复导出不会重复入库）。
- 首次全量导入约 90 万条消息，通常几分钟完成，进度实时显示。
- 导入完成后会自动生成「对话片段」。

### 第二步：填写 API Key（预留接口）

进入「设置」页：

- Base URL 默认 `https://api.deepseek.com/v1`（DeepSeek）
- 也可填 OpenAI / 通义 / Moonshot 等任何 OpenAI 兼容地址
- 填好 API Key 后点「保存设置」→「测试连接」

未配置 API Key 时，系统完全离线运行，不会发起任何外部请求。

### 第三步：生成人格与记忆

- 「人格」页 → 「重新生成统计人格」：纯本地统计，立即生成 `memory/persona/*.md`
- 配置 API Key 后 → 「LLM 精炼人格」：基于统计 + 随机发言样本生成更细腻的人格
- 「人格」页 → 「聊天分层人格」：按时期为当前聊天或全部聊天生成聊天子人格和状态人格。每段最多 100 条、每个聊天时期最多 10 段；超过 1000 条时记录均匀窗口的实际覆盖率。API 并发数可设为 1–1000，所有聊天任务和状态片段共用同一个并发上限。
- 「记忆」页 → 「规则提取记忆」：本地规则生成候选记忆
- 「记忆」页 → 「LLM 蒸馏记忆」：调用模型把历史片段蒸馏为长期记忆（推荐，会联网）

### 第四步：对话

「对话」页 → 选择私聊 / 群聊 → 输入对方发来的最新消息 → 「生成候选回复」。
系统会检索相关记忆与历史片段，按你的人格生成 3 个候选，并标注用到的记忆。

## 目录结构

```text
Another Me/
├── run.py                 # 启动入口（自动打开浏览器窗口）
├── run.bat                # Windows 双击启动
├── import_all.py          # 命令行全量导入
├── app/
│   ├── config.py          # 配置与路径（API Key 保存于 runtime/settings.json）
│   ├── db.py              # SQLite schema 与数据访问
│   ├── server.py          # 零依赖 HTTP 服务器
│   ├── api.py             # REST API
│   ├── importer.py        # QQ 导出导入器
│   ├── segmenter.py       # 对话分段
│   ├── indexer.py         # 关键词 / 向量检索
│   ├── memory.py          # 记忆提取 / 审核
│   ├── persona.py         # 人格统计与 Markdown 生成
│   ├── conversation_persona.py # 聊天子人格、状态人格与 70:30 分层检索
│   ├── retrieval.py       # 混合检索
│   ├── prompt.py          # 提示词组装
│   ├── snowluma.py        # SnowLuma OneBot HTTP / WebSocket 适配器
│   ├── qq_control.py      # 旧版桌面控制兼容模块（自动回复不再使用）
│   ├── auto_reply.py      # 自动回复状态机、去重、延迟、风控与熔断
│   └── llm.py             # OpenAI 兼容 LLM 客户端
├── app/qce/               # QQ Chat Exporter 解析（manifest/chunk/HTML）
├── web/                   # 网页控制台（对话/导入/记忆/人物/人格/设置）
├── data/                  # 你的聊天记录（friend/ group/ 压缩包）
├── memory/                # 生成的人格与记忆 Markdown（可人工修改）
└── runtime/               # SQLite 数据库与设置（可删除重建）
```

## SnowLuma QQ 接口

SnowLuma 是独立的第三方项目，不随本仓库分发。请从 [SnowLuma 官方仓库](https://github.com/SnowLuma/SnowLuma) 或其发行页下载与你系统匹配的版本，并将解压后的目录配置到本机。「QQ 接口」页通过 OneBot HTTP / WebSocket 读取和发送 QQ 消息：

1. 启动 QQ NT 并登录，然后双击 `SnowLuma-v1.14.0-win-x64\launcher.bat`。首次使用需要按 SnowLuma WebUI 提示完成加载；确保账号的 OneBot HTTP Server 和 WebSocket Server 已启用。
2. Another Me 自动读取 `config/onebot_*.json` 中已配置的 HTTP / WebSocket 地址和各自 access token。默认端口通常是 HTTP `3000`、WebSocket `3001`，若你在 SnowLuma 中改过端口，无需在 Another Me 里重复填写。
3. 在「QQ 接口」页手动选择实际目标是「私聊」还是「群聊」，再从 SnowLuma 返回的好友或群列表中选择**一个明确目标**。SnowLuma 没有“QQ 当前打开聊天”的接口，因此不会尝试猜测或检测桌面聊天栏。
4. “实际 QQ 目标”和“参考风格会话”彼此独立：可以故意使用另一段聊天的风格，但自动回复只监听、只发送到明确选择的 SnowLuma 目标。
5. 打开“启用”时，程序先调用 `get_friend_msg_history` / `get_group_msg_history` 读取最近历史并建立基线，已有消息不会触发补回；之后只处理该目标的实时 WebSocket 新消息。
6. 断线时开关保持启用但进入“等待重连”，不会离线发送；重连后补拉的历史只用于重建基线，不会触发迟到回复。是否正常停止由用户手动控制。
   私聊在延迟发送期间收到新消息会取消原计划并重新判断；群聊保留原计划，不会因群内新消息反复改判。
7. 模型自行决定 `reply / ignore / wait`、延迟、文本、置信度和风险等级。群聊还可选择引用当前目标的一条已知消息或 @ 当前目标的一名已知成员；模型提供的未知 ID 会被丢弃。群聊输入中的 OneBot `at` 段会按当前 SnowLuma 账号 ID 标记为“明确 @ 我”“@ 其他成员”或“@ 全体”；每条消息也会明确标记是否由当前账号自己发出，不会仅凭昵称、显示位置或正文中的 `@数字` 猜测。
8. 在「对话」页点击“发送到所选 QQ”，同样会通过 SnowLuma 向当前明确选择的目标发送。LLM 文本使用显式 OneBot `text` segment，避免被解析为 CQ 指令。
9. 自动回复的真实语境是当前 SnowLuma 目标最新的可配置 N 条消息；连续自动发送上限和通用重复抑制参数也可在「设置」页修改。重复抑制只比较最近自动回复的标准化文本，不使用任何中文固定词表；完全重复或达到相似度阈值时会要求模型换一种表达，仍重复则本轮等待。若模型根据当前语境明确判断正在接梗、模仿或玩复读节奏，可使用 `repetition_mode=echo` 在设置的连续次数内放行；普通重复不能借此绕过拦截。

聊天分层人格并发说明：单个聊天最多只有 10 个状态片段，因此设置为 1000 不会让单聊产生 1000 个同时请求；批量选择多个聊天或多个时期时，高并发才会被充分利用。请按模型服务商的速率限制和账户额度设置，过高可能收到限流响应。

安全与隐私：

- access token 只在进程内用于 `Authorization: Bearer`，不会返回到浏览器、显示在状态卡或写入日志。
- 参考聊天的标题和人物标识不会注入当前回复。完成聊天分层人格蒸馏后，系统会按“状态范围 70% + 聊天时期范围 30%”提供脱敏参考，并明确禁止把来源身份、私事或关系事实套到当前 QQ 对象。
- SnowLuma 连接和自动回复日志只记录连接、动作、字数与原因类别，不记录收到的完整消息。
- 具体接口依据与源码引用见 `docs/snowluma-v1.14.0-onebot-interface.md`。

## 技术说明

- 核心运行**零第三方依赖**（Python 标准库），便于在任何机器上直接跑。
- 数据存储在本地 SQLite（`runtime/another_me.db`），支持 FTS5 全文检索。
- 原始 HTML 消息完整保留（`raw_messages`），`parser_version` 留待未来重新解析。
- 所有记忆均可追溯到来源消息 / 对话片段，支持人工审核，避免错误记忆污染人格。
- 向量检索默认关闭；配置 embedding 接口后开启（`settings.json` 中 `embedding_enabled`）。

## 隐私

- 所有聊天记录仅在本机解析、存储。
- 未配置 API Key 时零联网。
- LLM 精炼 / 蒸馏时仅发送统计摘要与必要片段（见「人格」「记忆」页提示）。
- 全自动回复开启后，会把所选 SnowLuma 目标最新 N 条必要上下文、已蒸馏的人格 Markdown 和脱敏的分层检索参考发送给你配置的模型接口，用于判断状态、是否回复和生成文本。

## 后续规划（未实现）

1. QQ 图片、语音、表情等多模态内容理解。
2. 多 SnowLuma / 多 QQ 账号的显式账号选择。
3. 记忆矛盾检测、过期与版本管理。
# 人格与记忆系统（README 更新：AI 蒸馏）

## AI 蒸馏（证据分层）—— 参考 Chat2AI 结构

「人格」页新增 **AI 蒸馏人格（证据分层）** 按钮，实现 Chat2AI 的同款蒸馏流水线：

1. **配对**：把每条你的发言与「7 天内最近两条对方发言」配对为 `peer_before → owner_reply`，只分析你的反应，对方发言仅作语境。
2. **脱敏**：URL / 邮箱 / 手机号 / IP / 路径 / @提及 / 长 ID / 引用头中的对方昵称，统一替换为占位符；`memory/persona/redact_terms.txt` 可追加自定义词。
3. **近期分层采样**：按 45%（近90天）/ 25%（91-365天）/ 30%（更早年份均衡）配额，去重（同句+同语境只留最近 4 个变体），按半衰期加权。
4. **分批观察（MAP）**：每批样本交给模型产出观察（表达/情绪/社交/推理/冲突/关心/情境 + 证据等级 T1-T4 + 反例）。
5. **综合档案（SYNTHESIS）**：合并观察 + 本地聚合统计 + 你的纠错，生成 JSON 人格档案（identity / personality / mental_models / decision_heuristics / expression_engine / emotional_logic / context_modes / conversation_dynamics / period_personas / time_evolution / response_examples / response_policy…）。
6. **脱敏校验**：档案再次过滤敏感信息和原句泄漏。
7. **输出**：`memory/persona/llm_persona.md`（证据分层版）+ `profile.json` + `style_stats.json`，旧版自动存档到 `memory/persona/history/`。

### 证据等级

- T1：近90天跨场景重复 → 决定当前硬规则
- T2：一年内/跨年度重复 → 稳定底色
- T3：单一时期/情境 → 只能作情境规则
- T4：模型推断 → 必须保留不确定性

### 时期切换

蒸馏完成后，「对话」页输入框旁会出现「时期」下拉框（current / 2021-2022 / 2023…），
选择后会按该时期人格生成回复，且不会把现在的口癖倒灌进过去。

### 纠错

「人格」页下方「纠错」编辑框（`memory/persona/corrections.json`）：
明确的纠错在对应场景优先级最高，会注入蒸馏综合阶段与每次回复的提示词。

### 隐私

- 蒸馏仅发送脱敏后的样本（对方发言只作为语境），聚合统计不落明文。
- 未配置 API Key 时不会发起任何请求。
- 生成的档案不含原句、对方昵称、账号、链接等。
