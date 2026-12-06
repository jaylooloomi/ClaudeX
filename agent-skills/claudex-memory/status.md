# 狀態、修正、停用與還原

使用者說「ClaudeX 有在跑嗎」「怎麼都沒有候選」「剛剛那條修正記了嗎」「這條記憶不對，停用它」「回到上週那版」時照這份做。

## 1. ClaudeX 有在跑嗎

只跑這一個（真正唯讀）：

```bash
"$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex hook-status
```

回一行結論，加一個下一步，寫明由誰做。時間欄位是 UTC（結尾 `Z`），加 8 小時換成台灣時間。

| 看到 | 意思 | 下一步 |
| --- | --- | --- |
| `config.mode` 是 `probe` | 只記錄事件，什麼都還沒存 | 擁有者照安裝指南第 6 步改成 `capture` |
| `pool.available` 是 `false` | 讀不到記憶庫 | 照實說，請擁有者檢查 `pool.path` |
| `events` 沒有最近的紀錄 | hooks 沒觸發 | 確認會話是在允許清單的專案資料夾開的新會話 |
| `events.UserPromptSubmit.codes` 有 `skip-machine`、`skip-headless` | 那則訊息不是擁有者親手輸入的（Agent 代送或 `claude -p`） | 長期指示和交接只認擁有者親手打的字 |
| `work.gates` 有 `few-tools`、`no-outcome` | 那段工作太短，或沒有「改檔＋檢查通過」 | 不是錯誤；想留下來就說「記下來」 |
| `work.gates` 有 `no-handoff-value` | 交接時沒有值得接手的進度 | 不是錯誤 |
| `work.queue.count` 大於 0 | 在等排程提煉 | 等每小時的排程，或擁有者在排程任務頁對「ClaudeX 排程提煉」按「立即執行」 |
| `pending.total` 大於 0 | 有候選等審查 | 說「審查」（見 [review.md](review.md)） |
| `version.mismatch` 是 `true` | Claude Code 版本和安裝時核對的不同 | 只是提醒，仍會擷取 |
| `blocked_captures`、`inbox.errors`、`inbox.quarantined`、`unlisted_commits` 不是空的 | 有擷取被擋、inbox 檔有錯、或記憶庫有不是 ClaudeX 做的 commit | 照內容說明，不要自己修 |

如果有每日按鈕，順便照 [review.md](review.md) 最後一段檢查有沒有過期。

## 2. 剛剛那條修正記了嗎

說明它在哪個階段：

- **排隊中**：`work.queue.count` 大於 0，等排程提煉。
- **待審**：`pending.total` 有算到它（要看清單時跑 `review-plan`，見 review.md）。
- **已生效**：用 MCP `search` 查得到，附條目 ID 和 commit。

只是本次例外（例如「這次先不要跑測試」）不會變成長期記憶，這是正常的。

## 3. 停用一條記憶

1. 用 MCP `get` 讀到完整條目，記下回傳的完整 commit。
2. 用 MCP `propose` 送出：沿用同一個 `id`，11 個必填欄位照抄（有 `background`、`purpose`、`derived_from` 也照抄），加 `"status": "disabled"`；`why` 寫擁有者的原話；外層加 `"base": "<完整 40 碼 commit>"`，換一個新的 `event_id`（例如 `disable-<日期>-<id>`）。
3. 告訴擁有者：「已送出停用，審查核准後生效。」接著照 review.md。

## 4. 回到某個舊版本

1. 找到要回去的 commit（完整 40 碼）。預覽：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> revert-preview --json '{"version":"<完整 SHA>"}'
   ```

2. 把差異用白話摘要給擁有者看。用 Git Bash 重新導向把同一個指令的輸出原樣存成 `D:/claudex-install/revert.json`（不要用 PowerShell 的 `>`）。
3. 擁有者同意後交給這一行：

   ```powershell
   & "$env:USERPROFILE\.claudex\runtime\Scripts\python.exe" -I -m claudex --repo <pool> revert --file D:/claudex-install/revert.json
   ```

   應該會看到：新的 `version`。回 `stale revert preview` 表示中間又有變動，重做第 1、2 步。
4. 還原是一個新的 commit，想推到 GitHub 時照 [sync.md](sync.md)。
