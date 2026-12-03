# Claude Code M1 實機紀錄：Agent 代操作的 A1（2026-12-02）

**`kind`：`live-agent-driven`。** 這是 Code 分頁裡真實的 Claude Code 2.1.330 和真實的 ClaudeX hooks，但會話由主 Agent 開啟，提示由 Agent 送出（開場提示與 SendMessage），不是擁有者打字。依 07 底線 7，**這份紀錄不算擁有者驗收**，S1.2–S1.6 仍待擁有者親自操作。格式依 [範本](../claude-code-m1-TEMPLATE/README.md)，只存 ID、時間、代碼、計數與雜湊，不存任何對話文字。時間為 UTC，本機時間要加 8 小時（A1 是本機 2026-12-02 01:17 與 01:49）。

## 摘要

| 時間（UTC） | 事件 | runtime | 結果 |
|---|---|---|---|
| 12-01 15:49Z | 煙霧測試 1：無頭 `claude -p`（未設定 `CLAUDECODE`、`CLAUDE_CODE_ENTRYPOINT`） | `b8bb492` | 事件都觸發；UserPromptSubmit 沒有 `skip-machine`；Stop 與交接都是 `few-tools` |
| 12-01 16:39Z | 煙霧測試 2：同上 | `0d27485` | 同上 |
| 12-01 17:17Z | A1 第一次：P1（Agent 開會話時送出），Claude 用 Bash 改檔並在同一指令跑測試 | `0d27485` | G1 `no-outcome`：當時只把 Edit／Write 算成修改。修正為 `451a6ca`、`52f76a3` |
| 12-01 17:47Z | 實機 runtime 換成 `52f76a3` | — | — |
| 12-01 17:49Z | A1 第二次：P1（Desktop 會話 `local_27028bcf-565b-4e72-b314-3da546426790`） | `52f76a3` | G1 `g1`，停放為 `q-fddd8f1027db0ea41ba67c1c` |
| 12-01 17:51Z | 同一會話的 SendMessage | `52f76a3` | `skip-machine`；這一輪 Stop 為 `no-outcome` |
| 12-01 17:52Z | 主 Agent 手動執行排程任務 `claudex-distill`（`local_51ebdfea-9681-40e8-a051-b883eba1f663`） | `52f76a3` | 取得 1 個工作、送出 1 個；提煉回答 `none`（例行工作，現有條目已涵蓋），**沒有候選** |
| 12-02 01:23Z | 兩個 A1 會話的 SessionEnd | `52f76a3` | 交接工作 `no-handoff-value`、`few-tools` |

- 門檻總數（`status.json`）：`few-tools` 5、`no-outcome` 2、`no-handoff-value` 1，加上停放的 1 個 `g1`，正好是 12 月的 9 個工作；每個工作對應哪個代碼是 Claude 唯讀重算的結果（模擬），與總數相符（`gates.json`）。
- 預算（本機日期 12-02）：呼叫 1／40，候選 0／8。失敗 0，沒有 `dead/`，沒有帳本。
- 記憶庫 HEAD 前後都是 `3040d186192f`；沒有提議、沒有核准。
- 發現：hook 端的 `skip-machine` 只看文字開頭，無頭 `claude -p` 與 A1 第一次的開場提示都沒被略過。依程式推斷（未實測），G3 仍會以 `not-human` 擋下 Agent 送的糾正，但被擋的帳本列 24 小時內不重排，可能讓擁有者同一句糾正延後一天（`probes.md` 第 3 節）。

## 檔案

| 檔案 | 內容 |
|---|---|
| `environment.json` | Desktop 與 Claude Code 版本、模型、`hooks.json` 雜湊與欄位、runtime 快照時間線、記憶庫與 demo HEAD、會話 ID 對照與紀錄檔雜湊 |
| `hook-log.jsonl` | `~/.claudex/hooks/log/hook-202612.jsonl` 原樣複製（36 行，sha256 `8a645154…`），涵蓋兩次煙霧測試與兩次 A1；本身沒有 `transcript` 欄位 |
| `gates.json` | `status.json` 的門檻總數，以及每個工作的代碼與計數（逐項歸屬為唯讀重算，標為模擬） |
| `queue.json` | 停放工作、收據、預算、游標、提示狀態檔的 `seen_head` |
| `scheduled-runs.json` | 手動排程執行的時間與結果，以及之後 37 次整點執行 |
| `probes.md` | 探測 2、8、10、14 的觀察、G1 缺陷、機器訊息分類的發現 |
| `results.md` | S1.2–S1.6 逐項判定（都不算驗收）與對階段 A 的影響 |
| `scan.txt` | 對話文字掃描結果 |
| `MANIFEST.sha256` | 本資料夾各檔的 sha256 |

範本中的 `hook-status/`、`dead.json`、`review-plan-<n>.json`、`review-result.json`、`search-*.json`、`pool-git.txt`、`s1-6.json`、`demo-diff.txt`、`probe6-pids.txt`、`probe15.txt`、`owner-decisions.md` 這次沒有：當時沒有存 `hook-status` 輸出、沒有失敗、沒有候選、沒有核准，也沒有執行那些探測。
