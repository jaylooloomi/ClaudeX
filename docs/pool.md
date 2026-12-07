# 經驗池與審查

擁有者和 Agent 都透過同一個 CLI 使用同一個本機 Git 記憶庫（2026-12-08 起不再有 MCP 伺服器，見[擁有者決定 F](owner-decisions-2026-12-08.md)）。送出的候選預設直接生效，只有命中[審查關卡](#review-gates)的才等擁有者決定。決定待審候選的指令（核准、退回、拒絕、`review`、`confirm`）在 Claude Code 裡由擁有者在對話打字、Agent 以 `decide` 套用；`authorize`、`feedback-revert` 等擁有者指令由擁有者在對話裡打「同意 代碼」後以 `owner-run` 執行；擁有者自己在一般終端機執行也可以。在 Claude Code 啟動的程序裡（環境有 `CLAUDECODE`）只能執行唯讀動作，以及 Agent 替擁有者做的 `propose`（決定 F）、`sync`、`sync-due`、`settle`、`revert`、`disable`、`undo`、回報使用結果的 `feedback`（2026-12-07），和套用擁有者親手輸入之決定的 `decide`（見[在對話中決定](#owner-choices)），以及擁有者在對話裡打「同意 代碼」後才執行擁有者指令的 `owner-plan`、`owner-run`（見[在對話中同意擁有者指令](#owner-approvals)），見[安裝與操作](usage.md#誤操作防護)。Agent 只能用 `global` 和允許清單內專案的範圍（見下方[Agent 的範圍](#agent-scopes)）。CLI 的 JSON 可用 `--file -` 從 stdin 讀入，或以 `--file 路徑` 讀取已選定的 UTF-8 檔。請用獨立於產品的本機資料夾。一個人只用一個記憶庫，工作與生活用範圍區分（[擁有者決定 C](owner-decisions-2026-12-06.md#c-單一記憶庫)）。合成範例可直接送給 `propose`。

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
    "background": "交付合成匯出檔時，曾回報了一個空檔。",
    "purpose": "回報的檔案都真的有內容。",
    "applies": "交付匯出檔",
    "excludes": "討論草案",
    "evidence": "合成匯出測試讀回 4 bytes"
  }
}
```

<a id="candidates"></a>

## 候選與正式版

| 操作 | 輸入及結果 |
|---|---|
| `propose` | 使用上方格式。候選預設直接生效：回 `status: "approved"` 與新的 `version`；命中[審查關卡](#review-gates)時回 `status: "pending"` 與 `gates`，等擁有者決定。可加 `base` 完整 commit 指明宿主上次所讀的版本。相同事件重送得到原收件狀態。相同事件使用不同資料會被拒絕。內容與目前版本相同時回 `status: "duplicate"`、不進待審：同一 ID 內容未變，或同一 scope 已有內容完全相同、只是 ID 不同的條目（此時 `duplicate_of` 指出已有條目的 ID）；與另一筆仍在待審的候選完全相同時也回 `duplicate`，並以 `canonical_event` 指向那一筆。提案只收草稿；候選目前無法核准時（例如類型為 `method` 卻沒有 `method` 物件，或仍是 `unclassified`），回覆另附 `incomplete` 與 `warnings` 說明原因，候選停在待審但不算審查關卡，由送件的 Agent 用 `rebase` 附修訂後的 `entry` 補齊，再跑 `settle`。仍是 `unclassified` 時，訊息會列出十二種類型名稱。文字欄位含 U+2028／U+2029 時，`warnings` 另有一句提醒，列出是哪些欄位（不回顯內容；也檢查 `method` 各欄，例如 `method.goal`、`tags`／`links` 的每一項與 `code_ref.symbol`）；這只是提醒，候選照常進入待審，見下方[不可見字元的範圍](#不可見字元的範圍)。 |
| `pending` | 依授權 scope 回傳待處理候選清單；待審的候選另附 `gates`（等擁有者決定）、`incomplete`（等 Agent 補齊）或 `apply_error`（生效失敗，等 `settle` 重試）。 |
| `settle` | 不需參數。對還沒跑過審查關卡的舊待審候選（決定 E 之前送的），以及上次生效失敗的候選，重新跑一次：沒命中關卡就直接生效，命中就標上 `gates`。回覆列出每筆結果與 `counts`。Claude Code 背景程序每次啟動會跑一次。用 `no_auto` 留給擁有者的候選與已標關卡的候選不會動。 |
| `preview` | 提供 `event_id`。輸出原版、現版、提議內容、來源、scope、差異、base/current commit 和 `digest`。`event_id` 沒有對應的候選時（打錯字，或還沒 `propose`），`preview`、`approve`、`return`、`reject`、`rebase` 都回「no candidate has this event_id; check the event_id with pending, or propose the candidate first」，不回顯該 ID；先用 `pending` 查正確的 `event_id`。 |
| `approve` | 提供 `event_id` 與剛預覽的 `digest`。在乾淨且版本一致的記憶庫建立一筆本機 commit。重送同一份核准可恢復中斷的交易。候選的 base 必須等於目前 HEAD：同一 topic（或任何記憶檔）已有較新的 commit 時，例如剛核准同一主題的另一筆候選，單筆 `approve` 會回「base changed」，重新 `preview` 只會更新 `digest`、不會更新 base。條目本身沒變、只是 HEAD 移動時，訊息是「base changed (HEAD moved); rebase or use review …」；並行核准中落後的一方，若手上的 `digest` 是 HEAD 移動前預覽的、條目也沒變，第一次 `approve` 就直接回這句，不必先重新 `preview`；條目已被其他變更改動時則是「base changed; review three-way diff and explicitly rebase」，需先讀三方差異。這時先用 `rebase` 把候選移到目前 HEAD 再預覽與核准，或改用 `review` 批次審查，條目本身未變時它會自動 rebase。候選還不能核准時（例如仍是 `unclassified`），錯誤訊息與 `propose` 的 `warnings` 一樣，最後指向「revise it with rebase, then preview and approve again」。 |
| `return`、`reject` | 提供 `event_id` 與 `why`，留下處置理由。退回後可修訂，拒絕會關閉候選。 |
| `rebase` | 先讀 `preview` 的三方差異，送入 `event_id`、`digest`，可附修訂後的完整 `entry`。維持同一 ID。取得新預覽，再核准。 |
| `import` | `{"proposals":[…]}` 批次匯入明確授權、已由宿主精煉的候選。每筆和 `propose` 一樣：沒命中關卡就生效，命中就待審。回傳每筆位置、結果或失敗原因，可修好失敗筆再重送。 |
| `disable` | `{"event_id","id","why"}`：停用一條條目，自成一個 commit。見下方[停用與撤銷](#disable-undo)。 |
| `undo` | `{"commit" 或 "target_event","why"}`：把一條條目放回某次變更之前的樣子。見下方[停用與撤銷](#disable-undo)。 |
| `review-plan` | 批次審查的預覽：依會話、主題與條目分組列出待審候選，每筆附差異、`base_diff`、通道、scope、來源、證據、評審意見、條目是否已變（`entry_changed`）與 `review_digest`；候選目前無法核准時另附與 `propose` 相同的 `warnings`，審查別人送來的候選也能事先知道；不可見字元以 `\uXXXX` 顯示。命中審查關卡的候選附 `gates`。另列未列管 commit、自動提升（`auto_promotions`）與最近 20 筆自動生效（`auto_applied`）。 |
| `review` | `{"decisions":[{"event_id","decision","digest","why"}]}`，`decision` 為 `approve`、`return`、`reject` 或 `skip`，依序處理；`return` 與 `reject` 需附 `why`。見下方「批次審查」。 |

Git 存放 UTF-8 主題檔，目錄由類型決定：`preferences/<topic>.md` 放偏好與個人背景；`rules/<topic>.md` 放協作規則、判斷原則及驗收標準；`workflows/<topic>.md` 放工作方法與範本；`experiences/<主領域>/<topic>.md` 放教訓、決策、專案脈絡、工作進度與環境資源，沒有 `domains` 時放 `experiences/general/`。同一目錄及主題共用一檔。每次核准都在同一個 commit 中重新產生 `MEMORY.md`（active 條目的精簡索引）；仍在舊 `memory/<topic>.md` 的條目會在下一次核准時移到新目錄，也可用 `layout-migrate` 一次搬完（見 [Git 流程](git.md#layout-migrate)）。YAML 1.2 front matter 中每個項目使用單行 JSON flow map，正文以穩定 ID 的 Markdown 註解標記定位。編輯時維持這個格式，檢查 diff 後再以 Git 提交。檢索讀取指定的已提交內容。申請、含原版的預覽、審查意見與本機政策存於 `.git/claudex/pool/`。clone 可還原正式條目，未核准的草稿留在原裝置。來源代號只放精煉引用，原始證據由使用者在授權邊界內另管。

`scope` 支援 `global`、`category:<名稱>`、`project:<名稱>`。名稱、ID、topic 與 event ID 使用小寫英數、連字號及底線，首字元為英數，長度至多 80。選填的 `domains` 列 1–5 個領域名稱，第一個是主領域，決定 `experiences/` 底下的資料夾，其餘是關聯領域；新條目的領域名稱最長 32 個字元，不得是 Windows 保留名或以 `cc-` 開頭。偏好、個人背景與規則可以不給領域。類型為 `background`、`preference`、`collaboration-rule`、`judgment-principle`、`lesson`、`method`、`template`、`acceptance`、`project-context`、`decision`、`progress`、`resource`。宿主可以用 `unclassified` 送入分類不明的候選。只有完成分類並具來源、證據者可提升。`progress` 可放指向原專案進度的可攜引用；實際任務表由該專案維護。

<a id="provenance"></a>

每條新條目都要寫溯源（2026-12-06 擁有者決定 B）：`background` 是一開始在什麼情況下學到，`why` 是原因，`purpose` 是遵守它要達成什麼。三欄都用自己的話寫，換個專案也看得懂，`background` 與 `purpose` 各最多 2048 字元。新 ID 缺任一欄時，`propose` 回 `missing background` 或 `missing purpose`。修正既有條目時不能拿掉原本就有的 `background`、`purpose` 或 `derived_from`。決定前存下的舊條目沒有這兩欄也照常讀取、修正或停用；修正時回覆會在 `warnings` 提醒補上。

<a id="basis"></a>

### 依據（basis）

2026-12-07 擁有者條件 1：每條新條目都要寫 `basis`，說明它根據什麼。缺了 `propose` 回 `missing basis; set it to one of …`，值不在下列五種回 `unknown basis`。

| 值 | 意思 |
|---|---|
| `observed` | 實際發生過的成功或失敗，有證據記錄 |
| `owner-decision` | 擁有者明確說的偏好或規則；這是已確認的規則，不代表方法已實證有效 |
| `inference` | AI 的歸納或推測 |
| `hypothesis` | 待驗證的假設 |
| `external-method` | 外部來的方法，還沒實踐過 |

- 修正既有條目時省略 `basis` 就沿用原值。改動已有的 `basis`（例如把 `inference` 改成 `observed`）會命中 `conflict` 關卡，由擁有者決定。沒存 `basis` 的舊條目以讀出的值比較（見下方舊條目），所以替它補上不同的 `basis` 也算改動（2026-12-07 審查修正）。
- `basis` 本身不會提高信任層級：層級只看誰核准、有沒有實際使用的證據（見下方[信任層級](#trust)）。宣稱 `owner-decision` 的候選若不是擁有者自己核准或確認，仍是暫定。Claude Code 背景擷取的長期修正也一樣：hook 能證明那句話是擁有者打的，但候選的文字是提煉模型改寫的，直接算已確認等於讓模型的措辭變成擁有者的規則而擁有者沒看過；所以它以暫定生效，擁有者看過後用「確認 N」轉正（見[在對話中決定](#owner-choices)）。
- 沒有 `basis` 的舊條目照常讀取：不是暫定的（2026-12-06 以前核准、或經擁有者核准的）讀作 `owner-decision`，暫定的讀作 `inference`。`search`、`get`、`export` 都回傳讀出的值。

<a id="boundary"></a>

### 沉澱邊界

2026-12-07 擁有者條件 1–3：

- **只收實際經驗與本人決策**：實際成功、失敗的經驗與擁有者明確的決定可以當次沉澱；AI 推論只能是候選（`basis: inference`，暫定）。
- **純知識不進 Agents Neuron Hands**：文章、論文、文件或網頁的摘要、連結收藏、讀過但沒實踐的資訊都不收，屬於擁有者的 Second Brain（另一個知識庫，兩者不整合）。Claude Code 背景提煉的提示把這些判為 `none` 並在理由寫明屬 Second Brain；Agent 手動沉澱時照 [remember.md](../agent-skills/neuron-hands-memory/remember.md) 的同一條規則，並這樣告訴使用者。
- **已知限制（程式不擋）**：Agent 直接用 CLI 送來的摘要，程式認不出是純知識，`basis` 也是送件者自己填的（可能填成 `observed`）。這類條目只會以暫定生效：正式規則查詢（`min_trust`）不回傳，Agent 自己的回饋也無法讓它升級（見[信任層級](#trust)），擁有者在 `review-plan` 的暫定清單看得到、可停用。所以 G-04「摘要被拒收」在程式層只算部分達成，見 [Goal 驗收](goal-acceptance.md)。
- **外部方法**：沒實際做過的外部方法只能當待實踐候選，`basis` 寫 `external-method`，以暫定生效；擁有者核准最多到 `confirmed`，只有實際使用才升 `verified`（見[信任層級](#trust)）。實際做過之後，記的是做出來的結果（`observed`）。
- **`resource`**：維持原本已確認的用途，記環境資源（機器、工具、帳號以外的設定、服務位址等）。需要時可用 `links` 指向相關的工作方法，但不強制。
- **失敗也是結果**：見 [m1-design.md 的 G1](m1-design.md) 與下方說明。Claude Code 的 Stop 視窗在沒有已驗證成果、但有明確失敗訊號時，產生失敗工作（門檻代碼 `g1f`），只接受 `basis: observed` 的 `lesson`，證據寫明 `outcome: failed (…)`。

<a id="context-refs"></a>

#### project-context 與 progress 的引用（refs）

2026-12-07 擁有者條件 3：這兩種類型保留，但只存必要脈絡，加上指向專案權威文件的引用；不做第二套進度系統，專案自己的 `TASKS.md`、`PROGRESS.md` 等文件才是權威。

- 新的 `project-context`、`progress` 條目必須帶 `refs`：1–8 個專案內的相對路徑（例如 `PROGRESS.md`、`docs/plan.md#release`，不可用絕對路徑、磁碟代號、`..` 或反斜線）或公開的 `https` 網址（不可帶帳密或查詢字串）。引用只是指標，不能夾帶文字：`#` 後的錨點只能是字母、數字、`.`、`_`、`-`，網址不可含空白。缺了回 `<type> needs refs: …`。
- 改 `refs`（換成另一份文件或網址）等於改權威來源，命中 `conflict` 關卡；`refs` 也和其他文字欄位一樣經過 `sensitive` 關卡（2026-12-07 審查修正）。
- 正文最多 600 個字元。超過回 `<type> body holds at most 600 characters of necessary context; …`。脈絡裡可以重複使用的決策或教訓，另外送成 `decision` 或 `lesson` 條目。
- 修正時不能拿掉已有的 `refs`（回 `keep refs when revising`）。把別的類型改成這兩種，算新的脈絡條目，同樣要 `refs`。條件 3 之前存下、沒有 `refs` 的舊條目照常讀取、修正或停用；一旦補上 `refs`，就照 600 字元的上限。
- `search` 的結果與 `export` 會列出 `refs`（`Refs: …`），讀的人應該去讀那些文件取得最新狀態。

