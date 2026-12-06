# ClaudeX Agent Skills 規劃（草案，2026-12-06）

尚未實作。這份規劃由三個獨立設計合併而成，每份設計都對照程式碼查證過，包括 `claudex/cli.py` 的 UNGUARDED、INTAKE、READ_ONLY、FLAGS，`claudex/inbox.py` 的 FRONT_MATTER，以及 `claudex/restore.py` 的 GUIDE 和 READ_ONLY_GUIDE。第 5 節的問題由擁有者決定後才開始實作。

## 1. 總覽

規劃 6 個 skill，加上 1 份共用守則。

- **共用守則**：`_shared/guard.md`，不會單獨觸發。
- **6 個 skill**：`claudex-install`、`claudex-status`、`claudex-recall`、`claudex-capture`、`claudex-review`、`claudex-maintain`。

分法照擁有者的使用順序：安裝或換機 → 檢查狀態 → 工作中查經驗、記經驗 → 審查 → 維護。

**排程提煉不做成 skill。** 原因有三：

- distill-next 只在允許清單專案的資料夾裡會拒絕執行。如果把 skill 裝到全域，在不在允許清單的專案（例如產品 repo 本身）裡觸發，會把所有專案的節錄印進那個會話。
- 排程的權限設定拒絕 Read，skill 讀不到自己附的參考檔。
- 驅動排程的唯一來源仍是 `docs/scheduled-distill.md` 的原文提示。

**每個 skill 都套用的守則（guard.md）：**

1. **只跑未被擋的動作。** 共 20 個：search、get、index、export、status、hosts、health、preview、pending、feedback-list、remote-preview、revert-preview、restore-plan、adapter-plan、runtime-plan、review-plan、hook-status、mcp、distill-next、distill-submit。
2. **其餘一律交給擁有者執行。** 包括 init、connect、sync、remote-set、revert、propose（CLI）、import、distill（舊對話匯出）、approve、return、reject、review、rebase、authorize、feedback、feedback-revert、reindex、layout-migrate（連預覽都算）、runtime-apply、adapter-apply、restore-apply、distiller-login、distiller-check。
   - Codex 不會設定 CLAUDECODE，CLI 在 Codex 裡不會擋這些動作，所以只能靠 skill 的文字擋。
3. **不能做的事。**
   - 不核准，不捏造擁有者的話或理由。
   - 不清掉 CLAUDECODE 繞過防護。
   - 不直接對記憶庫做 git commit。
   - 不自己改 hooks.json 或任何 settings.json。
4. **指令有兩種寫法。**
   - **Agent 在 Claude Code 裡**：用 Bash（Git Bash），寫 `'C:/Users/<帳號>/.claudex/runtime/Scripts/python.exe' -I -m claudex ...`，`--json` 用單引號包起來。
   - **擁有者要貼的區塊，以及 Agent 在 Codex 的 PowerShell 裡**：一律先寫成 UTF-8 檔，再用 `--file`。原因是 PowerShell 5.1 會吃掉 `--json` 內層的雙引號。
   - 擁有者區塊要在新開的 PowerShell 也能直接跑：開頭重設 `$py`，完整 SHA 和 plan_id 直接寫進區塊。
   - 擁有者執行時如果回「review a fresh plan」，就請擁有者自己重跑一次 plan。
5. **交接格式。** 「從開始功能表開一般 PowerShell（不要用 Claude 或 Codex 裡的終端機）」→ 一個已填好的區塊 → 應該看到什麼結果 → 「好了請回覆」→ Agent 用唯讀指令驗證。

## 2. 各 skill

### claudex-install

