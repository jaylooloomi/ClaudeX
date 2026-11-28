# 經驗池與審查

CLI 與 MCP 都使用同一個本機 Git 記憶庫。擁有者在啟動時指定庫與 scope，MCP 呼叫只能在這個範圍內提名。CLI 的 JSON 可用 `--file -` 從 stdin 讀入，或以 `--file 路徑` 讀取已選定的 UTF-8 檔。請用獨立於產品的本機資料夾，並按個人／公司權限分庫。合成範例可直接送給 `propose`。

```json
{
  "event_id": "export-01",
  "entry": {
    "id": "artifact-check",
    "topic": "delivery",
    "type": "acceptance",
    "scope": "global",
    "title": "交付前確認輸出存在",
    "body": "在回報檔名之前，先檢查輸出存在且有內容。",
    "source_ref": "synthetic-run-01",
    "why": "合成輸入有可能產生空檔。",
    "applies": "交付匯出檔",
    "excludes": "討論草案",
    "evidence": "合成匯出測試讀回 4 bytes"
  }
}
```

## 候選與正式版

| 操作 | 輸入及結果 |
|---|---|
| `propose` | 使用上方格式。可加 `base` 完整 commit 指明宿主上次所讀的版本。相同事件重送得到原收件狀態。相同事件使用不同資料會被拒絕。 |
| `pending` | 依授權 scope 回傳待處理候選清單。 |
| `preview` | 提供 `event_id`。輸出原版、現版、提議內容、來源、scope、差異、base/current commit 和 `digest`。 |
| `approve` | 提供 `event_id` 與剛預覽的 `digest`。在乾淨且版本一致的記憶庫建立一筆本機 commit。重送同一份核准可恢復中斷的交易。 |
| `return`、`reject` | 提供 `event_id` 與 `why`，留下處置理由。退回後可修訂，拒絕會關閉候選。 |
| `rebase` | 先讀 `preview` 的三方差異，送入 `event_id`、`digest`，可附修訂後的完整 `entry`。維持同一 ID。取得新預覽，再核准。 |
| `import` | `{"proposals":[…]}` 批次匯入明確授權、已由宿主精煉的候選。回傳每筆位置、結果或失敗原因，可修好失敗筆再重送。 |

Git 存放 UTF-8 主題檔，`rules/<topic>.md` 放協作規則、判斷原則及驗收標準，其餘放 `memory/<topic>.md`。同一類別目錄及主題共用一檔。YAML 1.2 front matter 中每個項目使用單行 JSON flow map，正文以穩定 ID 的 Markdown 註解標記定位。編輯時維持這個格式，檢查 diff 後再以 Git 提交。檢索讀取指定的已提交內容。申請、含原版的預覽、審查意見與本機政策存於 `.git/claudex/pool/`。clone 可還原正式條目，未核准的草稿留在原裝置。來源代號只放精煉引用，原始證據由使用者在授權邊界內另管。

`scope` 支援 `global`、`category:<名稱>`、`project:<名稱>`。名稱、ID、topic 與 event ID 使用小寫英數、連字號及底線，首字元為英數，長度至多 80。類型為 `background`、`preference`、`collaboration-rule`、`judgment-principle`、`lesson`、`method`、`template`、`acceptance`、`project-context`、`decision`、`progress`、`resource`。宿主可以用 `unclassified` 送入分類不明的候選。只有完成分類並具來源、證據者可提升。`progress` 可放指向原專案進度的可攜引用；實際任務表由該專案維護。

工作方法另附 `method` 物件，十個文字欄位為 `goal`、`prerequisites`、`inputs`、`steps`、`decisions`、`details`、`human`、`outputs`、`acceptance`、`exceptions`。其他選填資料包括 `tags`、`links`、`code_ref`。程式引用含 `repo`、`path`、`revision` 與選填的 `symbol`，scope 必須與引用的專案一致。外部一般知識以 `source_kind: "external"` 提名，核准前須有可公開引用的 HTTPS `source_url`、`source_version`、`license` 與驗證證據。其他來源可用 `personal`、`joint` 或 `agent`。來源連結儲存為資料。系統不自動取回、安裝或執行它。

## 即時修正與證據

宿主依自然語言選擇 `intent`。「這次」用 `once`，傳回 `task-only`，僅在本任務沿用。「以後」用 `long-term`，在相同 ID 上提議完整的新內容。範圍含糊時用預設 `candidate` 或 `ambiguous: true`。涉及該記憶的下一步應重新 `get` 取得當前版本；各宿主須另外確認是否會自動呼叫。停用時在同一 ID 提案 `status: "disabled"`，重新啟用時改為 `active`。取代可把舊條目改為 `superseded`，再在同 scope 新條目加 `supersedes`；中間若中斷可依核准紀錄接續。不同適用情境可用不同 ID，明列 `applies`／`excludes`。舊版本仍能透過 Git 查看及還原。

客觀檢查可配合本機 `authorize`。擁有者選定某個已核准 ID 與獨立驗證流程會更新的固定 `receipt_file` 絕對路徑。檔案必須已存在並放在產品與記憶庫之外。這個來源應由獲授權的驗證者控制，宿主不能寫入或選擇其路徑。若驗證者與宿主擁有相同作業系統寫入權，擁有者應使用手動審查。需要依重複糾正提升時，可由擁有人在 `authorize` 明定 `repeat_threshold`（2–100）。獨立驗證者在通過的同版本收據中列出不同觀察的來源代號 `observations`。同一代號重送只計一次，單次例外及語意未明的候選保持原判斷。未設定門檻時，收據提升僅用於明確長期修正。撤銷可呼叫 `authorize {"id":"artifact-check","revoke":true}`。

每次檢查的收據須綁定 `id`、`scope`、`base`、`entry_digest`、`passed: true` 及具體 `evidence`。對預覽的 `proposal` 使用 `claudex.pool.digest(proposal)` 取得標準化 SHA-256。驗證者須獨立核對該具體改法、長期意圖及結果，不能拿候選自述生成通過收據。完成檢查後重送原事件即可重新評估。只有 lesson、acceptance、preference 或 method 的現行有效版在相同 scope 只修訂正文、理由、方法細節或證據時才可使用此政策。來源、權限、分類、適用範圍及高影響變更須重新審查。沒有獨立收據時保持待審。

候選可在 `reviews` 中附最多五份獨立評審紀錄，含 `reviewer`、`specialty`、`vote`（support、oppose、abstain）、`why`、`evidence`、`counterevidence`。差異預覽保存分歧與反證。評審不能簽發收據，反對意見會暫停自動提升。測試使用合成評審資料；實際模型獨立性依宿主能力驗證。

## 版本化回饋

`feedback` 由擁有者或已獲其授權的本機驗證流程送入 `event_id`、`id`、所用 commit `version`、任務 `context`、`outcome`、`why`、`evidence` 與 `attributable`。上下文與證據將進入記憶 Git，只使用已精煉的非敏感摘要。對 `pass`／`error`，具證據且可歸因時分別記為加／減。無證據、未知、不可歸因或情境不符均記為不變。`inapplicable` 的對應情境用於檢索排除。正式內容已變時，舊版回饋需先審查能否適用。可用 `feedback-list` 查核，`feedback-revert` 指定事件與理由，於一筆新 commit 中移除該次影響。Git 保留歷史。

系統會拒絕額外欄位、特定憑證樣式和電子郵件字串。自由文字仍需要人或獨立驗證者審查敏感性與真實性。來源不明的外部材料、自評和投票均無法自行核准條目。
