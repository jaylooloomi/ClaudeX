# 擁有者決定（2026-12-08）

2026-12-08 擁有者的決定 F：ClaudeX 只用 skill 加 CLI，不再提供 MCP 伺服器。本頁記錄決定的要點，以及它對[2026-12-06 擁有者決定](owner-decisions-2026-12-06.md) D 的影響。

## F. 只用 skill 與 CLI；移除 MCP

擁有者的要點：

1. **非終端機宿主（Claude 桌面聊天、網頁、手機）從 S2 刪除。** 依擁有者決定是刪除，不是延後。[07-final-goal.md](../07-final-goal.md) 的 S2 只加一則日期註記，原文保留。
2. **決定 D 改變：MCP 不登記，從 main 移除，保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`。** 安裝或更新時，以前登記在使用者範圍的 `claudex` MCP 會被移除，和其他設定在同一次同意裡完成（[環境還原](restore.md#claude-code-setup)）。
3. **自動帶入記憶透過 hooks。** 擷取模式下，`UserPromptSubmit` 掛鉤在每則擁有者訊息搜尋記憶，帶入最相關的幾筆（`global` 到處都帶；專案範圍只在允許清單內）。預設最多 3 筆、1200 字，可在 `hooks.json` 的 `recall` 調整或關閉（[自動帶入記憶](install.md#auto-recall)）。
4. **Agent 指令預先允許。** adapter 在 Claude Code 使用者設定的 `permissions.allow` 加上 ClaudeX 指令的前綴規則；skill 的呼叫寫法和規則一字不差。規則和 hooks 一樣有收據、備份，可移除（[預先允許的 Agent 指令](restore.md#agent-permissions)）。
5. **`--file` 規則。** Windows 上 JSON 先寫成檔案，再以 `--file` 傳給 CLI；agent-skills 的每個範例都照這個寫法，相關動作都接受 `--file`。
6. **skill 也裝到 `~/.agents/skills`。** 安裝時 skill 同時複製到 `%USERPROFILE%\.claude\skills` 與 `%USERPROFILE%\.agents\skills`（先備份），計畫摘要會列出兩邊。
7. **驗收矩陣的列不在此時更新。** 依擁有者指示，[Goal 驗收](goal-acceptance.md)與驗收矩陣維持原樣；[Goal 驗收教學](tutorial-goal-acceptance.md)只加註記，說明本機 MCP 的接法已不適用。

## 怎麼落實

- **寫入**：Agent 唯一的寫入是 CLI 的 `propose --file`（一次一筆）。Claude Code 裡的 CLI（`agent-cli` 通道）只能用 `global` 與允許清單內專案的範圍（[Agent 的範圍](pool.md#agent-scopes)），參數照 `claudex/schema.py` 檢查。整批的 `import` 改為受防護（只在擁有者終端機）。
- **規則只有一份**：怎麼查、怎麼看 `trust`／`basis`／`disputed`、怎麼提名，都只寫在 claudex-memory skill；掛鉤的提示只留最少的一行並指向 skill。將來若再提供 MCP，必須呼叫同樣的 Python 動作並照 skill 運作（[agent-skills/README.md](../agent-skills/README.md)）。
- **其他 Agent 工具**：讀 `~/.agents/skills` 的 skill，照 skill 執行同一個 CLI；`adapter-plan`／`adapter-apply` 只接 `claude-code`。

## 和先前文件的關係

- [2026-12-06 決定 D](owner-decisions-2026-12-06.md#d-舊對話也能沉澱claudex-是全域產品)的目標（任何資料夾、任何對話都能用）不變，只是不再靠 MCP。
- 文件中描述 MCP 的舊段落保留為歷史紀錄，並加上 2026-12-08 註記。
