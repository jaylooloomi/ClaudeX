# 狀態、修正、停用與還原

使用者說「Agents Neuron Hands 有在跑嗎」「怎麼都沒有候選」「剛剛那條修正記了嗎」「這條記憶不對，停用它」「回到上週那版」時照這份做。

## 1. Agents Neuron Hands 有在跑嗎

只跑這一個（真正唯讀）：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands hook-status
```

（開頭照 SKILL.md「執行方式」的 `config.agent_call`；第一次不知道時用 `"$USERPROFILE/.neuron-hands/runtime/Scripts/python.exe"`。）回一行結論，加一個下一步，寫明由誰做。時間欄位是 UTC（結尾 `Z`），加 8 小時換成台灣時間。

| 看到 | 意思 | 下一步 |
| --- | --- | --- |
| `config.mode` 是 `probe` | 只記錄事件，什麼都還沒存 | 你用 `owner-plan` 的 `{"action":"hooks-mode","args":{"mode":"capture"}}` 說明並給代碼，擁有者打「同意 代碼」後 `owner-run`（見 SKILL.md「擁有者同意」）；不要叫擁有者改 `hooks.json` |
| `pool.available` 是 `false` | 讀不到記憶庫 | 照實說，請擁有者檢查 `pool.path` |
| `events` 沒有最近的紀錄 | hooks 沒觸發 | 確認會話是在允許清單的專案資料夾開的新會話 |
| `events.UserPromptSubmit.codes` 有 `skip-machine`、`skip-headless` | 那則訊息不是擁有者親手輸入的（Agent 代送或 `claude -p`） | 長期指示和交接只認擁有者親手打的字 |
| `events.UserPromptSubmit.codes` 有 `recall-` 開頭的代碼 | 自動帶入記憶（決定 F）：`recall-injected` 帶了記憶、`recall-none` 沒有相關的、`recall-repeat` 這個會話已帶過、`recall-skip-choice` 那則是審查決定或同意代碼、`recall-timeout`／`recall-late` 查詢超過時間、`recall-error-…` 出錯、`recall-off` 已關閉 | 不是錯誤；沒帶到記憶時，需要就照 [recall.md](recall.md) 自己查。要關掉或調整筆數、字數，是擁有者用 `hooks.json` 的 `recall` 設定（見 docs/install.md），你不要手改 |
| `work.gates` 有 `few-tools`、`no-outcome` | 那段工作太短，或沒有「改檔＋檢查通過」，也沒有明確的失敗（檢查最後失敗、改了又還原、明說放棄） | 不是錯誤；想留下來就說「記下來」 |
| `work.gates` 有 `no-handoff-value` | 交接時沒有值得接手的進度 | 不是錯誤 |
| `work.queue.count` 大於 0 | 在等排程提煉 | 等每小時的排程，或擁有者在排程任務頁對「Agents Neuron Hands 排程提煉」按「立即執行」 |
| `pending.gated` 大於 0 | 有候選命中審查關卡，等擁有者決定 | 說「審查」（見 [review.md](review.md)） |
| `pending.incomplete` 大於 0 | 有送出的草稿還缺欄位 | 送件的 Agent 補齊後用新的 `event_id` 重送；不用擁有者處理 |
| `auto_applied.latest` | 最近直接生效的條目 | 擁有者覺得哪條不對，照第 3、4 節停用或撤銷 |
| `trust` | 範圍內 active 條目依信任層級計數：`provisional`（暫定候選）、`confirmed`（擁有者的規則）、`verified`（實際使用證明有效），另列 `disputed`（有爭議） | 暫定的多是正常的；擁有者想轉正時說「審查」，照 [review.md](review.md) 第 2.5 節；`disputed` 大於 0 時告訴擁有者有規則最近失敗過 |
| `push.due` 是 `true` | 有 commit 還沒推上 GitHub | 你照 [sync.md](sync.md) 第 0 節跑 `sync-due` |
| `version.mismatch` 是 `true` | Claude Code 版本和安裝時核對的不同 | 只是提醒，仍會擷取 |
| `blocked_captures`、`inbox.errors`、`inbox.quarantined`、`unlisted_commits` 不是空的 | 有擷取被擋、inbox 檔有錯、或記憶庫有不是 Agents Neuron Hands 做的 commit | 照內容說明，不要自己修 |

## 2. 剛剛那條修正記了嗎

說明它在哪個階段：

- **排隊中**：`work.queue.count` 大於 0，等排程提煉。
- **已生效**：用 `search` 查得到，附條目 ID 和 commit；最近的也列在 `auto_applied.latest`。
- **待審**：命中審查關卡，算在 `pending.gated`（要看清單時跑 `review-plan`，見 review.md）。
- **生效失敗**：送出時回 `promotion: "failed"`，多半是記憶庫有本機修改。照實告訴擁有者；記憶庫恢復乾淨後，你自己跑一次 `settle` 重新生效（範圍照 SKILL.md 的「必帶範圍」）：

  ```bash
  'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' settle --scope global --scope project:<名稱>
  ```

只是本次例外（例如「這次先不要跑測試」）不會變成長期記憶，這是正常的。

## 3. 停用一條記憶

1. 照 [recall.md](recall.md) 用 `search` 或 `get` 找到那條的 `id`，跟擁有者確認是這條。
2. 你自己停用（範圍照 SKILL.md 的「必帶範圍」填齊）：先用 Write 把 `{"event_id":"disable-<日期>-<id>","id":"<id>","why":"<擁有者的原話>"}` 寫成 UTF-8 的 `D:/neuron-hands-install/disable.json`，再執行：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' disable --scope global --scope project:<名稱> --file 'D:/neuron-hands-install/disable.json'
   ```

   應該會看到：`"status": "approved"` 和新的 `version`。已經停用的回 `duplicate`。停用是一個新的 commit，會自動推上 GitHub。
