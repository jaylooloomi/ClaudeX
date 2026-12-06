# 教學：把以前的對話沉澱成經驗，再推上 GitHub

這份教學帶你走一次完整流程：在另一個對話視窗請 Claude 把你以前的對話整理成經驗，你審查核准後，記憶自動推到 GitHub 私有庫，最後在 GitHub 上看到更新。全程你只需要「說話」和「在 PowerShell 貼一行」。

## 已經幫你準備好的

| 項目 | 狀態 |
| --- | --- |
| `claudex-memory` skill | 已裝在 `%USERPROFILE%\.claude\skills\claudex-memory`，新會話會自動載入 |
| 記憶庫 | `D:\claudex-m1\pool` |
| GitHub 私有庫 | <https://github.com/jaylooloomi/claudex-pool>（私有，已完成第一次推送） |
| 已啟用 ClaudeX 的專案資料夾 | `D:\claudex-m1\demo`（在這裡 Claude 可以直接送候選） |

`ClaudeX-Memory` 是 11/28 建的舊格式記憶庫，這次沒有動它。

## 第 1 步：開一個新的對話視窗

在 Claude app 的 Code 分頁開**新會話**，資料夾選 `D:\claudex-m1\demo`。

> 選其他資料夾也可以，只是 Claude 沒辦法直接送候選，會多給你一行「匯入」指令讓你貼。

## 第 2 步：請 Claude 沉澱以前的對話

直接說，例如：

- 「列出我以前的對話，我要挑一個沉澱成經驗」
- 「把我以前做會議 agent 的那個對話沉澱成經驗」
- 「把上週做麻將遊戲的對話整理進記憶」

Claude 會：

1. 列出你最近的對話（標題、日期、資料夾），請你挑一個；你講得夠明確時會直接選。
2. 分頁讀那段對話（先看開頭和結尾，必要時再看中間）。
3. 整理出 2–5 筆之後用得到的經驗：踩過的雷、做法、做過的決定和理由、你的偏好。
4. 送成「待審候選」，回你一句「已送出 N 筆待審（還沒生效）」。

第一次讀 `C:\Users\<你>\.claude\projects` 底下的對話紀錄時，Claude Code 可能會問你要不要允許執行，按允許即可。這個讀取是唯讀的，原始對話不會被存進記憶庫，只有整理後的經驗會。

## 第 3 步：審查

在同一個視窗說「**審查**」。Claude 會把每筆候選用一句話說明，附上建議（a 核准、r 退回、j 拒絕、s 略過）和理由，最後給你一行指令。

## 第 4 步：在 PowerShell 貼上那一行

1. 從開始功能表開 **PowerShell**（不要用 Claude 裡的終端機）。
2. 貼上 Claude 給的那一行，按 Enter。
3. 每筆會顯示一張卡片，按：
   - `a` 核准、`r` 退回（要打理由）、`j` 拒絕（要打理由）、`s` 略過、`q` 結束
4. 審完後，這一行會**自動把核准的記憶推到 GitHub**，最後印出 `"status": "synchronized"`。

只有你能核准，Claude 不會替你按。

## 第 5 步：回 Claude「好了」

Claude 會檢查本機和 GitHub 是否一致，回你「已同步到 GitHub @xxxxxxx」。

## 第 6 步：在 GitHub 看到更新

打開 <https://github.com/jaylooloomi/claudex-pool/commits/main>：

- 最上面會有一筆 `Review memory …` 的 commit，就是你剛核准的經驗。
- 點進 `experiences/` 資料夾可以看到新條目的 Markdown 檔，`MEMORY.md` 是目錄。

## 第 7 步：確認之後查得到

開一個新會話（資料夾一樣選 `D:\claudex-m1\demo`），問「記憶裡有沒有會議 agent 的經驗？」。Claude 會直接回答，並附上條目 ID 和版本。

## 之後的日常用法

| 你說 | 會發生什麼 |
| --- | --- |
| 「記下來」「把這段對話記進記憶」 | 這個對話的經驗送成待審 |
| 「把以前的對話沉澱成經驗」 | 第 2 步的流程 |
| 「審查」 | 第 3、4 步，審完自動推上 GitHub |
| 「同步記憶」 | 只推送（或從 GitHub 拉回），一行 |
| 「ClaudeX 有在跑嗎」 | 一行結論加下一步 |

## 遇到問題

| 狀況 | 怎麼辦 |
| --- | --- |
| Claude 沒有照 skill 做（例如自己組指令、問你 `--repo`） | 說「用 claudex-memory skill」；或確認是新開的會話 |
| 貼上後出現 `refused inside Claude Code` | 你貼在 Claude 裡的終端機了，改用開始功能表的 PowerShell |
| 推送出現 `git push failed` | 多半是網路或 GitHub 登入；在 PowerShell 跑一次 `git ls-remote https://github.com/jaylooloomi/claudex-pool.git` 讓登入視窗出現，再請 Claude「同步記憶」 |
| 審查時沒有卡片 | 候選還沒送出，或送到別的範圍；說「ClaudeX 有在跑嗎」看狀態 |
| 整理出的經驗屬於別的專案 | 通用的經驗會記成 `global`；只屬於那個專案的，要等那個專案也啟用 ClaudeX |
