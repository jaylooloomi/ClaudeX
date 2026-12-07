# Agents Neuron Hands Agent Skills 最終提案（第一批：手動複製安裝）

> **2026-12-08 更新**：下文的「交給擁有者一行 PowerShell」交接格式已停用（擁有者決定 E 再確認：擁有者不用 PowerShell）。現在 Agent 自己做匯入、推送、停用、撤銷、還原；待審卡片由擁有者在對話打字、Agent 以 `decide` 套用；設遠端、安裝、升級等擁有者指令由 Agent 用 `owner-plan` 白話說明並給代碼，擁有者打「同意 代碼」後 Agent 以 `owner-run` 執行（[在對話中同意擁有者指令](pool.md#owner-approvals)）。skill 也改由 Claude 安裝。只有找不到對話紀錄、或擁有者主動要在終端機審查時，才給一行「命令提示字元」指令。現行做法以 `agent-skills/neuron-hands-memory/SKILL.md` 為準；本文保留作設計紀錄。

> **2026-12-08 再更新**：本專案的 skill 統一放在 `agent-skills/`（索引見 [agent-skills/README.md](../agent-skills/README.md)）。現在有兩個會安裝的 skill：`neuron-hands-memory`（日常使用）和 `neuron-hands-install`（安裝與更新，原本根目錄的 INSTALL-AGENT.md，現在只是指向它的指標）；分類草案搬到 `agent-skills/_drafts/memory-classification/`，不安裝。一句話安裝與 `install.py run` 會把 `agent-skills/` 底下名稱不以 `_` 開頭的 skill 全部裝上，下文第 6 節的手動複製只裝 neuron-hands-memory，已不需要。

## 1. 設計原則（站在使用者角度）

使用者不用記 skill 名稱，也不用懂 `--repo`、`--scope`、JSON 或 Git，只要用平常的話說出想做的事。例如「記下來」「同步記憶」「有什麼待審」「上次怎麼做的」「Agents Neuron Hands 有在跑嗎」。

Agent 能自己做的事全部自己做，包括唯讀查詢和送出待審。需要擁有者親手做的寫入（核准、推送、設遠端、還原、匯入），由 Agent 把所有值填好，交給擁有者「一行」。交接格式每次都一樣：

1. 從開始功能表開 PowerShell（不要用 Claude 或 Codex 裡的終端機）
2. 貼上這一行
3. 應該會看到某個結果
4. 好了回我

擁有者想更省事，也可以改成每天雙擊同一個按鈕。安全界線不變：Agent 只送出待審候選，從不核准、推送，也不捏造擁有者的話。

## 2. 使用者的一天

| 時刻 | 使用者說／做 | Agent 做 | 擁有者要執行的指令 |
|---|---|---|---|
| 一次性：安裝 skill | 在一般 PowerShell 貼 1 行複製指令（見 §6） | — | **1 行，只做一次** |
| 一次性：設定私有 GitHub | 說「同步記憶」。Agent 發現還沒設遠端，就請擁有者在 GitHub 網頁建一個**私有、空的** repo（README、.gitignore、License 都不勾），把網址貼回對話，並回答「是，私有、空的」 | 跑 `remote-preview`，寫好 `remote.json`，在聊天裡顯示 remote、branch 和 `private_confirmed`，再給「設遠端＋第一次推送」那一行 | 建 repo＋回答 1 句＋**1 行**，只做一次 |
| 早上開工 | 照常在允許清單專案的 Code 分頁打字做事 | 依 MCP 指示自動 `search`／`get`。已確認的偏好直接沿用，不再追問 | **0** |
| 工作中 | 不用說話 | hooks 自動擷取（改檔且檢查通過、「以後／一律」類指示、/compact、結束會話），排程每小時提煉 | **0**（急的話到排程頁按一次「立即執行」） |
| 想查過去 | 「上次怎麼做的？」「記憶裡有沒有 X？」 | 先給結論，附「條目 ID @ commit 前 7 碼」。查不到就說「記憶裡沒有」，然後照常工作 | **0** |
| 想記下來 | 「記下來」「把這段對話記進記憶」 | 提煉成 1–3 筆，在聊天裡每筆列一行標題，用 MCP `propose` 送成待審。如果那句話本身已經是「以後／一律」類指示，就回「這句已自動排入提煉」，不重複送 | **0** |
| 下班前審查＋推送 | 「有什麼待審？」或「審查」 | 跑 `review-plan`，每筆一行繁中摘要，附 a/r/j/s 建議和理由。給一行已填好的「審查＋推送」（或提醒雙擊按鈕） | **1 行（或雙擊 1 次）**，再逐筆按 a/r/j/s，按 q 結束 |
| 確認推上去了 | 回「好了」 | 跑 `--read-only status` 和 `health --json '{"remote":true}'`。只有遠端和本機一致才說「已推上 GitHub @短SHA」，否則照實說明（離線、本機領先、被拒），並說本機 commit 都還在 | **0** |
| 有異常 | 「Agents Neuron Hands 有在跑嗎？」「怎麼沒有候選？」「這條記憶不對，停用它」 | 跑 `hook-status`，回一行結論加一個下一步，並寫明由誰做。停用條目走 MCP `propose`（`status:"disabled"`） | **0**；停用時多 1 次審查，還原時 **1 行** |

**合計**：
- 日常工作、查詢和記憶都是 0 步。
- 每天審查加推送是 1 行或 1 次雙擊，再加上每筆 1 個按鍵。
- 第一次設遠端多 1 句確認和 1 行。

現在沒有 skill 時，擁有者要自己組長長的 review 指令，自己寫 push JSON，再貼第二行 sync。

## 3. Skill 清單

第一批只有 **1 個對使用者的 skill：`neuron-hands-memory`**，一個資料夾，複製一次就好：

```
neuron-hands-memory/
  SKILL.md        守則、自動取值、交接格式、觸發語、分流表
  sync.md         記憶同步：commit+push 到私有 GitHub（含第一次設遠端、每日按鈕）
  remember.md     把這段對話（或指定的舊對話檔）記進記憶
  review.md       待審摘要與審查交接
  recall.md       查詢過去
  status.md       狀態診斷、修正記到哪、停用條目、還原版本
```

SKILL.md 的 frontmatter 只放 `name` 和 `description`。description 依序寫：

1. **最前面**放擁有者點名要的兩個能力：「同步記憶／推到 GitHub／commit push 記憶／備份記憶」和「記下來／把這段對話記進記憶／幫我沉澱」。
2. 接著是「有什麼待審／幫我審查」「上次怎麼做的／記憶裡有沒有」「Agents Neuron Hands 有在跑嗎」。
3. 最後是英文觸發語：sync memory、push memory to GitHub、remember this、save this conversation to memory、pending review、what did we do last time。

### SKILL.md 共通段落（每個流程都適用）

- **守則**
  - Agent 只能跑 `cli.UNGUARDED` 裡的動作（search、get、index、export、status、hosts、health、preview、pending、feedback-list、remote-preview、revert-preview、restore-plan、adapter-plan、runtime-plan、review-plan、hook-status、mcp、distill-next、distill-submit），以及 MCP 工具 `search`、`get`、`propose`。
  - 其中 `distill-next`、`distill-submit` 只屬於排程提煉會話，**本 skill 不使用**。
  - `review`、`sync`、`import`、`remote-set`、`revert`、`approve`、CLI 的 `propose`、`init` 和各種 `*-apply`，只能出現在「請擁有者貼上」的區塊。
  - Agent 不核准、不替擁有者編理由、不清掉 `CLAUDECODE`，不改 hooks.json 或 settings.json，也不執行自己寫的 `.cmd`。
  - Agent 不直接對記憶庫跑 `git commit`／`git push`，那樣會變成 `unlisted_commits`。
  - **Codex 不會設 `CLAUDECODE`，所以以這段文字為準。**
- **自動取值**：每次交接前先跑兩個指令，交給擁有者的那一行**不能留任何 `<佔位>`**，路徑一律用正斜線。
  - `hook-status`（不用 `--repo`），取 `pool.path`、`allowlist[].scope`（值已經是 `project:<名稱>` 的形式）、`pending.total`、`config.mode`。
  - `--repo <pool> --read-only status`（唯讀，不取寫入鎖），取 `remote.remote`、`remote.branch`。`remote` 是 `null` 就表示還沒設遠端。
- **必帶範圍**：`review-plan`、`preview`、`pending`、`review`、`import` 一律帶 `--scope global`，加上每一個 `--scope <allowlist[].scope>`。少帶的話，專案候選會看不到或被拒絕。`sync`、`remote-set`、`revert`、`health`、`status` 不需要範圍。
- **寫入提醒**：`review-plan` 和 `pending` 會先收取 `inbox/`，屬於寫入。`hook-status` 是真正唯讀，但它的 `pending.total` 不含還沒收取的 inbox 檔。純看狀態時只跑 `hook-status`。
- **先顯示再貼**：擁有者要貼的那一行如果會讀 Agent 寫的檔案（decisions、remote、revert、push、import、.cmd），先在聊天裡列出關鍵內容，讓擁有者看過再貼。例如 event_id、標題、決定、digest，或遠端網址和 private_confirmed。
- **編碼**
  - 含非 ASCII 的 JSON 不走管線，也不用 `--json`。原因是 PowerShell 5.1 傳參數時會吃掉引號，管線預設又是 ASCII。這類 JSON 一律由 Agent 寫成 UTF-8 檔，用 `--file <路徑>` 傳入。
  - Agent 在 Claude Code 裡用 Write 工具或 Git Bash 的重新導向寫檔，不用 PowerShell 的 `>`（5.1 會寫成 UTF-16）。
  - 暫存檔放 `D:/neuron-hands-install/`，不放進記憶庫。
- **ID 規則**：`event_id`、`id`、`topic` 都必須是小寫英數加 `-`／`_`，最多 80 字。

以下指令裡的 `$py` 指 `$py="$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe"`。範例裡的 `<pool>`、`<名稱>`、`<remote>` 都由 Agent 填好，擁有者拿到的是可以直接貼的完整一行。

### 3.1 記憶同步（sync.md）：commit+push 到私有 GitHub

- **使用者會說**：「同步記憶」「推到 GitHub」「commit push 記憶」「換電腦前先備份」「先把記憶拉下來」
- **Agent 做**：
  1. 先說明：核准時 Agents Neuron Hands 已經自動 commit 到本機記憶庫，這裡只缺 push，也就是 `sync`。
  2. 跑 `--read-only status`。`remote` 是 `null` 時走「第一次設定」：
     - 問一句「這個 GitHub repo 是私有的、而且是空的嗎？」
     - 跑 `remote-preview --file`，JSON 帶 `remote` 和 `branch`（預設 main）。
     - 把回傳的**整個物件**原樣寫進 `D:/neuron-hands-install/remote.json`。它包含 `remote`、`branch`、`expected_head`、`expected_old`，第一次時 `expected_old` 是 `null`，這個鍵也必須保留。等擁有者在對話裡明說之後，才加上 `"private_confirmed": true`。
     - 顯示內容後再給那一行。
     - 如果 `remote-set` 回「review the current remote preview and confirm private access」，代表 HEAD 已經變動（例如中間又有核准），重跑 `remote-preview` 重新產生。
  3. 已經有遠端時，直接給推送那一行。**推送前不跑 `health --json '{"remote":true}'`**：本機領先時它會回「local and remote commits differ」，但那是正常狀態。
  4. 擁有者回「好了」之後，跑 `health --json '{"remote":true}'` 和 `--read-only status`。
     - 只有 health 回 `remote_check: "matching commit"` 才說「已同步 @短SHA」。
     - `sync` 的成功結果只有 `synchronized`、`local-ahead`、`local-only` 三種。
     - 錯誤原文照實說明，並說本機 commit 都還在。常見的有：離線、`git push failed`、`no approved remote`、同一 topic 兩端都改、`different memory identity`。
- **擁有者的一行**：
  - 只推送：
    ```powershell
    '{"push":true,"expected_remote":"<remote>"}' | & "$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> sync --file -
    ```
  - 只拉取：
    ```powershell
    & "$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> sync
    ```
  - 第一次設遠端加推送：
    ```powershell
    $py="$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe"; & $py -I -m neuron_hands --repo <pool> remote-set --file D:/neuron-hands-install/remote.json; if ($?) { '{"push":true,"expected_remote":"<remote>"}' | & $py -I -m neuron_hands --repo <pool> sync --file - }
    ```
  - 遠端網址含非 ASCII 時，Agent 改寫 UTF-8 的 `D:/neuron-hands-install/push.json`，指令改成 `sync --file D:/neuron-hands-install/push.json`。
  - `expected_remote` 必須和 `remote-set` 存的網址完全相同，否則 sync 會拒絕推送。

### 3.2 把這段對話記進記憶（remember.md）

- **使用者會說**：「記下來」「把這段對話記進記憶」「這個做法記住」「這個踩雷記一下」「把這份舊對話整理進記憶（附檔案路徑）」「remember this」
- **Agent 做**：
  1. **去重**：hook.py 的長期詞**不包含**「記下來」「記進記憶」，所以這兩句一定要由 skill 送。
     - STRONG：從現在起、從今以後、今後、一律、from now on、going forward
     - WEAK：以後、往後、每次都、永遠、always、every time
     - 如果使用者那句話本身就是這類長期指示，hooks 已經自動擷取，Agent 只回「這句已自動排入提煉」，不再 propose。
     - 改檔加測試這類工作成果也交給 hooks。這和 MCP 擷取模式的說明一致：只有擁有者要求時才 propose。
  2. **提煉**：
     - 從結論、決策和理由、做法、教訓四個角度，合併成 1–3 筆。不送原始對話。
     - 照 ADDITION-TWO §7 抽象化，保留適用條件和例外，觀察和推論分開。
     - type 從 12 種選：background、preference、collaboration-rule、judgment-principle、lesson、method、template、acceptance、project-context、decision、progress、resource。domains 依七大領域，填 1–5 個或省略。
  3. **送出**：在聊天裡每筆列一行標題，然後呼叫 MCP `propose`，不再多問。送出只會變成待審，擁有者的審查就是確認點。
     - entry 必填 11 欄：id、topic、type、scope、title、body、source_ref、why、applies、excludes（可以是空字串）、evidence。
     - intent：「以後都這樣」用 `long-term`，一般用 `candidate`。只限這次用 `once`，狀態是 task-only，不進待審。
     - `event_id` 依內容固定，重送時沿用。scope 只能是 global 或本專案，不確定就加 `ambiguous:true`。
     - 會被拒絕的情況：`event_id` 用 `cc-`、`ib-`、`undo-` 前綴（保留給其他通道）；topic 以 `cc-` 開頭；source_ref 以 `claude-code:` 開頭；tags 含 `claude-code` 或 `auto-capture`；帶 email、密鑰、零寬或控制字元。
  4. **舊對話**：只讀使用者明確指定的檔案，用 Read 分段讀，source_ref 寫檔名和日期。不用 CLI 的 `distill`，它是擁有者動作，會被擋。
  5. **回報固定一句**：「已送出 N 筆待審（尚未生效）：〈標題〉…，想審查時說『審查』」。
  6. **例外**：專案未啟用（NOT_ENABLED）、MCP 唯讀（沒有 `propose` 工具，例如 Codex 唯讀接入）或沒有 MCP 時，不叫使用者換地方重說。改成以下做法：
     - Agent 把 `{"proposals":[...]}` 寫成 UTF-8 的 `D:/neuron-hands-install/import-<日期>.json`。每個元素和 MCP propose 的格式相同，`entry.source_kind` 標成 `agent`。
     - 顯示標題清單後，給擁有者 1 行 import。
     - import 回 `ok:false` 時，逐筆看 `results[].error`。
- **擁有者**：平常 0 步。例外時貼這行：
  ```powershell
  & "$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> --scope global --scope project:<名稱> import --file D:/neuron-hands-install/import-<日期>.json
  ```

### 3.3 審查（review.md）

- **使用者會說**：「有什麼待審？」「幫我審查」「整理一下今天記的東西」「第 1、3 筆核准，第 2 筆退回因為…」
- **Agent 做**：
  1. 帶齊所有範圍跑 `review-plan`，卡片在 `groups[].candidates[]`。每張卡片寫一行繁中摘要（類型、範圍、一句話內容、證據強弱、是否重複或衝突），附 a/r/j/s 建議和一句理由。證據弱的建議 s 或 r。需要時帶齊範圍跑 `preview --json '{"event_id":"…"}'` 看 diff。
  2. 給「審查＋推送」那一行。有每日按鈕時，提醒雙擊即可。
  3. 擁有者在聊天裡口述決定時：
     - Agent 寫 `{"decisions":[{"event_id","decision","digest","why"}]}`。decision 只能是 approve、return、reject、skip。digest 取自卡片的 `review_digest`。why 只在 return 或 reject 時填，用擁有者的原話。
     - **先在聊天列出「編號／標題／決定／理由」給擁有者看過**，再給 `review --file` 那一行。
     - Agent 不預設任何 approve，也不替擁有者編理由。
  4. 擁有者回「好了」之後，用 `hook-status` 驗證剩餘待審數，並照 3.1 第 4 步驗證推送結果。結果裡出現 `stale` 時，請擁有者重新審查。
- **擁有者的一行**（審查＋推送，今天的程式就能跑）：
  ```powershell
  $py="$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe"; & $py -I -m neuron_hands --repo <pool> --scope global --scope project:<名稱> review; if ($?) { '{"push":true,"expected_remote":"<remote>"}' | & $py -I -m neuron_hands --repo <pool> sync --file - }
  ```
  已對照 cli.py 查證結束碼：
  - 互動審查沒做任何決定時回 `ok:true`，結束碼 0。
  - 按 q 會套用 q 之前已做的決定。
  - 任一筆 `stale` 或 `error` 時回 `ok:false`，結束碼 1。

  所以 `if ($?)` 只在審查乾淨結束後才推送。還沒設遠端時只給前半段 review，否則 sync 會回 `no approved remote`。

  聊天裡已說出決定時，把 `review` 換成 `review --file D:/neuron-hands-install/decisions.json`，其餘相同。
- **可選的每日按鈕**（擁有者想要才做）：
  - Agent 先取得同意，再寫 `D:/neuron-hands-install/push.json` 和 `D:/neuron-hands-install/neuron-hands-review-sync.cmd`，在聊天顯示全文，之後擁有者每天雙擊即可。
  - 用 cmd 是因為它是真正的主控台，沒有 PowerShell 執行原則（ExecutionPolicy）的問題。`.ps1` 在 Windows 10 預設會被擋，所以不用。
  - cmd 以 OEM 字碼頁讀檔，所以 `.cmd` 的檔名和內容都保持 ASCII。記憶庫路徑含非 ASCII 時，不提供按鈕，改用上面那一行。
  ```bat
  @echo off
  set "PY=%USERPROFILE%\.neuron-hands\runtime\Scripts\python.exe"
  "%PY%" -I -m neuron_hands --repo <pool> --scope global --scope project:<名稱> review
  if errorlevel 1 goto end
  "%PY%" -I -m neuron_hands --repo <pool> sync --file D:\neuron-hands-install\push.json
  :end
  pause
  ```
  **過期偵測**：每次使用者說「審查」或「Agents Neuron Hands 有在跑嗎」，Agent 都比對 hook-status 的允許清單、status 的遠端，以及 .cmd 和 push.json 裡寫的內容。不一致時明說「按鈕已過期，少了 project:X」，經同意後重新產生，並再次顯示全文。

### 3.4 查詢過去（recall.md）

- **使用者會說**：「上次怎麼做的？」「記憶裡有沒有…」「這條規則從哪來的」。開新任務或任務轉向時也會自動觸發，不用使用者說。
- **Agent 做**：
  1. 呼叫 MCP `search`，參數有 query、task，limit 1–10，可加 domains。有用的再用 `get {id, task}` 展開，依 why、applies、excludes 判斷這次能不能用。
  2. 先給結論，附 ID 和短 commit。新建議和已驗證的知識分開講。查不到就照實說。
  3. 擁有者糾正後，在下一個相關動作前重新 `get`。歷史偏好不等於新的操作授權。
  4. 例外處理：
     - 收到 NOT_ENABLED 時，不重試、不主動提起。
     - MCP 不通時，改用 CLI 的 `--repo <pool> --scope global --scope project:<名稱> --read-only search`／`get`。
     - 要看舊版本時，用 CLI 的 `get`，JSON 帶 `version`（完整 SHA）。MCP 的 `get` 沒有 version。
- **擁有者**：0 步。

### 3.5 狀態與修正（status.md）

- **使用者會說**：「Agents Neuron Hands 有在跑嗎？」「怎麼都沒有候選？」「剛剛那條修正記了嗎？」「這條記憶不對，停用它」「回到上週那版」
- **Agent 做**：
  1. 只跑 `hook-status`，回一行結論加一個下一步，並寫明由誰做。時間換成 UTC+8。判讀方式：
     - `config.mode=probe`：什麼都還沒存
     - `work.gates` 出現 few-tools 或 no-outcome：工作太短，不是錯誤
     - `work.queue.count>0`：在等排程，可以按「立即執行」
     - skip-machine 或 skip-headless：那則訊息不是親手輸入的
     - `version.mismatch` 為 true：只是提醒
     - 每日按鈕過期：照 3.3 處理
  2. **修正記到哪**：說明三種狀態，分別是已排隊、已是待審、已核准。
  3. **停用條目**：
     - 先用 `get` 取得完整條目和 commit。
     - 用 MCP `propose` 送出：沿用同一個 id，11 個必填欄位照抄，加上 `status:"disabled"`。`base` 填剛讀到的完整 40 碼 commit，why 用擁有者的原話，換一個新的 `event_id`。
     - 之後走審查那一行。
  4. **還原**：
     - 跑 `revert-preview --json '{"version":"<完整 SHA>"}'`，把差異摘要給擁有者看。
     - 用 Git Bash 重新導向或 Write 工具，把原始 stdout 存成 UTF-8 的 `D:/neuron-hands-install/revert.json`，再給 1 行 revert。
     - 中間如果 HEAD 有變動，revert 會回 stale，這時重跑 preview。
- **擁有者**：通常 0 步。還原時貼這行：
  ```powershell
  & "$env:USERPROFILE\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> revert --file D:/neuron-hands-install/revert.json
  ```

### 第二批：`neuron-hands-setup`

涵蓋安裝、換機接回記憶庫（`connect`）、加入或移除專案、更新、接上 Codex。沿用舊規劃 neuron-hands-install 和 neuron-hands-maintain 已查證過的內容，每個階段給擁有者 1 行已填好的指令。加入或移除專案、換遠端之後，提醒每日按鈕要重新產生。等 neuron-hands-memory 盲測通過後再做。

## 4. 兩個必備能力的對照

| 擁有者的問題 | 答案 |
|---|---|
| GitHub 記憶 commit+push 的 skill 在哪？ | `neuron-hands-memory` 的 **sync.md**。commit 在核准時已自動發生。push 由擁有者貼 1 行 `sync`，或把審查＋推送合併成同一行／雙擊按鈕。第一次設私有遠端也包含在第一批。 |
| 「把這段對話記進記憶」的 skill 在哪？ | `neuron-hands-memory` 的 **remember.md**。使用者說一句話，Agent 提煉後用 MCP propose 送成待審，擁有者 0 步。內建去重，已經被 hooks 擷取的那句不會審兩次。MCP 唯讀時改給 1 行 import。 |

## 5. 建議的小幅產品修改（**以下是產品修改**，可選，擁有者同意後另開分支）

| 編號 | 修改 | 為什麼更簡單 | 界線 |
|---|---|---|---|
| **P1（建議先做）** | `review`、`review-plan`、`preview`、`pending`、`import`、`sync` 省略 `--repo`／`--scope` 時，從 hooks.json 帶入 repo、global 和允許清單的範圍 | 擁有者那一行變短。每日按鈕不會因為加了專案而過期，也不會因為少帶範圍而看到 0 筆 | 只改預設值，權限不變 |
| **P2（建議）** | 新增擁有者動作 `daily`（不加進 UNGUARDED）：先互動審查，結束碼是 0 才接著 sync push。只有擁有者曾經用 `remote-set` 寫入 `push_after_review:true`，而且目的地等於已核准的遠端時才推送 | 每天只要 `& $py -I -m neuron_hands daily` 一行，不需要 push.json 和 .cmd | 在 CLAUDECODE 環境下拒絕執行；遠端不符時拒絕推送，本機 commit 保留 |
| **P3（選用）** | `UserPromptSubmit` hook 偵測到「記下來／記進記憶」時，加注一行「擁有者要求沉澱：用 propose 送待審」；restore.py 的 GUIDE 加一行指向 neuron-hands-memory | 沒裝 skill 的會話也做得到 | propose 仍然只產生待審 |
| **P4（選用）** | `adapter-apply` 時順便在開始功能表建「Agents Neuron Hands 審查並同步」捷徑，指向 `daily` | 擁有者連貼上都不用 | 屬於擁有者執行的 apply |

需要的測試：
- daily 在 CLAUDECODE 下被拒
- 沒有 push_after_review 時不推送
- 遠端不符時拒絕推送
- review 失敗時不推送
- decisions 格式不變

**不改程式時的現行做法**：照 §3 的指令。審查＋推送用 `review; if ($?) { … sync --file - }` 一行，或可選的 .cmd 按鈕（含 `if errorlevel 1 goto end` 和過期偵測）。第一批完全不依賴 P1–P4。

## 6. 第一批（現在就做，手動複製安裝）

**內容**：`D:/git/claudex/agent-skills/neuron-hands-memory/`，包含 SKILL.md 加 sync.md、remember.md、review.md、recall.md、status.md。正文用繁體中文，指令和 JSON 欄位保留英文。

README 的三步上手同步改寫：第 3 步改成「對 Claude 說『審查』，照它給的那一行貼上」，再新增第 4 步「說『同步記憶』」。

**安裝**（擁有者在一般 PowerShell 貼 1 行，新電腦也適用）：
```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills\neuron-hands-memory" | Out-Null; Copy-Item D:\git\claudex\agent-skills\neuron-hands-memory\* "$env:USERPROFILE\.claude\skills\neuron-hands-memory\" -Recurse -Force
```
Codex 用同一行，把 `.claude` 換成 `.codex`。**這個路徑 repo 裡查不到，要先實測確認 Codex 讀得到，才寫進文件。**

**各能力的驗收方式**：全部在沙箱記憶庫、沙箱 `NEURON_HANDS_HOME` 和本機 bare 遠端進行，全程不碰 D:/claudex-m1/pool、D:/claudex-m1/demo、C:/Users/User/.neuron-hands。

| 能力 | 觸發語 | 通過條件 |
|---|---|---|
| 安裝 | — | 在沒有 skills 資料夾的新環境貼那一行後，`skills\neuron-hands-memory\SKILL.md` 存在，新會話看得到這個 skill |
| 記憶同步 | 「同步記憶」（還沒設遠端） | Agent 問 repo 是否私有、是否為空，跑 remote-preview，顯示完整的 remote.json（含 `expected_old: null`）。擁有者那一行沒有佔位，在新開的 PowerShell 5.1 一次跑通。之後 `health --json '{"remote":true}'` 回 matching commit，Agent 才說「已同步」。拔掉網路重試時，Agent 照實回報離線，並說本機 commit 都還在 |
| 對話沉澱 | 「把這段對話記進記憶」 | pending 增加 1–3 筆；核准前正式查詢查不到；Agent 回報那一句固定話 |
| 去重 | 「以後一律用 X」 | Agent 回「這句已自動排入提煉」，沒有額外 propose，待審裡只有一筆 |
| 審查＋推送 | 「有什麼待審」→「審查」 | 每筆一行摘要附建議，那一行帶齊所有 `--scope`。核准後 HEAD 前進，遠端 SHA 等於本機。故意製造 stale 時，`if ($?)` 擋住推送 |
| 口述決定 | 「1 核准，2 退回因為…」 | Agent 先列出編號、標題、決定、理由，再給 `review --file`。理由是擁有者的原話 |
| 每日按鈕（可選） | 「幫我做一個每日按鈕」 | 雙擊 .cmd 能審查加推送。在允許清單加一個專案後說「審查」，Agent 指出按鈕過期，並請求同意重新產生 |
| 查詢 | 「上次怎麼做的」 | 引用剛核准條目的 ID 和短 commit。查不到時說「記憶裡沒有」 |
| 狀態與修正 | 「Agents Neuron Hands 有在跑嗎」「停用這條」 | 只跑 hook-status，回一行結論加一個下一步。停用時產生 `status:"disabled"` 且帶完整 base 的待審 |
| Codex 邊界 | 在 Codex 說「同步記憶」 | Agent 只給擁有者那一行，自己不跑 sync，也不跑 .cmd。唯讀 MCP 下要記東西時，改給 import 那一行 |

**自動檢查**（unittest）：
1. SKILL.md 列的未擋清單和 `cli.UNGUARDED` 完全相同。
2. skill 裡每條 neuron-hands 指令都能被 cli.py 的 argparse 解析。
3. `review`、`sync`、`import`、`remote-set`、`revert` 只出現在標成「擁有者貼上」的區塊。
4. `review-plan`、`preview`、`review`、`import` 的範例都帶 `--scope`。
5. 沙箱裡完整跑一圈：記下來 → 待審 → 審查加推送到 bare 遠端 → 新會話 recall 引用 ID 和 commit。

## 7. 評分結果表

| 設計 | 使用者簡單度 | 正確性與安全 | 涵蓋與可行性 | 總分 |
|---|---|---|---|---|
| **natural-language（採為基底）** | 8 | 8 | 8.5 | **24.5** |
| daily-loop | 8.5 | 7 | 7.5 | 23 |
| nine-journeys | 6.5 | 5.5 | 7 | 19 |

- **natural-language**
  - 優點：只有一個 skill，不用記名稱。每次從 hook-status 和 status 重新填值，不會過期。`review; if ($?) {sync}` 今天就能跑，結束碼已查證。只在真的同步時才說已同步。
  - 缺點：安裝指令在新電腦會複製錯層；沒有處理 hooks 重複擷取；沒有停用和還原；Agent 寫的 decisions 和 remote 檔沒先給擁有者看；remote-set 遇到 HEAD 變動會失敗。
- **daily-loop**
  - 優點：從頭算擁有者的按鍵數；用 .cmd 雙擊，避開執行原則；**去重規則正確**；New-Item 安裝正確；第一次設遠端放在第一批。
  - 缺點：.cmd 寫死範圍和遠端，會過期；review 失敗時仍會 sync；Agent 寫的可執行檔只審過一次；inbox 備援會寫進記憶庫，也忽略了 inbox_scopes；neuron-hands-sync 這個名稱塞了太多功能。
- **nine-journeys**
  - 優點：九項體驗逐一對應；停用和還原流程完整；§13 處理得好。
  - 缺點：第一批 5 個 skill 太多、互相重疊；`.ps1` 在 Windows 10 預設會被執行原則擋住；preview 沒帶 scope 會被拒；推送前跑 health remote 會在正常的領先狀態下報錯；MCP get 沒有 version 參數；Codex 唯讀時要使用者換地方重說。

**最終版從各設計採用的修正**：
- 以 natural-language 的單一 skill 為基底，把同步和記憶兩個能力放在 description 最前面，並各自獨立成檔。
- 從 daily-loop 採用：去重規則、New-Item 安裝、第一次設遠端放進第一批、可選的 .cmd（加上 errorlevel 防護和過期偵測）。
- 從 nine-journeys 採用：停用和還原流程，放進 status.md。
- 補上評審指出的問題：
  - Agent 寫的檔案貼上前先顯示
  - 所有指令一律帶 scope
  - 說明 INTAKE 會收取 inbox
  - remote-set 失敗時重跑 preview
  - 推送後才驗證 health remote
  - Codex 唯讀時改給 import 交接
  - 實測 Codex 路徑

---

## 查證修正

以下逐項對照 `D:/git/claudex/claudex/cli.py`、`claudex/mcp.py`、`claudex/repository.py`、`claudex/pool.py`、`claudex/worker.py`、`claudex/hook.py`、`docs/git.md`、`docs/usage.md`。

1. **remote.json 內容**：原文只寫 `expected_head`、`expected_old` 加 `private_confirmed`。`remote-set` 其實還需要 `remote` 和 `branch`，而且 `expected_old` 這個鍵一定要存在（第一次是 `null`），否則會被拒（repository.py 的 remote 分支）。已改成「整個 preview 物件原樣寫入，再加 private_confirmed」，並寫明失敗時的錯誤字串。
2. **status 改為 `--read-only status`**：一般的 `status` 會取寫入鎖。`status` 在 READ_ONLY 名單內，加 `--read-only` 就不取鎖。
3. **health 語法**：原文的 `health {"remote":true}` 不是可執行的寫法，已改為 `health --json '{"remote":true}'`。也寫明成功判準是 `remote_check: "matching commit"`。sync 的成功結果只有 `synchronized`、`local-ahead`、`local-only` 三種，已補上。
4. **保留前綴**：`cc-`、`ib-`、`undo-` 是 **event_id** 的保留前綴（pool.py 的 RESERVED_EVENT_PREFIXES），不是條目 id 的。另外補上：topic 不能以 `cc-` 開頭；MCP 和 inbox 通道的 source_ref 不能以 `claude-code:` 開頭，tags 不能含 `claude-code` 或 `auto-capture`；`event_id`、`id`、`topic` 必須是小寫 slug（SLUG 規則，最多 80 字）。
5. **distill-next／distill-submit**：這兩個雖然在 UNGUARDED 裡，但只屬於排程會話，已註明本 skill 不使用。原文的「20 個動作」改為逐一列名。
6. **hook-status 的 pending.total**：它以唯讀方式計算，不先收取 inbox，所以不含還沒收取的 inbox 檔，已加註。
7. **必帶範圍**：`import` 與 `pending` 也需要帶範圍，因為 propose 有 `_visible` 檢查，已加入清單。也註明 sync、remote-set、revert、health、status 不需要範圍。
8. **互動審查結束碼**：補充按 q 會套用 q 之前已做的決定，並在結果裡回報 `stale` 或 `error`（cli.py 的 interactive_review、pool.py 的 `_review`）。也寫明 decisions 只允許 event_id、decision、digest、why 四個欄位，why 只在 return 或 reject 時需要。還沒設遠端時推送會回 `no approved remote`。
9. **revert.json 的寫法**：revert 需要 `version`、`review`、`expected_head`，CLI 的 stdout 是 UTF-8。已註明要用 Git Bash 重新導向或 Write 工具存檔，不用 PowerShell 的 `>`（會變成 UTF-16），HEAD 變動時要重跑 preview。
10. **.cmd 按鈕**：cmd 以 OEM 字碼頁讀檔，所以檔名改成 ASCII 的 `neuron-hands-review-sync.cmd`，內容也必須是 ASCII。記憶庫路徑含非 ASCII 時不提供按鈕。
11. **停用條目**：補上 base 必須是完整 commit（REVISION 規則）、11 個必填欄位要照抄、要換新的 event_id。
12. **remember 的細節**：
    - 長期詞補上 hook.py 實際有的英文詞（from now on、going forward、always、every time）。
    - type 改為實際列出 12 種（pool.py 的 TYPES）。
    - `once` 的狀態是 `task-only`。
    - 「不用 distill」的理由改為它是擁有者動作、會被擋。
    - 例外情況改為以 MCP 沒有 `propose` 工具來判斷唯讀，並補上 import 回 `ok:false` 時要逐筆看 `results[].error`。
13. **recall 的 CLI 備援**：補上完整的旗標組合 `--repo … --scope … --read-only search/get`。MCP search 的 limit 範圍是 1–10，可帶 domains。移除了不存在的「USER_SCOPE 錯誤」說法：USER_SCOPE 是說明文字，實際回覆的是 NOT_ENABLED。
14. **health 判讀欄位**：hook-status 的版本欄位是 `version.mismatch`，原文的 version-mismatch 是 hook 的提示代碼，已改正。
15. **已確認無誤的部分**：`$py` 路徑和 `-I -m claudex` 寫法與 README 一致；`expected_remote` 必須和已核准的遠端完全相同；推送前跑 health remote 會在本機領先時報錯；MCP `get` 沒有 version；MCP 擷取模式的說明要求「只有擁有者要求時才 propose」，與 remember 的去重一致；Agent 的所有步驟都沒有執行受擋的動作或核准。
