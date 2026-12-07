# Claude Code M1 實機證據（範本）

這是階段 A 正式證據資料夾的範本。實際執行時複製成 `acceptance/runs/claude-code-m1-<YYYY-MM-DD>/`（日期為 A1 的日期），依本文件放入檔案，再把本節改寫成該次的摘要。操作步驟見 [階段 A 擁有者操作腳本](../../../docs/owner-steps-a-s1.md)；證據要求見 [M1 設計](../../../docs/m1-design.md) 第 5 節。

## 規則

- **不存對話文字**：擁有者的提示、Claude 的回答、`distill-next` 印出的節錄與提示、排程會話的回答、Claude Code 紀錄檔的任何一行，都不得放進這個資料夾。提示一律以操作腳本的代號（P1–P5、6.1 等）引用。
- 允許的內容：`hook-status` 輸出、hook 紀錄（本身不含文字）、佇列記錄與收據中的指標欄位、合成記憶庫的候選卡片與 Git 差異、demo 專案的檔案差異、ID、commit、時間、代碼、PID，以及擁有者用自己的話寫的觀察。
- 路徑中的使用者資料夾縮寫為 `~`；不抄 Claude Code 紀錄檔的完整路徑（`transcript` 欄位整欄刪除）。
- 每個檔案都標明 `kind`：`live`（擁有者在 Code 分頁實際操作）或 `simulation`（沙盒、假 claude 執行檔、Claude 代為重現）。模擬不算實機通過（07 底線 7）。由 Claude 手動代跑的提煉標為 `live-manual-distill`，不算排程任務的證據。
- commit 進產品庫之前，先對整個資料夾執行設計 5.3 的測試字串掃描，結果寫在 `scan.txt`；不是 0 就不 commit。

## 檔案

| 檔案 | 內容與欄位 | 來源（操作腳本） |
|---|---|---|
| `environment.json` | `kind`；`date`；Claude Desktop 版本；Code 分頁 Claude Code 版本（內建資料夾名稱）；會話使用的模型；`hooks.json` 的 sha256 與 `mode`、`distiller`、`verified_version`；runtime 快照 commit；Agents Neuron Hands 分支與 commit；記憶庫 HEAD（開始與結束）；demo 專案 HEAD | 0、7.1 |
| `hook-status/<步驟>.json` | 每次 `hook-status` 的完整輸出，檔名為步驟，例如 `00-before.json`、`a1-after.json`、`a2-after-run.json`、`a3-after.json`、`a5-6.1.json` | 7.1 |
| `hook-log.jsonl` | hook 紀錄中本次操作時段的行，原樣複製（只有事件、雜湊、代碼、事件檔名、耗時與版本） | 7.2 |
| `queue.json` | 每個停放工作與收據一列：佇列記錄的 `job`、`kind`（`stop`／`handoff`／`correction`）、`gate`、`scope`、`queued_at`，以及 `events[]` 的 `event`、`at`、`trigger`、`reason`；收據的 `status`、`code`、`candidates`（`cc-` ID）、`rejected`、`at`；**不含** `transcript` | 7.2 |
| `dead.json` | `dead/` 中本次產生的失敗紀錄：`stage`、`kind`、`error`、`attempts`、`at` | 7.2 |
| `scheduled-runs.json` | 排程任務 `neuron-hands-distill` 的執行：開始時間、狀態、是否為手動「立即執行」、最後一行中的數字、`cc-` ID 與代碼（不抄其他文字） | 3.2 |
| `review-plan-<n>.json` | `review-plan` 輸出（候選卡片含差異、範圍、通道、`source_ref`、證據與 `review_digest`）。這些是經遮蔽與禁止照抄檢查的提煉結果，不是對話文字 | 3.3、7.3 |
| `review-result.json` | 擁有者 `review` 的最終 JSON 輸出（每筆的 `event_id`、`status`、`version`（commit）、`rebased`；擁有者的決定另記） | 4.1 |
| `search-before.json`、`search-after.json` | 核准前與核准後的 `search` 輸出，證明核准前找不到新候選 | 3.3、7.3 |
| `pool-git.txt` | `git log --oneline` 與每個新 commit 的 `git show --stat` | 4.1、7.4 |
| `s1-6.json` | A4：`/mcp` 是否列出 claudex（有／無）、會話二回報的 ID、`scope`、`source_ref`、`version`，以及 `rev-parse HEAD`、CLI `get` 的 `version`；三者是否相同 | 5、7.4 |
| `prompt-state.json` | 4.2 之後會話一提示狀態檔只抄 `seen_head` 與 `notified`（條目 ID、主題檔路徑、commit）兩欄 | 4.2、7.2 |
| `demo-diff.txt` | `git -C D:/claudex-m1/demo diff` 的輸出（下一個動作在合成專案產生的檔案） | 4.2、6.5 |
| `probes.md` | 探測 6、7、8、10、13、15 與 2.1.330 重確認的逐項表：探測、時間、觀察（擁有者自己的話）、證據檔、結果（通過／受阻／已知限制）、`kind` | 3.2、5、6 |
| `probe6-pids.txt` | 6.1 觀察迴圈的輸出（時間與 PID） | 6.1 |
| `probe15.txt` | 6.3 寫出的時間行與 `spares` 數量 | 6.3 |
| `owner-decisions.md` | 擁有者的決定與日期：是否接受排程會話失去工具隔離（探測 13）、是否把已驗證版本改為 2.1.330、demo 專案的修改是否保留 | 3.2、6.5、6.6 |
| `results.md` | S1.2–S1.6 逐項判定：條件、對應證據檔與欄位、結果、`kind`；未完成或受阻的項目寫明原因 | A6 |
| `scan.txt` | 測試字串掃描的範圍、形式（原文、JSON 跳脫、NFKC 小寫；UTF-8、UTF-16LE）與各通道命中數 | A6 |
| `MANIFEST.sha256` | 本資料夾每個檔案的 sha256 | A6 |