<a id="trust"></a>

### 信任層級（trust）

2026-12-07 擁有者決定（條件 1）：實際成功、失敗的經驗與擁有者明確的決定可以當次沉澱；AI 推論只是候選，正式規則取用時不得把它當事實或直接執行；實際使用後依證據改善、提升。條目有三個層級，由 Agents Neuron Hands 寫入，提議時不能帶（帶了回 `trust is set by Agents Neuron Hands, never by a proposer; remove it`）：

| 層級 | 意思 | 怎麼得到 |
|---|---|---|
| `provisional`（暫定） | 候選：推論、假設、外部方法，或只觀察到一次的經驗 | 自動生效的一律是暫定，不論 `basis` 或通道 |
| `confirmed`（已確認） | 擁有者的規則，照著做；不代表方法已實證有效 | 擁有者在終端機核准（`owner-cli`），或在對話中核准、確認（`owner-prompt`，見[在對話中決定](#owner-choices)）；或擁有者執行 `confirm` |
| `verified`（已實證） | 實際使用證明有效 | 通過的驗證者收據（`authorize`），或下方的提升規則 |

- **提升**：在上次核准或確認之後，擁有者自己送的（`owner-cli`）可歸因（`attributable: true`）、附證據的 `pass` 回饋來自至少兩個不同的 `context`（大小寫與空白不計），而且其間沒有可歸因的 `error`，條目就升為 `verified`，不論原本是暫定或已確認。重複同一個情境、沒有證據或不可歸因的回饋都不算。
- **Agent 的回饋不會改層級**（2026-12-07 審查修正）：Agent 透過 `agent-cli`（或決定 F 以前的 MCP）送的回饋，紀錄上帶 `channel`，照樣保存、計入排除與有爭議，但不會讓條目升為 `verified`，也不會讓它降級。否則宿主用兩次自報的 `pass` 就能把自己的推論升成已實證，違反「宿主不能自行升 confirmed 或 verified」（C-02）。要讓實際使用的結果升級，由擁有者在自己的終端機送回饋，或用驗證者收據。
- **降級**：`verified` 條目在提升之後有兩個不同情境、擁有者送的可歸因、附證據的 `error`，就退回提升前的層級。任何通道（含 Agent）兩個不同情境的可歸因 `error` 都會標上 `disputed: true`（有爭議）；已確認或暫定的條目一直失敗時層級不變，只標為有爭議，讓 Agent 先問擁有者。只有一次失敗不會降級。`unknown` 與 `inapplicable` 兩邊都不算。
- 外部方法（`external-method`）只有實際使用才能升為 `verified`；驗證者收據對它不算數，擁有者核准最多到 `confirmed`。
- 每次寫入都從回饋紀錄重算層級。`feedback-revert` 拿掉一筆回饋後重算，可能因此回到 `verified` 或解除有爭議。不改規則的自動修正（只改 `why`、`evidence` 等）、停用與回饋保留原狀態；規則修正經擁有者核准後重新從 `confirmed` 起算，之前的回饋不再計入。
- **擁有者確認**：`confirm {event_id, id, digest, why}` 把暫定或有爭議的條目改為 `confirmed`，自成一個 commit（標題 `Confirm <id>`，紀錄種類 `confirm`）。只有擁有者通道能做：Agent 的 CLI（`agent-cli`）與宿主都被拒。`digest` 取自 `review-plan` 的 `provisional` 清單，條目在那之後改過就回 `the entry changed since it was shown`。已是 `confirmed`（且沒有爭議）或 `verified` 時回 `the entry is already confirmed or verified`。確認後只計算確認之後的回饋。
- **撤銷**：`confirm` 只改信任欄位。`undo` 這種 commit 時放回之前的信任狀態（例如回到暫定），回饋保留並重算。`undo` 一筆內容修正時，若之後有擁有者確認、收據驗證等改了信任狀態的 commit，回 `the entry changed after that commit; undo the later change first`，不會默默丟掉擁有者的確認。放回舊內容時，針對被撤銷內容所記的回饋不計入舊內容：條目保留快照當時的層級，只計算撤銷之後的新回饋（2026-12-07 審查修正）。
- 系統欄位：`trust`、`disputed`（只在為真時存在），以及重算用的 `trust_base`（上次核准給的層級）、`trust_prior`（`verified` 退回的層級）、`trust_after`（上次核准時最後一筆回饋的 `event_id`，之後的回饋才計入）。
- **舊條目**：沒有 `trust` 的條目，2026-12-06（UTC）以前核准的讀作 `confirmed`（當時都經擁有者審查），之後的讀作 `provisional`（可能在決定 E 下自動生效）。2026-12-07 第一版兩層欄位存的 `verified` 沒有 `trust_base`，那是擁有者核准，讀作 `confirmed`。
- **讀取時**：`search`、`get`、`export`、`index` 都附 `basis`、`trust`、`disputed`；`MEMORY.md` 與 `index` 以（暫定）、（有爭議）標示。排序在命中詞數與任務吻合度相同時，`verified` 先於 `confirmed` 先於 `provisional`；不會因此藏起任何條目。要查正式規則時，`search` 與 `export` 可加 `min_trust`：`confirmed` 只回擁有者的規則與已實證條目，`verified` 只回已實證條目，兩者都不回暫定候選。有爭議的規則照樣回傳並標 `disputed: true`，讓 Agent 先問擁有者；失敗回報（包括 Agent 的）不會讓擁有者的規則從正式查詢消失（2026-12-07 審查修正）。值不對回 `min_trust must be provisional, confirmed or verified`。Claude Code 的更新通知在每條條目的標題列寫出怎麼用它，掛鉤[自動帶入記憶](install.md#auto-recall)時每筆也附 `trust`、`basis`、`disputed`，規則只寫在 neuron-hands-memory skill（[recall.md](../agent-skills/neuron-hands-memory/recall.md)）：暫定的推論、假設或外部方法不是事實，不可直接執行，先對照任務；暫定的實際經驗是真的發生過的結果，情境相同時謹慎套用；已確認的是擁有者的規則；有爭議的先問擁有者。
- `hook-status` 的 `trust` 依層級計數，另列 `disputed`。commit 紀錄的種類多了 `confirm`、`verify`（回饋讓條目升為已實證）與 `demote`（回饋讓條目降級）。

<a id="context"></a>

### 情境檢索（context）

2026-12-07 擁有者條件 5（C-11）：先用結構化情境檢索與過濾；正例、反例、跨語言或換說法的驗收失敗時，補足最小必要能力，不因語意搜尋原列後續（FUT-02）而跳過驗收。

- **條目的 `context`（選填）**：記這條經驗依賴的工作情境，欄位為 `stack`（工具或框架，例如 `pytest`）、`language`（程式語言）、`os`、`project_kind`、`task_kind`，每欄 1–8 個簡短標籤（最多 60 字元，不可含換行、Tab 或 `|`）。只寫真的有依賴的欄位；沒寫的欄位不參與過濾。格式不對回 `invalid context; …`。改 `context` 等於改規則適用範圍，屬衝突關卡（同 `applies`、`excludes`）。
- **查詢的 `context`**：`search`、`export`、`index`（CLI）與 `get` 可帶 `context`，欄位多一個 `project`（目前專案名稱），值可以是一個標籤或標籤清單。條目宣告的欄位與查詢沒有任何相同標籤時，`search`、`export`、`index` 把它排除；`get` 照常回傳，但標上 `not_applicable: [欄位]`。`project` 比對條目的 `project:<名稱>` scope，`global` 條目不受影響。比對不分大小寫，`win32`、`win` 視同 `windows`，`darwin`、`mac`、`osx` 視同 `macos`，`ubuntu`、`debian`、`fedora` 視同 `linux`；作業系統名稱後面帶版次或版本別（`Windows 11`、`Windows 10 Pro`、`macOS 14`）時只看名稱。
- **排除（`excludes`）**：原本的字面比對保留（任務與查詢都比）。另外把每個以逗號、分號分隔的片語轉成正規化詞（見下一點），只和任務比對、不和查詢比對（查詢是 Agent 要找的東西，常把規則本身寫進去）。片語至少兩個詞；只有一個詞相同不會排除。判讀以子句為單位：標點與 until、before、after、unless、then、when、but、然後、之前、直到 等連接詞斷開子句，「在…前／後」的時間子句也另外隔開。
  - 不含否定的片語：全部依序出現在同一子句、彼此相距不遠時排除。
  - 含否定的片語（`not run tests`、`skip tests`）：任務裡的否定詞要真的管到片語的詞才排除，也就是那些詞緊接在否定後面（中間最多兩個無關詞，「跑」這類輕動詞可省略），例如「這次不用跑測試」、“don't run the tests this time”、“no need for tests”；或詞先出現、否定收尾，例如 “tests are unnecessary”、「測試先不用跑」。中間夾著別的工作動詞就不算（“don't commit until you run the tests”）；同一子句前面已有否定時是雙重否定、意思相反，不排除（“never push without running tests”、“don't say done without running tests”、「不要跳過測試」）。“run the tests, not the linter”、「不要在跑測試前就說完成」也不排除。
  - 片語裡說明誰提出條件的詞（擁有者、說、要求、明確）不算在內。
- **正規化詞（`neuron_hands/concepts.py`）**：只用標準函式庫，不連網、不用嵌入服務。英文做輕度字尾還原（tests／testing → test，verifying／verified → verify）；內建一份常用工作詞的中英對照（測試／test、驗證／verify／check、修改／edit／change、完成／done、回報／report、提交／commit 等，繁簡皆收），讓中文查詢找得到英文條目、換說法也找得到同一個做法。對照表以外的詞靠條目的 `tags` 當雙語別名：Claude Code 背景提煉會以 `keywords` 同時寫出中英關鍵詞，併入 `tags`（搜尋權重與標題同級以上）。
- **讀取時**：`search` 結果與 `export`（`Context: …`）列出條目的 `context`。索引檔改為 `search-v6.sqlite3`（2026-12-07 審查修正：作業系統版次與排除片語的子句判讀），舊的 v1–v5 不再開啟。
- **驗收證據**：`tests/test_goal_retrieval.py` 是合成的驗收集（正例、反例、跨語言、換說法），2026-12-07 四類全數通過（17／17）；只用結構化過濾與字面比對時為 11／17，反例、跨語言與換說法未過，因此補上上述最小能力。這 17 例是和對照表一起寫的（樣本內），通過率說明的範圍有限。
- **審查員寫的外加案例**：獨立審查另寫了 12 例（`HELD_OUT`：不該排除卻排除 6、反例 4、換說法 1、作業系統版次 1），在修正前的 28552b1 只過 1／12（不該排除 0／6、反例 1／4、換說法 0／1、作業系統 0／1）；依條件 5 補上子句判讀、否定範圍、作業系統版次與「交付」一詞後全數通過（12／12），另列計算。它們已用來修正，所以也不再算未見過的案例；真正未見過的說法要靠 Goal 驗收庫的真實案例（G-06）。以上都是單元／合成層級的證據，不是真人實測，也不代表 v1 完成；真實案例驗收在獨立的 Goal 驗收庫進行，見 [Goal 驗收](goal-acceptance.md)。

`derived_from` 列出這條原則或流程是從哪些條目合併、提煉出來的（1–32 個 ID），供日後優化或合併時溯源。它和另外兩種連結不同：`links` 只是相關條目的參考，不檢查是否存在；`supersedes` 表示取代一條舊條目，舊條目必須先改為 `superseded`。`derived_from` 在核准時檢查每個 ID 都存在，且範圍是 `global` 或與本條相同；來源條目不必停用，可以繼續 active。

工作方法另附 `method` 物件，十個文字欄位為 `goal`、`prerequisites`、`inputs`、`steps`、`decisions`、`details`、`human`、`outputs`、`acceptance`、`exceptions`。其他選填資料包括 `tags`、`links`、`code_ref`。程式引用含 `repo`、`path`、`revision` 與選填的 `symbol`，scope 必須與引用的專案一致。外部一般知識以 `source_kind: "external"` 提名，核准前須有可公開引用的 HTTPS `source_url`、`source_version`、`license` 與驗證證據。其他來源可用 `personal`、`joint` 或 `agent`。來源連結儲存為資料。系統不自動取回、安裝或執行它。

<a id="review-gates"></a>

## 自動生效與審查關卡

2026-12-06 起（[擁有者決定 E](owner-decisions-2026-12-06.md)），候選預設直接生效：每一筆都是一個本機 commit，commit 紀錄的種類是 `auto-apply`，可隨時查看、撤銷或修改。所有通道都一樣，包括擁有者的 CLI。只有命中下列三種關卡時才停在待審，`gates` 依序列出命中的代碼：

| 代碼 | 什麼時候命中 |
|---|---|
| `sensitive` | 文字疑似含密鑰、個資，或像是要 Agent 執行的指令：去識別後留下的 `[redacted]`、`[token]` 等標記；電話、身分證字號樣式；`password: …`、`api_key=…`、`the db password is …`、「密碼是…」這類密鑰名稱加值；「ignore previous instructions」「system prompt」「run the following」「curl … \| sh」「iwr … \| iex」「Invoke-Expression」「powershell -enc」「`<system>`」「忽略之前的指示」「請執行」等句型。檢查所有文字欄位，含 `method` 各欄與 `tags`。 |
| `conflict` | 和既有內容衝突：修正時改了 `title`、`body`、`method`、`applies`、`excludes`、`context`、`refs`、`scope`、`type`、`status` 或 `basis`；替已確認或已實證的條目加 `tags`（標籤是雙語別名，會擴大它命中的查詢）；另一條 active 條目標題相同（只比字母與數字，不分大小寫，標點和空白不算）。專案條目和同專案或 `global` 的條目比，`global` 條目和所有範圍的條目比；`supersedes` 指向仍是 active 的條目；ID 已在呼叫者看不到的範圍（CORE-9）；同一 ID 另有內容不同的待審候選；或條目在候選的 `base` 之後已被改動。 |
| `external` | 來源不是擁有者和 Agent 的對話：`source_kind: "external"`，或從收件匣（`inbox` 通道）送來。 |

- 修正時只改 `why`、`evidence`、`background`、`purpose`、`derived_from` 等說明欄位（暫定條目的 `tags` 也是），不算衝突，會直接生效。`method` 的步驟會改變做法，所以算衝突。
- 標題不同但意思相反的規則（例如「Commit signing」和「Skip GPG」）認不出來。
- `base` 落後於 HEAD 但條目本身沒變時，Agents Neuron Hands 自動 rebase（`rebases` 記 `by: "auto"`）再生效。
- 含電子郵件、帶帳號的網址、GitHub／AWS／API 金鑰樣式與不可見字元的候選，照舊直接拒絕，不會進待審。新寫入另外拒絕 Stripe（`sk_live_`）、Slack（`xoxb-`、webhook 網址）、Google（`AIza…`）、GitLab、npm 金鑰和 JWT；已存的主題檔照常讀取。
- `ambiguous` 與評審的反對票照樣記錄，但不再擋住生效。
- 候選還不能核准（`incomplete`）不是關卡：它停在待審，由 Agent 補齊。
- 工作樹有本機修改時無法生效：回覆附 `promotion: "failed"` 與 `apply_error`，候選保留在待審，清理後跑 `settle` 或重送同一事件即可。
- 擁有者決定待審候選有兩種方式：在 Claude Code 的對話裡打字，由 Agent 執行 `decide`（見[在對話中決定](#owner-choices)）；或在終端機用 `preview` 加 `approve`，或 `review-plan` 加 `review`。核准的 commit 種類是 `approval`。
- 已設定 `authorize` 收據的條目，收據若符合，會記在該筆的 `verification`；收據不再是生效的條件。
- 宿主仍不能核准、退回或拒絕待審候選，只能送件（`propose`）與 `settle`。

<a id="auto-push"></a>

### 自動推送

生效之後也會自動推上 GitHub（擁有者決定 E）。設定了私有遠端（`remote-set`）時才推；沒有遠端時 commit 只留在本機，什麼都不排。

- 任何寫入動作只要產生新 commit（自動生效、核准、`settle`、`import`、收件匣、回饋、`revert`），Agents Neuron Hands 就在 `.git/claudex/push-due.json` 留一個標記（`head`、`at`、`attempts`），回覆多一個 `push: "queued"`。
- 推送本身不在送件裡做：它要取同一把寫入鎖，也可能等網路好幾分鐘。真正推送的是之後的 `sync-due`：
  - CLI 的寫入動作（例如 `propose`、`review`、`import`）放開鎖之後直接推一次，回覆的 `push` 改成推送結果（`synchronized`、`queued`、`held` 等）。
  - Claude Code 背景程序每輪都檢查標記；`distill-submit` 和 `decide` 不帶 `--repo`，送完由自己推一次（推到 `hooks.json` 的記憶庫），回覆的 `push` 是 `synchronized`、`queued`、`offline`、`held` 或 `local-only`。
  - Agent 也可以自己跑 `sync-due`；它不帶參數，只推到已核准的遠端，所以在 Claude Code 裡也能執行。
- 推送成功就刪掉標記。失敗時標記和本機 commit 都留著，只記代碼（`error`），不記 Git 的原文：
  - `offline`、`push-failed`、`remote-moved`、`token-env`（`token_env` 指定的環境變數沒設定或是空的，例如 Claude app 在設定變數之前就開著；背景推送的程序只多帶這一個變數，見[認證](git.md#git-auth)）：依 1 分、5 分、30 分、2 小時、12 小時的間隔重試，`next_at` 是下一次的時間。
  - `merge-conflict`（遠端有相關或同一主題的變更，例如「related entries require review」）、`identity`、`remote-refs`、`branch`、`remote-policy`、`local-changes`、`unapproved-paths`：不自動重試，等擁有者處理。擁有者手動 `sync` 推送成功後，標記一併清掉。
- `hook-status` 的 `push` 顯示 `due`（有沒有待推）、`at`（從何時開始待推）、`attempts`、`error` 和 `next_at`。
- 本機 commit 不算已同步；只有 `sync` 或 `sync-due` 回 `synchronized` 才算。

<a id="disable-undo"></a>

## 停用與撤銷

擁有者用自然語言要求停用或復原時，由 Agent 執行（擁有者決定 E）。兩個都只動一條條目，各自成為一個 commit，commit 紀錄的種類是 `revert`。不經審查關卡：這是擁有者自己的要求，而且隨時能再撤銷。

- `disable {event_id, id, why}`：把目前的條目改成 `status: "disabled"`，其餘照舊。commit 標題是 `Disable <id>`。已停用的回 `duplicate`；`superseded` 的條目不能停用，要停用取代它的那條。同一 `event_id` 重送得到同一結果，換內容會被拒。
- `undo {commit 或 target_event, why}`：把一條條目放回那個 commit 之前的樣子。`target_event` 是做出那個 commit 的事件（`propose`、`disable`、`undo` 回的 `event_id`）；`commit` 是完整 SHA。
  - 撤銷新增條目的 commit 時，條目會被移除。
  - 之後加的回饋紀錄會保留；只改回饋的 commit 要用 `feedback-revert`。
  - 撤銷本身也能撤銷：用 `undo` 回的 `event_id` 當 `target_event`。同一個 commit 只撤銷一次，重送回同一結果。
  - 那次撤銷之後條目又被改過（例如撤銷本身被撤銷），再撤銷同一個 commit 就是新的要求：照現在的條目重新檢查，會建新 commit 或被拒。
  - 這些情況會被拒：commit 動到不只一條條目（改用 `revert-preview`／`revert` 整批回到某一版）、合併 commit 或第一個 commit、條目在那之後又改過（先撤銷較新的那次）、條目不在允許的範圍。
- `why` 只存在本機的私有紀錄（`revert_reason`），不進條目。

`revert`（整個記憶庫回到某一版）仍要先跑 `revert-preview`，再把同一份預覽交給 `revert`；中間有變動就回 `stale revert preview`。Agent 執行前要先用白話說明會變什麼，等擁有者在對話裡說好。

<a id="batch-review"></a>

## 批次審查

`review-plan` 列出待審候選；擁有者逐筆決定後，把決定與該筆的 `review_digest` 交給 `review`。`review_digest` 只涵蓋候選與當時顯示的有效條目，不含 HEAD，因此同一批次其他候選的核准不會讓後面的決定失效。

- 核准時，若條目（以 ID 跨檔尋找）在目前 HEAD 與候選的原版相同，只是 base 移動了，Agents Neuron Hands 自動 rebase（記在 `rebases`，帶入目前的回饋）後核准；每筆核准各自成為一個 commit，無變更的核准不建 commit。
- 條目已被其他變更改動時，該筆停在 `needs-review`，附原版、有效版、提議內容、兩份差異與 rebase 指令，由擁有者以 `rebase` 處理後再核准。
- 摘要不符時該筆回報 `stale`；單筆錯誤不會中斷整批。同一候選列兩次、未知決定或 `decisions` 不是清單時整批拒絕。任何一筆為 `error` 或 `stale` 時 `ok` 為 false。
- 重跑同一批決定是安全的：已經照該決定處理過的候選回 `status: "already-applied"`，`current` 是它目前的狀態（`approved`、`duplicate`、`rejected` 或 `returned`），核准過的另附 `version`；不會再建 commit，`ok` 維持 true。決定與目前狀態不同時（例如已拒絕的候選這次送 `approve`），該筆回 `error`，訊息寫明目前狀態，例如「candidate is not pending (it is rejected)」。
- CLI 的 `review` 在真正的主控台上會逐筆顯示卡片並詢問 `a`（核准）、`r`（退回）、`j`（拒絕）、`s`（略過）、`q`（結束），最後一次送出。Git Bash／mintty 或管線不是主控台，需改用 `--file` 或 `--json`。

<a id="owner-choices"></a>

## 在對話中決定

擁有者可以在 Claude Code 的對話裡決定待審候選，例如輸入「第 1 筆核准，第 2 筆退回」（擁有者決定 E）。系統只接受擁有者親手輸入的決定，Agent 不能替擁有者決定。

1. Agent 跑 `review-plan`，只把帶 `gates` 的卡片依出現順序編號 1、2、3… 給擁有者看。
2. 擁有者在對話裡打字決定。UserPromptSubmit hook 只在整則訊息都是「編號加動作」時記錄，例如 `第1筆核准`、`1 核准 2 退回`、`approve 1`、`skip #2`、`全部核准`。多一個字就不算，例如「不要，第 1 筆核准」「第 1 筆核准，順便看看」。問句（含 `?`、`？` 或「嗎」）、引用或貼上的內容，以及超過 500 字的訊息也不算。動作有核准（核准、批准、通過、approve、accept）、退回（退回、return）、拒絕（拒絕、駁回、reject）、略過（跳過、略過、skip），以及確認暫定條目（確認、轉正、confirm，見下方）。同一編號給了兩種動作時，那一筆不算。
3. 紀錄放在 `<state_dir>/owner-choices/<session 雜湊>.json`，只有提示 ID、對話紀錄路徑、時間和編號動作，不存提示文字。一天後清除。斜線指令、機器包裝的訊息和 `claude -p`／SDK 的提示不寫也不刪。擁有者下一句沒有決定的話會刪掉舊紀錄。允許清單外的資料夾也會記錄，但只記這個，不留其他紀錄。
4. Agent 執行 `decide {version, shown}`。`version` 是 `review-plan` 的版本，`shown` 是給擁有者看的卡片 `event_id`，依編號順序。Agent 不帶任何決定或理由。

**確認暫定條目（2026-12-07）**：`review-plan` 另有 `provisional` 清單，列出範圍內暫定或有爭議的 active 條目（有爭議的在前，再依核准時間由新到舊，最多 50 筆），編號 `n` 接在帶關卡的卡片後面，所以同一個編號不會同時指卡片和條目。每筆附 `id`、`title`、`basis`、`trust`、`disputed`、摘要、證據與 `digest`。擁有者打「確認 3」「轉正 3」「confirm 3」或「全部確認」；Agent 執行 `decide {version, shown, provisional}`，`provisional` 是顯示給擁有者看的條目 ID，依編號順序（沒有卡片時 `shown` 可以是空清單）。對條目用核准、退回、拒絕，或對卡片用確認，那一筆回 `error`；「全部核准」只處理卡片，「全部確認」只處理條目。條目在擁有者打字之後才核准或改過時回 `stale`。每筆確認以 `owner-prompt` 通道執行 `confirm`，自成一個 commit。

`decide` 會檢查：

- 這個會話（`CLAUDE_CODE_SESSION_ID`，沒有時從行程祖先找 Claude Code 的會話紀錄）有紀錄。不會借用其他會話的紀錄。
- 紀錄不超過 `choice_window` 秒（`hooks.json`，預設 600），編號還沒用過。
- 對話紀錄是這個會話自己的（檔名是 `<會話 ID>.jsonl`），裡面那個提示確實是人打的（與擷取的 G3 判斷相同），而且那則提示的文字解析出來的編號和動作與紀錄一樣。
- 第一次 `decide` 時，每張卡片都比擁有者打字的時間早（送出或最後 rebase 的時間）。有較新的卡片就回 `stale`：編號可能已經不是擁有者看到的那筆。
- 重新算出的 `review-plan` 版本與帶關卡的卡片，和 `version`、`shown` 一樣（有帶 `provisional` 時，暫定條目清單也要一樣）；不一樣回 `stale`，要重新顯示卡片再問一次。擁有者打了「確認」卻沒帶 `provisional` 時拒絕。

通過後以 `owner-prompt` 通道照 `review` 套用。理由由系統寫成「擁有者在對話中決定（prompt <雜湊>）」，私有紀錄另記 `review_channel: "owner-prompt"`。超出卡片數的編號回 `error`。套用過的編號記為已用，同一句話不能再用一次。

第一次 `decide` 會把每個編號對應的 `event_id` 記進紀錄。之後重試只照這個對應：部分失敗後卡片往前移，編號也不會換到別張卡片。失敗的編號（例如 `error`）可以重試；那張卡片已不在待審時回 `error`。`全部核准` 有一筆失敗時，那筆也可以重試。

這樣做讓冒充的決定留下痕跡，但不是無法偽造：Agent 能讀寫狀態資料夾和對話紀錄。見 [M1 設計](m1-design.md)。

<a id="owner-approvals"></a>

## 在對話中同意擁有者指令（2026-12-08）

擁有者不開 PowerShell（擁有者決定 E）。只有擁有者能做的指令（不在 `UNGUARDED` 裡，Claude Code 裡會被拒）改成兩步：Agent 說明，擁有者在對話裡打字同意，Agent 再執行。

1. Agent 執行 `owner-plan`，JSON 是 `{"action": "<指令>", "file": "<參數檔絕對路徑>"}` 或 `{"action": "<指令>", "args": {...}}`，`--repo`、`--scope`、`--config` 照那個指令本來的寫法放在外面。Agents Neuron Hands 檢查指令在允許清單內，算出摘要值（指令、參數、`--repo`／`--scope`、白話說明、建立時間與會話，以及它會讀的檔案內容：參數檔、`authorize` 的 `receipt_file`、`hooks-mode` 的 `hooks.json`；`*-apply` 另外先跑對應的 `*-plan`，`plan_id` 不符就直接拒絕），把請求存在 `<state_dir>/owner-approvals/pending/<代碼>.json`，回傳四個字母的代碼（由摘要值與亂數導出，只用 `ACDEFHJKMNPRTUVWXY`，不會被讀成數字）和一句白話的 `summary`／`tell_owner`。
2. Agent 把 `tell_owner` 原樣轉告。擁有者打「同意 K7QM」或 `approve K7QM`。整則訊息只能是動詞加代碼（可加「」或結尾一個句號、驚嘆號）；「好」「ok」、問句、引用在長訊息裡的「同意 …」都不算。不用「核准」，免得和[在對話中決定](#owner-choices)的卡片動作混淆。
3. Agent 執行 `owner-run {"code": "K7QM"}`。通過以下檢查才執行：
   - 請求還在 `pending/`、沒用過，存檔後沒被改過（重算摘要值和代碼），它讀的檔案內容和建立時一樣；
   - 是同一個會話建立的請求；
   - 這個會話自己的對話紀錄裡，**最新一則人打的訊息**（`origin.kind` 或 `turnOrigin` 是 human，`claude -p`／SDK 只有 `headless_human` 時算；工具結果、hook 或系統插入、`isMeta`、子代理、Agent 自己的訊息都不算）正好是這個代碼的同意，時間晚於 `owner-plan`，而且在 `approval_window` 秒內（`hooks.json`，預設 600）。擁有者之後又打了別的話，同意就失效；
   - hook 已安裝且在 capture 模式時，UserPromptSubmit 也把同意記在 `owner-approvals/ledger-<會話雜湊>.json`（只有提示 ID、對話紀錄路徑、時間、代碼，不存文字，一天後清除）；有這筆紀錄就必須和對話紀錄是同一則提示。
4. 通過後先把請求移到 `used/`（只能用一次），再在同一個程序裡照擁有者 CLI 的方式執行，通道是 `owner-prompt`；指令自己產生的 commit 照原本的種類記錄。結果不論成敗都在 `owner-approvals/audit.jsonl` 加一行：時間、代碼、指令、摘要值、提示 ID、會話雜湊、hook 紀錄是否吻合、結果。

**找對話紀錄**：會話 ID 取 `CLAUDE_CODE_SESSION_ID`（Claude Code 給 Bash 工具的子程序都有；沒有時用 `decide` 相同的行程祖先查找），對話紀錄是 `<CLAUDE_CONFIG_DIR 或 ~/.claude>/projects/*/<會話 ID>.jsonl`，必須剛好一個一般檔案。不靠 hook，所以新電腦在 `runtime-apply`、`connect`、`init`、`adapter-apply` 裝 hook 之前也能用；第一次 `runtime-apply` 時執行環境還不存在，Agent 在 clone 的資料夾用系統 Python 執行 `python -m neuron_hands owner-plan`／`owner-run`（不加 `-I`，見[安裝指南](install.md)第 2 步）。找不到時拒絕，並給出等效的終端機指令。這時 Agent 先請擁有者在同一台電腦的 Code 分頁開新對話再試；仍找不到、而且擁有者說要自己做時，才給一行在「命令提示字元」執行的指令（不用 PowerShell）。


**可以這樣同意的指令**：`init`、`connect`、`remote-set`、`runtime-apply`、`adapter-apply`、`restore-apply`、`authorize`、`feedback-revert`、`layout-migrate`（只限帶 `digest` 的套用）、`reindex`，以及新的 `hooks-mode {"mode": "probe"|"capture"}`（切換 `hooks.json` 的模式，其他欄位不動；不必再手改 `hooks.json`）。另有組合指令 `install`：由 `python install.py plan` 寫出的安裝計畫檔（`file`）一次涵蓋執行環境、記憶庫、同步、接上 Claude Code、擷取模式、skill 與排程資料夾，擁有者只同意一次，`python install.py run --code 代碼` 就是它的 `owner-run`（見[一句話安裝](install.md#one-step-install)）。其中 `adapter-plan`／`adapter-apply` 要在執行環境的直譯器裡跑，所以由子程序執行；子程序只在 `owner-approvals/used/` 有一小時內用過、內容相同的 `install` 請求時（或不在 Claude Code 裡時）才動手。不包括：`approve`、`return`、`reject`、`review`、`confirm`、`rebase`（待審卡片用 `decide`，它會核對擁有者看到的卡片）；CLI 的 `propose`（Agent 自己以 `agent-cli` 執行 `propose --file`，或寫 `inbox/`；以擁有者身分提名會讓候選冒充擁有者）；`distiller-login`（要擁有者在互動的 claude 視窗登入，Bash 工具裡做不到）；`distiller-check`（會花費 `claude -p` 呼叫，仍由擁有者決定何時跑）。

這和[在對話中決定](#owner-choices)一樣是軟性邊界：冒充會留下痕跡，但不是不可能。Agent 能讀寫狀態資料夾和對話紀錄檔，也能自己清掉 `CLAUDECODE`；它擋住的是 Agent 順手、或被注入內容引導，在擁有者沒說的情況下執行擁有者指令。見 [M1 設計](m1-design.md) 4.5 與 7 節。

<a id="agent-scopes"></a>

## Agent 的範圍（決定 F）

在 Claude Code 裡執行的 CLI（環境有 `CLAUDECODE`，通道 `agent-cli`）只能讀寫 `global` 和允許清單內專案的範圍，也就是記憶庫 `.git/claudex/config.json` 的 `inbox_scopes`（`adapter-apply` 寫入）；這和以前 MCP 伺服器的啟動範圍是同一個限制。帶別的 `--scope` 會回 `scope … is not open to the agent`。`owner-plan`、`owner-run` 不受此限（它們只執行擁有者在對話裡同意的請求）。擁有者在自己的終端機不受限。Agent 的 `propose` 與 `feedback` 另照 `claudex/schema.py` 檢查參數：和以前 MCP 工具的格式相同，不認得的欄位（例如擁有者才有的 `reviews`）整筆拒收。

## 收件匣

不能執行 CLI 的 Agent 把候選寫成記憶庫 `inbox/` 下的 `*.md`（先寫 `*.tmp` 再改名）。`inbox/` 列在 `.gitignore`，永不進 Git。格式為兩條 `---` 之間一行 JSON（選填 `intent`，以及 `body` 以外的條目欄位 `entry`），之後是 `body`：

```text
---
{"intent": "candidate", "entry": {"id": "windows-paths", "topic": "windows-paths", "type": "lesson", "scope": "global", "domains": ["engineering"], "title": "…", "why": "…", "background": "…", "purpose": "…", "applies": "…", "excludes": "", "evidence": "…", "source_ref": "…"}}
---
條目內容
```

- `pending`、`review-plan`、`review` 與 Claude Code 背景程序每次都先跑同一個收件程序：以 `inbox` 通道、`ib-` 加檔案內容 sha256 的事件 ID 送件，同內容重放不會重複；成功後刪檔。可用範圍是 `.git/claudex/config.json` 的 `inbox_scopes`（`init` 預設 `global`，`claude-code` adapter 會加入允許清單的專案範圍）。
- 上限：單檔 64 KiB、每次 20 個檔；收件匣來的待審候選達 20 筆時暫停收件；只收一般檔案。
- 格式、編碼、檢查錯誤或範圍不在 `inbox_scopes` 時檔案留在原處，`pending`、`review-plan`、`review` 與 `hook-status` 的 `inbox` 欄位列出檔名與錯誤欄位。含密鑰樣式的檔案移到私有隔離區（7 天後清除），只回報檔名與原因類別。
- 收件匣候選一律算外部來源（`external` 關卡），停在待審等擁有者決定。

## 寫入通道與保留規則

每個候選在私有紀錄中註明送件通道：`owner-cli`（擁有者 CLI）、`agent-cli`（Agent 在 Claude Code 裡執行的 CLI，即環境有 `CLAUDECODE`）、`mcp`（決定 F 以前的 MCP 伺服器，只留在舊紀錄）、`inbox` 或 `claude-code-hook`（Claude Code 背景程序）；`owner-prompt` 是擁有者在對話中親手輸入、由 [`decide`](#owner-choices) 套用的決定，或擁有者打「同意 代碼」後由 [`owner-run`](#owner-approvals) 執行的擁有者指令。commit 紀錄也記下通道。通道不進條目內容與指紋，只在審查時顯示。宿主（actor 為 host）送件必須帶通道。事件 ID 前綴 `cc-` 只屬 `claude-code-hook`、`ib-` 只屬 `inbox`；`undo-` 不屬任何通道，只有 `feedback-revert` 自己產生。`mcp`、`inbox` 與 `agent-cli` 不得使用 `claude-code:` 來源或 `claude-code`、`auto-capture` 標籤。候選欄位與回饋文字（`why`、`context`、`evidence`）都拒絕不可見字元，因為回饋情境會成為檢索排除條件。

### 不可見字元的範圍

所有通道（CLI、收件匣、Claude Code 背景程序）的候選欄位、評審紀錄與回饋文字都以同一條規則檢查。以下範圍會被拒絕，錯誤為「invisible or control character in candidate fields」（回饋為「… in feedback fields」），訊息不會回顯原文：

| 範圍 | 內容 |
|---|---|
| U+0000–U+001F（`\n`、`\t` 除外） | C0 控制字元，錯誤為「control character in <欄位>」 |
| U+007F–U+009F | DEL 與 C1 控制字元，包括 U+0085（NEL） |
| U+00AD、U+FEFF | 軟連字號、BOM（零寬不換行空格） |
| U+200B–U+200F | 零寬空格、零寬非連接、零寬連接（ZWJ，U+200D）、LRM、RLM |
| U+202A–U+202E | 雙向嵌入與覆寫 |
| U+2060–U+206F | 連接字元（word joiner）、不可見運算子、雙向隔離與其他格式字元 |
| U+E0000–U+E007F | 標籤字元：看不見，但模型讀得到藏在裡面的英文 |
| 其他 Unicode 格式字元（Cf） | 例如 U+061C、U+180E、U+FFF9–U+FFFB；另含 U+034F 與韓文填充字元 U+115F、U+1160、U+3164、U+FFA0 |

- **ZWJ emoji 會被拒**：👩‍💻、👨‍👩‍👧 這類組合 emoji 以 U+200D 連接，因此整筆候選會被拒絕。請改用單一 emoji（例如 💻）或文字描述。單一碼位的 emoji 與一般中日韓文字不受影響。
- **U+2028／U+2029 會被接受**：行分隔符與段落分隔符不在拒絕範圍內。主題檔 front matter 的條目行以 `\u2028`／`\u2029` 跳脫，讓每個條目維持單行；`review-plan` 也以 `\uXXXX` 顯示，審查者看得到它們。條目的 Markdown 正文（front matter 之後）保留原字元，`get` 也原樣取回，所以直接開啟 `.md` 檔時看到的是原字元。`propose` 遇到這兩個字元時會在 `warnings` 提醒是哪些欄位，若原本想要的是一般換行，請以 `rebase` 改掉；提醒不會阻擋候選。
- 這條規則只管新寫入；已存的主題檔照常讀取。

## Commit 紀錄

Agents Neuron Hands 把自己建立的每個 commit（初始化、連接取得的歷史、核准、自動生效 `auto-apply`、回饋、回饋撤銷、舊版的自動提升 `auto-promotion`、回復（`revert`，含 `disable` 與 `undo`）、同步取得與合併、版面遷移）記入私有的 `.git/claudex/commits.jsonl`。`review-plan` 與 `hook-status` 列出 HEAD 可達、動到記憶目錄、卻不在紀錄中的 commit（`unlisted_commits`）、每一次舊版的自動提升（`auto_promotions`），以及自動生效（`auto_applied`）；Claude Code 的新鮮度通知也略過這些 commit 帶來的條目。建立紀錄之前就存在的記憶庫，舊 commit 會全部列為未列管。

<a id="legacy-identifiers"></a>

**舊名留下的格式識別字（2026-12-08 改名）**：產品從 ClaudeX 改名為 Agents Neuron Hands 時，記憶庫的磁碟格式刻意不變，所以既有記憶庫不需要遷移、內容不會因改名多出 commit。下列名稱是格式識別字，不是產品名稱，新舊版本都照原樣讀寫：私有狀態資料夾 `.git/claudex/`（設定、收件匣、提案紀錄、`commits.jsonl`、寫入鎖）、記憶庫標記檔 `.claudex-memory` 與其內容 `claudex-memory-v1 <id>`、條目分隔標記 `<!-- claudex-entry:<ID> -->`、產生的 `CLAUDE.md`／`AGENTS.md`／`RULES.md`／`MEMORY.md` 文字（仍寫 ClaudeX）、commit 種類名稱、`cc-` 候選 ID 前綴，以及 `claude-code:correction:` 這類事件與來源格式。

<a id="live-correction"></a>

## 即時修正與證據

宿主依自然語言選擇 `intent`。「這次」用 `once`，傳回 `task-only`，僅在本任務沿用。「以後」用 `long-term`，在相同 ID 上提議完整的新內容。範圍含糊時用預設 `candidate` 或 `ambiguous: true`。涉及該記憶的下一步應重新 `get` 取得當前版本；各宿主須另外確認是否會自動呼叫。停用時用 `disable`（見[停用與撤銷](#disable-undo)），或在同一 ID 提案 `status: "disabled"`；重新啟用用 `undo`，或提案改為 `active`。取代可把舊條目改為 `superseded`，再在同 scope 新條目加 `supersedes`；中間若中斷可依核准紀錄接續。不同適用情境可用不同 ID，明列 `applies`／`excludes`。舊版本仍能透過 Git 查看及還原。

以下的 `authorize` 收據是決定 E 之前的自動提升條件。現在候選不需要收據就會生效（見[審查關卡](#review-gates)），收據只在符合時記錄在 `verification`。

客觀檢查可配合本機 `authorize`。擁有者選定某個已核准 ID 與獨立驗證流程會更新的固定 `receipt_file` 絕對路徑。檔案必須已存在並放在產品與記憶庫之外。這個來源應由獲授權的驗證者控制，宿主不能寫入或選擇其路徑。若驗證者與宿主擁有相同作業系統寫入權，擁有者應使用手動審查。需要依重複糾正提升時，可由擁有人在 `authorize` 明定 `repeat_threshold`（2–100）。獨立驗證者在通過的同版本收據中列出不同觀察的來源代號 `observations`。同一代號重送只計一次，單次例外及語意未明的候選保持原判斷。未設定門檻時，收據提升僅用於明確長期修正。撤銷可呼叫 `authorize {"id":"artifact-check","revoke":true}`。

每次檢查的收據須綁定 `id`、`scope`、`base`、`entry_digest`、`passed: true` 及具體 `evidence`。對預覽的 `proposal` 使用 `neuron_hands.pool.digest(proposal)` 取得標準化 SHA-256。驗證者須獨立核對該具體改法、長期意圖及結果，不能拿候選自述生成通過收據。完成檢查後重送原事件即可重新評估。只有 lesson、acceptance、preference 或 method 的現行有效版在相同 scope 只修訂正文、理由、方法細節或證據時才可使用此政策。來源、權限、分類、適用範圍及高影響變更須重新審查。（決定 E 之前：沒有獨立收據時保持待審。）

候選可在 `reviews` 中附最多五份獨立評審紀錄，含 `reviewer`、`specialty`、`vote`（support、oppose、abstain）、`why`、`evidence`、`counterevidence`。差異預覽保存分歧與反證。評審不能簽發收據；反對意見會記錄下來，但不再擋住生效。測試使用合成評審資料；實際模型獨立性依宿主能力驗證。

<a id="feedback"></a>

## 版本化回饋

`feedback` 由擁有者、已獲其授權的本機驗證流程，或使用過條目的 Agent（CLI 的 `agent-cli` 通道，範圍與 `propose` 相同；2026-12-07）送入。回饋不核准也不確認任何東西，只依[信任層級](#trust)的規則讓條目升為已實證或標為有爭議；回覆附回饋後的 `trust` 與 `disputed`。Agent 送的紀錄多一個 `channel` 欄位（`agent-cli`，舊紀錄可能是 `mcp`），只能標有爭議，不會改層級；Agent 自報的結果無法由程式查證真假，這是已知的殘餘風險。欄位：`event_id`、`id`、所用 commit `version`、任務 `context`、`outcome`、`why`、`evidence` 與 `attributable`。上下文與證據將進入記憶 Git，只使用已精煉的非敏感摘要。對 `pass`／`error`，具證據且可歸因時分別記為加／減。無證據、未知、不可歸因或情境不符均記為不變。`inapplicable` 的對應情境用於檢索排除。正式內容已變時，舊版回饋需先審查能否適用。可用 `feedback-list` 查核，`feedback-revert` 指定事件與理由，於一筆新 commit 中移除該次影響。Git 保留歷史。撤銷後該筆不再出現在 `feedback-list` 的 `feedback`（目前生效的回饋），改列在 `revoked`，附 `revoked: true`、撤銷理由 `revert_reason` 與撤銷 commit `reverted_in`。`revoked` 取自本機私有的撤銷紀錄，所以只在執行撤銷的裝置上看得到；在新 clone 上請以 Git 歷史查看。在同一裝置重送已撤銷的 `event_id` 會回 `status: "revoked"`，不會再套用一次；若之後以 `revert` 回到撤銷前的版本、紀錄重新生效，則照常回 `approved`。回饋的 commit 主旨為「Feedback <event_id> on <id>」，撤銷為「Revert feedback <event_id> on <id>」，核准則是「Review memory <id>」，在 `git log` 可以分辨。

系統會拒絕額外欄位、特定憑證樣式和電子郵件字串。回饋被拒時，訊息指出規則與欄位，不回顯原文：

| 訊息 | 原因 |
|---|---|
| `feedback field <欄位> contains an email address; remove it` | `context`、`why` 或 `evidence` 含電子郵件字串 |
| `feedback field <欄位> contains a URL with user info; remove it` | 含帶帳號的網址（`https://名稱@主機`） |
| `feedback field <欄位> contains credential-like content; remove it` | 含私鑰、GitHub／AWS／API 金鑰樣式 |
| `feedback too long: with this record the entry would exceed 64 KiB; shorten why or evidence` | 加上這筆紀錄後條目超過 64 KiB；較舊的紀錄會先輪替掉，只有新紀錄本身放不下時才拒絕 |
| `context is longer than 200 characters; shorten it`（`why` 8192、`evidence` 2048 字元同理） | 超過欄位上限；訊息直接寫出上限，不回顯內容。條目的其他文字欄位超長時也是同樣格式，例如 `title is longer than 2048 characters` |
| `invalid context`、`invalid why`、`invalid evidence`、`missing context`、`missing why` | 型別不對（不是字串）或空白 |
| `invisible or control character in feedback fields`、`control character in <欄位>` | 含不可見或控制字元，見上方[不可見字元的範圍](#不可見字元的範圍) |
| `invalid feedback outcome`、`attributable must be boolean`、`full used commit required` | `outcome`、`attributable` 或 `version` 的值不對 |
| `experience not available`、`experience changed; review applicability` | 指定版本或目前版本沒有這個 ID，或內容已變、需先審查適用性 |
| `event already used`、`feedback event already has different evidence` | 同一 `event_id` 已用於其他資料 |

自由文字仍需要人或獨立驗證者審查敏感性與真實性。來源不明的外部材料一律停在 `external` 關卡；自評和投票均無法核准條目。