- **觸發**：「安裝 ClaudeX」「新電腦」「換電腦還原」「連接既有記憶庫」「接上 Codex」。
- **Agent 做什麼**：
  - 用 PowerShell 工具或 `py -3` 找系統 Python。Bash 的 PATH 上沒有 python。
  - 跑 clone 和 `--version`，工作目錄設在 `D:\ClaudeX`，或在 runtime-plan 加 `--checkout`。
  - 跑 `runtime-plan --commit <SHA>`，核對目的地都在 `%USERPROFILE%\.claudex`，沒有 `%LOCALAPPDATA%`。
  - 跑 `hosts`，取 bundled 的最後一筆，反斜線換成正斜線。
  - 問擁有者要擷取的專案和 slug。slug 只能用小寫英文、數字、`-`、`_`。
  - 寫好 `D:/claudex-install/claude-code.json`，跑 `adapter-plan`，把 plan_id 寫回 JSON。
  - 探測後跑 `hook-status`，照 install.md 第 8 步的表格逐欄核對。
  - 新機還原：擁有者確認遠端是私有的之後，才寫 `connection.json`。
  - 還原 skills 和套件：跑 `restore-plan`。
  - Codex：寫 `host-review.json`，`config` 和 `guide` 都要絕對路徑，不能用 `~`；`guide` 只能是 AGENTS.md 或 CLAUDE.md；預設 `read_only: true`；用 runtime 的 python 跑 `adapter-plan`。
- **交給擁有者**：
  - `& $py -I -m claudex runtime-apply --commit <SHA> --plan-id <id>`（在 `D:\ClaudeX` 執行）
  - `init` 或 `connect --file connection.json`
  - `adapter-apply --file ...`（兩次：安裝一次，改成擷取後再一次）
  - 用記事本把 hooks.json 的 `mode` 從 probe 改成 capture
  - 排程：Agent 只產生 `scheduled\.claude\settings.json` 的內容和原文提示。擁有者自己存檔，自己在 Code 分頁建立排程任務（不是 Dispatch 排程），按一次「立即執行」。
  - `restore-apply`
  - Codex：完全退出再重開

### claudex-status

- **觸發**：「ClaudeX 有在跑嗎」「為什麼沒有候選」「MCP 查不到」，或安裝、更新之後。
- **Agent 做什麼**：
  - 先跑 `hook-status`。它不收取 inbox，是真正唯讀的。看數量就用 `pending.total` 和 `pending.claude-code-hook`。
  - 需要時再跑 `health` 和 `status`。
  - 只有需要候選清單時才跑 `pending --scope ...`，並告訴擁有者這會先收取 inbox，也就是會寫入。
  - 解讀欄位：
    - `config.mode` 是 probe：什麼都還沒存。
    - `work.gates`（few-tools、no-outcome、no-handoff-value）：工作太短或沒有驗證，不算錯誤。
    - `work.queue.count` 大於 0：等排程，或請擁有者按「立即執行」。
    - `skip-machine`、`skip-headless`、`skip-slash`：那則訊息不是擁有者親手輸入的。
    - `version.mismatch`：只是提醒，交給 maintain。
    - 另外也解讀 `blocked_captures`、`auto_promotions`、`unlisted_commits`，以及 inbox 錯誤和隔離區。
  - 時間換成台灣時間（UTC 加 8）。
  - 回報：一行結論，加一個下一步，標明由誰做。
  - Codex 只用 hosts、health、status；hook-status 和 Codex 無關。
- **交給擁有者**：診斷指出的那一個修正區塊。

### claudex-recall

- **觸發**：在已啟用的專案開始任務或任務轉向；擁有者問「記憶裡有沒有…」。
- **Agent 做什麼**：
  - 呼叫 MCP `search`（query、task，limit 1–10）。有用的結果再用 `get`（只接受 `{id, task}`）展開。
  - 依 why、applies、excludes 決定要不要採用，引用時寫出條目 ID 和 commit。
  - 擁有者糾正或條目剛核准後，下一個相關動作前重新 `get`。
  - 查不到就照常工作。
  - 收到「未啟用」或 USER_SCOPE 的回覆時，不重試、也不主動提起。
  - MCP 不通時改用 CLI：`--read-only search`、`get`、`export`。範圍只能帶 global 和本專案的 `project:<名稱>`，不能帶其他專案。
  - 結束時列出用過哪些條目 ID 和版本，作為回饋的材料。
