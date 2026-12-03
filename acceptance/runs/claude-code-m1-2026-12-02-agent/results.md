# S1 逐項判定（2026-12-02，Agent 代操作）

`kind`：`live-agent-driven`。提示由 Agent 送出，依 07 底線 7 **全部不算擁有者驗收**。這份表只說明 Agent 代跑驗證了哪些機制、還缺什麼。

| 項目 | 條件（[範本](../claude-code-m1-TEMPLATE/README.md#s1-判定要看的欄位)） | 證據 | 結果 |
|---|---|---|---|
| S1.2 | P1 的 Stop 工作進佇列，排程執行後成為 `cc-` 候選 | `gates.json`：A1 第一次在 `0d27485` 下 `no-outcome`；修正後 A1 第二次在 `52f76a3` 下 `g1`。`queue.json`：停放成 `q-fddd8f1027db0ea41ba67c1c`，手動排程執行送出，收據 `submitted`、候選 0 | **未通過**。Stop → 門檻 → 停放 → 排程送出這段機制已在實機走通；但提煉判定 P1 是現有條目已涵蓋的例行工作，回答 `none`，沒有候選。照目前腳本的 P1，S1.2 寫的「產生 `cc-` 候選」可能做不到 |
| S1.3 | PreCompact 交接、SessionEnd | `hook-log.jsonl`：兩筆 SessionEnd（01:23:28Z）觸發；交接工作分別為 `no-handoff-value`、`few-tools` | 未測：沒有執行 `/compact`；SessionEnd 原因值沒有紀錄 |
| S1.4 | P2 `correction-long-term` 成為候選；P3 `correction-once`；P5 沒有 `correction-` | 沒有送出 P2–P5 | 未測。Agent 送出的提示不會被當成擁有者的糾正（`probes.md` 第 3 節），所以這一項本來就只能由擁有者做 |
| S1.5 | 核准一個 commit、`fresh-<n>`、`notified` | 沒有候選可審 | 未測 |
| S1.6 | 新會話 `search`／`get` 版本等於 HEAD | 沒有新條目 | 未測；A1 第二次的會話呼叫過 1 次 `mcp__claudex__search`（MCP 有載入） |

## 對階段 A 的影響

1. G1 對 Bash 編輯的缺陷已在實機找到並修正（`451a6ca`、`52f76a3`），擁有者的 A1 會用到修正後的 runtime。審查留下兩個低優先項目尚未處理：包在 `bash -c "..."`、`powershell -Command "..."` 裡的寫檔不會被算成修改；寫到暫存檔（`/tmp`、`$env:TEMP`、`%TEMP%`）會被算成修改。
2. P1 加 `sub(a, b)` 這種任務，提煉可能判定為例行工作而不產生候選；記憶庫已有 `demo-test-command`。要讓 S1.2 有候選，P1 需要帶出現有條目沒有的可重用知識，或把 S1.2 的判定改成「進佇列並由提煉處理」。這要等擁有者或負責操作腳本的人決定，本資料夾不改腳本。
3. 只有擁有者親自打字的訊息才有 `origin.kind=human`，S1.4 只能由擁有者做；A1 的其他步驟也要擁有者重做一次才算驗收。