## S1 判定要看的欄位

| 項目 | 通過時應看到 |
|---|---|
| S1.2 | `queue.json` 有 P1 的 `stop` 工作；排程執行後成為 `cc-` 候選，`scope` 為 `project:m1-demo`、`source_ref` 為 `claude-code:<12 碼>:done:<8 碼>`；`search-before.json` 沒有該 ID；P3 沒有產生 Stop 工作 |
| S1.3 | `hook-log.jsonl` 在 A1 `/compact`、6.4 自動壓縮與 6.4 第 4 步的時間各有一筆 `PreCompact` 結束紀錄（`events` 列出 `...-precompact-...json`）；hook 紀錄不含 `trigger`，auto 與 manual 以擁有者看到的畫面加時間對照區分，`trigger` 只在交接工作通過門檻時出現在 `queue.json`；`queue.json` 有 `kind: handoff` 的工作（`events[].event` 為 `precompact` 或 `session-end`；若門檻通過）；`/compact` 後立刻結束只多一筆；各種結束方式是否觸發 `SessionEnd`。已知限制：有沒有自訂指示（`custom`）與未通過門檻輪次的 SessionEnd `reason` 都沒有留存紀錄，`results.md` 註明，不算通過也不算失敗 |
| S1.4 | P2 的 `UserPromptSubmit` 帶 `correction-long-term`，之後成為 `source_ref` 為 `claude-code:correction:<12 碼>` 的候選；P3 帶 `correction-once`，帳本為 `once`，沒有候選；P5 沒有 `correction-` 代碼 |
| S1.5 | `review-result.json` 的核准各一個 commit（`version`），`pool-git.txt` 每個 commit 只動同一條目的主題檔（類型改變時是舊檔刪除、新檔新增各一）加 `MEMORY.md`、記憶庫沒有未提交的修改；**決定性證據**是 4.2 那一則 `UserPromptSubmit` 帶 `fresh-<n>`，且 `prompt-state.json`（會話一提示狀態檔的 `notified`）列出核准的 ID、`commit` 等於核准後的 HEAD。`demo-diff.txt` 與擁有者觀察只是旁證：會話一自己就聽過 P2，照新版行為不能單獨算通過 |
| S1.6 | `s1-6.json` 三個版本值相同，ID 與 `source_ref` 為核准的條目 |