3. 告訴擁有者「已停用 <id> @<version 前 7 碼>」，並說想恢復時說一聲就好（第 4 節）。

只想改寫或縮小適用範圍、不是整條停用時，照 [remember.md](remember.md) 送出同一個 `id` 的修改。

## 4. 撤銷一次變更（復原、恢復）

擁有者說「剛剛那條不要」「恢復剛剛停用的」「那條改回來」時，用 `undo` 把**一條**記憶放回那次變更之前的樣子：

- 指定變更：知道是哪個 `event_id` 造成的（停用回報的、`propose` 回的、`hook-status` 的 `auto_applied.latest[].event_id`）就用 `target_event`；只知道 commit 時用 `commit`（完整 40 碼）。
- 撤銷的是新增那條的變更時，那條會被移除。撤銷本身也能再撤銷：用回覆裡的 `event_id` 當 `target_event`。

先把 `{"target_event":"<event_id>","why":"<擁有者的原話>"}` 寫成 `D:/neuron-hands-install/undo.json`：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' undo --scope global --scope project:<名稱> --file 'D:/neuron-hands-install/undo.json'
```

應該會看到：`"status": "approved"` 和新的 `version`。

- `the entry changed after that commit`：那條之後又改過。先撤銷較新的那次。
- `that commit changes more than one entry`：那是整批的變更，用第 5 節。
- `that commit changed only feedback`：那是回饋紀錄，要用擁有者指令 `feedback-revert`：先白話說明要撤銷哪筆回饋，再用 `owner-plan` 的 `{"action":"feedback-revert","args":{"event_id":"<回饋的 event_id>"}}` 給代碼，擁有者打「同意 代碼」後 `owner-run`（見 SKILL.md「擁有者同意」）。

## 5. 整個記憶庫回到某個舊版本

1. 找到要回去的 commit（完整 40 碼），把 `{"version":"<完整 SHA>"}` 寫成 `D:/neuron-hands-install/revert-preview.json`。預覽：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' revert-preview --file 'D:/neuron-hands-install/revert-preview.json'
   ```

2. 把差異用白話摘要給擁有者看：哪些條目會消失、改回、恢復。用 Git Bash 重新導向把同一個指令的輸出原樣存成 `D:/neuron-hands-install/revert.json`（不要用 PowerShell 工具的 `>`，會寫成 UTF-16）。

3. 問擁有者：「要整個回到這一版嗎？」擁有者在對話裡明確說好之後，你自己執行：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' revert --file 'D:/neuron-hands-install/revert.json'
   ```

   應該會看到：新的 `version`。回 `stale revert preview` 表示中間又有變動，重做第 1、2、3 步。
4. 還原是一個新的 commit，會自動推上 GitHub。要再回來，對還原前的 commit 再做一次本節。
