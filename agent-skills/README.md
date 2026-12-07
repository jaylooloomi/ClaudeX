# ClaudeX 的 Agent skills

這個資料夾集中管理本專案給 Agent（Claude Code）用的 skill。`agent-skills/` 底下每個名稱**不以 `_` 開頭**的資料夾都是可安裝的 skill：一句話安裝（[claudex-install](claudex-install/SKILL.md) 第 0 步）和 `install.py run`（`claudex/setup.py`）都會把它們逐一複製到 `%USERPROFILE%\.claude\skills\<名稱>`，原有的先備份到 `%USERPROFILE%\.claudex\install\backups`。`_drafts/` 是草稿，不會安裝。

| skill | 用途 | 會安裝 | 入口 |
| --- | --- | --- | --- |
| claudex-memory | 日常使用：同步記憶、記下來、沉澱以前的對話、審查待審、查記憶、檢查狀態、停用與還原 | 會 | [claudex-memory/SKILL.md](claudex-memory/SKILL.md) |
| claudex-install | 安裝、更新、重裝 ClaudeX（一次同意裝完全部） | 會 | [claudex-install/SKILL.md](claudex-install/SKILL.md) |
| memory-classification | 記憶分類規範草案（類型、領域、範圍分開；只產生供審閱的分類草案） | 不會（草稿） | [_drafts/memory-classification/SKILL.md](_drafts/memory-classification/SKILL.md) |

根目錄的 [INSTALL-AGENT.md](../INSTALL-AGENT.md) 只是指標：擁有者的一句話安裝「照裡面的 INSTALL-AGENT.md 做」會被導到 claudex-install。

新增 skill：在這裡建一個資料夾，放有 frontmatter（`name` 與資料夾同名、`description`）的 `SKILL.md`；下次安裝或更新就會一起裝上，`tests/test_agent_skills.py` 會檢查它。

## 刻意留在別處的 Agent 文字

下面這些也是寫給 Agent 看的，但它們由程式在執行時送出或寫入，跟著程式走，所以不搬進這裡：

| 文字 | 位置 | 何時用到 |
| --- | --- | --- |
| MCP 指示 | `claudex/mcp.py` 的 `INSTRUCTIONS`、`CAPTURE_INSTRUCTIONS`、`READ_ONLY_INSTRUCTIONS` | MCP 伺服器初始化時交給 Claude（依擷取、唯讀模式選用） |
| 專案 CLAUDE.md 的 ClaudeX 區塊 | `claudex/restore.py` 的 `GUIDE`（唯讀時是由它衍生的 `READ_ONLY_GUIDE`；`<!-- ClaudeX begin -->`…`<!-- ClaudeX end -->`） | `adapter-apply` 寫進允許清單內每個專案的 `CLAUDE.md` |
| 掛鉤提示 | `claudex/hook.py`：`NOTICE_LONG`、`NOTICE_ONCE`、`_corrections`、`_fresh`、`_alert`、`_start` 產生的 `additionalContext`／`systemMessage` | 擷取模式下 `UserPromptSubmit`、`SessionStart` 掛鉤 |
| 提煉者提示 | `claudex/distill.py` 的 `SYSTEM`、`SCHEMA` 與 `prompt()` | 背景或排程提煉時交給提煉者 |
| 排程提煉任務的提示 | [docs/scheduled-distill.md](../docs/scheduled-distill.md)「排程任務」（`claudex/setup.py` 的 `PROMPT` 逐字相同） | 「ClaudeX 排程提煉」排程任務 |
| Goal 驗收的 Agent 附錄 | [docs/tutorial-goal-acceptance.md](../docs/tutorial-goal-acceptance.md)「附錄：給 Claude 的技術細節」 | 擁有者照教學請 Claude 驗收 Goal 時 |

另外，`examples/restore/memory/skills/check-delivery/SKILL.md` 是換機還原範例記憶庫裡的**樣本資料**（記憶庫自己的 skill），不是本專案的 skill，不會被安裝。
