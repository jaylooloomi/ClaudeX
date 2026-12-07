# 審查待審候選

使用者說「有什麼待審」「幫我審查」「整理一下今天記的東西」「第 1、3 筆核准，第 2 筆退回因為…」時照這份做。

大部分候選送出時就已生效，不會出現在這裡。待審的只有命中審查關卡的那幾筆，所以這份流程通常很短；沒有卡片時就說「目前沒有待審」。

**只有擁有者能決定。** 你負責把每筆候選講清楚、給建議，擁有者在對話裡打字決定（例如「第 1 筆核准」），你再執行 `decide` 套用。你不預設任何決定，也不替擁有者編理由；`decide` 只接受擁有者在這個會話親手輸入、hook 記下的決定，你帶不進任何決定。

## 1. 列出待審並摘要

照 SKILL.md 的「自動取值」取 `<pool>` 和所有範圍，然後（範圍要帶齊）：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' review-plan --scope global --scope project:<名稱>
```

卡片在 `groups[].candidates[]`。沒有卡片就說「目前沒有待審」，結束。沒有命中審查關卡的候選早已直接生效，不會出現在這裡；卡片的 `gates` 說明它為什麼停下來（`sensitive`、`conflict`、`external`），沒有 `gates` 但有 `warnings` 的是還缺欄位的草稿，由送件的 Agent 補齊，不給擁有者決定。（`review-plan` 會順便收取 `inbox/`，使用者問「有什麼待審」時這樣做是對的，收進來的候選也該讓擁有者看到。）

**只替帶 `gates` 的卡片編號**，依 `review-plan` 的順序從 1 開始。記下 `version` 和這些卡片的 `event_id`（照編號順序），第 2 節要原樣帶上。

每張卡片在聊天裡寫一行：編號、一句話內容、類型、範圍、為什麼停下（`gates`）、證據強不強、有沒有和既有記憶重複或衝突，最後是建議（核准／退回／拒絕／略過）和一句理由。證據弱、範圍不清楚或像是一次性的內容，建議略過或退回。

需要看差異時（範圍一樣要帶齊），把 `{"event_id":"<event_id>"}` 寫成 `D:/neuron-hands-install/preview.json`：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands --repo '<pool>' preview --scope global --scope project:<名稱> --file 'D:/neuron-hands-install/preview.json'
```

最後告訴擁有者怎麼回：「請直接打，例如『第 1 筆核准，第 2 筆退回』、『approve 1』或『全部核准』。」

## 2. 擁有者打字決定之後：執行 decide

擁有者的那一則訊息要**只有**編號和動作（核准、退回、拒絕、略過，或 approve、return、reject、skip），例如「第 1 筆核准，第 2 筆退回」「1 核准 2 拒絕」「全部核准」。多一個字就不算，例如「第 1 筆核准也可以吧」「不要，第 1 筆核准」；問句（「全部核准？」「第 1 筆核准嗎」）不算；同一編號給兩種動作也不算。不清楚時請擁有者照格式再打一次，不要自己猜。

然後把 `{"version":"<review-plan 的 version>","shown":["<第 1 筆的 event_id>","<第 2 筆的 event_id>"]}` 寫成 `D:/neuron-hands-install/decide.json`（`version`、`shown` 用第 1 節記下的值，`shown` 依編號順序），在 bash 執行：

```bash
'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands decide --file 'D:/neuron-hands-install/decide.json'
```

- 不帶決定、不帶理由；理由由系統寫成「擁有者在對話中決定」。擁有者說了退回的原因，就在聊天裡轉述，不要放進指令。
- 擁有者打字之後要在 10 分鐘內執行（`choice_window`）；同一句話只能用一次。
- 回 `stale`：卡片在顯示後變了，或有卡片比擁有者那句話新。重新從第 1 節開始，再請擁有者打一次。
- 部分成功時，可以修好原因後重跑第 1 節再執行 `decide`：第一次執行就固定了每個編號對應的卡片，編號不會跑到別張卡片。
- 回「no owner decision is recorded」：hook 沒有記到（例如那句話夾了其他內容，或是在別的會話打的）。請擁有者照格式再打一次。
- 回「not one the owner typed」或「cannot be identified」：照實告訴擁有者，不要繞過。請擁有者在這台電腦 Claude app 的 Code 分頁開新對話再審一次；擁有者主動說要自己在終端機審查時才用第 4 節。
- 套用後的新 commit 會在背景推送，結果的 `push` 說明狀態（見 [sync.md](sync.md)）。

## 2.5 確認暫定條目（轉正）

`review-plan` 另有 `provisional` 清單：範圍內暫定或有爭議的條目（AI 推論、假設、外部方法，或只觀察過一次的經驗）。擁有者問「有哪些暫定的」或想把某條轉成正式規則時：

1. 接在帶 `gates` 的卡片後面繼續編號（`provisional[].n` 已經算好），每筆一行：編號、標題、`basis`、`trust`、是否 `disputed`、證據強弱，最後給建議（確認或先不動）。記下這些條目的 `id`，照編號順序。
2. 告訴擁有者怎麼回：「請直接打，例如『確認 3』、『轉正 3』、『confirm 3』或『全部確認』。」
3. 擁有者打字後執行 `decide`，`decide.json` 多帶 `provisional`（顯示過的條目 `id`，照編號順序；沒有卡片時 `shown` 給空清單），例如 `{"version":"<review-plan 的 version>","shown":[],"provisional":["<第 1 筆條目 id>"]}`：

   ```bash
   'C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe' -I -m neuron_hands decide --file 'D:/neuron-hands-install/decide.json'
   ```

- 確認後的層級是 `confirmed`：擁有者的規則，不代表方法已實證；要升 `verified` 只能靠實際使用的結果：擁有者自己在終端機送的回饋，或驗證者收據；Agent 的回報不算。
- 對卡片打「確認」、對條目打「核准」都回 `error`；條目在擁有者打字之後才改過時回 `stale`，重新顯示再問。
- 你不能自己確認：`confirm` 只來自擁有者自己在終端機的操作，或 `decide` 套用擁有者親手打的「確認 N」。

## 3. 套用之後

- 用 `hook-status` 看 `pending.gated` 剩幾筆。
- 結果裡有 `error`：照訊息說明（例如「there is no gated card 3」是編號超出範圍）。
- 回報：「核准 N 筆、退回 N 筆、略過 N 筆」，或照實說哪裡沒成功。

## 4. 擁有者想自己在終端機審查時

只在擁有者主動說「我想自己在終端機審查」時才給，平常一律在對話裡審（第 2 節）。請擁有者從開始功能表開「命令提示字元」（搜尋 `cmd`；不要用 PowerShell，Git Bash 也不行，它不是真正的主控台），貼上這一行（每筆顯示一張卡片，按 `a` 核准、`r` 退回、`j` 拒絕、`s` 略過、`q` 結束）：

```bat
"%USERPROFILE%\.neuron-hands\runtime\Scripts\python.exe" -I -m neuron_hands --repo <pool> --scope global --scope project:<名稱> review
```


## 以前的每日按鈕

以前做過的 `neuron-hands-review-sync.cmd`（審查加推送的按鈕）已經不需要：生效與推送都是自動的，待審在對話裡決定。擁有者問起時這樣說明；要刪掉由擁有者自己刪，你不要執行它。
