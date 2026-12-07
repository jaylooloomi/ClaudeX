# Agents Neuron Hands 的 Agent skills

這個資料夾集中管理本專案給 Agent（Claude Code）用的 skill。`agent-skills/` 底下每個名稱**不以 `_` 開頭**的資料夾都是可安裝的 skill：一句話安裝（[neuron-hands-install](neuron-hands-install/SKILL.md) 第 0 步）和 `install.py run`（`neuron_hands/setup.py`）都會把它們逐一複製到 `%USERPROFILE%\.claude\skills\<名稱>`，也複製一份到 `%USERPROFILE%\.agents\skills\<名稱>` 給其他 Agent 工具（決定 F），原有的先備份到 `%USERPROFILE%\.neuron-hands\install\backups`。`_drafts/` 是草稿，不會安裝。

| skill | 用途 | 會安裝 | 入口 |
| --- | --- | --- | --- |
| neuron-hands-memory | 日常使用：同步記憶、記下來、沉澱以前的對話、審查待審、查記憶、檢查狀態、停用與還原 | 會 | [neuron-hands-memory/SKILL.md](neuron-hands-memory/SKILL.md) |
| neuron-hands-install | 安裝、更新、重裝 Agents Neuron Hands（一次同意裝完全部） | 會 | [neuron-hands-install/SKILL.md](neuron-hands-install/SKILL.md) |
| memory-classification | 記憶分類規範草案（類型、領域、範圍分開；只產生供審閱的分類草案） | 不會（草稿） | [_drafts/memory-classification/SKILL.md](_drafts/memory-classification/SKILL.md) |

根目錄的 [INSTALL-AGENT.md](../INSTALL-AGENT.md) 只是指標：擁有者的一句話安裝「照裡面的 INSTALL-AGENT.md 做」會被導到 neuron-hands-install。

新增 skill：在這裡建一個資料夾，放有 frontmatter（`name` 與資料夾同名、`description`）的 `SKILL.md`；下次安裝或更新就會一起裝上，`tests/test_agent_skills.py` 會檢查它。

## 規則只有一份（決定 F，2026-12-08）

[neuron-hands-memory](neuron-hands-memory/SKILL.md) 是 Agents Neuron Hands 給 Agent 的**唯一規則來源**：怎麼查、怎麼看信任層級（[recall.md](neuron-hands-memory/recall.md)）、怎麼寫入（`propose --file`）、哪些動作可以自己跑。Agents Neuron Hands 的 MCP 伺服器已移除，完整程式保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`。**將來若再提供 MCP，它必須呼叫同樣的 Python 動作（`neuron_hands/cli.py` 的 `dispatch`，和 `neuron_hands/schema.py` 的參數形狀），並照這個 skill 的規則運作**，不另寫一套指示；掛鉤的提示也只指回這裡。

## 刻意留在別處的 Agent 文字

下面這些也是寫給 Agent 看的，但它們由程式在執行時送出或寫入，跟著程式走，所以不搬進這裡：

| 文字 | 位置 | 何時用到 |
| --- | --- | --- |
| 專案 CLAUDE.md 的 Agents Neuron Hands 區塊 | `neuron_hands/restore.py` 的 `_project_guide`（`<!-- Agents Neuron Hands begin -->`…`<!-- Agents Neuron Hands end -->`，只寫記憶庫位置與範圍） | `adapter-apply` 寫進允許清單內每個專案的 `CLAUDE.md` |
| 掛鉤提示 | `neuron_hands/hook.py`：`NOTICE_LONG`、`NOTICE_ONCE`、`RECALL_RULE`、`_recall`、`_corrections`、`_fresh`、`_alert`、`_start` 產生的 `additionalContext`／`systemMessage` | 擷取模式下 `UserPromptSubmit`、`SessionStart` 掛鉤；只放最少的事實，規則一律指回 neuron-hands-memory skill |
| 提煉者提示 | `neuron_hands/distill.py` 的 `SYSTEM`、`SCHEMA` 與 `prompt()` | 背景或排程提煉時交給提煉者 |
| 排程提煉任務的提示 | [docs/scheduled-distill.md](../docs/scheduled-distill.md)「排程任務」（`neuron_hands/setup.py` 的 `PROMPT` 逐字相同） | 「Agents Neuron Hands 排程提煉」排程任務 |
| Goal 驗收的 Agent 附錄 | [docs/tutorial-goal-acceptance.md](../docs/tutorial-goal-acceptance.md)「附錄：給 Claude 的技術細節」 | 擁有者照教學請 Claude 驗收 Goal 時 |

另外，`examples/restore/memory/skills/check-delivery/SKILL.md` 是換機還原範例記憶庫裡的**樣本資料**（記憶庫自己的 skill），不是本專案的 skill，不會被安裝。
