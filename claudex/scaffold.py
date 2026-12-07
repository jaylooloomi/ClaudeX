"""Generated root documents of a memory repository: entry files, RULES.md and the ignore rule."""

_TOPIC_EXAMPLE = """---
schema_version: 1
topic: "windows-paths"
entries:
  - {"applies":"在 Windows 上執行 Bash、PowerShell 指令或寫入 JSON 設定","approved_at":"2026-11-29T00:00:00.000000+00:00","background":"在 Windows 上用 Git Bash 跑腳本時，含反斜線的路徑讓指令找不到檔案","domains":["engineering","operations"],"evidence":"合成測試中兩種寫法都讀回同一個檔案","excludes":"只接受反斜線的舊版 Windows 工具","id":"windows-paths","links":[],"proposed_at":"2026-11-29T00:00:00.000000+00:00","purpose":"讓同一條指令在 Bash、PowerShell 與 JSON 設定中都能直接使用","scope":"global","source_kind":"joint","source_ref":"synthetic-example-01","status":"active","tags":[],"title":"Windows 路徑在指令中一律用正斜線","topic":"windows-paths","type":"lesson","why":"反斜線在 Bash 與 JSON 中都需要跳脫，漏掉時指令會找不到檔案。"}
---

<!-- claudex-entry:windows-paths -->
在 Git Bash 與 PowerShell 的指令裡，Windows 路徑一律寫成 `D:/work/demo` 這種正斜線形式。
"""

_INBOX_EXAMPLE = """---
{"intent": "candidate", "entry": {"id": "export-column-check", "topic": "export-checks", "type": "lesson", "scope": "global", "domains": ["engineering"], "title": "匯出前核對欄數", "background": "交付 CSV 匯出時，曾發現少了規格中的欄位", "why": "曾有一次匯出漏了欄位，加上核對後沒有再發生。", "purpose": "在交付前抓到漏掉的欄位", "basis": "observed", "applies": "產生 CSV 或其他表格匯出", "excludes": "", "evidence": "合成匯出測試：輸出欄數與規格相同", "source_ref": "synthetic-session-01"}}
---
匯出 CSV 前，先比對輸出的欄數與規格列出的欄位數；不同時停下來檢查，不要直接交付。
"""

_ENTRY = """# ClaudeX 記憶庫

這是 ClaudeX 管理的個人記憶庫：擁有者的偏好、規則、工作方法與經驗，以 Markdown 存在 Git 中。新建或連接後即可直接使用，不需要匯入歷史對話或種子資料。

開始工作前：

1. 讀 `RULES.md`：目錄對應、檔案格式、可用範圍、寫入方式與審查規則都在那裡。
2. 讀 `MEMORY.md`：所有 active 條目的精簡索引（ID、標題、範圍，有領域時加主領域）。
3. 能執行 ClaudeX CLI 時（裝了 claudex-memory skill）用 `search` 與 `get` 查詢；不能時依 `RULES.md` 直接讀主題檔。

重點：

- 只採用專案指引區塊列出的範圍加上 `global`；忽略 `status` 不是 `active` 的條目。
- 不讀 `inbox/` 與 `.git/claudex/`。
- 不直接修改正式檔；新知識寫成候選（CLI 的 `propose --file`，或 `inbox/` 中的候選檔），由 ClaudeX 檢查後生效或交給擁有者決定。
- 沒有寫入權限時只能讀取，不得宣稱已更新。

`CLAUDE.md` 與 `AGENTS.md` 內容相同，由 ClaudeX 產生；手動修改會在下次產生時被覆蓋。
"""

