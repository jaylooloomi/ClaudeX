# 審查待審候選（並順便推送）

使用者說「有什麼待審」「幫我審查」「整理一下今天記的東西」「第 1、3 筆核准，第 2 筆退回因為…」時照這份做。

**只有擁有者能決定。** 你負責把每筆候選講清楚、給建議，擁有者在對話裡打字決定（例如「第 1 筆核准」），你再執行 `decide` 套用。你不預設任何決定，也不替擁有者編理由；`decide` 只接受擁有者在這個會話親手輸入、hook 記下的決定，你帶不進任何決定。

## 1. 列出待審並摘要

照 SKILL.md 的「自動取值」取 `<pool>` 和所有範圍，然後（範圍要帶齊）：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> review-plan
```

卡片在 `groups[].candidates[]`。沒有卡片就說「目前沒有待審」，結束。沒有命中審查關卡的候選早已直接生效，不會出現在這裡；卡片的 `gates` 說明它為什麼停下來（`sensitive`、`conflict`、`external`），沒有 `gates` 但有 `warnings` 的是還缺欄位的草稿，由送件的 Agent 補齊，不給擁有者決定。（`review-plan` 會順便收取 `inbox/`，使用者問「有什麼待審」時這樣做是對的，收進來的候選也該讓擁有者看到。）

**只替帶 `gates` 的卡片編號**，依 `review-plan` 的順序從 1 開始。記下 `version` 和這些卡片的 `event_id`（照編號順序），第 2 節要原樣帶上。

每張卡片在聊天裡寫一行：編號、一句話內容、類型、範圍、為什麼停下（`gates`）、證據強不強、有沒有和既有記憶重複或衝突，最後是建議（核准／退回／拒絕／略過）和一句理由。證據弱、範圍不清楚或像是一次性的內容，建議略過或退回。

需要看差異時（範圍一樣要帶齊）：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> preview --json '{"event_id":"<event_id>"}'
```

最後告訴擁有者怎麼回：「請直接打，例如『第 1 筆核准，第 2 筆退回』、『approve 1』或『全部核准』。」

## 2. 擁有者打字決定之後：執行 decide

擁有者的那一句要**只有**編號和動作（核准、退回、拒絕、略過，或 approve、return、reject、skip），例如「第 1 筆核准，第 2 筆退回」「1 核准 2 拒絕」「全部核准」。夾在其他句子裡的「第 1 筆核准也可以吧」不算；同一編號給兩種動作也不算。不清楚時請擁有者照格式再打一次，不要自己猜。

然後在 bash 執行（`version`、`shown` 用第 1 節記下的值，`shown` 依編號順序）：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex decide --json '{"version":"<review-plan 的 version>","shown":["<第 1 筆的 event_id>","<第 2 筆的 event_id>"]}'
```

- 不帶決定、不帶理由；理由由系統寫成「擁有者在對話中決定」。擁有者說了退回的原因，就在聊天裡轉述，不要放進指令。
- 擁有者打字之後要在 10 分鐘內執行（`choice_window`）；同一句話只能用一次。
- 回 `stale`：卡片在顯示後變了。重新從第 1 節開始，再請擁有者打一次。
- 回「no owner decision is recorded」：hook 沒有記到（例如那句話夾了其他內容，或是在別的會話打的）。請擁有者照格式再打一次。
- 回「not one the owner typed」或「cannot be identified」：照實告訴擁有者，不要繞過。改用第 4 節的 PowerShell。
- 套用後的新 commit 會在背景推送，結果的 `push` 說明狀態（見 [sync.md](sync.md)）。

## 3. 擁有者說「好了」之後

- 用 `hook-status` 看 `pending.total` 剩幾筆。
- 結果裡有 `error`：照訊息說明（例如「there is no gated card 3」是編號超出範圍）。
- 回報：「核准 N 筆、退回 N 筆、略過 N 筆」，或照實說哪裡沒成功。

## 4. 擁有者想自己在終端機審查時

擁有者說「我自己審」或 `decide` 無法使用時，給這一行，由擁有者在 PowerShell 執行（每筆顯示一張卡片，按 `a` 核准、`r` 退回、`j` 拒絕、`s` 略過、`q` 結束；要用 PowerShell 或命令提示字元，Git Bash 不行）：

```powershell
& "$env:USERPROFILE\.claudex\runtime\Scripts\python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> review
```

## 可選：每日按鈕

擁有者說「幫我做一個每日按鈕」時才做。先取得同意，再寫兩個檔案，**並在聊天顯示全文**：

- `D:/claudex-install/push.json`：`{"push": true, "expected_remote": "<remote>"}`
- `D:/claudex-install/ClaudeX-review-sync.cmd`（內容和檔名都只能是 ASCII；記憶庫路徑有非 ASCII 時不做按鈕，改用第 4 節那一行）：

  ```bat
  @echo off
  set "PY=%USERPROFILE%\.claudex\runtime\Scripts\python.exe"
  "%PY%" -I -m claudex --repo <pool> --scope global --scope project:<名稱> review
  if errorlevel 1 goto end
  "%PY%" -I -m claudex --repo <pool> sync --file D:\claudex-install\push.json
  :end
  pause
  ```

之後擁有者每天雙擊這個檔案就能審查並推送。你不要自己執行它。

每次使用者說「審查」或「ClaudeX 有在跑嗎」時，比對 `hook-status` 的允許清單、`status` 的遠端，和按鈕裡寫的範圍與遠端；不一致就說「每日按鈕已過期（少了 project:X）」，經同意後重新產生並再次顯示全文。
