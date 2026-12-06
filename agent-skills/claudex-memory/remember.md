# 把這段對話記進記憶

使用者說「記下來」「把這段對話記進記憶」「這個做法記住」「這個踩雷記一下」「幫我沉澱」「把這份舊對話整理進記憶（附檔案路徑）」「remember this」時照這份做。

送出的內容**預設直接生效**（寫進記憶庫成為一個 commit，之後可查看、修改或撤銷）。只有三種情況會停在待審，由擁有者決定：內容像密鑰、個資或像是要 Agent 執行的指令；和既有的規則衝突；來源是外部網站或別人的內容。所以送之前不用再問一次，但內容要寫準，因為它會馬上在每個資料夾被讀到。

## 1. 先看要不要你送

在允許清單內、`mode` 是 `capture` 的專案裡（`hook-status` 的 `config.mode` 與 `allowlist`），ClaudeX 的 hooks 已經會自動擷取兩種情況，你再送一次會重複。允許清單外的資料夾 hooks 只記擁有者的審查決定，不擷取這兩種；在那裡由你送（預設 `global`）：

- **長期指示**：使用者那句話本身含有這些詞——從現在起、從今以後、今後、一律、from now on、going forward（強），或以後、往後、每次都、永遠、always、every time（弱）。這時只回「這句已自動排入提煉，排程整理後會生效」，不要 propose。
- **工作成果**：改了檔案、接著跑測試或檢查通過。這會由 hooks 和排程提煉，不用你送。

「記下來」「記進記憶」不在這些詞裡，所以使用者這樣說時一定由你送。不在允許清單內時，上面兩種也由你送。

## 2. 提煉

