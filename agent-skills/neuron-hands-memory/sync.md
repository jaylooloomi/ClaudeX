# 記憶同步：commit + push 到私有 GitHub

使用者說「同步記憶」「推到 GitHub」「commit push 記憶」「換電腦前先備份」「先把記憶拉下來」時照這份做。

先跟使用者說清楚：**commit 在生效時已經自動做了**（每次生效或核准都會在本機記憶庫產生 commit）。設了私有遠端之後，**推送也是自動的**（擁有者決定 E）：生效後會在背景推上去，不用使用者操作。同步只在第一次設定遠端、背景推送失敗，或要從遠端拉回來時才需要。都由你執行，擁有者不用開 PowerShell 或任何終端機；第一次設定遠端也只要擁有者在對話裡打「同意 代碼」。

## 0. 先看背景推送的狀態

照 SKILL.md 的「自動取值」跑 `hook-status`，看 `push`：

- `due` 是 `false`：沒有待推的 commit。若 `status` 的 `remote` 有值，已經推上去了。
- `due` 是 `true`：還有 commit 等著推，`at` 是從何時開始。直接替使用者推一次：

  ```bash
  'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' sync-due
  ```

  - 回 `synchronized`：說「已推上 GitHub @<version 前 7 碼>」。
  - 回 `queued` 或 `waiting`（`code` 是 `offline`、`push-failed`、`remote-moved`，或 `waiting` 時沒有 `code`）：commit 都還在本機，之後會自動重試。說「已存在本機，稍後自動推送」。
    - `offline`：連不上遠端，請使用者確認網路。
    - `push-failed`：多半是 GitHub 登入。不要叫擁有者開終端機跑 `git push`；改用 token 環境變數（第 5 節）。
    - `remote-moved`：遠端在推送時剛好變了，之後會自動重試。
  - 回 `held`，`code` 是 `merge-conflict`：遠端有相關的變更，要擁有者決定。照第 3 節跑一次 `sync` 拿到錯誤原文，照第 4 節說明，不要自己改檔或重試。其他 `held` 代碼（`identity`、`remote-refs`、`branch`、`remote-policy`、`local-changes`、`unapproved-paths`）也一樣照實說明，交給擁有者處理。
  - 回 `local-only`：沒有設遠端，走第 2 節。
  - 回 `busy`：另一個寫入正在進行，稍後再跑一次。

第 2 節的 `remote-set` 是擁有者的動作：你用 `owner-plan` 準備，擁有者在對話裡打「同意 代碼」後你用 `owner-run` 執行；第 3 節的 `sync` 你自己執行。

## 1. 看現在的狀態

照 SKILL.md 的「自動取值」跑 `hook-status` 取 `<pool>`，再跑：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' status --read-only
```

- `remote` 是 `null`：還沒設遠端，走第 2 節。
- `remote` 有值：記下 `remote.remote`（下面的 `<remote>`），走第 3 節。
- `clean` 是 `false`：記憶庫有未提交的變更，同步會被拒。照實告訴擁有者，不要自己清。

## 2. 第一次設定私有遠端

1. 請擁有者在 GitHub 網頁建一個**私有、空的** repo：README、.gitignore、License 都不要勾。把網址貼回對話（例如 `https://github.com/<帳號>/<repo>.git`）。
2. 問一句：「這個 repo 是私有的、而且是空的嗎？」擁有者明確回答「是」之前，不要往下做。
3. 預覽：把 `{"remote":"<remote>","branch":"main"}` 寫成 `D:/neuron-hands-install/remote-preview.json`，再執行：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' remote-preview --file 'D:/neuron-hands-install/remote-preview.json'
   ```

4. 把回傳的**整個物件**原樣寫進 `D:/neuron-hands-install/remote.json`（含 `remote`、`branch`、`expected_head`、`expected_old`；第一次 `expected_old` 是 `null`，這個鍵也要保留），再加上 `"private_confirmed": true`。用 Write 工具寫，UTF-8。
5. 照 SKILL.md 的「擁有者同意」請擁有者同意設遠端（`D:/neuron-hands-install/owner-plan.json` 內容 `{"action":"remote-set","file":"D:/neuron-hands-install/remote.json"}`）：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' owner-plan --file 'D:/neuron-hands-install/owner-plan.json'
   ```

   把 `tell_owner` 原樣轉告；擁有者打「同意 代碼」後把 `{"code":"<代碼>"}` 寫成 `D:/neuron-hands-install/owner-run.json` 並執行 `owner-run`，成功（`"changed": true`）再照第 3 節自己做第一次推送：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands owner-run --file 'D:/neuron-hands-install/owner-run.json'
   ```

   跟擁有者說的話例如：「接下來要把記憶庫的備份位置設成你剛建的私有 GitHub 庫，之後新的記憶都會自動推上去。」然後原樣轉告 `tell_owner`。

   `owner-plan`／`owner-run` 回「transcript cannot be found」時，先照 SKILL.md 的「找不到對話紀錄時」請擁有者開新對話再試。仍然不行、而且擁有者說要自己做時，先用 Write 工具寫好 `D:/neuron-hands-install/push.json`（內容 `{"push": true, "expected_remote": "<remote>"}`），再給這一行，請擁有者在「命令提示字元」（不是 PowerShell）貼上（設遠端，成功才接著第一次推送）：

   ```bat
   "%USERPROFILE%\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> remote-set --file D:/neuron-hands-install/remote.json && "%USERPROFILE%\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> sync --file D:/neuron-hands-install/push.json
   ```

   應該會看到：先印出含 `"changed": true` 的結果，再印出 `"status": "synchronized"`。

- `remote-set` 回 `review the current remote preview and confirm private access`：中間 HEAD 變了（例如又核准了一筆），重跑第 3、4 步再給一次。
- `sync` 回 `is not an Agents Neuron Hands memory pool`：那個 repo 不是空的（建立時勾了 README 等），請擁有者換一個空的 repo。

## 3. 推送（已經有遠端）

你自己執行。`<remote>` 是 `status` 的 `remote.remote`：GitHub 這類網址必須**一字不差**；遠端是本機資料夾時（例如測試用的 bare repo）改寫成正斜線，Agents Neuron Hands 接受同一路徑的任何寫法，也免去 JSON 裡反斜線要寫成 `\\` 的麻煩：

先用 Write 工具寫 UTF-8 的 `D:/neuron-hands-install/push.json`（內容 `{"push": true, "expected_remote": "<remote>"}`）：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' sync --file 'D:/neuron-hands-install/push.json'
```

