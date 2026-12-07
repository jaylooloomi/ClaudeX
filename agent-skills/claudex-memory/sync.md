# 記憶同步：commit + push 到私有 GitHub

使用者說「同步記憶」「推到 GitHub」「commit push 記憶」「換電腦前先備份」「先把記憶拉下來」時照這份做。

先跟使用者說清楚：**commit 在生效時已經自動做了**（每次生效或核准都會在本機記憶庫產生 commit）。設了私有遠端之後，**推送也是自動的**（擁有者決定 E）：生效後會在背景推上去，不用使用者操作。同步只在第一次設定遠端、背景推送失敗，或要從遠端拉回來時才需要。都由你執行，不用擁有者開 PowerShell；第一次設定遠端也只要擁有者在對話裡打「同意 代碼」。

## 0. 先看背景推送的狀態

照 SKILL.md 的「自動取值」跑 `hook-status`，看 `push`：

- `due` 是 `false`：沒有待推的 commit。若 `status` 的 `remote` 有值，已經推上去了。
- `due` 是 `true`：還有 commit 等著推，`at` 是從何時開始。直接替使用者推一次，不用 PowerShell：

  ```bash
  "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> sync-due
  ```

  - 回 `synchronized`：說「已推上 GitHub @<version 前 7 碼>」。
  - 回 `queued` 或 `waiting`（`code` 是 `offline`、`push-failed`、`remote-moved`，或 `waiting` 時沒有 `code`）：commit 都還在本機，之後會自動重試。說「已存在本機，稍後自動推送」。
    - `offline`：連不上遠端，請使用者確認網路。
    - `push-failed`：多半是 GitHub 登入；請擁有者在一般 PowerShell 跑一次 `git push`，讓 Git 認證視窗出現。
    - `remote-moved`：遠端在推送時剛好變了，之後會自動重試。
  - 回 `held`，`code` 是 `merge-conflict`：遠端有相關的變更，要擁有者決定。照第 3 節跑一次 `sync` 拿到錯誤原文，照第 4 節說明，不要自己改檔或重試。其他 `held` 代碼（`identity`、`remote-refs`、`branch`、`remote-policy`、`local-changes`、`unapproved-paths`）也一樣照實說明，交給擁有者處理。
  - 回 `local-only`：沒有設遠端，走第 2 節。
  - 回 `busy`：另一個寫入正在進行，稍後再跑一次。

第 2 節的 `remote-set` 是擁有者的動作：你用 `owner-plan` 準備，擁有者在對話裡打「同意 代碼」後你用 `owner-run` 執行；第 3 節的 `sync` 你自己執行。

## 1. 看現在的狀態

照 SKILL.md 的「自動取值」跑 `hook-status` 取 `<pool>`，再跑：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --read-only status
```

- `remote` 是 `null`：還沒設遠端，走第 2 節。
- `remote` 有值：記下 `remote.remote`（下面的 `<remote>`），走第 3 節。
- `clean` 是 `false`：記憶庫有未提交的變更，同步會被拒。照實告訴擁有者，不要自己清。

## 2. 第一次設定私有遠端

1. 請擁有者在 GitHub 網頁建一個**私有、空的** repo：README、.gitignore、License 都不要勾。把網址貼回對話（例如 `https://github.com/<帳號>/<repo>.git`）。
2. 問一句：「這個 repo 是私有的、而且是空的嗎？」擁有者明確回答「是」之前，不要往下做。
3. 預覽：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> remote-preview --json '{"remote":"<remote>","branch":"main"}'
   ```

4. 把回傳的**整個物件**原樣寫進 `D:/claudex-install/remote.json`（含 `remote`、`branch`、`expected_head`、`expected_old`；第一次 `expected_old` 是 `null`，這個鍵也要保留），再加上 `"private_confirmed": true`。用 Write 工具寫，UTF-8。
5. 照 SKILL.md 的「擁有者同意」請擁有者同意設遠端：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> owner-plan --json '{"action":"remote-set","file":"D:/claudex-install/remote.json"}'
   ```

   把 `tell_owner` 原樣轉告；擁有者打「同意 代碼」後執行 `owner-run`，成功（`"changed": true`）再照第 3 節自己做第一次推送：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex owner-run --json '{"code":"<代碼>"}'
   ```

   `owner-run` 回「transcript cannot be found」時才改給擁有者這一行 PowerShell（設遠端，成功才接著第一次推送）：

   ```powershell
   $py="$env:USERPROFILE\.claudex\runtime\Scripts\python.exe"; & $py -I -m claudex --repo <pool> remote-set --file D:/claudex-install/remote.json; if ($?) { '{"push":true,"expected_remote":"<remote>"}' | & $py -I -m claudex --repo <pool> sync --file - }
   ```

   應該會看到：先印出含 `"changed": true` 的結果，再印出 `"status": "synchronized"`。

- `remote-set` 回 `review the current remote preview and confirm private access`：中間 HEAD 變了（例如又核准了一筆），重跑第 3、4 步再給一次。
- `sync` 回 `is not a ClaudeX memory pool`：那個 repo 不是空的（建立時勾了 README 等），請擁有者換一個空的 repo。

## 3. 推送（已經有遠端）

你自己執行。`<remote>` 是 `status` 的 `remote.remote`：GitHub 這類網址必須**一字不差**；遠端是本機資料夾時（例如測試用的 bare repo）改寫成正斜線，ClaudeX 接受同一路徑的任何寫法，也免去 JSON 裡反斜線要寫成 `\\` 的麻煩：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> sync --json '{"push":true,"expected_remote":"<remote>"}'
```

應該會看到：`"status": "synchronized"`。

遠端網址含非 ASCII 時，用 Write 工具寫 UTF-8 的 `D:/claudex-install/push.json`（內容 `{"push": true, "expected_remote": "<remote>"}`），指令改成 `sync --file D:/claudex-install/push.json`。

推送前**不要**跑 `health` 的遠端比對：本機領先遠端時它會回 `local and remote commits differ`，那是正常狀態。

只想拉回遠端的新內容（換電腦後、或另一台推過）時：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> sync
```

## 4. 推送之後確認

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> health --json '{"remote":true}'
```

- 回 `"remote_check": "matching commit"` 才說「已同步到 GitHub @<version 前 7 碼>」。
- 否則照錯誤原文說明，並告訴擁有者本機 commit 都還在：
  - `no approved remote`：還沒設遠端，走第 2 節。
  - `a push requires the exact approved remote as expected_remote`：網址和已核准的不同，重新取值再給。
  - `git push failed`：多半是離線或 GitHub 登入；請擁有者確認網路，或在一般 PowerShell 跑一次 `git push` 讓 Git 認證視窗出現。
  - `merge conflict needs review`：兩台電腦改了同一個主題檔，照錯誤裡的 commit 說明，請擁有者決定。
  - `different memory identity`：遠端是另一個記憶庫，不要推。
- `sync` 只會回三種成功狀態：`synchronized`（一致）、`local-ahead`（沒要求推送，本機領先）、`local-only`（沒有遠端）。