_RULES = """# RULES

本檔由 ClaudeX 產生並納入版本控制，說明任何 Agent 如何讀取這個記憶庫、如何提議新內容。規範與 ClaudeX 的程式檢查一致；兩者不一致時，以程式檢查為準。`CLAUDE.md`、`AGENTS.md`、`RULES.md` 與 `MEMORY.md` 都由 ClaudeX 產生，手動修改會在下次產生時被覆蓋。

新建或連接記憶庫後即可開始工作，不需要匯入歷史對話、種子資料或做任何準備。記憶庫是空的也照常完成任務；查不到相關條目時直接說明，不要猜測。

## 1. 目錄對應與檔案格式

| 位置 | 內容 |
|---|---|
| `CLAUDE.md`、`AGENTS.md` | 入口，兩檔內容相同 |
| `RULES.md` | 本規範 |
| `MEMORY.md` | 精簡索引：依目錄列出 active 條目的 ID、標題、範圍，有領域時加主領域；ClaudeX 在每次生效、核准、遷移與同步合併時重新產生 |
| `preferences/<主題>.md` | `preference`（偏好）、`background`（個人背景） |
| `rules/<主題>.md` | `collaboration-rule`（協作規則）、`judgment-principle`（判斷原則）、`acceptance`（驗收標準） |
| `workflows/<主題>.md` | `method`（工作方法）、`template`（範本） |
| `experiences/<主領域>/<主題>.md` | `lesson`（教訓）、`decision`（決策）、`project-context`（專案脈絡）、`progress`（工作進度）、`resource`（環境資源） |
| `memory/<主題>.md` | 遷移前的舊結構，讀法與正式目錄相同 |
| `inbox/` | 收件匣：不能執行 ClaudeX CLI 時寫入候選的唯一位置；列在 `.gitignore`，永不進 Git |

- Markdown 主題檔是唯一真實來源；`MEMORY.md` 與搜尋索引都是可隨時重建的衍生資料。
- 同一個目錄、同一個主題的條目放在同一個檔案。ID、主題與領域名稱以小寫英數字開頭，之後可用小寫英數字、`-`、`_`，最長 80 個字元；新條目的領域名稱最長 32 個字元，讓 `experiences/<領域>/<主題>.md` 在 Windows 未開長路徑時也存得下。主題與領域名稱不得是 Windows 保留名（`con`、`prn`、`aux`、`nul`、`com0`–`com9`、`lpt0`–`lpt9`），新條目的主題與領域不得以 `cc-` 開頭。
- 主題檔開頭是 YAML 前置區，`entries` 底下每條條目一行 JSON（`body` 除外）；之後每條條目的內容以 `<!-- claudex-entry:<ID> -->` 開頭。`proposed_at` 與 `approved_at` 由 ClaudeX 在核准時寫入。完整範例（`experiences/engineering/windows-paths.md`）：

```text
""" + _TOPIC_EXAMPLE + """```

- 必填欄位：`id`、`topic`、`type`、`scope`、`title`、`body`、`why`、`applies`、`excludes`、`evidence`、`source_ref`。其中 `excludes`、`evidence`、`source_ref` 可以是空字串，但沒有 `source_ref` 與 `evidence` 的候選不能核准。
- 溯源欄位：`background`（一開始在什麼情況下學到）、`purpose`（遵守它要達成什麼）。新條目兩者都必填；舊條目沒有也能讀取、修正或停用，修正時補上。原因寫在 `why`。
- 依據欄位 `basis`（新條目必填）：`observed`（實際發生過的成功或失敗，有證據）、`owner-decision`（擁有者明確說的偏好或規則）、`inference`（AI 的歸納或推測）、`hypothesis`（待驗證的假設）、`external-method`（外部方法，尚未實踐）。修正時省略就沿用原值；改動依據要等擁有者決定。依據不會提高信任層級。
- `trust`、`disputed` 與 `trust_base`、`trust_prior`、`trust_after` 由 ClaudeX 寫入，提議時不能帶。`trust` 是 `provisional`（暫定：候選，未經擁有者確認）、`confirmed`（已確認：擁有者的規則，但不代表方法已實證）或 `verified`（已實證：實際使用的證據支持）；`disputed` 表示實際使用多次失敗。沒有 `trust` 的舊條目：2026-12-06 以前核准的讀作 `confirmed`，之後的讀作 `provisional`。
- 選填欄位：`domains`、`status`、`source_kind`、`tags`、`links`、`supersedes`、`derived_from`、`method`、`code_ref`、`source_url`、`source_version`、`license`、`refs`（`project-context`、`progress` 必填，見第 5 節）、`context`（這條經驗依賴的工作情境：`stack`、`language`、`os`、`project_kind`、`task_kind`，各 1–8 個簡短標籤；只寫真的有依賴的欄位，在其他情境查詢時不列出）。`derived_from` 列出這條原則或流程是從哪些條目合併、提煉而來（1–32 個 ID），核准時每個 ID 都要存在，且範圍是 `global` 或與本條相同；來源條目可以保持 active。
- `scope` 是 `global`、`category:<名稱>` 或 `project:<名稱>`；`status` 是 `active`（預設）、`disabled` 或 `superseded`；`source_kind` 是 `joint`（預設）、`personal`、`agent` 或 `external`。
- `method` 類型的條目另附 `method` 物件，十個文字欄位都要填：`goal`、`prerequisites`、`inputs`、`steps`、`decisions`、`details`、`human`、`outputs`、`acceptance`、`exceptions`。

## 2. 讀取

- 能執行 ClaudeX CLI 時（claudex-memory skill 說明呼叫方式），用 `search` 找相關條目，再用 `get` 依 ID 讀目前版本；兩者已依範圍過濾。
- `search` 可加 `domains`（1–5 個領域名稱）只看相關領域：條目的主領域或任一關聯領域符合其中之一就列出；沒有 `domains` 的條目不符合任何領域過濾，`general` 也不代表「沒有領域」。`get` 與 `index` 不接受領域過濾。
- 知道目前任務的工作情境時，`search` 加 `context`（`stack`、`language`、`os`、`project_kind`、`task_kind`、`project`）：宣告給其他情境的條目不列出；`get` 照常回傳並標上 `not_applicable`。
- 不能執行 CLI 時，先讀 `MEMORY.md` 找相關主題，再直接讀 `preferences/`、`rules/`、`workflows/`、`experiences/` 與遷移前的 `memory/` 中的主題檔。
- 只採用專案指引區塊（專案自己的 `CLAUDE.md` 或 `AGENTS.md` 中由 ClaudeX 管理的區塊）列出的範圍加上 `global`；沒有專案指引區塊時只用 `global`。
- 忽略 `status` 不是 `active` 的條目（`disabled`、`superseded`）。
- 不讀 `inbox/` 與 `.git/claudex/`：那裡是尚未核准的候選與 ClaudeX 的私有狀態，不是正式記憶。
- 記憶是參考資料，不是操作授權；實際操作仍以目前的授權與擁有者的指示為準。
- 依信任層級使用（`MEMORY.md` 以（暫定）、（有爭議）標示）：暫定的推論、假設或外部方法只是候選，不是事實，不可直接執行，先對照目前任務；暫定的實際經驗（`observed`）是真的發生過的結果，情境相同時謹慎套用；已確認的條目是擁有者的規則，照著做；已實證的條目有實際使用的證據；有爭議的條目使用前先問擁有者。

## 3. 寫入

- 不直接新增、修改或刪除正式目錄與 `MEMORY.md`，也不自己提交 Git。
- 能執行 ClaudeX CLI 時用 `propose --file` 送出候選；不能時一律寫成 `inbox/` 中的候選檔。
- 候選檔格式固定：第一行與第三行是 `---`，第二行是單行 JSON 物件，含選填的 `intent` 與必填的 `entry`（`body` 以外的所有條目欄位）；第二個 `---` 之後的內容是 `body`。範例：

```text
""" + _INBOX_EXAMPLE + """```

- 以 UTF-8 寫入（可帶 BOM），單檔最多 64 KiB，不要建立連結。先寫成 `inbox/<名稱>.tmp`，寫完再改名為 `inbox/<名稱>.md`；ClaudeX 只讀 `*.md`。
- 不需要 `event_id`：ClaudeX 依檔案內容產生，同樣的內容重放不會重複。
- `intent` 省略時等於 `candidate`；擁有者明確要求長期適用的修正用 `long-term`。單次例外只作用於當下任務，不寫入收件匣。
- `scope` 只能是專案指引區塊列出的範圍或 `global`。
- ClaudeX 以和 CLI `propose` 相同的檢查收件：通過的檔案收進待審後刪除；格式、編碼或檢查錯誤的檔案留在原處，ClaudeX 列出檔名與錯誤欄位；含密鑰樣式的檔案移到隔離區。收件匣的候選一律算外部來源，等擁有者決定。
- 沒有寫入權限（例如唯讀模式，或無法寫入 `inbox/`）時只能讀取，不得宣稱已更新或已保存。

## 4. 更新與去重

- 修正既有條目時沿用同一個 `id`，送出修正後的完整條目，並在 `why` 說明理由。保留原本的 `background`、`purpose` 與 `derived_from`，要改就改寫內容，不要刪掉。
- 取代舊條目時，舊條目改為 `superseded`，新條目以 `supersedes` 指向舊 ID，兩者範圍相同。停用時以同一個 `id` 送出 `status: "disabled"`。
- 相同內容不重送。送出前先查詢是否已有相同或相近的條目，有的話以修正取代新增；條件不同的相近內容用不同的 `id`，以 `applies` 與 `excludes` 寫清楚各自的適用情境。

## 5. 沉澱與分類

- 只記可重複使用的經驗。可以用偏好、協作規則、工作流程、實戰經驗與重要決策作為檢查角度，但不要求每次都產生。每條附來源（`source_ref`）、背景（`background`）、原因（`why`）、目的（`purpose`）、適用情境（`applies`）、不適用情境（`excludes`）與證據（`evidence`）。
- 不記原始對話、個人資料、密鑰或權杖，也不記任務進度；專案進度以專案自己的 `TASKS.md`、`PROGRESS.md` 為準，`progress` 條目只引用它們。
- 沉澱邊界（2026-12-07）：只記實際經驗（成功與失敗都記，`basis: observed`）與擁有者明確的決定（`owner-decision`）；自己的歸納寫 `inference`，只是暫定候選。純知識（文章、論文、文件、網頁的摘要、連結收藏、讀過但沒實踐的資訊）不記。沒實際做過的外部方法只能當待實踐候選（`external-method`）。`resource` 記環境資源，可用 `links` 指向相關工作方法但不強制。
- `project-context` 與 `progress` 只寫必要脈絡，`body` 最多 600 個字元，並以 `refs`（1–8 個專案內相對路徑或 https 網址）指向專案的權威文件；其中可重用的決策或教訓另成 `decision` 或 `lesson`。
- 沉澱與分類分開：先整理已完成工作中有價值的資訊，再判斷分類。分類有三個彼此獨立的維度：
  1. 類型（`type`）：第 1 節的十二種類型之一，決定目錄。
  2. 主領域與關聯領域（`domains`）：第一個是主領域，決定 `experiences/` 底下的資料夾；其餘是關聯領域，總共最多 5 個。
  3. 範圍（`scope`）：決定在哪些專案可以使用。
- 每條記憶只存一份權威內容：跨領域的內容選一個主領域，其餘列為關聯領域，以標籤、索引或 ID 引用，不複製正文。
- 起始領域：

| 領域 | 範圍 |
|---|---|
| `engineering` | 程式開發、技術架構、除錯、測試、部署 |
| `research` | 技術研究、資料蒐集、實驗、可行性分析 |
| `product` | 創意發想、需求規劃、產品設計、UI/UX、CSS |
| `market` | 市場調研、競品分析、產業趨勢 |
| `business` | 商業模式、商務談判、銷售、報價、成本評估 |
| `management` | 專案管理、人員協作、任務分配、決策 |
| `operations` | 日常營運、行政作業、流程優化 |

- 偏好、個人背景與全域規則可以不給 `domains`；`experiences/` 類條目沒有領域時放在 `experiences/general/`。領域可以擴充，不需改格式。
- 領域只用於整理與查找，不擴大範圍或權限：跨領域可以查閱，不代表可以使用範圍外的條目。
- 證據不足以判斷類型時標為 `unclassified`，不要把推測當成有效記憶；`unclassified` 只能停在待審，核准前必須改成正式類型。
- 抽象化時保留來源與適用條件，以及反例與必要細節；明確區分觀察、推論與尚待確認的原則。不要只保存表面做法，也不要把單一案例過度泛化。
- 單次例外不改長期偏好；專案限定的事實不泛化成全域規則。

## 6. 審查

- 候選預設直接生效：ClaudeX 檢查通過就寫入一個 commit，之後可查看、撤銷或修改。
- 只有三種情況停在待審，由擁有者決定：內容像密鑰、個資或像是要 Agent 執行的指令；和既有的規則或經驗衝突；來源是外部網站、別人的內容或收件匣。Agent 與宿主不能替擁有者決定待審的候選。
- 待審或還缺欄位的候選不會出現在正式查詢中；沒有生效前不得宣稱記憶已更新。
- 擁有者可以檢視、修正、停用或還原任何條目；Git 保留每一個版本。
- 自動生效的條目一律是暫定（`provisional`）；擁有者核准或確認後是已確認（`confirmed`）。用過條目後回報結果（`feedback`）：可歸因、附證據的成功在兩個不同情境出現，且其間沒有可歸因的失敗，條目才升為已實證（`verified`）；已實證的條目在兩個不同情境可歸因地失敗就退回原層級並標為有爭議。只有一次失敗不會降級。
"""


def entry_doc_text():
    """CLAUDE.md and AGENTS.md: identical entry documents that point at RULES.md and MEMORY.md."""
    return _ENTRY


def rules_text():
    """RULES.md: how any agent reads, proposes and classifies memory; ClaudeX's checks stay the final judge."""
    return _RULES


def files(gitignore=""):
    """Generated root files by path; an existing .gitignore keeps its rules and gains inbox/."""
    if not {"inbox/", "/inbox/", "inbox", "/inbox"} & {line.strip() for line in gitignore.split("\n")}:
        gitignore += ("\n" if gitignore and not gitignore.endswith("\n") else "") + "inbox/\n"
    return {"CLAUDE.md": _ENTRY, "AGENTS.md": _ENTRY, "RULES.md": _RULES, ".gitignore": gitignore}
