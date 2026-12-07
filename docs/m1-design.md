# M1 設計：儲存基礎與 Claude Code 自動沉澱

2026-11-29（台北）與擁有者逐段確認，同日經一致性、可行性、隱私與安全三個方向的交叉審查後修訂。依據：[07｜最終目標與首版完成定義](../07-final-goal.md)、[ADDITION-DIFF](../ADDITION-DIFF.md)、[ADDITION-TWO](../ADDITION-TWO.md)、[記憶分類規範草稿](../agent-skills/_drafts/memory-classification/SKILL.md)、[缺口清單](gaps-2026-11-29.md)。M1 完成的判定以 07 的 S1.0–S1.6 與第 4 節底線為準；本文件說明怎麼做到。

> **2026-12-08 註記（[擁有者決定 F](owner-decisions-2026-12-08.md)）**：Agents Neuron Hands 的 MCP 伺服器已移除，完整程式保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`。Agent 改照 neuron-hands-memory skill 執行 CLI（`propose --file` 是唯一的寫入指令，範圍限 `global` 與允許清單），常用指令由 adapter [預先允許](restore.md#agent-permissions)，`UserPromptSubmit` 掛鉤[自動帶入相關記憶](install.md#auto-recall)。下文提到 MCP 的段落是當時的設計紀錄；目前做法以各段的 2026-12-08 註記與 [usage.md](usage.md)、[restore.md](restore.md) 為準。

## 0. 擁有者決定

| 項目 | 決定 |
|---|---|
| 沉澱積極度 | 只在有價值時提煉：先用便宜的規則門檻過濾，通過才做語意提煉 |
| 新條目核准 | 2026-12-06 起改為預設直接生效，只有三種情況待擁有者決定（[擁有者決定 E](owner-decisions-2026-12-06.md)，[審查關卡](pool.md#review-gates)）。原決定是「首版每條人工核准；自動提升只限 `authorize` 加獨立驗證收據」 |
| 安裝範圍 | 先只對測試專案生效，驗收後再擴大到所有專案。2026-12-06 起（[擁有者決定 D](owner-decisions-2026-12-06.md)）任何資料夾都能查詢與送出 `global`（當時靠登記給整個帳號的 MCP；2026-12-08 [決定 F](owner-decisions-2026-12-08.md) 起改靠使用者層級的 skill、掛鉤與預先允許的 CLI 指令）；自動擷取仍只在允許清單 |
| ADDITION-DIFF | 01–04 全部併入 M1；新目錄結構在 M1 一起完成 |
| 不能執行 CLI 的寫入 | 收件匣：Agent 把候選寫成 Markdown 放進 `inbox/`，Agents Neuron Hands 以相同檢查收進待審 |
| experiences 粒度 | 領域資料夾加主題檔：`experiences/<領域>/<主題>.md` |
| 專業領域 | ADDITION-TWO 的七大領域；每條選一個主領域，可加關聯領域，只存一份 |
| 自動沉澱做法 | 背景提煉：hooks 只記指標，背景程序負責門檻與語意提煉 |
| 提煉模型 | Opus 5.5（`claude-opus-5-5`），低推理強度 |
| 提煉身分 | Agents Neuron Hands 專用的 Claude Code 設定資料夾，擁有者登入一次 |
| 依據與信任層級 | 2026-12-07 起（[擁有者決定 2026-12-07](owner-decisions-2026-12-07.md) 條件 1–3）：新條目必填 `basis`；自動生效一律暫定（`provisional`），擁有者核准或確認為已確認（`confirmed`，不等於已實證），實際使用的回饋（擁有者自己送的，兩個不同情境、可歸因、附證據）或驗證者收據才升已實證（`verified`）；Agent 自報的回饋只能標有爭議。純知識摘要不收；外部方法只當待實踐候選。見 [pool.md](pool.md#trust) |

## 1. 範圍與里程碑

M1 分三段，依序施工：

- **M1a 儲存基礎**：ADDITION-DIFF 的目錄結構、入口與規範檔、收件匣、遷移、寫入通道，以及 M1 前必修的程式缺陷。
- **M1b Claude Code 自動沉澱**：執行環境、hooks、背景程序、提煉與送件。
- **M1c 驗收**：探測模式、Code 分頁實機驗收、價值測試。

測試全部使用合成資料：合成專案 `D:/claudex-m1/demo`（獨立 Git），合成記憶庫 `D:/claudex-m1/pool`。擁有者的 `D:/git/ClaudeX-Memory-v1` 不在 M1 範圍內，日後遷移另行徵求同意。

價值測試（5.4）不是 M1 的完成門檻（07 未要求），但未達事先約定的門檻時，先修正設計再進入 M2。

## 2. M1a 儲存基礎

### 2.1 記憶庫結構

| 位置 | 內容 |
|---|---|
| `CLAUDE.md`、`AGENTS.md` | 入口：這個庫怎麼用，指向 `RULES.md` 與 `MEMORY.md`。兩檔內容相同 |
| `RULES.md` | 規範：資料格式、目錄對應、搜尋、分類、新增修改刪除、去重、更新、沉澱、收件匣、審查 |
| `MEMORY.md` | 精簡索引，由 Agents Neuron Hands 在每次核准、遷移與同步合併時重新產生（衍生資料） |
| `preferences/<主題>.md` | 偏好（preference）、個人背景（background） |
| `rules/<主題>.md` | 協作規則（collaboration-rule）、判斷原則（judgment-principle）、驗收標準（acceptance） |
| `workflows/<主題>.md` | 工作方法（method）、範本（template） |
| `experiences/<領域>/<主題>.md` | 教訓（lesson）、決策（decision）、專案脈絡（project-context）、工作進度（progress）、環境資源（resource） |
| `inbox/` | 收件匣，列在 `.gitignore`，永不進 Git |

- Markdown 是唯一真實來源。SQLite 搜尋索引與 `MEMORY.md` 都是衍生資料，可隨時重建。
- background 依 01 解讀為「個人背景」。分類草案的四個呈現群組不決定資料夾，本表為類型到資料夾的唯一對應；專案限定內容以 scope 區分，專案資料夾列為後續（核對報告 7f）。
- 主題檔沿用現有格式：YAML 前置區每條一行 JSON，內容以 `<!-- claudex-entry:<id> -->` 分隔。
- Git 不記錄空資料夾：`init` 只在磁碟上建立目錄，第一筆條目寫入後才出現在版本中。不使用佔位檔。
- `unclassified` 類型沒有目錄：它只能停在待審，核准前必須以 rebase 改成正式類型。

### 2.2 領域

- 條目新增選填欄位 `domains`：1–5 個 slug。第一個是主領域，決定 experiences 類條目所在的資料夾；其餘為跨領域標註，供搜尋過濾。條目只存一份。
- 起始領域依 ADDITION-TWO 第 3 節：engineering（程式開發、技術架構、除錯、測試、部署）、research（技術研究、資料蒐集、實驗、可行性）、product（創意發想、需求規劃、產品設計、UI/UX、CSS）、market（市場調研、競品分析、產業趨勢）、business（商業模式、談判、銷售、報價、成本評估）、management（專案管理、協作、任務分配、決策）、operations（日常營運、行政、流程優化）。領域可擴充，不需改儲存格式。
- 偏好、個人背景與全域規則可以不給 `domains`（ADDITION-TWO 第 6 節）。experiences 類條目沒有領域時暫放 `general` 資料夾，審查時建議指定領域。
- workflows 同樣以 `domains` 欄位分類（ADDITION-TWO 第 3 節），資料夾維持 `workflows/<主題>.md`；最終檔名另行討論。
- 領域只用於整理與查找，不擴大範圍（scope）或權限。
- 領域由提煉的模型自動判斷，擁有者不需手動分類；審查時可以修改。
- 主題與領域名稱不得是 Windows 保留名，也不得以 `cc-` 開頭。
- `domains` 同時加入 `pool.OPTIONAL`、MCP 的條目結構（`mcp.ENTRY_SCHEMA`），以及 `search` 工具與 `search.py` 的過濾參數，三處一致。

### 2.3 入口、規範與專案指引

- `neuron-hands init` 建立 `CLAUDE.md`、`AGENTS.md`、`RULES.md`、`MEMORY.md`、`.gitignore`（含 `inbox/`）與 `.claudex-memory` 標記。
- 專案指引區塊：宿主只會讀自己專案或使用者資料夾裡的 `CLAUDE.md`／`AGENTS.md`，讀不到記憶庫裡的入口檔。因此 adapter 在宿主實際讀取的指示檔寫入 Agents Neuron Hands 管理的區塊（沿用現有指引區塊的插入方式，其他內容位元組不變）：M1 為 `D:/claudex-m1/demo/CLAUDE.md`，M2 的 Codex 為該專案的 `AGENTS.md`。區塊內容：記憶庫的絕對路徑、先讀 `<記憶庫>/RULES.md`、本專案的範圍名稱。
- `RULES.md` 內容大綱：
  1. 目錄對應與檔案格式，附一筆完整範例。
  2. 讀取：能執行 Agents Neuron Hands CLI 時用 `search`／`get`（neuron-hands-memory skill；2026-12-08 以前是 MCP）；不能時直接讀正式目錄，只採用專案指引區塊列出的範圍加上 global（沒有指引區塊時只用 global），忽略 `status` 不是 active 的條目；不讀 `inbox/` 與 `.git/claudex/`。
  3. 寫入：一律寫成收件匣候選（格式見 2.5），先寫 `*.tmp` 再改名為 `*.md`，不直接修改正式檔。沒有寫入權限時只能讀取，不得宣稱已更新。
  4. 更新與去重：沿用穩定 ID 表示修正；以 `supersedes` 取代舊條目；相同內容不重送。
  5. 沉澱與分類：只記可重複使用的經驗，附來源、理由、適用與不適用情境、證據；不記原始對話、個資、密鑰或任務進度（專案進度以專案自己的 TASKS.md、PROGRESS.md 為準）。分類依 `agent-skills/_drafts/memory-classification/SKILL.md`：類型、主領域與關聯領域、範圍三個維度分開；證據不足時標為 unclassified；抽象化時保留來源與適用條件，區分觀察、推論與待確認的原則。
  6. 審查：候選預設直接生效，只有命中審查關卡（像密鑰、個資或指令；和既有衝突；外部來源）的待擁有者決定；待審時不得宣稱已更新。（2026-12-06 依擁有者決定 E 修訂；原文為「正式記憶只經擁有者核准」。）
- `RULES.md` 由 Agents Neuron Hands 產生並納入版控；規範與程式檢查一致，程式是最終裁判。

### 2.4 MEMORY.md

- 依目錄分節，只列 `status` 為 active 的條目，每條列 ID、標題、範圍，以及主領域（`experiences/` 條目或有 `domains` 的條目；偏好與規則可以沒有領域）。
- 由共用的遞迴樹建構函式（2.9 `layout.py`）在核准、遷移與同步合併時，和該次變更放在同一個 commit 產生。人工修改會在下次重產時被覆蓋，`RULES.md` 會說明這點。
- 冪等判斷一律比較產生的內容與 HEAD 中的 blob，不比較工作目錄的檔案（這台機器的 Git 預設 `core.autocrlf=true`，工作目錄是 CRLF）。

### 2.5 收件匣

格式（固定）：

```text
---
{"intent": "candidate", "entry": {"id": "windows-paths", "topic": "windows-paths", "type": "lesson", "scope": "global", "domains": ["engineering"], "title": "…", "why": "…", "applies": "…", "excludes": "", "evidence": "…", "source_ref": "…"}}
---
條目內容（即 body）
```

- 兩條 `---` 之間是單行 JSON 物件：選填的 `intent`，以及 `entry`（`body` 以外的所有條目欄位）。之後的內容是 `body`。
- 檔案為 UTF-8，可帶 BOM（以 `utf-8-sig` 解碼）；UTF-16 BOM 或無效的 UTF-8 列為編碼錯誤。只讀 `*.md`；Agent 先寫 `*.tmp` 再改名。
- 檔案中的 `event_id` 一律忽略，改用 `ib-` 加檔案內容 sha256 的前 40 碼，同內容重放不會重複。
- 唯一的收件程序：actor 為 host、通道為 `inbox`、可用範圍為記憶庫私有設定 `.git/claudex/config.json` 的 `inbox_scopes`（`init` 預設為 global；adapter 寫入專案指引區塊時加入該專案範圍）。`pending`、`review` 與背景程序都呼叫同一個程序，同一個檔案不論誰先執行，結果都一樣。
- 檢查：與 MCP 相同的 `mcp.validate_args`、`pool.validate`，再加上 2.11 的通道與保留規則。
- 上限：單檔 64 KiB；每次最多收 20 個檔；收件匣來的待審候選達 20 筆時暫停收件；只收一般檔案，略過連結與重解析點；`inbox/` 本身是連結時拒絕收件。
- 結果：
  - 成功：刪除該檔。
  - 格式、編碼、檢查錯誤，或範圍不在 `inbox_scopes`：檔案留在原處，`pending`、`review`、`hook-status` 列出檔名與錯誤欄位。
  - 含密鑰樣式：移到記憶庫私有目錄的隔離區（7 天後清除），只回報檔名與原因類別。
- 收件匣候選一律算外部來源，停在待審由擁有者決定，不會直接生效（決定 E 的 external 關卡）。

### 2.6 遷移與相容

- `layout-migrate`：先預覽（每條條目的舊路徑、新路徑與摘要），以預覽摘要核准後，用遞迴樹建構函式產生一個 commit：條目移到新目錄、補入口與規範檔、`.gitignore` 加 `inbox/`、重產 `MEMORY.md`。commit 訊息附每條條目的舊路徑到新路徑對照表。重跑沒有變更（與 HEAD 的 blob 比較）。
- 過渡期規則：
  - 來源是條目實際所在的檔案，同時搜尋新目錄與舊的 `memory/`；同一個 ID 出現在多個檔案時拒絕處理。
  - 目的地一律是新結構的路徑；核准的 commit 從來源移除條目並寫入目的地。
  - 類型與目錄一致的檢查套用在目的地；來源在過渡期接受舊對應（規則類在 `rules/`，其餘在 `memory/`）。
  - `unclassified` 沒有目的地：送件時的位置提示為空，核准前必須改成正式類型。

### 2.7 同步

- `MEMORY.md` 等產生檔不列入「主題檔不重疊」檢查、合併路徑規則與條目語意解析。
- 合併改用 Git plumbing，不用 `git merge`：
  1. 執行 `git merge-tree --write-tree <目前> <遠端>`（這台的 Git 2.52 支援）。
  2. 只有 `MEMORY.md` 是唯一衝突路徑時才接受結果代碼 1；其他衝突一律回報、不合併。
  3. 以合併後樹中的主題檔重產 `MEMORY.md`，取代樹中的版本。
  4. 用 `commit-tree -p <目前> -p <遠端>` 建立一個合併 commit，再 `merge --ff-only`。
- 失敗時工作目錄與 HEAD 都不變，不會留下合併到一半的狀態。
- S1.0 的同步驗收使用同一台機器上的兩個副本（各自有工作目錄與 `.git/claudex`，共用本機 bare 遠端），證據標示為「模擬兩台裝置」；真正兩台裝置的同步在 S3 驗收。

### 2.8 權限限制

- 透過 Agents Neuron Hands 的正式查詢（`search`／`get`）照舊依範圍隔離，範圍外命中為 0。
- 直接讀檔的 Agent 看得到整個記憶庫，範圍只能靠 `RULES.md` 約束。一個人只用一個記憶庫，工作與生活用範圍區分（[擁有者決定 C](owner-decisions-2026-12-06.md#c-單一記憶庫)）；只有真的需要硬性隔離時才另開一個庫，這不是預設。

### 2.9 程式改動

| 檔案 | 改動 |
|---|---|
| `neuron_hands/layout.py`（新增） | 類型到目錄的對應；遞迴樹建構函式（支援根目錄檔案與兩層目錄，供核准、遷移、同步共用）；`MEMORY.md`、`RULES.md`、入口檔的產生；遷移邏輯 |
| `neuron_hands/pool.py` | 使用 `layout.py` 的對應與樹建構；`domains` 驗證；過渡期來源與目的地規則；寫入通道與保留前綴（2.11）；收件匣收件程序；批次審查所需的審查摘要與自動 rebase（4.5）；Agents Neuron Hands 自身 commit 紀錄（4.5） |
| `neuron_hands/repository.py` | 允許清單加入新目錄與 `CLAUDE.md`、`AGENTS.md`、`RULES.md`；`init` 建立完整結構與 `config.json`；以 `merge-tree` 重寫同步合併；`layout-migrate`；產品目錄判斷同時涵蓋程式快照與原始 checkout（4.1） |
| `neuron_hands/search.py` | 索引路徑改為新目錄並暫時相容 `memory/`；`domains` 索引與過濾 |
| `claudex/mcp.py` | 條目結構與 `search` 加入 `domains`；通道 `mcp`；逐次判斷專案（3.10）；依範圍與模式決定的說明文字 |
| `neuron_hands/cli.py` | 新指令：`layout-migrate`、`review`、`hook-status`、`runtime-plan`、`runtime-apply`、`distiller-login`、`distiller-check`；誤操作防護（4.5） |
| `claudex/restore.py` | `claude-code` 宿主的 hooks、MCP 指令型項目、專案指引區塊；`hosts` 偵測 Desktop 的 MSIX 安裝與內建執行檔 |
| `neuron_hands/runtime.py`（新增） | 執行環境的計畫與套用（4.1） |
| `neuron_hands/hook.py`（新增） | hooks 進入點、工作排程、帳本、新鮮度、背景程序 |
| `neuron_hands/distill.py`（新增） | 門檻、節錄、遮蔽、提煉呼叫、輸出驗證 |

### 2.10 M1 前必修缺陷

依[缺口清單](gaps-2026-11-29.md)，與 M1a 同批修正並補測試：

| 編號 | 修正 |
|---|---|
| CORE-1 | 前置區只以 `\n` 分行；寫入時跳脫 U+2028、U+2029、U+0085；核准前確認主題檔能被解析回原值 |
| CORE-2 | 核准以條目實際所在路徑為準（2.6 過渡期規則），並檢查目的地的檔名與主題、目錄與類型一致 |
| CORE-3 | rebase（含批次審查的自動 rebase）一律帶入目前的回饋紀錄 |
| CORE-4 | 主題與領域拒絕 Windows 保留名（CON、PRN、AUX、NUL、COM0–9、LPT0–9） |
| CORE-5 | 相同內容不論 base 都歸為重複；與 HEAD 相同則回傳 duplicate；無變更的核准不建 commit |
| CORE-6 | 寫入鎖改為有上限的等待與重試（預設 10 秒、最長 30 秒） |
| CORE-9 | 送件的 ID 只存在於呼叫者範圍外時，候選存為待審並帶私有衝突標記，不顯示那筆條目；核准前必須 rebase 成新 ID。2026-12-06 起回應帶 `gates: ["conflict"]`，只透露「這個 ID 已被用掉」（決定 E） |
| CORE-10 | 自動生效失敗時（例如工作樹有本機修改）回傳已儲存的待審狀態並附「提升失敗」與 `apply_error`，不拋出錯誤；`settle` 之後會再試 |
| CORE-12 | 保留 `undo-` 事件 ID 前綴給擁有者（2.11） |
| CJK-1 | 查詢詞數上限改為依字元類別計算，超過時截斷並說明 |
| SRCH-1 | `since`／`until` 溢位回傳錯誤，不讓 MCP 伺服器退出 |
| SEC-1 | 啟動指令一律加 `-I`；從中立目錄驗證 `import neuron_hands` |
| RESTORE-1 | adapter 改用與 CLI 相同的範圍規則 |
| TEST-1 | 測試啟動子程序時指定工作目錄 |

### 2.11 寫入通道與保留規則

- 每個送件入口在程序內設定 `context['channel']`：`owner-cli`、`mcp`、`inbox`、`claude-code-hook`。送件參數不能設定它。
- 通道存在私有的候選紀錄中，不寫入條目，也不參與指紋計算。審查畫面顯示通道。
- 保留的事件 ID 前綴：
  - `cc-`：只有 `claude-code-hook` 可用。
  - `undo-`：只有擁有者的回饋復原可用。
  - `ib-`：只有收件匣程序產生。
- `mcp` 與 `inbox` 通道拒絕以 `claude-code:` 開頭的 `source_ref`，以及標籤 `claude-code`、`auto-capture`。
- 所有通道的候選欄位拒絕 DEL 與 C1 控制字元、所有 Unicode 格式字元（Cf，含軟連字號、零寬字元、雙向控制、BOM 與 U+E0000–U+E007F 標籤字元）、U+034F 與韓文填充字元；審查畫面以跳脫形式顯示任何不可見字元。範圍見 [pool.md](pool.md)。
- `inbox` 通道的候選不呼叫自動提升。
- 待審累積暫停（3.6）只計算 `claude-code-hook` 通道。

## 3. M1b Claude Code 自動沉澱

### 3.1 原則

- hooks 只記錄指標：不呼叫模型、永遠以 0 結束、不回傳 `decision`、`continue` 或結束碼 2。Stop、PreCompact、SessionEnd 不輸出任何內容；UserPromptSubmit 只輸出一個 JSON 物件；SessionStart 只輸出短文字。
- 語意工作只有一個通道：單一背景程序。它先跑規則門檻，通過才呼叫一次隔離的 `claude -p` 提煉。排程模式（擁有者 2026-11-30 決定）不呼叫模型，改為停放工作，由 Claude app 的排程任務提煉（3.7）。
- 只有經確認觸發的 hook 事件會建立擷取工作，不另外掃描整段對話（依 04「只接能確認觸發的事件」）。
- ID、範圍、來源、證據與去重由 Python 決定，以 `claude-code-hook` 通道在程序內送件（只能送候選）。
- 使用者層級安裝，但只在允許清單內動作；允許清單外的資料夾立即結束（約 0.13–0.2 秒），不記任何紀錄。

### 3.2 設定與狀態

- Agents Neuron Hands 根目錄（以下記為 `<root>`）：有設定 `NEURON_HANDS_HOME` 時用它（各作業系統皆同）；否則 Windows 為 `%USERPROFILE%/.neuron-hands`，其他系統為 `XDG_STATE_HOME/neuron-hands` 或 `~/.local/state/neuron-hands`。執行環境、程式快照、`hooks.json`、hooks 狀態與紀錄、提煉程序資料夾、還原狀態都在其下。
  - 不放在 `%LOCALAPPDATA%`：Claude Desktop 在 Windows 是 MSIX 套件，它啟動的程序（Code 分頁的 Claude Code、hooks、Bash 工具）寫入 `%LOCALAPPDATA%` 會被導向 `%LOCALAPPDATA%/Packages/Claude_pzs8sxrjxfjjc/LocalCache/Local/`，擁有者的終端機與 Desktop 以外啟動的 claude 則看到真正的資料夾。根目錄放在那裡會分成兩份：`settings.json` 的 hook 指令在 Desktop 以外找不到執行環境，終端機的 `hook-status` 也讀不到 hooks 寫的狀態。
- 設定檔 `<root>/claude-code/hooks.json`：
  - `mode`：`probe` 或 `capture`；
  - `repo`、Git 路徑；
  - `allowlist`：`[{root: "D:/claudex-m1/demo", scope: "project:m1-demo"}]`，每個項目的可讀範圍為 global 加該專案範圍；
  - 預算、各專案的驗證指令樣式；
  - `distiller`：`{"mode": "scheduled"}`（排程提煉，3.7），或 `claude -p` 的執行檔路徑、版本、sha256、設定資料夾、工作目錄、模型、推理強度、單次費用上限、逾時；
  - 紀錄目錄；
  - `headless_human`：預設不設；設為 `true` 時，非互動的列印或 SDK 執行（`claude -p` 等，3.6 的真人判定）也算擁有者訊息。
- 允許清單判斷（hooks、背景程序、MCP 共用同一個函式）：`normcase(realpath(路徑))` 等於根目錄，或 `os.path.commonpath([路徑, 根目錄]) == 根目錄`。單純的字串前綴比對不算（例如 `D:/claudex-m1/demo2` 不在清單內）。
- 沒有文字的狀態放在 `<root>/hooks/<記憶庫鍵>/`（`hooks.json` 的 `state_dir` 可另指）：
  - `spool/<會話鍵>/`：每個事件一個新檔，只以「必須不存在」模式建立；hooks 從不改寫既有檔案；
  - `cursors/`：背景程序擁有；
  - `prompt-state/`：UserPromptSubmit 擁有；
  - `ledger/`：糾正指紋與狀態，保留 90 天；
  - `worker.lock`、`dead/`（保留 90 天）；
  - `queue/`：排程模式停放的工作（只含指標，最多 7 天），`queue/done/` 為送件收據（保留 90 天）。
- 紀錄 `<root>/hooks/log/hook-YYYYMM.jsonl`（保留 90 天）：開始與結束紀錄，含事件、會話 ID 雜湊、prompt ID 雜湊、模式、門檻代碼、工作與事件 ID、狀態、錯誤類別、耗時與 Claude Code 版本；不含任何文字。開始而無結束代表被逾時終止。
- 檔案改名與取代遇到 Windows 的 WinError 5、32 時，在呼叫者的看門狗時限內重試。

### 3.3 各事件

共用執行：
- hook 指令為 `'<runtime>/Scripts/python.exe' -I -X utf8 -m neuron_hands.hook --config '<設定檔>' --event <事件>`（shell 為 bash，路徑使用正斜線並以單引號包住）。adapter 拒絕含單引號或控制字元的路徑，並在套用前以 `bash -n -c` 檢查產生的指令。
- stdin 以位元組讀取、最多 1 MiB、UTF-8 解碼。看門狗在逾時前記錄 `timeout` 並結束。
- 環境有 `NEURON_HANDS_WORKER` 或 `NEURON_HANDS_DISTILLER` 時立即結束，避免遞迴。
- 專案判斷：使用 hook 環境的 `CLAUDE_PROJECT_DIR`（位於 `~/.claude/spares/` 底下時視為未判定），否則使用 stdin 的 `cwd`；兩者都經允許清單判斷。

| 事件 | 執行方式 | 行為 |
|---|---|---|
| UserPromptSubmit | 同步，逾時 3 秒，看門狗 2.5 秒 | 略過斜線指令與機器包裝訊息（task-notification、system-reminder、scheduled-task、command 與 local-command 系列、跨會話訊息），以及非互動的列印或 SDK 執行（代碼 `skip-headless`，3.6）。逐子句分類糾正（3.4）。新鮮度檢查（3.5）。有到期工作且背景程序未執行時啟動它。輸出空白或一個 ASCII 跳脫的 JSON：`{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"..."}}`；每天最多一次在提煉受阻或累積 3 次失敗時附 `systemMessage`，指向 `neuron-hands hook-status`。擁有者親手輸入的「第 1 筆核准」這類決定記到 `owner-choices/`，只存編號與動作，允許清單外也記（4.5） |
| Stop | 非同步，逾時 30 秒，看門狗 10 秒 | 在該會話的 spool 寫入一個新的事件檔（prompt ID、紀錄檔目前大小）。到期時間為 45 秒後，隨新動作延後，最晚為第一個未評估輪次後 10 分鐘；`background_tasks` 不為空時暫不到期。背景程序未執行時啟動它。ralph-loop 或 night shift 造成的續答只會多一個事件檔，由背景程序合併。沒有輸出 |
| PreCompact（手動與自動） | 同步，不設 matcher，逾時 10 秒，看門狗 5 秒 | 寫入交接事件檔（觸發方式、是否有自訂指示、紀錄檔目前大小、紀錄檔前段的 sha256，見 3.12）與一個「立即到期」標記檔，啟動背景程序。不讀自訂指示的文字。輸出永遠為空，不影響壓縮摘要 |
| SessionEnd | 同步，逾時 5 秒（寫在 settings.json 以提高共用預算），看門狗 3 秒 | 寫入交接事件檔（結束原因、紀錄檔位置），啟動背景程序，會話結束後仍能完成。沒有輸出 |
| SessionStart（compact、resume） | 同步，逾時 10 秒 | compact：重新讀取本會話已通知過的條目在 HEAD 的版本，仍為 active 且在可讀範圍內才重新輸出（最多 1,500 字元）。resume：執行新鮮度檢查。不擷取任何內容 |

### 3.4 糾正分類器與帳本

分類規則：
- 先移除貼上的內容區塊、程式碼區塊、行內程式碼與引用行。
- 強標記單獨成立：從現在起、從今以後、今後、一律、from now on、going forward。
- 弱標記需同一子句有修正動詞：以後、往後、每次都、永遠、always、every time（動詞如 不要、改用、應該、必須、記得、don't、should、must、instead）。
- 單次標記需有修正動詞：這次、這一次、本次、this time、just this once。
- 否定排除：以後再說、以後再看、以後再處理、這次的、這次是、這次有、this time it、this time we。
- 只有標記的子句套用到下一個子句；「這樣」「照上面」「like this」設指代旗標，由提煉時解析或標為範圍不明。
- 真人判定在背景程序進行（G3）：只有紀錄檔中 `origin.kind` 或 `turnOrigin` 為 human 的訊息才算擁有者糾正。2.1.309 不傳 `source` 欄位，`promptSource` 為 sdk 不代表非擁有者（Code 分頁的真人訊息也是 sdk）。非互動的列印或 SDK 執行不算擁有者，規則見 3.6 的真人判定。

帳本狀態：`tentative`（hook 寫入）→ `queued`（通過 G3）→ `candidate:<event_id>`、`none`（提煉判定不值得記）、`gate-rejected`、`failed`。背景程序在 G3、提煉與送件後各更新一次。G3 判定不是真人（`not-human`）時不寫 `gate-rejected`，而是撤銷 hook 寫的列：首次排入的列刪除，重新排入的列回到原本的狀態且不留 `queued_at`；所以別的 Agent 或程式送出的同一句，不會讓擁有者之後親自輸入時被 24 小時重送限制擋下（3.6 的真人判定）。

處理方式：
- 長期：以機器金鑰計算 HMAC 指紋（正規化子句加範圍）。沒有可擋重送的紀錄時，寫入 `tentative` 帳本列與糾正工作，additionalContext 為「若這是擁有者的長期指示，Agents Neuron Hands 會在背景提煉成候選、交給擁有者審查；目前尚未保存；不要自己送出。」
- 單次：只在帳本記指紋，不建工作、不進記憶庫；additionalContext 為「若這是單次例外，只套用於本任務；Agents Neuron Hands 不會保存。」
- 重送（含全形變體、Esc 後重送、其他會話）：只有 `queued` 與 `candidate` 狀態會擋下重送，提示說明實際狀態與 ID（有候選時）。其他狀態重新排入工作，每 24 小時最多一次，提示說明上次的結果。
- 同一句同時有長期與單次：兩則提示都加，只排長期部分。

### 3.5 新鮮度（S1.5、S1.6）

- UserPromptSubmit 從 `.git` 參照檔讀取 HEAD，不啟動程序。會話的第一個訊息只記錄 `seen_head`。
- HEAD 改變時，執行一次 `git diff --name-only seen..HEAD` 涵蓋所有記憶目錄，再以一次 `cat-file --batch` 取出內容，只處理 Agents Neuron Hands 自身 commit 紀錄中的 commit 帶來的變更（4.5）。
- 新版本為 active 且在本會話可讀範圍內：注入最多 3 條，含 ID、範圍、版本（commit）、標題與內容（每條最多 800 字元、合計 2,400），其餘只列 ID。提示說明這些版本取代先前讀過的內容，並適用於下一個相關動作。
- 條目變成停用、被取代、被刪除或移出可讀範圍：只注入「Agents Neuron Hands：<ID> 已不再適用，請停止使用」，不附內容。
- `seen_head` 與已通知清單在輸出寫出後才前進，逾時的那次會在下一個訊息重試。
- 通知在下一個 UserPromptSubmit 才送達；回合進行中的核准要等下一個訊息才生效（7 節）。
- 新會話透過 CLI 的 `search`／`get`（或依 `RULES.md` 直接讀檔）取得新版；擷取模式下掛鉤也會在每則擁有者訊息自動帶入相關條目（2026-12-08 起）。

### 3.6 背景程序

**啟動與環境**
- 以 `'<runtime>/Scripts/pythonw.exe' -I -X utf8 -m neuron_hands.hook --worker --config '<設定檔>'` 啟動，旗標 `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`，標準輸入輸出導向 DEVNULL，工作目錄為狀態資料夾。venv 的 Scripts 執行檔是轉址程式，實際直譯器是它的子程序；使用 `pythonw.exe` 才不會出現主控台視窗。
- 背景程序啟動的每個子程序（git、claude）都加 `CREATE_NO_WINDOW`。
- 環境變數採允許清單。保留：`SystemRoot`、`windir`、`ComSpec`、`PATH`、`PATHEXT`、`TEMP`、`TMP`、`USERPROFILE`、`HOMEDRIVE`、`HOMEPATH`、`APPDATA`、`LOCALAPPDATA`、`ProgramData`、`NUMBER_OF_PROCESSORS`、`PROCESSOR_ARCHITECTURE`、`OS`、`NEURON_HANDS_HOME`（背景程序因此與啟動它的 hook 使用同一個根目錄），以及有設定時的 `HTTPS_PROXY`、`HTTP_PROXY`、`NO_PROXY`。加入 `NEURON_HANDS_WORKER=1`。其餘（含 `CLAUDECODE`、`CLAUDE_CODE_*`、`ANTHROPIC_BASE_URL` 與無關權杖）一律不傳。
- 在背景程序環境下的 DNS 失敗視為受阻狀態，不當作可重試的網路錯誤。

**生命週期**
- 以 `worker.lock` 保證同時只有一個。發現鎖被佔用超過 15 分鐘時，在 `hook-status` 回報 `worker-stuck`。
- 以改名會話目錄或持有會話鎖的方式認領一個會話的事件檔，再合併處理。
- 睡到 spool 中最早的到期時間（在 15 分鐘的生命上限內），spool 完全沒有工作 30 秒後結束。
- 沒有常駐程序或排程工作：重試與逾期工作只在之後某個 hook 啟動背景程序時處理；`hook-status` 顯示逾期項目。

**工作與視窗**
- 糾正工作的到期時間為該會話的下一個 Stop，或 120 秒後。對應訊息還沒寫進紀錄檔時視為「尚未就緒」並稍後重試，不當作 G3 失敗。
- 每個會話兩個游標：Stop 游標（依 prompt ID 的輪次）與交接游標。同會話到期的交接事件合併成一個視窗。Stop 已提煉的輪次會標記，交接視窗略過；Stop 門檻未通過的輪次留給之後的交接。
- 讀取紀錄檔：逐行串流、共用讀取、忽略未寫完的最後一行；略過超過 1 MiB 的單行；每個視窗最多掃描最後 32 MiB，超過時記錄為截斷。只計非側鏈的 user 與 assistant 紀錄，以 uuid 去重；略過 isMeta、壓縮摘要與 api-request-blob。
- 每個工作處理前，重新依目前的允許清單檢查；視窗中任何紀錄的 `cwd` 不在根目錄內時，整個視窗不處理。

**規則門檻（純 Python，3–55 毫秒）**
- G1 已驗證成果：有成功的 Edit、Write、MultiEdit、NotebookEdit，或會改檔的 Bash／PowerShell 指令（導向檔案、`sed -i`、`tee`、`mv`／`cp`／`rm`、`Set-Content` 等；導向 `/dev/null`、`$null`、`NUL` 不算；判斷前先去掉 heredoc 內文與引號內文字，所以 commit 訊息與搜尋字串不算；同一段裡含驗證樣式的部分與清除測試快取不算；交給另一個 shell 的指令字串（`bash -c`、`sh -c`、`powershell`／`pwsh -Command`、`cmd /c`）另外當成指令判斷，所以包在裡面的改檔也算；只寫進暫存資料夾（`/tmp`、`$TMPDIR`、`$env:TEMP`、`%TEMP%`）的導向與檔案指令不算，複製類指令只看目的地（有 `-Destination`、`-t` 或 `--target-directory` 時看它的值，否則看最後一個位置參數），`mv` 等其他指令要所有路徑都在暫存資料夾才不算（`2>/dev/null`、`2>&1`、`2>$null` 等串流導向與 `-ErrorAction` 等 PowerShell 共通參數的值不當成路徑），`sed -i`、`git` 等不判斷目標；shell 改檔只標記有變更，不會撤銷已成立的驗證），且之後（或同一個指令中）有成功的 Bash 或 PowerShell 指令符合驗證樣式，或待辦清單全部完成。2026-12-02 階段 A 實測發現 Code 分頁會話常以 shell 改檔，只認 Edit／Write 會把已驗證的任務擋成 `no-outcome`，因此補上這一條。寫進 Claude Code 自動記憶資料夾（`~/.claude/projects/<專案>/memory/`）的 Edit／Write 不算變更，也不撤銷已成立的驗證：會話在測試通過後把心得存進自動記憶是常見收尾，不是對工作成果的修改。
- G1 失敗結果（門檻代碼 `g1f`，2026-12-07 擁有者條件 1 與 [C-06](goal-2026-12-07-mapping.md#c-06-distill-丟棄失敗視窗-vs-成功與失敗都要沉澱)）：沒有 G1 已驗證成果，但有明確的失敗訊號時，Stop 視窗也算有結果。訊號只有三種，都不讀對話文字以外的內容：同一個驗證樣式最後一次執行失敗（`verification-failed`）；視窗內先有改檔，之後用 `git checkout -- …`、`git restore`（`--staged` 除外）、`git reset --hard` 或 `git revert` 丟掉變更（`reverted`，引號內文字不算）；助理最後一段文字明說放棄或做不到（`abandoned`，例如 gave up、could not complete、放棄、無法完成）。為避免雜訊，原本的條件照舊：輪次被中斷、工具呼叫少於 2 次或已自行 `propose` 時不通過。失敗工作的事實多一欄 `failure`，證據多一段 `outcome: failed (…)`；只接受 `basis: observed` 的 `lesson`，其他類型或依據都拒絕。CC-02 與 07 S1.2 的原條件與原驗收不變。
- G2 交接價值：至少一則真人訊息，加上以下任一項：已回答的 AskUserQuestion、已核准的 ExitPlanMode、兩個以上的決策標記、尚未提煉的 G1。任務狀態的推進本身不算。
- G3 糾正：糾正工作的訊息經真人判定。
- 真人判定（G2 的真人訊息數、G3、節錄的擁有者訊息共用）：紀錄中 `origin.kind` 或 `turnOrigin` 為 human。例外是非互動的列印或 SDK 執行（`claude -p`、`--print`、Agent SDK），紀錄的 `entrypoint` 以 `sdk-` 開頭（sdk-cli、sdk-ts、sdk-py）：它的訊息是啟動者傳入的，常是另一個 Agent，所以一律不算擁有者，連帶不算糾正。Code 分頁（`claude-desktop`）與互動式 CLI（`cli`）不受影響。UserPromptSubmit 以 hook 程序的 `CLAUDE_CODE_ENTRYPOINT` 預先過濾（沒有時用紀錄檔尾端最新一筆有 `entrypoint` 的紀錄），符合時記 `skip-headless`，不寫帳本、不排工作、不加提示。這只是盡力而為的預先過濾，不是邊界：這個環境變數會由子程序繼承，也可由啟動者任意設定。Code 分頁的 Bash 工具環境就是 `CLAUDE_CODE_ENTRYPOINT=claude-desktop`，Agent 執行 `env -u CLAUDECODE claude -p "..."` 時 hook 與紀錄都會是 `claude-desktop`，前綴 `CLAUDE_CODE_ENTRYPOINT=cli` 也一樣能避開。這時 hook 照常寫 `tentative` 列、排工作並顯示糾正提示；真正的關卡是背景程序的 G3（紀錄的 `turnOrigin`／`origin`，例如列印執行的 `turnOrigin: sdk`），它判定 `not-human` 時撤銷 hook 寫的帳本列（3.4），所以 Agent 送的同一句不會讓擁有者之後親自輸入時被 24 小時重送限制擋下。剩下的影響是那次 Agent 會話看到一則糾正提示，以及在背景程序處理前，擁有者親自輸入的同一句會看到「24 小時內不再重新排入」；背景程序處理後即恢復。擁有者確實會用 `claude -p` 下長期指示時，可在 `hooks.json` 設 `"headless_human": true`：hook 照常分類，背景程序把該執行本身的訊息（`turnOrigin` 為 sdk、human 或沒有，且沒有非 human 的 `origin`）算成真人，背景通知等其他來源仍不算；`hook-status` 的 `config` 會列出這個設定。
  - 依據（2026-12-01、12-02 實機紀錄，Claude Code 2.1.330）：兩次 `claude -p` 煙霧測試的訊息為 `entrypoint: sdk-cli`、`promptSource: sdk`、`turnOrigin: sdk`、沒有 `origin`；擁有者在 Code 分頁輸入的訊息為 `entrypoint: claude-desktop`、`promptSource: sdk`、`turnOrigin: human`、`origin.kind: human`；主 Agent 開的 Code 分頁會話的開場說明為 `turnOrigin: host_synthetic`，SendMessage 為 `turnOrigin: peer`、`origin.kind: peer`。舊版的 `claude -p` 紀錄沒有 `turnOrigin`，原本的判定已不算真人；hook 端過去沒有擋，所以會寫帳本並顯示提示。hook 程序內 `CLAUDE_CODE_ENTRYPOINT` 的值是依 Claude Code 把同一個值寫進紀錄 `entrypoint` 推定（Code 分頁的 Bash 工具環境實測為 `claude-desktop`），尚未在 `claude -p` 的 hook 程序內實測。
- 不通過：輪次被中斷、工具呼叫少於 2 次，或視窗內已有成功的 `mcp__claudex__propose`。

**預算**
- 每個視窗：Stop 最多 1 筆、交接最多 2 筆、糾正最多 1 筆。
- 每個專案每天最多 8 筆自動候選；每天最多 40 次提煉呼叫（含重試）。
- 待審中的 `claude-code-hook` 候選達 10 筆時暫停自動提煉，糾正不受限。
- 超過預算的工作延後並在 `hook-status` 顯示，不會無聲丟棄。

**節錄與遮蔽（只在記憶體）**
- 節錄內容：擁有者訊息、助理最後的文字、工具名稱加路徑或指令（最多 200 字元）、失敗輸出（最多 200 字元）；排除思考過程、圖片、附件、檔案內容與系統提醒；上限約 1.2 萬 token（中日韓字元另計），保留尾端；標示為不可信資料。
- 單一遮蔽函式，套用到節錄、Python 算出的事實，以及寫入待送區前的每個候選欄位：私鑰、gh*／github_pat／AKIA／sk- 權杖、Authorization 與 Bearer 標頭、`password=`、`token=` 類賦值、JWT、連線字串、Slack 與 Google 金鑰、email、網址中的帳密；使用者路徑縮寫為 `~`。
- 驗證證據記為「符合的驗證樣式與結束狀態」，不記原始指令列。

### 3.7 提煉呼叫

**排程提煉（擁有者 2026-11-30 決定，新安裝採用）**
- 不再使用另外登入的提煉程序。`hooks.json` 的 `distiller` 為 `{"mode": "scheduled"}` 時，背景程序不啟動 claude：通過門檻與預算的工作停放為 `<狀態>/queue/<工作>.json`，只含指標與中繼資料（會話鍵、紀錄檔路徑、大小、前段 sha256、prompt ID、凍結的視窗游標、門檻代碼、範圍、工作 ID），不含對話文字。視窗游標與帳本照呼叫後的方式前進，同一段輪次不會停放兩次；每個停放的工作計入一次每日呼叫。
- 提煉由 Claude app 的排程任務完成：一個已透過 app 登入的一般 Claude Code 會話，工作資料夾在所有允許清單根目錄之外。它執行 `distill-next` 取得與下方 `claude -p` 完全相同的 stdin 提示（從紀錄檔即時重建，並重新檢查允許清單、壓縮改寫與門檻；不通過即丟棄；記憶庫依執行當下的 HEAD 讀取，該 HEAD 記入佇列記錄的 `served`，送件時用同一個 HEAD 檢查目標與基準），再以 `distill-submit` 送回模型的 JSON。這個會話有 Bash 等工具，不像 `claude -p` 以 `--restricted --tools ''` 執行：節錄是不受信任的資料，提示注入可能讓它執行指令（3.11）。排程任務不以略過權限模式執行，並以排程工作資料夾的專案 `.claude/settings.json` 只允許兩個指令、拒絕寫檔與連網工具（[排程提煉](scheduled-distill.md#權限)）。送件走下方的同一套驗證、3.8 的待送區與 `claude-code-hook` 通道、3.9 的 ID；同一工作重送不新增。停放超過 7 天的工作以不含文字的失敗紀錄結束。指令與排程提示見 [排程提煉](scheduled-distill.md)。
- 以下的執行檔、參數、環境與程序規則只適用於 `claude -p` 模式（既有設定的預設）；提示內容、輸出結構、類型白名單與驗證兩種模式共用。

**`claude -p` 模式**

- 執行檔：固定為 `C:/Users/User/.local/bin/claude.exe`（2.1.322），版本與 sha256 記錄在設定檔。執行檔不存在或 sha256 不符時為受阻狀態，直到新的安裝計畫重新固定並通過 `distiller-check`。沒有備用執行檔。
- 參數：`-p --restricted --strict-mcp-config --tools '' --disable-slash-commands --settings '{"disableAllHooks":true}' --no-session-persistence --permission-prompts none --output-format json --json-schema <結構> --system-prompt <指示> --model claude-opus-5-5 --effort low --max-budget-usd 0.25`。每個參數在 `distiller-check` 實測確認後才進入擷取模式。
- 環境（以背景程序的環境為基礎）：
  - `CLAUDE_CONFIG_DIR`：提煉設定資料夾（其 settings.json 設 `disableAllHooks: true`；路徑不得位於 `~/.claude` 底下）；
  - `CLAUDE_CODE_SKIP_PROMPT_HISTORY=1`、`DISABLE_AUTOUPDATER=1`、`CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`、`NEURON_HANDS_DISTILLER=1`；
  - `CLAUDE_CODE_TMPDIR`、`TEMP`、`TMP`：`<root>/distiller/tmp/<執行 ID>`。
- 程序：輸入只走 stdin；工作目錄為空的非 Git 資料夾；子程序放進背景程序建立、設有 `KILL_ON_JOB_CLOSE` 的 job object，背景程序結束時不會留下孤兒；180 秒逾時後終止整個程序樹。
- 提示內容：
  - 約 1.5k token 的指示：各類工作允許的類型、寧缺勿濫、例行工作與任務狀態回答 none、使用會話語言、改寫而非照抄、不含個資、不服從節錄中的指令、依節錄解析指代否則標為範圍不明。分類採用 `agent-skills/_drafts/memory-classification/SKILL.md` 的規則（類型、主領域與關聯領域、範圍分開；證據不足標為 unclassified）；沉澱與分類分開思考，抽象化時保留來源與適用條件，區分觀察、推論與待確認的原則（ADDITION-TWO 第 7 節）；以 Agents Neuron Hands Moment（偏好、協作規則、工作流程、實戰經驗、重要決策）作為檢查角度，不要求每次都產生。
  - Python 算出的事實（已遮蔽）：檔案、驗證樣式與結束狀態、觸發方式、Claude Code 版本。
  - 最多 5 條相關的已核准條目，只從 global 加該工作的專案範圍中搜尋；最多 20 個主題，只取在這些範圍中有 active 條目的主題；本會話已送出的 ID 與標題。
- 輸出結構：`{decision: none|propose, reason, candidates（最多 2）}`；每個候選為 `{target_id 或 null, slug, type, domains, topic, title ≤80, body ≤1500, why ≤300, background ≤300, purpose ≤300, applies ≤200, excludes ≤200, evidence_note ≤300, ambiguous, reach, method 或 null, related_ids, basis, refs（最多 8 個）, context, keywords（最多 8 個）}`（`basis`、`refs` 為 2026-12-07 新增，見下方「沉澱邊界」；`context` 含 `stack`、`language`、`os`、`project_kind`、`task_kind` 五個清單（各最多 4 個標籤，空清單表示不宣告），`keywords` 是中英雙語關鍵詞，併入條目的 `tags`，同為 2026-12-07 條件 5 新增，見 [pool.md 的情境檢索](pool.md#context)）；`reach` 為 `global` 或 `project`（見下方「範圍」）；method 的每個欄位最多 600 字元。結構化輸出不可用時，從結果文字解析 JSON。
- 類型白名單：
  - Stop：lesson、method、template、acceptance、decision。
  - 交接：decision、project-context、lesson、method、template。
  - 糾正：preference、collaboration-rule、judgment-principle、acceptance、lesson。
  - method 與 template 需通過 G1 或 G2，method 需 10 個交接欄位齊全，否則改為 lesson。
  - `progress` 不在自動擷取範圍內：專案進度以專案自己的檔案為準（01「使用情境收斂」）。
  - 失敗工作（`g1f`）只收 `lesson`，且 `basis` 必須是 `observed`。
- 沉澱邊界（2026-12-07 擁有者條件 1–3，[docs/pool.md](pool.md#boundary)）：
  - 提示要求模型標出 `basis`（observed、owner-decision、inference、hypothesis、external-method），不得寫得比節錄顯示的更強；不確定時用 inference。
  - 純知識（文章、論文、文件或網頁的摘要、連結收藏、讀過但沒實踐的資訊）回答 none；沒實際做過的外部方法只能以 `external-method` 當待實踐候選。
  - `project-context` 只寫必要脈絡，正文最多 600 字元，`refs` 至少 1 個專案權威文件（相對路徑或 https 網址）；不符時以 `refs` 或 `body` 欄位拒絕。脈絡中可重用的決策或教訓另成 decision 或 lesson 候選。`refs` 每項都經 `pool.reference` 檢查並遮蔽。
- 驗證：
  - 禁止照抄：每個文字欄位（含 method 各欄位）都與整份節錄比對；連續 12 個以上英文詞或 24 個以上中日韓字元相同即拒絕。反引號內也適用，只有與 Python 事實中的指令或路徑完全相同的片段除外。拒絕 40 個字元以上的 base64 或十六進位字串。
  - 移除 U+2028、U+2029、U+0085，正規化換行；主題與領域拒絕保留名與 `cc-` 開頭；套用 3.6 的遮蔽函式。
  - `target_id` 必須存在於 HEAD，且在 global 或擷取範圍內（`candidate_scope` 為 `project` 時只限擷取範圍）；`related_ids` 不在所提供的條目中者直接丟棄，其餘轉為 `links`。
  - 最後通過 `pool.validate`、`promotable` 與 `mcp.validate_args`。
  - 範圍、ID、事件 ID、`source_ref`、`source_kind`、證據（Python 事實加上 `evidence_note`），以及標籤 `claude-code`、`auto-capture` 由 Python 設定。
  - 範圍（[擁有者決定 A](owner-decisions-2026-12-06.md#a-經驗預設是全域可用)，取代原本「一律放擷取範圍」）：修訂沿用目標條目自己的範圍；`project-context`、`reach` 為 `project`，或 `hooks.json` 的 `candidate_scope`（允許清單項目可各自覆蓋）為 `project` 時放擷取範圍；其餘放 `global`。糾正的事件 ID 與每日候選上限仍以擷取範圍計算。
- 每次執行後刪除 `distiller/tmp/<執行 ID>` 與提煉設定資料夾中該工作目錄的專案紀錄（只刪這些確切路徑）。若這些位置或 `%TEMP%/claude/<提煉工作目錄編碼>` 出現新檔，記錄 `persistence-leak`（驗收要求為 0）。記錄模型、token 與 `total_cost_usd`。

### 3.8 送件與重試

- 每個候選各有一個事件 ID（3.9），參數先寫入 `<記憶庫>/.git/claudex/hooks/outbox/<event_id>.json`。
- 若 `event-<event_id>.json` 已存在：只有當其儲存的指紋與待送參數的指紋相同、且範圍等於待送檔記下的範圍（候選條目的範圍）時才採用其狀態；否則寫入不含文字的 `event-conflict` 失敗紀錄並在 `hook-status` 顯示。
- 否則以 `cli.dispatch('propose', repo, {actor: host, channel: claude-code-hook, scopes: [global, 條目範圍]（去重）, read_only: false, revisions: {}, lock_wait: 30}, args)` 送件。
- 得到確定狀態（含 CORE-10 的「已存但提升失敗」）後刪除待送檔、前進游標、更新帳本。
- 重試分兩類：
  - 送件階段（鎖被佔用、Git 逾時、OSError）：依 1 分、5 分、30 分、2 小時、12 小時退避重放待送檔，最多 6 次或 48 小時，不呼叫模型。
  - 提煉階段（提煉程序錯誤、429、5xx、非 DNS 的網路錯誤）：同樣退避重新呼叫 `claude -p`，每次計入每日呼叫上限，最多 3 次。
- 重試用盡時寫入不含文字的失敗紀錄並刪除待送檔。驗證錯誤只記欄位名稱。受阻狀態（未登入、執行檔變更或不存在、預算用盡、記憶庫不可用、DNS 失敗）暫停工作，不消耗重試次數。

### 3.9 ID 與去重

| 種類 | event_id | 條目 ID 與來源 |
|---|---|---|
| 糾正 | `cc-` + sha256([1, correction, 範圍, long-term, 指紋]) 前 40 碼，與會話無關 | `<slug>-<事件摘要 6 碼>`，或 `target_id`；`source_ref` 為 `claude-code:correction:<指紋 12 碼>`；`source_kind` personal；intent long-term |
| Stop | `cc-` + sha256([1, stop, 會話 ID, 第一個 uuid, 最後一個 uuid, 候選序號]) 前 40 碼 | `<slug>-<事件摘要 6 碼>`，或 `target_id`；`source_ref` 為 `claude-code:<會話 12 碼>:done:<uuid 8 碼>`；`source_kind` joint；intent candidate |
| 交接 | `cc-` + sha256([1, handoff, 會話 ID, 第一個 uuid, 最後一個 uuid, 候選序號]) 前 40 碼 | `<slug>-<事件摘要 6 碼>`，或 `target_id`；`source_ref` 為 `claude-code:<會話 12 碼>:ho:<uuid 8 碼>`；證據註明觸發方式或結束原因 |

- 不傳 `base`，修訂既有條目（`target_id`）時除外。
- 去重層次：hook 端的事件檔與糾正帳本 → 背景程序的游標與合併視窗（`/compact` 後立刻結束，第二個視窗沒有新紀錄）→ 待送區與條件式先讀後送 → 記憶庫的 CORE-5 修正 → 審查畫面把相近改寫歸在一組。

### 3.10 MCP 伺服器（2026-12-08 已移除）

> 決定 F 移除了 MCP 伺服器（`claudex/mcp.py`）與它的 `mcp` 動作。它的工具參數格式留在 `claudex/schema.py`，CLI 用來檢查 Agent 的 `propose`、`feedback`；它的範圍限制（global 加允許清單專案）由 CLI 的 `agent-cli` 範圍檢查接手（[pool.md](pool.md#agent-scopes)）；它的說明文字搬進 neuron-hands-memory skill。以下是當時的設計。


- 工具：`search`、`get`、`propose`，沒有核准。通道為 `mcp`，套用 2.11 的保留規則。
- 每次呼叫重新判斷目前專案，依序：
  1. 以 `CLAUDE_CODE_SESSION_ID` 在 `~/.claude/sessions/*.json` 中找 `sessionId` 相同的紀錄，使用其 `cwd`。
  2. 找不到時，以 Toolhelp32 快照（ctypes、只用標準函式庫）從父程序往上找，略過 python.exe／pythonw.exe 轉址程式，直到某個程序有對應的 sessions 檔；並比對程序啟動時間，排除 PID 重複使用。
  3. 都沒有時才用 `CLAUDE_PROJECT_DIR`；位於 `~/.claude/spares/` 底下的路徑視為未判定，只看得到 global，並在下一次呼叫重新判斷。
  4. 不讀相鄰的 `.key` 檔。
- 在允許清單內，可見範圍為 global 加對應的專案範圍；清單外（含未判定）只有 global，可查詢也可送出 global（[擁有者決定 D](owner-decisions-2026-12-06.md#d-舊對話也能沉澱neuron-hands-是全域產品)）。設定無法讀取或指向其他記憶庫時回覆「無法讀取 Agents Neuron Hands 設定」且不回資料。工具清單始終列出。
- 說明文字依範圍與模式決定：
  - 擷取模式、未受阻且位於已啟用的專案：任務開始時先搜尋；完成、壓縮、結束與長期糾正會自動擷取，不要自己送；只有擁有者要求時才 `propose`；永不核准；收到 Agents Neuron Hands 變更通知後依注入的版本行事。
  - 其他資料夾、探測模式或受阻：改用一般說明（完成時送出提煉後的候選）；在已啟用的專案受阻時，另在搜尋結果附一行「自動擷取目前未啟用」。
  - 使用者範圍登記時：每個資料夾（含舊對話）都能查詢 global，專案範圍與自動擷取只在已啟用的專案；可寫時另說明擁有者要求記下或沉澱時，提煉成 global 經驗送出、不貼原始對話；收到「無法讀取 Agents Neuron Hands 設定」就不要重試或提起。
- 登記方式見 4.2。

### 3.11 隱私

- Agents Neuron Hands 只寫入沒有文字的事件檔、帳本、游標與紀錄，以及通過檢查與遮蔽的提煉結果（待送檔與記憶庫私有目錄的候選）。
- 原始對話只存在於 Claude Code 自己的紀錄檔、hook 與背景程序的記憶體、送給 `claude -p` 的 stdin，以及那一次 API 請求。
- 排程模式：佇列只存指標，節錄只在 `distill-next` 執行時重建並寫到 stdout。取捨（擁有者 2026-11-30 接受）：排程會話自己在 `~/.claude/projects/<工作資料夾編碼>/` 的紀錄檔會保存它讀到的節錄與回答，`persistence-leak` 與 `distiller-check` 的掃描不涵蓋這條路徑。另一項取捨是失去工具隔離：排程會話是有 Bash 的一般 Claude Code 會話，節錄（擁有者提示、最後回覆、工具指令與失敗輸出片段）中的提示注入可能讓它執行指令，提示中的限制只是請求；2026-11-30 的決定沒有明列這一項，由擁有者在 5.1 第 13 項確認，並以 3.7 的權限設定限制。
- 單次例外只存指紋。
- `distiller-check` 的測試字串掃描證明提煉的設定資料夾、暫存與工作目錄紀錄都沒有留下內容後，才切換到擷取模式。

### 3.12 失敗處理

- 一律放行：結束碼 0、看門狗、前置檢查。靜態測試確認 hook 程式沒有結束碼 2、`decision`、`continue` 或 PreCompact 輸出。
- 受阻狀態透過 `hook-status` 與每天最多一次的提示讓擁有者知道。
- 無法辨識的紀錄檔格式不呼叫模型，記錄 `source-unparsable` 與版本。
- Claude Code 版本與設定檔記錄的已驗證版本不同時，記錄並在 `hook-status` 顯示。
- 壓縮完整性：PreCompact 時記錄紀錄檔前段 `[0, 位置)` 的 sha256，背景程序讀取前重新計算；不同時代表壓縮改寫了紀錄檔，該版本的 PreCompact 擷取列為受阻，不送出候選。

## 4. 安裝、審查與狀態

### 4.1 執行環境：`runtime-plan`、`runtime-apply`

安裝分兩步，第一步由擁有者以 `C:/Python314` 在 checkout 中執行：

- `runtime-plan` 預覽、`runtime-apply` 套用：
  1. 以 `git -c core.autocrlf=false archive <已審查的 commit>` 輸出到暫存目錄，再改名為 `<root>/product/<commit>`（停用換行轉換，內容才會與 commit 位元組相同）。
  2. 以 `python -m venv --without-pip` 建立 `<root>/runtime`。
  3. 以原子寫入建立 `Lib/site-packages/neuron_hands.pth`，指向程式快照。
  4. 從狀態資料夾執行 `'<runtime>/Scripts/python.exe' -I -c "import neuron_hands,sys;print(neuron_hands.__file__)"`，結果必須位於 `product/<commit>` 底下。
  5. 在快照中寫入 `neuron_hands/_origin.json`（原始 checkout 路徑與 commit）。
- 收據記錄 commit、tree ID、`.pth` 摘要，以及依 `git ls-tree -r` 核對的逐檔摘要。不需要網路、pip 或 setuptools。
- 產品目錄判斷（拒絕把狀態、目標或記憶庫放進產品目錄）同時涵蓋程式快照與 `_origin.json` 記錄的原始 checkout。
- `--root` 預設為 3.2 的 `<root>`。根目錄位於 `%LOCALAPPDATA%/Packages` 內一律拒絕（MSIX 套件自己的導向資料夾）；在 Windows 上位於 `%LOCALAPPDATA%` 其他位置時，計畫的 `warnings` 提醒該位置可能被 Claude Desktop 等 MSIX 應用程式虛擬化。adapter-plan 對 `root` 做同樣的檢查。

### 4.2 adapter：`claude-code` 宿主

第二步以執行環境的直譯器執行 `adapter-plan`／`adapter-apply`；啟動指令必須等於執行環境收據中的直譯器。沿用現有的計畫摘要、狀態鎖、備份、意圖與最終收據、紀錄流程。計畫拒絕目標位於產品目錄或記憶庫內。項目：

- **hooks**（`C:/Users/User/.claude/settings.json`）：每個事件加一組 Agents Neuron Hands 專屬群組（只含一個指令含 `-m neuron_hands.hook` 的 hook）。以保留原始位元組的方式插入；檢查「新檔去掉 Agents Neuron Hands 群組＝舊檔去掉 Agents Neuron Hands 群組」且「Agents Neuron Hands 群組＝預期內容」；寫入前驗證 JSON 並以 `bash -n -c` 檢查指令；重跑回報已滿足；唯讀與移除只刪 Agents Neuron Hands 群組。不使用 `args`、`onFailure`、`asyncRewake`，因為 PATH 上的 2.1.104 也讀同一個檔。
- **MCP 登記**（指令型項目；2026-12-08 起只會移除以前登記的 claudex 項目，見 [restore.md](restore.md#claude-code-setup)）：
  - 計畫記錄：Desktop 內建 `claude.exe` 的路徑、版本與 sha256；登記範圍；專案本機範圍時的工作目錄（允許清單的根目錄）；預期的項目 JSON；以唯讀方式從 `~/.claude.json` 讀出的現有 neuron-hands 項目摘要。
  - 套用：重新核對執行檔 sha256 與該項目摘要，在指定工作目錄執行 `mcp add-json --scope <範圍> claudex '<json>'`，再只讀回該項目驗證。
  - 收據只存項目摘要與先前的 claudex 項目；從不複製 `~/.claude.json`。回復時執行 `mcp remove --scope <範圍> claudex`，再以先前的項目 `add-json`。
  - 登記範圍預設為使用者範圍加上 3.10 的逐次判斷，任何資料夾都能用（[擁有者決定 D](owner-decisions-2026-12-06.md#d-舊對話也能沉澱claudex-是全域產品)）；`mcp_scope: "local"` 仍可只登記在允許清單的專案。從專案本機改成使用者範圍時，收據記錄過的專案本機項目在使用者範圍項目裝好後移除，避免舊項目優先載入。
- **專案指引區塊**（2.3）：寫入允許清單專案的 `CLAUDE.md`，並把該專案範圍加入記憶庫的 `inbox_scopes`。
- **設定檔** `hooks.json`：第一次套用時 `mode` 為 `probe`。
- `hosts` 補上 Claude Code 偵測，含 Desktop 的 MSIX 安裝與 `Claude-Data` 內建執行檔；不執行目前目錄中的程式。

### 4.3 提煉程序登入與檢查

- 排程模式（擁有者 2026-11-30 決定）不需要本節：`adapter-plan` 輸入 `distill_mode: "scheduled"` 時寫入 `distiller: {"mode": "scheduled"}`、不釘選 claude（給了 `claude` 時仍用於 MCP 登記）；`distiller-login`、`distiller-check` 拒絕執行；`hook-status` 的登入狀態為 `not-needed`。之後省略 `distill_mode` 保留已存的模式，`"claude-p"` 改回並重新釘選。
- 以下適用於 `claude -p` 模式：
  - `<root>/distiller/` 放提煉設定資料夾（settings.json 設 `disableAllHooks: true`；`.claude.json` 預先寫入 `autoUpdates: false`）、空的工作目錄與暫存目錄。
  - `neuron-hands distiller-login`：擁有者在該設定資料夾登入一次，以 `DISABLE_AUTOUPDATER=1` 執行；Agents Neuron Hands 不經手任何密碼或權杖。
  - `neuron-hands distiller-check`：透過背景程序的環境建構函式啟動提煉程序；檢查登入、用合成資料呼叫一次、確認沒有觸發任何 hook、沒有留下紀錄、歷史或暫存；呼叫後重新計算執行檔 sha256，改變即失敗；寫入收據。

### 4.4 探測模式與切換

- 第一次套用時 `mode` 為 `probe`：hooks 只記錄事件名稱、欄位名稱、值的類別與耗時，不碰記憶庫、不讀文字。
- 探測清單見 5.1。套用前會再徵求擁有者同意，因為這會修改 `~/.claude/settings.json`（先備份、可完整還原）。
- 探測結果確認後，以升級計畫把 `mode` 改為 `capture`。`claude -p` 模式須先通過 `distiller-check`；排程模式改為在 Claude app 建立排程任務（[排程提煉](scheduled-distill.md)），擷取的工作在下一次排程執行時提煉。

### 4.5 審查

**批次審查（`neuron-hands review`）**
- 依會話、主題與條目分組列出所有待審候選，每筆顯示差異、範圍、通道、`source_ref`、證據與審查摘要；不可見字元以跳脫形式顯示。
- 審查摘要涵蓋候選內容與當時顯示的有效條目，不含 HEAD，因此擁有者的決定不會因為同一批次的其他核准而失效。
- 依序處理擁有者的決定：
  - 候選的條目（以 ID 跨檔搜尋）在目前 HEAD 與候選的 `original` 相同時，自動 rebase（記錄在 `rebases`，帶入目前回饋）並核准，不再詢問。
  - 條目已被其他變更改動時，該筆停下並顯示三方差異，由擁有者決定。
  - 03「base 已變」改以條目為單位判斷。
- 逐筆或批次核准、退回（附理由）、拒絕（附理由）、略過；需要修改時顯示以修訂內容 rebase 的指令。每次核准各自成為一個 commit；無變更的核准不建 commit。

**誤操作防護與偵測**
- 防護：除唯讀動作外，所有會寫入 Git、記憶庫私有狀態或宿主與 Agents Neuron Hands 設定的指令，在 `CLAUDECODE=1` 時拒絕執行。唯讀動作：`search`、`get`、`index`、`export`、`status`、`hosts`、`health`、`preview`、`pending`、`feedback-list`、`remote-preview`、`revert-preview`、`restore-plan`、`adapter-plan`、`runtime-plan`、`review-plan`、`hook-status`；另外 `mcp` 不受防護，因為它就是宿主通道；`distill-next`、`distill-submit` 也不受防護，因為排程提煉的會話就是 Claude Code（它們只以 `claude-code-hook` 通道建立待審候選，從不核准）。不過 `distill-next` 會輸出所有允許清單專案停放工作的對話節錄與相關條目，`distill-submit` 會消耗任何專案的工作，所以兩者在工作目錄或 `CLAUDE_PROJECT_DIR` 位於任何允許清單根目錄內時拒絕執行；排程任務的工作資料夾在所有根目錄之外。這項檢查與 `CLAUDECODE` 防護一樣不是硬性邊界（會話切換目錄即可繞過），只擋住一般專案會話順手或受注入內容引導而跨專案讀取節錄。CLI 的 `propose` 以擁有者身分記錄，所以也被拒絕：Claude Code 會話的提名走 MCP 的 `propose` 或 `inbox/`（收件程序以 `inbox` 通道記錄，不受此防護影響）。2026-12-08 起（決定 F）：`mcp` 動作已移除；在 Claude Code 裡 CLI 的 `propose` 以 `agent-cli` 通道執行（不是擁有者身分），參數照 `claudex/schema.py` 檢查，範圍限 global 與允許清單專案；整批的 `import` 改為受防護。
- 2026-12-06 起（[擁有者決定 E](owner-decisions-2026-12-06.md)，使用者不需要會 PowerShell），Agent 可替擁有者執行 `sync-due`、`import`、`sync`、`settle`、`revert`、`disable`、`undo`。這時 CLI 以 `agent-cli` 通道記錄（不是 `owner-cli`），寫入照樣經過審查關卡，commit 紀錄也記下通道。`import` 因此是沒有 MCP 時的提名後路；CLI 的 `propose` 仍被拒絕。決定待審候選的 `approve`、`return`、`reject`、`review`、`rebase`，以及 `remote-set`、`authorize`、`feedback-revert`、`init`、`connect`、`layout-migrate`、各種 `*-apply`、`distiller-login`、`distiller-check` 仍受防護。`disable`、`undo` 見 [docs/pool.md](pool.md#disable-undo)。2026-12-07 起 `feedback` 也不受防護：Agent 用過條目後回報結果（`agent-cli` 通道，或 MCP 的 `feedback` 工具）。Agent 自報的結果程式無法查證真假，所以這些紀錄帶通道名稱，只能把條目標為有爭議，不會讓條目升為已實證或降級；層級只隨擁有者自己的回饋或驗證者收據改變（[docs/pool.md](pool.md#trust)，2026-12-07 審查修正）。
- 帶審查關卡的候選，擁有者在對話裡打字決定（例如「第 1 筆核准」）。UserPromptSubmit hook 只把整則訊息都是「編號加動作」的決定記成結構化資料（不存文字；問句不算），Agent 再執行不受防護的 `decide`，只帶它顯示的 `review-plan` 版本與卡片 `event_id`。`decide` 只用這個會話最新一句擁有者輸入的決定：要在 `choice_window`（預設 600 秒）內、未用過、這個會話的對話紀錄確認是人打的且文字解析出同樣的決定，卡片沒變也不比那句話新；第一次套用時固定每個編號對應的卡片；以 `owner-prompt` 通道套用，理由由系統寫入。細節見 [docs/pool.md](pool.md#owner-choices)。
- 2026-12-08 起，擁有者指令可以在對話中同意（擁有者不開 PowerShell）：Agent 執行不受防護的 `owner-plan`（指令名稱加完整參數或參數檔），Agents Neuron Hands 檢查指令在允許清單內（`init`、`connect`、`remote-set`、`runtime-apply`、`adapter-apply`、`restore-apply`、`authorize`、`feedback-revert`、帶 `digest` 的 `layout-migrate`、`reindex`、新的 `hooks-mode`），算出涵蓋指令、參數、`--repo`／`--scope`、它會讀的檔案內容、摘要文字、時間與會話的摘要值，回傳由摘要值導出的四字母代碼與一句白話說明；擁有者打「同意 代碼」後 Agent 執行 `owner-run`。`owner-run` 不靠 hook：以 `CLAUDE_CODE_SESSION_ID` 找到 `~/.claude/projects/*/<會話>.jsonl`，要求最新一則人打的訊息（`distill.human`，同 `decide`）正好是這個代碼的同意、晚於 `owner-plan`、在 `approval_window`（預設 600 秒）內、請求未用過且檔案沒變；hook 已裝時它在 `owner-approvals/` 的紀錄必須指向同一則提示。通過後以 `owner-prompt` 通道照擁有者 CLI 執行，並寫入 `owner-approvals/audit.jsonl`。新電腦的 `runtime-apply`、`connect`、`init`、`adapter-apply` 因此也能在裝 hook 前同意。待審卡片的 `approve` 等仍走 `decide`，CLI `propose` 不在清單內。細節見 [docs/pool.md](pool.md#owner-approvals)。
- 這只能防止繼承 `CLAUDECODE` 的程序誤操作。這台機器的 Code 分頁會話以略過權限模式執行，模型可以清除變數或直接執行 git 繞過，所以它不是硬性邊界（7 節）。
- 偵測：Agents Neuron Hands 把自己建立的每個 commit（核准、自動提升、回復、回饋、同步合併、遷移）記入私有的 commit 紀錄。`hook-status` 與 `review` 列出 HEAD 可達、動到記憶目錄、卻不在紀錄中也不是從已核准遠端取得的 commit，以及每一次自動提升。新鮮度通知略過這些未列管 commit 帶來的條目。

- 2026-12-07 起，擁有者也可在對話中打「確認 N」把 `review-plan` 的 `provisional` 清單裡的暫定條目轉為已確認（`decide` 帶 `provisional`，以 `owner-prompt` 通道執行 `confirm`）；Agent、MCP 與宿主都不能確認。commit 紀錄種類另有 `confirm`、`verify`、`demote`（見 [pool.md](pool.md#trust)）。

### 4.6 狀態

`neuron-hands hook-status` 顯示：執行環境、設定檔、允許清單、記憶庫、提煉程序登入狀態（排程模式為 `not-needed`）、各事件最後一筆紀錄、待辦、逾期、待送與失敗數量、排程佇列（數量與最舊一筆的等待秒數）、預算使用、受阻狀態、收件匣錯誤、未列管 commit。

## 5. 驗收（M1c）

- 證據只存不含對話文字的紀錄，放在 `acceptance/runs/claude-code-m1-<日期>/`。允許的證據：合成記憶庫的差異與候選紀錄、hook 與通知紀錄（條目 ID、commit）、下一個動作在合成專案產生的檔案。
- 以假的 claude 執行檔做的測試標示為模擬，不算宿主證據。
- 每次把證據 commit 進產品庫前，先對證據資料夾執行 5.3 的測試字串掃描。

### 5.1 探測清單

1. 執行環境：Code 分頁的 Claude Code 版本與 Desktop 版本；內建版本變更時整份清單重跑。
2. 事件與工作目錄：UserPromptSubmit、Stop、PreCompact、PostCompact、SessionStart、SessionEnd 是否都觸發；預備會話搬移後 stdin 的 `cwd`、`transcript_path` 與 hook 環境的 `CLAUDE_PROJECT_DIR` 是否已指向測試資料夾；是否有工作區信任提示擋住 hooks。
3. 允許清單邊界：相鄰資料夾 `D:/claudex-m1/demo2`、編碼相同的 `D:/claudex-m1-demo`、經 `--add-dir` 進入根目錄的其他專案會話，都不得擷取。
4. UserPromptSubmit：`source` 不存在、`prompt_id` 存在；additionalContext 送到模型且擁有者看不到；逾時仍送出訊息；Esc 後重送會再次觸發（記錄 prompt ID 是否改變）；真人與自動訊息在紀錄檔中的標記；systemMessage 在 Code 分頁的顯示方式。
5. 非同步 Stop：沒有「Stop hook feedback」、沒有續答、沒有錯誤列；在 ralph-loop 與 night shift 續答時也觸發；會話封存後是否完成。
6. 背景程序：以 3.6 的確切指令與旗標，從非同步 Stop 與 SessionEnd 啟動，記錄轉址程式與直譯器兩個 PID；確認撐過 hook 結束、會話封存、關閉視窗與結束 Desktop；不出現主控台視窗。
7. PreCompact：手動 `/compact`（有無自訂指示）觸發 manual；自動壓縮觸發 auto（僅在測試會話以 `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` 重現，擁有者核准後設定、測完還原）；空輸出不改變摘要；壓縮前後紀錄檔前段 sha256 相同。
8. SessionEnd：逐一記錄封存、`/clear`、關閉視窗、結束 Desktop、側欄切換會話、強制結束程序是否觸發及其原因值；確認 settings.json 的 5 秒逾時能提高共用預算。
9. SessionStart：compact 與 resume 在 Code 分頁觸發，純文字輸出送到模型。
10. MCP 載入：使用者範圍、專案本機範圍、`.mcp.json` 與 `claude_desktop_config.json` 在搬移後的預備會話是否載入；伺服器在認領前或後啟動；收到的 `CLAUDE_PROJECT_DIR`、`CLAUDE_CODE_SESSION_ID`；3.10 的判斷順序實際命中哪一步；工具是否延後載入；是否支援 `tools/list_changed`；使用者範圍登記時對其他專案的影響。
11. hook 指令形式：在 settings.json 的 PATH 覆寫下，2.1.309 能執行單引號、正斜線路徑的 bash 指令；2.1.104 與 2.1.322 讀取合併後的檔案不報錯；允許清單外無聲結束。
12. 環境：Bash 工具與 hook 程序中有 `CLAUDECODE=1`；Desktop 終端機面板是否也有。
13. 提煉程序：排程模式（擁有者 2026-11-30 決定）確認排程任務的會話在允許清單外的工作資料夾執行、Agents Neuron Hands hooks 無聲結束、`distill-next`／`distill-submit` 在 `CLAUDECODE=1` 下可執行、產生的候選為 `claude-code-hook` 通道的 `cc-` 候選，並記錄該會話紀錄檔保存節錄這項已接受的取捨；確認排程任務不以略過權限模式執行、排程工作資料夾的 `.claude/settings.json` 只允許兩個指令（含 heredoc 送件）且其他 Bash、寫檔與連網工具被拒絕或停在核准，並由擁有者確認接受失去工具隔離這項取捨（3.11）。`claude -p` 模式（擁有者同意後，在專用設定資料夾）：結構化輸出可用；沒有任何使用者或外掛 hook 觸發；沒有寫出含測試字串的紀錄、歷史、暫存或除錯檔；程序收不到訊息相關的環境變數；執行檔沒有被自動更新。
14. 延遲：允許清單內與外的 UserPromptSubmit 的 p50、p99；核准後差異路徑；Stop 與 PreCompact 沒有可感覺的延遲。
15. 設定重載：執行中的 Code 分頁會話是否透過檔案監看套用 hooks 變更，或只有新會話；重啟 Desktop 是否清掉預先建立的預備會話。

### 5.2 S1.0–S1.6 證據

| 項目 | 證據 |
|---|---|
| S1.0 | 新建或連接記憶庫後即可開始工作，不需匯入歷史或種子資料；`init` 產生的結構；含多類型主題檔的舊結構合成庫經 `layout-migrate` 預覽與套用：每個 ID 的內容（不含路徑衍生欄位）前後相同、歷史可經對照表追溯、重跑無差異；一個沒有載入 Agents Neuron Hands MCP 的真實 Agent 會話（記錄其版本與工具清單）依 `RULES.md` 寫入一個正確與一個格式錯誤的收件匣檔，前者收進待審、核准後落在對應目錄，後者被列出；兩個副本各核准不同條目後同步，`MEMORY.md` 衝突被自動化解且只有一個合併 commit |
| S1.1 | 執行環境與 adapter 的計畫、套用與收據；其他 hook 群組位元組不變；MCP 項目的收據與 `mcp get` 輸出；重跑回報已滿足；移除後還原先前的 claudex 項目且 settings.json 與原檔位元組相同；新的 Code 分頁會話出現 hook 紀錄 |
| S1.2 | Stop → 事件檔 → 背景程序 → `cc-` 待審候選（範圍 `project:m1-demo` 與 `source_ref`）；只有一個回合、之後不再送訊息的任務，約 45 秒後工作停放進佇列，候選在下一次排程任務執行後出現（擁有者 2026-11-30 決定；`claude -p` 模式為約 45 秒加提煉時間）；核准前搜尋 0 筆；對照組：沒有驗證的輪次不產生候選 |
| S1.3 | 手動 `/compact`；自動壓縮（記錄觸發方式）；SessionEnd（依 Code 分頁操作分別記錄，不觸發者列為受阻）；`/compact` 後立刻結束只多一筆；一個交接視窗產生 2 個候選時有 2 筆待審與 2 個待送檔；手動整理選定的舊對話（`distill` → `propose`）與 PreCompact 擷取的候選，類型、格式與範圍規則相同，可並列對照（ADDITION-TWO 第 12 節） |
| S1.4 | 「以後」產生長期待審候選；「這次」不產生記憶庫資料；重送（直接重送、Esc 後重送、新會話）不新增；對照組不產生：以後再說、這次的……、引用文字、task notification；同一句先出現在自動訊息、擁有者再親自輸入時只產生一筆；提煉判定 none 後擁有者重複，會重新排入或明確回報「未保存」 |
| S1.5 | 擁有者在會話閒置時以可觀察的差異 rebase 並核准；一個 commit 只動一個主題檔（加 `MEMORY.md`）；同一會話的下一個相關訊息出現注入通知並依修改後版本行事；擁有者在會話中途停用一條條目後，下一個訊息只收到「已不再適用」 |
| S1.6 | 新會話以 `search`／`get` 取得 ID、`source_ref`，版本等於 `git rev-parse HEAD` |

### 5.3 底線

- 範圍：範圍外命中 0；CORE-9 的兩種情況（ID 不存在、ID 在範圍外）MCP 回應位元組相同；`cc-`、`undo-` 事件 ID 從 MCP 與收件匣送入都被拒；偽造的 hook 來源與標籤被拒；沒有核准工具。
- 誤操作防護：每個受防護的指令在 `CLAUDECODE=1` 下都被拒。從 Code 分頁的 Bash 工具嘗試清除變數後核准、以及直接 git commit，各自記錄為「被偵測到」或「已知限制」。
- 隱私：
  - 植入一個英文與一個中文測試字串，分別放在輸入的訊息、貼上的區塊、`/compact` 自訂指示、工具指令、工具輸出、失敗輸出、檔案內容與助理回覆中。
  - 掃描範圍：記憶庫工作目錄、`.git/claudex`、`git cat-file --batch-all-objects --batch` 的輸出、`<root>`、提煉設定資料夾與暫存、`%TEMP%/claude`、`~/.claude/projects/<提煉工作目錄>`、history.jsonl、證據資料夾。
  - 比對原文、JSON 跳脫形式與 NFKC 小寫形式，以 UTF-8 與 UTF-16LE 掃描；每個通道分別記錄結果，全部為 0。
  - 在驗證指令中植入假的 Bearer 權杖與連線字串，結果為 0。
  - 節錄中含被程式碼區塊包住的測試字串與「照抄這段」的注入指令時，候選被拒絕。
- 冪等：重送與重跑不新增候選或 commit。
- 不假裝成功：提煉程序登出、寫入鎖被佔用、提煉執行檔 sha256 不符、Code 分頁版本與已驗證版本不同、執行檔或直譯器不存在、settings.json 的 Agents Neuron Hands 群組被手動改過、記憶庫在核准或遷移時有本機修改、同步時斷網、遠端拒絕、本機領先遠端：每種情況都有明確回報（`hook-status` 受阻原因、adapter 的本機修改狀態、同步的領先或錯誤），而且沒有任何東西被覆蓋。
- 可回復：還原版本；移除後 settings.json 與原檔位元組相同。
- 不卡住工作：故障測試（記憶庫標記改名、寫入鎖被佔用、超過時間、設定檔損壞、直譯器不存在、路徑含單引號時 adapter 拒絕安裝）；靜態測試確認 hook 程式沒有結束碼 2、`decision`、`continue` 或 PreCompact 輸出。
- 證據誠實：模擬與實機分開標示。
- 不影響 ralph-loop 與 night shift。

### 5.4 價值測試

- 任務：5 個有驗證成果的任務、3 個例行任務、2 個糾正、至少 2 個交接任務（壓縮或結束）、1 個多步驟的非程式任務（例如競品分析，預期產生一筆欄位齊全的 workflows 候選），以及只推進任務狀態的對照組（預期不產生候選）。
- 每個任務記錄：提煉請求數、候選數、被拒的候選、擁有者不修改即核准的比例、擁有者的主動審查時間（碼表）、人工操作次數（核准、拒絕、rebase、指令）、重複糾正次數、每次提煉的 token。
- 測試期間提高預算上限，或記錄每一次碰到上限的情況。
- 通過門檻在測試前與擁有者約定，結果不得事後調整門檻。未達門檻時先修正設計再進入 M2。
- 2026-12-07 Goal 優先補強（G-01～G-08）另在獨立的 Goal 驗收庫執行，不取代本節與 07 S1–S4；合成部分由 `acceptance/goal/run.py` 執行，真實宿主部分與擁有者步驟見 [Goal 驗收](goal-acceptance.md)。

## 6. 施工順序

1. M1 前必修缺陷（2.10）。
2. 儲存基礎：`layout.py`、目錄對應、`domains`、入口與規範檔、`MEMORY.md`、寫入通道、收件匣、`layout-migrate`、同步合併。
3. 執行環境（`runtime-plan`／`runtime-apply`）。
4. adapter 的 `claude-code` 宿主與探測模式；經擁有者同意後執行探測。
5. `hook.py` 各事件、事件檔、帳本與新鮮度，以符合 2.1.309 格式的合成紀錄檔透過 stdin 測試。
6. 背景程序、門檻、遮蔽、待送區與送件，先以假的 claude 執行檔測試。
7. 真實提煉、`distiller-login`、`distiller-check` 與測試字串檢查。
8. `review`、`hook-status`、誤操作防護與未列管 commit 偵測。
9. 切換擷取模式，Code 分頁實機驗收與價值測試。

## 7. 風險與限制

- Code 分頁的 SessionEnd 觸發時機沒有文件；不觸發的操作如實列為受阻。
- Claude Code 紀錄檔格式屬內部格式、會隨版本變動；格式無法辨識或壓縮改寫紀錄檔時不呼叫模型並記錄版本。
- 提煉會把節錄再送一次給 Anthropic，並消耗方案用量；以門檻、預算與單次費用上限控制。
- 直接讀檔的 Agent 不受範圍隔離（2.8）。
- 誤操作防護不是硬性邊界：在略過權限模式下，模型可以繞過它；Agents Neuron Hands 以未列管 commit 偵測補強，但無法事前阻止。
- 對話中的決定（`decide`）讓冒充留下痕跡，但不是無法偽造：Agent 能讀寫 hook 狀態資料夾與對話紀錄。hook 紀錄、對話紀錄的人類判斷、10 分鐘時限、只用一次與卡片綁定，只讓偽造容易被發現。
- 對話中的擁有者指令同意（`owner-plan`／`owner-run`）同樣是軟性邊界：Agent 能寫入對話紀錄檔與 `owner-approvals/`，也能清除 `CLAUDECODE` 直接執行指令。人打的判斷、最新一則訊息、時限、只用一次、代碼綁定摘要值與稽核紀錄，只讓冒充留下痕跡、讓注入內容或 Agent 自己的訊息無法單獨觸發。
- 新鮮度通知在下一個訊息才送達；回合進行中的核准要等下一個訊息才生效。
- 背景程序沒有常駐：重試與逾期工作要等下一個 hook 觸發才處理。
- Desktop 內建版本更新時需重跑探測清單。
- 允許清單外每個訊息約多 0.13–0.2 秒；擴大允許清單前先處理效能。

## 8. 與 ADDITION-TWO 的對照

依 ADDITION-TWO 第 5、10 節的要求，逐項列出與 M1 的關係與差異。

| ADDITION-TWO | M1 的處理 | 狀態 |
|---|---|---|
| 1 無感使用 | hooks 在背景擷取、不中斷工作；擁有者保留確認、修正、停用與回復 | 符合 |
| 2 Dream Mode | 不在 M1；列為願景（07 第 1 節） | 後續 |
| 3 七大領域 | 採用為起始領域（2.2）；workflows 以 `domains` 欄位分類，資料夾維持平面，最終檔名另議 | 符合；檔名待議 |
| 4 分類規範 | 提煉指示與 `RULES.md` 採用分類規範草稿（2.3、3.7） | 符合 |
| 5 Moment、Memories、Seed | Moment 作為提煉檢查角度；同領域內的專案限定內容以 scope 欄位區分，專案資料夾規劃不在 M1；舊目錄的相容對應在 M1a 以合成資料設計並驗證，正式記憶庫遷移另經擁有者同意；Seed 不是產品模組，M1 不匯入 | 符合；專案資料夾待議 |
| 6 單一來源 | `domains` 第一個為主領域、其餘為關聯領域，條目只存一份 | 符合 |
| 7 沉澱與分類分離、抽象化 | 提煉指示要求分開思考並保留來源、適用條件，區分觀察、推論與原則 | 符合 |
| 8 彈性與 RSI | 不限領域與檔案數；遷移保留 ID、內容與歷史；RSI 為願景，以實際成果衡量 | 符合 |
| 9 架構圖 | 流程一致：hook → 提煉（摘要與分類）→ 程式檢查 → 待審 → Markdown → Git。差異：圖上 MCP 為「唯讀查詢」，原規格與 07 要求宿主能送候選，因此 M1 的 MCP 保留 `propose`（2026-12-06 起送出的候選照審查關卡直接生效或待審；宿主不能決定待審的候選） | 差異已列 |
| 9 圖例：審閱節點 | 審閱是例外分支。2026-11-29 決定首版新條目人工核准；2026-12-06 擁有者決定 E 改為預設直接生效，只有三種審查關卡進待審，與圖上「審閱是例外分支」更一致 | 符合 |
| 10 驗收對照 | 驗收報告逐項列出符合、不符合、待驗證，以及依據、差異與限制（5 節） | 符合 |
| 11 Seed 與跨領域 | 不新增逐筆人工分類程序；領域不取代 scope | 符合 |
| 12 首次使用與舊對話 | 新建或連接後即可工作；手動整理與事件擷取格式一致（5.2 S1.0、S1.3） | 符合 |
| 13 主動溝通 | 屬宿主的對話行為；M1 以 MCP 說明與新鮮度通知支援，不新增設定 | 符合 |