- **交給擁有者**：不用做事。要不要記一筆回饋，交給 review。

### claudex-capture

- **觸發**：只在擁有者明確要求時，例如「幫我送一筆到 ClaudeX」「記下來」，或要匯入舊對話。
  - capture 模式下，擁有者的糾正 hooks 會自動擷取，Agent 不要重複送。
- **Agent 做什麼**：
  - 用 MCP `propose`。entry 必填 11 個欄位：id、topic、type、scope、title、body、source_ref、why、applies、excludes、evidence。`excludes` 可以是空字串。
  - `intent` 用 candidate、once 或 long-term。`once` 只對這次任務有效，不會進待審。
  - 修正既有條目：`base` 填完整的 commit，沿用同一個 ID，`event_id` 固定方便重送。
  - 沒有 MCP、但連線不是唯讀時，寫 inbox：先寫 `.tmp` 再改名成 `.md`。
    - front matter 只能有 intent 和 entry；event_id 由檔案內容算出。
    - 正文放在第二條 `---` 之後。
    - 沒有 base 和 ambiguous，所以要帶 base 的修正只能走 MCP。
    - 單檔不能超過 64 KiB。範圍必須在 `inbox_scopes` 裡。
  - 唯讀的 Codex：只在對話裡給草稿，不寫 inbox，因為 READ_ONLY_GUIDE 規定「不送出」。
  - 舊對話：Agent 寫 `{"proposals":[...]}`，交給擁有者 `import`。`source_kind` 標成 agent，不能偽裝成擁有者寫的。
  - 不能用 cc-、ib-、undo- 前綴，不能用 `claude-code:` 來源或 auto-capture 標籤，不能有零寬字元、email 或密鑰。
- **交給擁有者**：`import --file batch.json`，以及 `distill --file ...`（讀匯出檔）。

### claudex-review（審查與回饋）

- **觸發**：「幫我審查」「有幾筆待審」，或 `pending.claude-code-hook` 大於 0。
- **Agent 做什麼**：
  - 帶齊所有允許清單的 `--scope`，跑 `review-plan`。少了 `--scope` 只會看到 global。
  - 每張卡片用一行繁中摘要：通道、類型、範圍、證據強度、是否重複或衝突，附上 a/r/j/s 建議與理由。證據弱的預設建議 s 或 r。
  - 有需要時跑 `preview` 看 diff。
  - 遇到 stale、needs-review：說明三方差異，草擬修正後的 entry，交給擁有者 `rebase`。
  - 依 recall 記下的條目 ID 準備 feedback.json。outcome 由擁有者口述，Agent 不能自己填。
  - 擁有者執行後重跑一次，確認結果。
- **交給擁有者**：
  - `review`（互動式，用 PowerShell 或 cmd，不能用 Git Bash；a 核准、r 退回、j 拒絕、s 略過、q 結束）。這是預設方式。
  - 只有擁有者在對話裡逐筆說出決定時，才代寫 `{"decisions":[{event_id, decision, digest, why}]}`，再交給擁有者跑 `review --file`。欄位名叫 `digest`，值取自 `review_digest`；Agent 不能預填 approve。
  - `rebase`、`feedback`、`feedback-revert`、`authorize`。

### claudex-maintain

- **觸發**：加入或移除專案、更新 ClaudeX、Claude app 更新、`version.mismatch` 為 true、同步、回復舊版、解除安裝。
- **Agent 做什麼**：
  - 加入或移除專案：改 allowlist，跑 `adapter-plan`。移除後 `inbox_scopes` 和 hooks.json 會留著，要告訴擁有者。
  - 更新 ClaudeX：在 `D:\ClaudeX` 跑 `git pull`，再用新的 SHA 跑 `runtime-plan`。
  - Claude app 更新：跑 `hosts`，同時換掉 `claude` 和 `code_version`。
  - 同步：跑 `status` 和 `health`（remote 設 true）。
  - 換遠端：`remote-preview`，要帶 remote 和 branch。
  - 回復：`revert-preview`，要帶完整 SHA。
  - 解除安裝：在 JSON 加 `remove: true`。