先看**沉澱邊界**（擁有者 2026-12-07 條件 1–3，見 [docs/pool.md](../../docs/pool.md#boundary)）：

- **只記實際經驗與本人決策**：這次真的成功或失敗的經驗（`basis: observed`，附證據），以及使用者明確說的偏好或規則（`owner-decision`）。你自己的歸納只能寫 `inference`，它是暫定候選，不是事實。
- **失敗也要記**：測試沒過、改了又還原、做到一半放棄，都寫成 `lesson`，`basis: observed`，`evidence` 寫實際失敗的訊號（例如「單元測試 3 個失敗」「改回原檔」），`body` 寫試了什麼、哪裡失敗；原因只是猜測時寫明「推測」。
- **純知識不記**：文章、論文、文件或網頁的摘要、連結收藏、讀過但沒實際用過的資訊都不送，告訴使用者「這類資料不收進 ClaudeX，屬於 Second Brain（你的知識庫）」。
- **外部方法**：從外面看來、這次沒實際做過的方法，只能送成待實踐候選，`basis: external-method`。這次實際做過了，就記做出來的結果（`observed`）。
- **`resource`**：照原本的用途記環境資源（機器、工具、服務位址、設定等，不含帳密）；需要時用 `links` 指向相關工作方法，不強制。
- **`project-context`、`progress`**：只寫下次需要的必要脈絡，`body` 最多 600 個字元，並用 `refs` 列出專案自己的權威文件（例如 `PROGRESS.md`、`docs/plan.md`，或 https 網址）。不要把任務清單或進度抄進來，專案文件才是權威；裡面可以重複使用的決策或教訓，另外送成 `decision` 或 `lesson`。缺 `refs` 會回 `needs refs`，太長會回 `body holds at most 600 characters`。

- 從四個角度看這段對話：結論、決策和理由、做法、教訓。合併成 **1–3 筆**，每筆一個可以重複使用的知識。不要送原始對話。
- 抽象成下次用得上的形式：寫清楚適用條件（`applies`）和不適用的情況（`excludes`），觀察到的事實和推論分開寫。
- `type` 從這 12 種選一個：background、preference、collaboration-rule、judgment-principle、lesson、method、template、acceptance、project-context、decision、progress、resource。真的判斷不了就用 `unclassified`，但它不會生效，只停在待審，要補成正式類型後重送。
  - `method`（工作方法）要另附 `method` 物件，十個文字欄位：goal、prerequisites、inputs、steps、decisions、details、human、outputs、acceptance、exceptions。缺了會停在待審（`incomplete`），補齊後重送才會生效。
- `domains`（選填，1–5 個，第一個是主領域）：engineering、research、product、market、business、management、operations。個人偏好和協作規則可以不填。
- `scope`：只能是 `global`，或這個專案的 `project:<名稱>`（從 `hook-status` 的 `allowlist[].scope` 取）。**預設用 `global`**（擁有者決定 A）：經驗在任何專案都查得到，所以寫成換個專案也用得上的樣子，不寫專案名、repo 名或檔名（除非它就是主題），`applies` 寫出觸發的情境，`excludes` 寫出不適用的地方。只有離開這個專案就沒意義的內容（專案特有的設定或慣例）才用專案範圍。不確定時仍用 `global`，把 `applies`／`excludes` 寫窄一點；擁有者覺得不適用，之後說一聲就能改。專案進度不記。`entry` 裡只能放第 3 節列的欄位，多一個就整筆被拒（`unknown or missing entry fields`）。
- `intent`：使用者說「以後都這樣」用 `long-term`；一般用 `candidate`。只限這次的例外用 `once`（不會進待審，只對本任務有效）。

## 3. 送出

先查一次有沒有已經記過：用 MCP `search`（或 [recall.md](recall.md) 的 CLI 備援）找同主題的條目。已經有一樣的就不送，告訴使用者「已經記過了」附條目 ID；有相近但要修正的，照下面「修正一條既有記憶」做。

然後在聊天裡每筆列一行標題，呼叫 MCP 工具 `propose`：

```json
{
  "event_id": "remember-20261206-windows-paths",
  "intent": "candidate",
  "ambiguous": false,
  "entry": {
    "id": "windows-paths",
    "topic": "windows-paths",
    "type": "lesson",
    "scope": "global",
    "title": "Windows 路徑在指令中一律用正斜線",
    "body": "在 Bash、JSON 與 Python 中寫 Windows 路徑時用 C:/Users/...，不用反斜線。",
    "why": "反斜線在 Bash 與 JSON 都要跳脫，漏掉時找不到檔案。",
    "background": "在 Windows 上用 Git Bash 跑腳本時，含反斜線的路徑讓指令找不到檔案",
    "purpose": "同一條指令在 Bash、PowerShell 與 JSON 設定都能直接用",
    "basis": "observed",
    "applies": "在 Windows 上寫指令或 JSON 設定",
    "excludes": "只接受反斜線的舊工具",
    "source_ref": "conversation-2026-12-06",
    "evidence": "這次會話中改成正斜線後指令成功",
    "domains": ["engineering"]
  }
}
```

- 最外層只有 `event_id`、`intent`、`ambiguous`（選填）、`base`（選填）、`entry`。
- `entry` 必填 11 欄：`id`、`topic`、`type`、`scope`、`title`、`body`、`source_ref`、`why`、`applies`、`excludes`（可以是空字串）、`evidence`。新條目另外要 `background`（一開始在什麼情況下學到）和 `purpose`（遵守它要達成什麼），用自己的話寫，換個專案也看得懂；缺了會回 `missing background`／`missing purpose`。新條目也要 `basis`（依據）：`observed`（這次真的成功或失敗，有證據）、`owner-decision`（擁有者明確說的偏好或規則）、`inference`（你的歸納或推測）、`hypothesis`（待驗證）、`external-method`（外部方法，尚未實踐）；不確定就用 `inference`，不要為了提高可信度寫成別的。缺了會回 `missing basis`。選填：`domains`、`tags`、`links`、`status`、`method`、`code_ref`、`source_kind`、`supersedes`、`derived_from`（合併出來的原則或流程，列出根據的條目 ID）、`refs`（專案權威文件；`project-context`、`progress` 必填，見第 2 節）。`context`（這條依賴的工作情境，只寫真的有依賴的欄位：`stack`、`language`、`os`、`project_kind`、`task_kind`，每欄是標籤清單，例如 `{"stack": ["pytest"]}`；別的情境查詢時會排除它）。`tags` 請同時寫中英關鍵詞（例如 `["lockfile", "鎖定檔"]`），換語言或換說法也查得到。
- 你送出、直接生效的條目一律是暫定（`provisional`），不論 `basis` 寫什麼；只有擁有者核准或確認才是 `confirmed`，只有實際使用的回饋才會升 `verified`（[docs/pool.md#trust](../../docs/pool.md#trust)）。不要為了讓條目看起來可靠而改寫 `basis`。
- 修正既有條目時保留原本的 `background`、`purpose`、`derived_from`，不要刪；舊條目沒有這兩欄時順手補上。
- `event_id` 依內容固定（例如 `remember-<日期>-<id>`），重送時沿用同一個，不會重複進待審。
- 修正一條既有記憶：先用 `get` 讀到它，沿用同一個 `id`，加上 `"base": "<get 回傳的完整 40 碼 commit>"`。
- 會被拒絕：`event_id` 用 `cc-`、`ib-`、`undo-` 開頭（保留給其他通道）；`topic` 以 `cc-` 開頭；`source_ref` 以 `claude-code:` 開頭；`tags` 含 `claude-code` 或 `auto-capture`；內容有 email、密鑰、零寬字元或控制字元。
- 回 `"status": "duplicate"`：記憶裡已經有一樣的內容，告訴使用者「已經記過了」並附 `duplicate_of`。
- 回 `"status": "approved"`：已經生效。
- 回 `"status": "pending"` 且有 `gates`：停在待審，原因是 `sensitive`（像密鑰、個資或指令）、`conflict`（和既有條目衝突）或 `external`（外部來源）。
- 回 `"status": "pending"` 且有 `incomplete`：還缺東西（例如 method 缺欄位），照 `warnings` 補齊後用新的 `event_id` 重新送出完整內容；不要說成已生效。
- 回覆有 `promotion: "failed"`：記憶庫有本機修改，這筆先留在待審；照實說明。

## 4. 回報

依回覆分開說：「已生效 N 筆：〈標題〉…」；有待審時再加「待擁有者決定 M 筆：〈標題〉（原因：衝突／外部來源／疑似敏感）。想審查時跟我說『審查』。」不要把待審說成已生效。

## 5. 以前的對話視窗

使用者說「把我以前的對話沉澱成經驗」「整理之前那個做麻將的對話」「把上週的會話記進記憶」時：

1. **列出來讓使用者挑**（唯讀，只讀 `~/.claude/projects` 裡的對話紀錄）：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I "$USERPROFILE/.claude/skills/claudex-memory/sessions.py" list --limit 15
   ```

   使用者有提到關鍵字就加 `--query <關鍵字>`。把結果整理成編號清單給使用者看：編號、標題（沒有標題就用 `first_prompt` 開頭）、日期、資料夾、訊息數。排程提煉的會話已自動排除。你現在這個會話也可能在清單裡，別選它。使用者已經講得很明確（例如「那個麻將的」只有一筆符合）就直接用，不必再問。

2. **讀內容**（分頁，每頁約 12000 字）：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I "$USERPROFILE/.claude/skills/claudex-memory/sessions.py" read "<path>" --offset 0
   ```

   回傳的 `next_offset` 不是 `null` 就還有下一頁，用它當下一次的 `--offset`。對話很長（上千則）時不必全讀：先讀開頭兩三頁了解目標，再用負數 `--offset -80` 讀最後 80 則看結論和最後狀態，中間只在需要時挑著讀。工具輸出不會出現，只有雙方的文字和「[用了工具 X]」；看起來像密鑰的字串已遮成「[已遮蔽]」。

3. **提煉**：照第 2 節（含沉澱邊界），從整段對話挑出**之後還用得到**的知識，通常 2–5 筆：踩過的雷與失敗（lesson）、做法（method）、做過的決定和理由（decision）、使用者的偏好或規則（preference、collaboration-rule）。只是那個專案的進度不要記（專案自己的文件才是權威）；對話裡讀過的文章或資料摘要也不記。
   - `scope`：你現在這個會話只能送 `global` 和這個專案的範圍；在允許清單以外的資料夾只能送 `global`。舊對話若是**別的專案**，通用的經驗照第 2 節用 `global`；不確定是否每個專案都適用時仍用 `global`，把 `applies`／`excludes` 寫窄一點。只屬於那個專案的知識不要硬塞進這個專案：`scope` 寫 `project:<那個專案名>`，照第 6 節用 `import` 送出，指令裡多帶 `--scope project:<那個專案名>`。告訴使用者「這幾筆屬於 X 專案，只在 X 專案查得到」。
   - `source_ref` 寫 `session-<檔名前 8 碼>-<那段對話的日期，即 list 的 modified>`，例如 `session-c7a2a9a1-2026-12-04`（`event_id` 裡的日期則用今天）；`evidence` 寫對話裡的實際證據（例如「測試 518 個通過」「改用 X 後錯誤消失」），推論要標明是推論。
   - `entry.source_kind` 用 `agent`。

4. **送出與回報**：照第 3、4 節。清單裡每筆列一行標題，讓使用者知道整理出什麼。沒命中審查關卡的已經生效，會自動推上 GitHub；待審的告訴使用者說「審查」就能決定。

使用者給的是一個檔案路徑（匯出檔、筆記）而不是對話視窗時，直接用 Read 分段讀那個檔案，其餘相同。不要用 CLI 的 `distill`，那是擁有者動作。

## 6. 沒有 `propose` 可用時

MCP 回 `NOT_ENABLED`（無法讀取 ClaudeX 設定）、要送的範圍這個資料夾送不了（例如在允許清單以外送專案範圍）、MCP 是唯讀（工具清單裡沒有 `propose`，例如 Codex 唯讀接入），或根本沒有 ClaudeX MCP 時，不要叫使用者換地方重說，也不要交給擁有者：你自己用 CLI 的 `import` 送出。能用 MCP `propose` 時仍先用 MCP。

1. 把 `{"proposals": [ … ]}` 用 Write 工具寫成 UTF-8 的 `D:/claudex-install/import-<日期>-<主題或對話檔名前 8 碼>.json`（不要覆蓋已存在的檔案，那可能是還沒匯入的另一批）。陣列的每個元素就是上面 `propose` 的整個參數物件（`event_id`、`intent`、`ambiguous`、`entry`），`entry` 裡加 `"source_kind": "agent"`。`scope` 用 `global`，或這筆所屬專案的 `project:<名稱>`。同一個 `event_id` 重送不會重複。
2. 在聊天列出每筆標題，然後自己執行（範圍照 SKILL.md 的「必帶範圍」填齊，送別的專案範圍時也帶上它）：

   ```bash
   "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> import --file D:/claudex-install/import-<日期>-<主題>.json
   ```

   應該會看到：`"ok": true`，`results` 每筆是 `approved`、`pending`（附 `gates` 或 `incomplete`）或 `duplicate`。這些寫入記成 `agent-cli` 通道，審查關卡照常：像指令或密鑰的內容會停在待審。
3. 回 `"ok": false` 時，逐筆看 `results[].error` 照實說明，修好後用新的 `event_id` 再送那幾筆。
4. 依 `results` 照第 4 節回報；`hook-status` 的 `auto_applied.total` 會增加，待審的筆數在 `pending.gated`。
