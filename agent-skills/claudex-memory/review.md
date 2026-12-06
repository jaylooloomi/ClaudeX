# 審查待審候選（並順便推送）

使用者說「有什麼待審」「幫我審查」「整理一下今天記的東西」「第 1、3 筆核准，第 2 筆退回因為…」時照這份做。

**只有擁有者能核准。** 你負責把每筆候選講清楚、給建議，然後交給擁有者一行指令，由擁有者在 PowerShell 逐筆決定。你不預設任何核准，也不替擁有者編理由。

## 1. 列出待審並摘要

照 SKILL.md 的「自動取值」取 `<pool>` 和所有範圍，然後（範圍要帶齊）：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> review-plan
```

卡片在 `groups[].candidates[]`。沒有卡片就說「目前沒有待審」，結束。沒有命中審查關卡的候選早已直接生效，不會出現在這裡；卡片的 `gates` 說明它為什麼停下來（`sensitive`、`conflict`、`external`），沒有 `gates` 但有 `warnings` 的是還缺欄位的草稿。（`review-plan` 會順便收取 `inbox/`，使用者問「有什麼待審」時這樣做是對的，收進來的候選也該讓擁有者看到。）

擁有者決定的和你的建議不同時（例如你建議略過，擁有者要核准），提醒一句原因就照擁有者的決定做，不要再三追問。

每張卡片在聊天裡寫一行：編號、一句話內容、類型、範圍、證據強不強、有沒有和既有記憶重複或衝突，最後是建議（a 核准／r 退回／j 拒絕／s 略過）和一句理由。證據弱、範圍不清楚或像是一次性的內容，建議 s 或 r。

需要看差異時（範圍一樣要帶齊）：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> preview --json '{"event_id":"<event_id>"}'
```

## 2. 交給擁有者：審查，乾淨結束後推送

已經設好遠端（`status` 的 `remote` 不是 `null`）時給這一行；`<remote>` 的寫法照 [sync.md](sync.md) 第 3 節（網址一字不差，本機資料夾改正斜線）：

```powershell
$py="$env:USERPROFILE\.claudex\runtime\Scripts\python.exe"; & $py -I -m claudex --repo <pool> --scope global --scope project:<名稱> review; if ($?) { '{"push":true,"expected_remote":"<remote>"}' | & $py -I -m claudex --repo <pool> sync --file - }
```

還沒設遠端時只給前半段：

```powershell
& "$env:USERPROFILE\.claudex\runtime\Scripts\python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> review
```

並提醒：「想推到 GitHub 時跟我說『同步記憶』。」

告訴擁有者怎麼按：每筆會顯示一張卡片，按 `a` 核准、`r` 退回（要輸入理由）、`j` 拒絕（要輸入理由）、`s` 略過、`q` 結束；按 `q` 之前做的決定仍會送出。要用 PowerShell 或命令提示字元，Git Bash 不行。

`if ($?)` 只有在審查乾淨結束時才推送；任何一筆 `stale` 或 `error` 時不會推。

## 3. 擁有者在聊天裡直接說出決定時

例如「1 核准，2 退回因為範圍太大，3 略過」：

1. 寫 `D:/claudex-install/decisions.json`（UTF-8）：

   ```json
   {"decisions": [
     {"event_id": "<卡片的 event_id>", "decision": "approve", "digest": "<卡片的 review_digest>"},
     {"event_id": "<…>", "decision": "return", "digest": "<…>", "why": "<擁有者的原話>"}
   ]}
   ```

   `decision` 只能是 approve、return、reject、skip；`why` 只在 return、reject 時填，用擁有者的原話。擁有者沒有提到的卡片不要放進去。
2. **先在聊天列出「編號／標題／決定／理由」給擁有者看過**，再給第 2 節那一行，把 `review` 換成 `review --file D:/claudex-install/decisions.json`。

## 4. 擁有者說「好了」之後

- 用 `hook-status` 看 `pending.total` 剩幾筆。
- 有推送時照 [sync.md](sync.md) 第 4 節確認遠端。
- 結果裡有 `stale`：那筆候選看過之後記憶庫又變了，請擁有者再審一次（重新從第 1 步開始）。
- 回報：「核准 N 筆、退回 N 筆、略過 N 筆；已同步到 GitHub @<前 7 碼>」，或照實說哪裡沒成功。

## 可選：每日按鈕

擁有者說「幫我做一個每日按鈕」時才做。先取得同意，再寫兩個檔案，**並在聊天顯示全文**：

- `D:/claudex-install/push.json`：`{"push": true, "expected_remote": "<remote>"}`
- `D:/claudex-install/ClaudeX-review-sync.cmd`（內容和檔名都只能是 ASCII；記憶庫路徑有非 ASCII 時不做按鈕，改用第 2 節那一行）：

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
