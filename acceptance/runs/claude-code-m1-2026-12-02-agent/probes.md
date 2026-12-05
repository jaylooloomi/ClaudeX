# 探測與發現（2026-12-02，Agent 代操作）

`kind`：除另行註明外皆為 `live-agent-driven`，也就是 Code 分頁裡真實的 Claude Code 2.1.330 和真實的 ClaudeX hooks，但每一則提示都由 Agent 送出，不是擁有者打字。依 07 底線 7，這些結果都不算擁有者驗收。時間為 UTC；本機時間要加 8 小時。

## 1. 事件與門檻

| 探測 | 時間 | 觀察 | 證據 | 結果 |
|---|---|---|---|---|
| 2 事件（2.1.330 重確認的一部分） | 17:17Z、17:49Z | 兩次 A1 會話都有 `SessionStart`、`UserPromptSubmit`、`Stop` 的結束紀錄，`status` 都是 `ok`；SessionEnd 在 2026-12-02T01:23:28Z 兩個會話同時出現。這次沒有執行 `/compact`，所以沒有 `PreCompact`、`PostCompact` 的紀錄 | `hook-log.jsonl` | 部分：PreCompact 未測 |
| 8 SessionEnd 原因 | 01:23:28Z | 兩筆 SessionEnd 都觸發，背景程序重新啟動（`worker-spawn`）；hook 紀錄不存原因值，是哪一種結束方式也沒有其他紀錄 | `hook-log.jsonl` | 未判定 |
| 14 延遲 | 全程 | 允許清單內的 hook 結束紀錄耗時 12–113 ms（UserPromptSubmit 37–49 ms，Stop 101–108 ms，SessionEnd 98–113 ms） | `hook-log.jsonl` 的 `ms` | 通過（預算 3 秒） |
| G1 與 Bash 編輯 | 17:17Z | P1 用 Bash 改 `calc.py`，並在同一個指令跑測試。當時的 runtime `0d27485` 只把 Edit／Write 算成修改，所以判為 `no-outcome` | `gates.json` | 發現缺陷，已由 `451a6ca`、`52f76a3` 修正 |
| G1 修正後 | 17:49Z | 在 `52f76a3` 下，P1 通過 G1（`g1`），約 45 秒後停放成 `q-fddd8f1027db0ea41ba67c1c` | `gates.json`、`queue.json` | 通過 |
| 版本不符 | 全程 | `hooks.json` 的 `verified_version` 是 2.1.309，實際版本是 2.1.330，所以已知 `cc`（2.1.330）的結束紀錄都帶 `version-mismatch`；`cc` 為 null 的紀錄（各會話的 SessionStart 與第一個 UserPromptSubmit，以及兩次煙霧測試的 Stop）不帶（底線 4 的「不假裝成功」如預期運作） | `hook-log.jsonl`、`environment.json` | 如預期；要不要改成 2.1.330，等擁有者決定（腳本 6.6） |
| 10 MCP（部分） | 17:49Z 之後 | A1 第二次的會話呼叫了 1 次 `mcp__claudex__search`，表示 Code 分頁會話載入了 ClaudeX MCP；載入時機與判斷順序沒有另外記錄 | 紀錄檔中工具名稱的計數（不含文字） | 部分 |

## 2. 排程提煉的手動執行

- 17:52:16Z，主 Agent 在 Claude app 對 `claudex-distill` 按了「立即執行」（會話 `local_51ebdfea-9681-40e8-a051-b883eba1f663`，17:52:35Z 結束，`succeeded`）。
- `distill-next` 回傳 1 個工作，送出 1 個；提煉的回答是 `none`（理由大意是例行工作，現有條目已經涵蓋），所以收據是 `submitted`、`candidates` 為空，**沒有產生 `cc-` 候選**。記憶庫 HEAD 仍是 `3040d186192f`。
- 這次是 Agent 按的，沒有人看著哪些工具停在核准，不能代替擁有者的探測 13。

## 3. 機器訊息的分類（skip-machine）

| hook 會話 | 時間 | 送出方式 | 紀錄檔標記 | UserPromptSubmit 代碼 |
|---|---|---|---|---|
| `6820da8e101aba61` | 15:49:42Z | 無頭 `claude -p`（煙霧測試 1，`CLAUDECODE` 與 `CLAUDE_CODE_ENTRYPOINT` 未設定） | `entrypoint=sdk-cli`、`turnOrigin=sdk` | 無代碼（當作可能是真人） |
| `e4a015fee1ecfba7` | 16:39:57Z | 無頭 `claude -p`（煙霧測試 2，同上） | `entrypoint=sdk-cli`、`turnOrigin=sdk` | 無代碼 |
| `f9eafdf45ff52061` | 17:17:16Z | Agent 開會話時附的開場提示（A1 第一次） | `entrypoint=claude-desktop`、`turnOrigin=host_synthetic` | 無代碼 |
| `44ba79cc3197c30b` | 17:49:08Z | Agent 開會話時附的開場提示（A1 第二次） | `entrypoint=claude-desktop`、`turnOrigin=host_synthetic` | `skip-machine` |
| `44ba79cc3197c30b` | 17:51:48Z | SendMessage | `origin.kind=peer`、`hostInjected`、`turnOrigin=peer` | `skip-machine` |

說明：

- hook 端的 `skip-machine` 只看提示文字的開頭是不是機器包裝標籤（`hook.py` 的 `_WRAPPED`），不看紀錄檔的標記。所以無頭 `claude -p` 和 A1 第一次的開場提示都沒有被略過，hook 當作可能是擁有者的訊息處理。這幾則提示都不是糾正，所以實際上沒有寫入帳本（沒有 `correction-` 代碼）。
- 依程式推斷（**未實測**）：如果 Agent 用這種方式送出一句像「以後……一律……」的糾正，hook 會寫帳本、排入糾正工作，並把「目前尚未保存」的提示送給模型；但背景程序的 G3（`distill.human`）只接受 `origin.kind=human` 或 `turnOrigin=human`，`sdk`、`host_synthetic`、`peer` 都不符合，工作會以 `not-human` 拒絕，不會變成候選。這和 11-30 無頭模式的觀察相同（[預驗收第 2 節](../../../docs/acceptance-m1-preflight-2026-11-30.md#2-實機預驗收真實-claude-code-21309無頭模式)）。
- 依程式推斷的副作用（**未實測**）：被拒的帳本列在 24 小時內不會重新排入。如果 Agent 先用無頭模式送出和擁有者同一句的糾正，擁有者在 24 小時內親自輸入同一句時，只會收到「上次的結果是 gate-rejected；24 小時內不再重新排入」，那句糾正不會進待審。也就是說，Agent 無法冒充擁有者寫入糾正，但可能讓擁有者的同一句糾正延後一天。

## 4. 這次沒有測的

PreCompact（手動與自動壓縮，探測 7）、P2–P5 的糾正與對照組（S1.4）、審查與同會話生效（S1.5）、新會話讀回（S1.6）、探測 6、13、15、隱私測試字串（設計 5.3）。