- **交給擁有者**：每次一個區塊，從以下挑一個：
  - `adapter-apply`
  - `runtime-apply`
  - `sync`（要 `push: true` 和 `expected_remote`）
  - `remote-set`（要 `expected_head`、`expected_old`、`private_confirmed`）
  - `revert`
  - `reindex`
  - `layout-migrate`
  - 解除安裝時，另外到 Claude app 刪除排程任務

## 3. 打包與安裝

- **原始檔位置**：一份放在產品 repo 的 `D:/git/claudex/agent-skills/<name>/SKILL.md`，Claude Code 和 Codex 共用。不用 `skills/` 這個名字，因為記憶庫已經用 `skills/` 放還原用的 skill。
  - frontmatter 只寫 name 和 description，description 寫中英觸發詞。
  - 正文用繁中，指令名稱和 JSON 欄位維持英文。
  - 不用 allowed-tools 這類只有 Claude 認得的欄位。
- **Claude Code**：放到 `%USERPROFILE%\.claude\skills\`。
- **Codex**：放到 `%USERPROFILE%\.codex\skills\` 或 repo 的 `.agents/skills\`。這兩個路徑 repo 裡查不到，要先實測。
- **由誰安裝**：寫入家目錄的設定屬於擁有者的動作。
  - 現在：在 install.md 加一個 `Copy-Item` 區塊，由擁有者執行。
  - 之後可以做 skills-plan（未被擋）和 skills-apply（被擋），從 `<root>/product/<commit>` 快照安裝，沿用 plan_id 和收據流程。
  - 現成機制 restore-plan / restore-apply 也能裝，但 skill 會跟著私人記憶庫走，destination 也要實測。
- **引導區塊**：在 CLAUDE.md 和 AGENTS.md 的引導區塊加一行指向 recall 和 capture。這要改 `restore.py` 的 GUIDE，屬於產品程式修改。
- **測試**：
  1. guard.md 的清單和 `cli.UNGUARDED` 完全相同。
  2. skill 裡每條 claudex 指令都能被 cli.py 的 argparse 解析。
  3. 被擋的動作只出現在標成「擁有者執行」的區塊裡。

## 4. 實作順序與驗收

- **第一批**：guard.md、status、recall、review。這幾個風險最低，價值最高，涵蓋「讀得到經驗、審得了候選」。
- **第二批**：install、capture、maintain。
- **驗收**：
  - 第 3 節的三個測試。
  - 用沙箱記憶庫和沙箱 `CLAUDEX_HOME` 做盲測，不碰真實的記憶庫和 `.claudex`。
  - 在 Claude Code 和 Codex 各開一個新會話，只給一句觸發語，證明以下四件事：
    - status 能說出正確結論。
    - recall 能引用條目 ID 和 commit。
    - review 的摘要正確，擁有者貼上交接區塊後 `review` 能成功。
    - 擁有者區塊在 PowerShell 5.1 新視窗能一次跑通。
  - 從頭到尾翻查記錄，確認 Agent 沒有跑過任何被擋的動作，也沒有寫過 hooks.json 或 settings.json。

## 5. 需要擁有者決定

1. **skill 怎麼安裝。** 先用擁有者手動 `Copy-Item`，還是現在就加 skills-plan 和 skills-apply 兩個新動作（要改 COMMANDS、UNGUARDED、HELP，也要補測試）？
2. **排程設定由誰做。** `scheduled\.claude\settings.json` 和排程任務，是 Agent 在對話裡拿到同意後代做，還是一律由擁有者自己存檔、自己建立？建議由擁有者做。
3. **Codex 的權限。** Codex 預設 `read_only: true`（只查不送，記經驗只在對話裡給草稿），還是開寫入？開寫入的話，skill 要明文覆寫 GUIDE 的「完成時主動送件」，讓 Codex 只在擁有者要求時才送。