應該會看到：`"status": "synchronized"`。

推送前**不要**跑 `health` 的遠端比對：本機領先遠端時它會回 `local and remote commits differ`，那是正常狀態。

只想拉回遠端的新內容（換電腦後、或另一台推過）時：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' sync
```

## 4. 推送之後確認

把 `{"remote":true}` 寫成 `D:/neuron-hands-install/health.json`：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' health --file 'D:/neuron-hands-install/health.json'
```

- 回 `"remote_check": "matching commit"` 才說「已同步到 GitHub @<version 前 7 碼>」。
- 否則照錯誤原文說明，並告訴擁有者本機 commit 都還在：
  - `no approved remote`：還沒設遠端，走第 2 節。
  - `a push requires the exact approved remote as expected_remote`：網址和已核准的不同，重新取值再給。
  - `git push failed`：多半是離線或 GitHub 登入；請擁有者確認網路。是登入問題時改用 token 環境變數（第 5 節），不要叫擁有者開終端機。
  - `merge conflict needs review`：兩台電腦改了同一個主題檔，照錯誤裡的 commit 說明，請擁有者決定。
  - `different memory identity`：遠端是另一個記憶庫，不要推。
- `sync` 只會回三種成功狀態：`synchronized`（一致）、`local-ahead`（沒要求推送，本機領先）、`local-only`（沒有遠端）。

## 5. GitHub 登入失敗：改用 token 環境變數

推送因為 GitHub 登入失敗時（`push-failed`、`git push failed`，或 `hook-status` 的 `push.error` 提到認證），改讓 Agents Neuron Hands 從環境變數讀 token，不靠 Windows 的認證視窗：

1. 請擁有者**自己**設定環境變數（不要貼進對話）：在 GitHub 建一個只給記憶庫那個 repo、權限只有 **Contents: Read and write** 的 fine-grained token；按「開始」，搜尋「編輯您帳戶的環境變數」並開啟，在「使用者變數」按「新增」，名稱填 `GithubSelfToken`，值貼上 token，按「確定」兩次；然後完全關掉 Claude app 再打開，回到對話說「好了」。
2. 新對話裡確認變數看得到，但不印出值：

   ```bash
   [ -n "$GithubSelfToken" ] && echo set || echo missing
   ```

3. 照第 2 節第 3 到 5 步重做一次遠端設定，只是 `remote-preview.json` 多帶 `"token_env":"GithubSelfToken"`（遠端網址不變），例如 `{"remote":"<remote>","branch":"main","token_env":"GithubSelfToken"}`：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' remote-preview --file 'D:/neuron-hands-install/remote-preview.json'
   ```

   `owner-plan` 的說明會寫「用環境變數 GithubSelfToken 裡的 token 登入（只記名稱，不記 token）」。擁有者打「同意 代碼」、`owner-run` 成功後，照第 3 節推送一次；`status` 的 `remote` 應有 `"token_env_set": true`。

