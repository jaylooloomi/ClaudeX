# 規格差異核對報告（2026-11-29）

依 [ADDITION-RECONCILIATION.md](../ADDITION-RECONCILIATION.md) 逐項核對。只讀核對，未修改任何程式、權限或原始規格。

- 基準：main `70a44c5`（使用者指定的 `fa6ae90` 之後只多了 ADDITION-TWO 第 14 節與核對文件本身）。產品程式最後一次變更是 `6747604`。
- 分支 `m1a-storage-foundation` 另有一個未合併的提交 `f12ea34`（07 與 M1 設計對齊 ADDITION-TWO 的七大領域），只在它會改變判定時註明。
- 方法：4 位核對員分組查證，再由 4 位驗證員逐列反駁引用與判定。共 86 列，驗證員推翻 7 列，已採用其結論並在該列註明。
- 證據類型：【程式】【測試／驗收】【提交】【原規劃】（01–06、README 舊段落）【後續決策】（07、ADDITION-DIFF、ADDITION-TWO、M1 設計）【本次實測】（以合成記憶庫在本機暫存區執行）。私人記憶庫 `D:/git/ClaudeX-Memory-v1` 只核對結構，未讀內容。
- 範圍外：核對期間 main 又新增 [NON-FUNCTIONAL-REQUIREMENTS.md](../NON-FUNCTIONAL-REQUIREMENTS.md)（`1386dcb`、`a7efa8e`）與 [PRODUCT-SCOPE-AND-SUCCESS.md](../PRODUCT-SCOPE-AND-SUCCESS.md)（`5338203`），不在本報告的基準內，另行核對。
- 附註：同一時段在暫存區進行的 M1 前置實作（Part A 的 11 項缺陷修正、第 0 波共用基礎）尚未進入正式 repo，不列為已完成。

## 摘要

| 狀態 | 列數 |
|---|---|
| 已符合 | 21 |
| 部分符合 | 45 |
| 尚未完成 | 11 |
| 待驗證 | 5 |
| 規格衝突 | 4 |

### 需要擁有者裁定的事項

| 編號 | 問題 | 建議 |
|---|---|---|
| 1a | 07 對 01–06 與 ADDITION-DIFF 宣告優先，但 07 與 ADDITION-TWO、ADDITION-RECONCILIATION 之間沒有任何先後；ADDITION-TWO 仍稱 01–06 為「既有版本基準」 | 在 07 寫明：兩份追加文件與核對文件是討論與核對紀錄；影響首版的已確認方向由 07 吸收，首版完成以 07 的 S1–S4 為準；未吸收部分屬願景或後續 |
| 1g、4c2 | main 上的 M1 設計仍用 ADDITION-DIFF 的六個候選領域；ADDITION-TWO 與分類草案用七大領域 | 合併 `f12ea34`，採用七大領域 |
| 7f | 分類草案的四個呈現群組只涵蓋 preference、三種規則、lesson、method；M1 設計把其餘六種類型也分進四個資料夾，其中 project-context、progress 屬專案限定 | 維持 M1 的類型到目錄對應：background 依 01 解讀為「個人背景」放 preferences/；template 放 workflows/；decision、project-context、progress、resource 放 experiences/<領域>/，以 scope 區分專案；專案資料夾列後續。在分類草案註明呈現群組不決定資料夾 |
| 1n | ADDITION-TWO 第 14 節九項體驗驗收「未測不得標通過」，但沒說是否屬首版門檻；07 的 S1–S4 不含第 12、14 節 | 第 12 節已由 `f12ea34` 併入 S1.0、S1.3；第 14 節九項以 M4 真人實測與首版之後的體驗驗收對照，已被 S1–S4 涵蓋的部分以 S 項證據計；Dream Mode 屬後續 |
| 1b | 缺口清單仍把 CORE-7 列為「需要擁有者決定」，但 M1 設計第 0 節已記錄「首版每條人工核准」 | 把缺口清單的 CORE-7 改為指向 M1 設計第 0 節，結案 |

### 記憶分類與既有資料結構的相容性（第 C 列）

- 今天能原樣存進現有條目的：標題（title）、類型（type；待釐清用 unclassified）、範圍（scope）、來源（source_ref、source_kind）。
- 今天存不進去的：主領域與關聯領域（沒有欄位；加 domains 會被現行驗證拒絕，【本次實測】已重現）、分類理由（沒有對應欄位）。
- 建議處置不是欄位，而是對應到送件行為：新增候選（新 ID → pending）、補充或修正（同 ID 帶 base → pending）、重複（由 ClaudeX 比對後回 duplicate）、待釐清（ambiguous 或 unclassified → pending，擁有者可退回）、不保留（不送件或擁有者拒絕）、單次例外（intent once → task-only）。
- 不建議用 tags 前綴暫代領域（沒有驗證、不能過濾），也不能用 scope 表示領域（scope 是授權邊界）。M1a 計畫新增選填的 domains 欄位：既有條目不受影響，但第一筆含 domains 的條目被核准或同步前，所有裝置與宿主都要先升級。

### 已完成、不需重做

十二種類型與 unclassified 的處理、候選與正式資料的界線（待審不進檢索）、CLI 作為不需 MCP 的路徑、MCP 沒有核准工具、穩定 ID 機制、首次使用不強制匯入（新建、連接、匯入三入口）、Initial Seed Memory 不是產品模組，以及 07 已裁定的首發宿主、平台範圍與 Codex 桌面自動沉澱範圍（1d、1e、1f）。詳見各列。

### 尚未完成

七大領域的實作（4c）、專案目錄（4d）、既有庫遷移（4e）、無 MCP 的收件匣寫入（5d）、繞過 ClaudeX 直接提交的偵測（5g）、README 索引缺漏（10b）、產品 repo 的目錄圖（10e）、Claude Code 接入與實機驗收（6a）、四個 hook 事件的自動沉澱（6b）、07 中與宿主和事件相關的情境（6h）、Dream Mode（9b）。

### 對 M1 平行開發的影響

- 第 1、2、3 條線（記憶庫路徑、檢索與 MCP、記憶庫結構與遷移）要等 1g 與 7f 定案，否則目錄與領域名稱可能返工。
- 第 4 條線（收件匣）與 1k 的裁定一致，可以照設計做。
- 第 5、6 條線（執行環境與會話判斷、hooks 與提煉）不受這些衝突影響。
- 文件同步（10b、10e、3k 等）列入整合波次。

## 逐項結果

### 第 1 項｜07、01–06 與兩份 Addition 的權威與衝突處理

#### 1a｜規格衝突｜權威順序：07 的優先條款 vs ADDITION-TWO、ADDITION-RECONCILIATION 的「不覆蓋」聲明

- 依據：
  - 【後續決策】07-final-goal.md:3「與 01–06 衝突時以本文件為準，01–06 原文保留」；需求矩陣「不再單獨決定首版是否完成」；ADDITION-DIFF 的「不修改…」「不啟動修改或遷移」說法「自此由本文件第 2–3 節與 M1 設計取代」
  - 【後續決策】ADDITION-TWO.md:3「獨立討論紀錄，不修改既有規格、程式、驗收基準或 ADDITION-DIFF.md」；:84「原始規格仍為既有版本基準」；:126、:140「原始規格及既有程式不修改」；全文沒有提到 07
  - 【後續決策】ADDITION-RECONCILIATION.md:3「不覆蓋原規格或兩份追加文件」；:7 讀取範圍「README.md、01–07 原始及後續規格」；:16「未決衝突不得視為已解」
  - 【提交】c41b42f（07、gaps、m1-design，20:25）的親代是 98569b4，與 ADDITION-TWO 的 e9404b0…e2d845f 平行撰寫；2c75041（20:53）是無衝突合併，沒有任何協調修改；之後的 fa6ae90（§14，21:01）與 70a44c5（21:08）也沒有裁定 07 與 ADDITION-TWO 的先後
  - 【原規劃】TODO.md:14「較晚明確決策優先」；PROGRESS.md:14「後來的規格優先」（原本用於判讀 01–06）
  - 【未合併】f12ea34 在 07:3 加入「ADDITION-TWO 已確認的方向中，影響首版的部分（七大領域、分類規範、首次使用體驗）併入第 2–3 節；Dream Mode 列入願景」
- 差異：07 只對 01–06 與 ADDITION-DIFF 宣告優先。07 與 ADDITION-TWO 在 main 上沒有任何先後順序，也互不引用。ADDITION-TWO 仍稱 01–06 為「既有版本基準」，07 則把首版完成定義移到自己的 S1–S4，兩者對「基準」的說法相反。ADDITION-RECONCILIATION 把 07 列入讀取範圍，但同樣聲明不覆蓋任何文件，也沒有裁定先後。07 與 ADDITION-TWO 是平行分支寫成，且 ADDITION-TWO 自稱不覆蓋，所以 TODO.md 的「較晚決策優先」也無法直接套用。1c、1g、1i、1n 都因此缺少裁定依據。
- 限制：只依 main 70a44c5 判定。f12ea34 若合併，可解決大部分問題（由 07 吸收 ADDITION-TWO 中影響首版的部分），但它早於 §14，不涵蓋九項旅程。要結案，需擁有者在 07（或新的權威索引）明定 07、ADDITION-TWO 與 ADDITION-RECONCILIATION 的先後。

#### 1b｜部分符合｜新條目核准：07／M1 設計「首版每條人工核准」vs 01/03/04/06「例行低風險更新預設自動」

- 依據：
  - 【原規劃】01-requirements.md:6「明確低風險更新自動處理，無法判斷者才待確認」、:11「例行更新自動處理」、:23「免逐筆例行確認」
  - 【原規劃】03-memory-and-git.md:19、:64「例行且明確的低風險更新預設自動，不再逐筆詢問本人」、:65「具體授權邊界…待細化；不把此產品設計決策等同允許現有工具徑自執行」、:97 方案 B「其餘維持一般記憶，不逐筆要求人工確認」；04-integrations.md:25；06-v1-acceptance.md:51、:56
  - 【後續決策】07-final-goal.md:85「正式記憶只經擁有者核准，或符合擁有者預先以 authorize 設定的條件並有獨立驗證收據時才寫入」；:12「首版已有擁有者預先授權的窄範圍版本」
  - 【後續決策】docs/m1-design.md:10（§0 擁有者決定）「新條目核准｜首版每條人工核准；審查可批次進行。自動提升維持現有的窄範圍（authorize 加獨立驗證收據）」
  - 【後續決策】docs/gaps-2026-11-29.md:92 CORE-7「需要擁有者決定」：「程式對新條目一律人工核准，07 照程式寫…決定首版維持人工核准，或擴大自動提升範圍」（與 m1-design §0 同屬 c41b42f，至今未關閉）
  - 【程式】claudex/pool.py:390（_auto 遇到沒有 original 的新條目即 return False）、:612-613（authorize 要求 existing reviewed ID）
  - 【測試／驗收】docs/traceability.md:31（實作時把方案 B 解讀為：待審候選走人工流程，明確低風險修正另驗）；docs/requirements.csv:23 POOL-22「長期及低風險自主提升｜驗收通過」
  - 【本次實測】work-items12/approval_probe.out.txt 第 11、14 行：對新 ID 的 authorize 被拒；新條目即使 intent=long-term 仍為 pending
- 【2026-12-06 更新】[擁有者決定 E](owner-decisions-2026-12-06.md) 取代這條限制：候選預設直接生效，只有命中三種審查關卡（密鑰／個資／像指令、與既有衝突、外部來源）才待擁有者決定；`authorize` 收據不再是生效條件。見 [docs/pool.md](pool.md#review-gates)。
- 差異：擁有者的決定已記錄（m1-design §0），也寫入 07 底線；07 對 01–06 有優先權，程式行為一致。所以首版規則是：新條目一律人工核准，只有已核准條目的修正可經 authorize 加獨立收據自動提升。但同一提交的缺口清單仍把 CORE-7 列為「需要擁有者決定」，兩份現行文件互相矛盾。01/03/04/06 原文依 07:3 保留，沒有加註；03 方案 B「其餘維持一般記憶」的兩層概念，在 07 與程式中都沒有對應。
- 限制：07 只裁定首版，願景層仍有「全面的自我改進與自動提升」（07:12）。此決策會增加擁有者的審查時間（gaps:92），對北極星指標的影響尚未量測。只要把 CORE-7 更新為指向 m1-design §0，即可收斂。

#### 1c｜部分符合｜審閱節點：ADDITION-TWO §9 圖例與 §10 說它是「例外分支、非所有分類必經」vs 07／M1「新條目每條人工核准」

- 依據：
  - 【後續決策】ADDITION-TWO.md:80（c19671e）「圖中的使用者授權／審閱表示原規格既有的例外分支…不表示所有分類結果或例行整理都須逐筆人工確認。應沿用原始規格與實作既有的候選、證據驗證、審查及授權規則；此圖不得解讀為取消既有核准條件」
  - 【後續決策】ADDITION-TWO.md:93「使用者審閱｜可檢視與例外處理，非所有分類必經節點｜既有候選與審查規則的符合性；有疑義不得靜默覆蓋」
  - 【後續決策】docs/images/claudex-architecture.png 的事件流把「使用者授權審閱」畫在主流程上，位於格式與重複檢查之後、Markdown 儲存之前
  - 【後續決策】07-final-goal.md:85；docs/m1-design.md:10、:69（RULES.md「正式記憶只經擁有者核准」）、:99（收件匣候選一律人工核准）
  - 【程式】claudex/pool.py:388-434、:588-589（新條目只能由 owner 經 preview／approve 寫入）
  - 【未合併】f12ea34 的 docs/m1-design.md §8「9 圖例：審閱節點｜審閱是例外分支；首版新條目人工核准是擁有者 2026-11-29 的決定（沿用既有實作規則）…｜符合」
- 差異：ADDITION-TWO 的操作規則（沿用既有審查與授權、不得取消核准條件）與 07 一致。但它把審閱定性為「原規格既有的例外分支」，同時指向「原始規格與實作既有」兩套規則，而這兩套本身就不同：01/03 是例行更新自動、審查只處理例外；程式則規定新條目必審。07 已為首版選了程式的規則，可是 ADDITION-TWO 與 07 互不引用。另一種讀法是把 ADDITION-TWO 的「審閱」當成可選的檢視，與「審查／核准」不同，但 main 上沒有文字確認這種讀法。架構圖本身把審閱畫成必經步驟，反而與 07 一致、與圖例的說法相反。
- 限制：不影響程式行為（見 2c、2d）。只有未合併的 f12ea34 提出協調，而且它把「例外分支」與「每條人工核准」並列，仍需擁有者確認。
- 驗證員更正：原判「規格衝突」改為「部分符合」。ADDITION-TWO:80 明文寫「應沿用原始規格與實作既有的候選、證據驗證、審查及授權規則；此圖不得解讀為取消既有核准條件」。實作既有的規則就是新條目必須由擁有者核准（pool.py:390、:588-589），這正是 07:85 與 m1-design §0 的首版規則。ADDITION-TWO:80 的「不表示所有分類結果或例行整理都須逐筆人工確認」是否定「全部都要」，這在 07 下字面上成立：重複內容會自動判為 duplicate（pool.py:464-471），intent=once 只得到 task-only（:463），已授權條目的修正可經 authorize 加收據自動提升（:388-434）。ADDITION-TWO:93 的「非所有分類必經節點」也是同樣情況。剩下的差異只有兩點。第一，「例外分支」這個說法沿用 01/03「例行更新自動處理」的模型，與首版新條目每條人工核准不同。這正是 1b／CORE-7 的同一個分歧，m1-design §0 已經就首版作出決定；checker 對 1b 判「部分符合」，同一個問題在 1c 卻判得更重，前後不一致。第二，main 上兩份文件互不引用，明文對照只存在於未合併的 f12ea34。依 checker 自訂的分級（實質相容但缺明文連結＝部分符合），應改為「部分符合」。只有當擁有者的本意是用 ADDITION-TWO 恢復 03 對新條目的自動處理時，才會構成衝突，但那屬於 1b 的範圍。此項不影響程式行為。

#### 1d｜已符合｜首發宿主：07 四個宿主（Claude Code 為主力）vs README／01／04／06 三個宿主、Claude Code hooks 另列

- 依據：
  - 【後續決策】07-final-goal.md:18「首發由三個增為四個，Claude Code 為主力，四者都須在 Windows 實機通過」、:20-25 宿主表、:39「Claude Code hooks：列為首版必要」、:72（S3.2 還原四個宿主設定，含 Claude Code 的 MCP 與 hooks）
  - 【原規劃】README.md:28「首發目標：Claude（先以 Claude Desktop 驗證）、Codex、Antigravity。Claude Code 的 hooks 是獨立相容性項」（README.md:21 標明以下是「原始產品規格與當時的規劃狀態」）
  - 【原規劃】01-requirements.md:10「允許三個首發宿主提出候選」；04-integrations.md:15「Claude Code（獨立驗證）｜不替代 Desktop；若配置納入」；06-v1-acceptance.md:8、:24、:44
  - 【測試／驗收】docs/requirements.csv:100 FUT-07「Code hook 首版取捨另定｜待定」；docs/acceptance.md:45「Claude Code｜相容性待定，VM 無 CLI」
  - 【後續決策】docs/gaps-2026-11-29.md:90（矩陣尚未依 07 更新、沒有 Claude Code 的列）、:14-15（Claude Code adapter 與 hooks 未實作）
  - 【程式】claudex/restore.py:19 的 HOSTS 只有 codex、claude-desktop、antigravity；claudex/*.py 沒有任何 hook 程式
- 差異：07 明文寫「由三個增為四個」，並裁定 06 的 Claude Code hooks 未決項，對 01–06 有優先權；README 該段已自標為歷史規劃。仍有文件未同步：矩陣 FUT-07 仍是「待定」，驗收報告的宿主表仍寫「相容性待定」。不過 07:3 已把矩陣降為證據追溯用途，gaps:90 也已列為待更新。
- 限制：「已符合」只表示這個規格衝突已有決策。實作與驗收都還沒開始：沒有 claude-code adapter，沒有 hooks，Claude Code 的實機證據為零。

#### 1e｜已符合｜06「尚待決定」（最低版本、Windows／macOS 矩陣、保留期限、HTTP）vs 07 §2 的裁定（首版只支援 Windows）

- 依據：
  - 【原規劃】06-v1-acceptance.md:24「三個宿主的首發最低版本及 Windows／macOS 支援矩陣；私有原始資料的保留期限；是否在 v1 加上 Claude Code hook 實作；後續跨機即時查詢何時值得上 HTTP」
  - 【後續決策】07-final-goal.md:17「平台：Windows，含乾淨 Windows 還原」；:34-40 逐項處理（最低版本以實際驗收通過者為準；首版只支援 Windows；保留期限維持現況、列後續；hooks 為首版必要；HTTP 維持後續）；:32 macOS、Linux 列後續
  - 【測試／驗收】docs/requirements.csv:100 FUT-07、:101 FUT-08 仍為「待定」
  - 【後續決策】docs/gaps-2026-11-29.md:90（矩陣待依 07 重新分類）、:104（macOS 列在願景缺口）
- 差異：07 逐項裁定了 06 的未決清單，且有優先權，規格文字上已沒有未決衝突。矩陣 FUT-07、FUT-08 尚未同步，屬於 gaps:90 已列出的文件過時項。
- 限制：只代表範圍已定。乾淨 Windows 換機仍未驗證（requirements.csv:66 RESTORE-10「部分已測」；gaps:44）。

#### 1f｜已符合｜自動沉澱範圍：07「首版只做 Claude Code、Codex 桌面自動沉澱不列必要」vs 04／06 的 Windows 桌面補充驗收，以及 01/03 依宿主事件自動沉澱

- 依據：
  - 【後續決策】07-final-goal.md:27「其他宿主採手動沉澱：distill → Agent 提煉 → propose。Codex 桌面自動沉澱不列首版必要，未通過不得宣稱支援」
  - 【原規劃】06-v1-acceptance.md:60-66（41d0cca，11-29 15:07）第 3 項要求在 Codex 桌面核對 Stop、PreCompact、UserPromptSubmit；04-integrations.md:32；docs/codex-desktop-distillation.md:24-34
  - 【原規劃】01-requirements.md:23；03-memory-and-git.md:62（依宿主可驗證的事件自動沉澱）
  - 【測試／驗收】docs/requirements.csv:71 HOST-05 的驗收條件仍含「指定 Windows Codex 桌面須逐項核對真實 Stop、PreCompact…」（部分已測）；docs/acceptance.md:43 桌面隨附 App Server 的隔離試驗寫「完成、壓縮前和糾正通過」
  - 【後續決策】docs/gaps-2026-11-29.md:78 ACC-7（實際用的是測試用 hook，應改寫為「隔離後端以測試 hook 通過」）
- 差異：07 較晚寫成，且對 01–06 有優先權，已明確把 Codex 桌面自動沉澱移出首版必要項目。06 的桌面補充驗收仍保留，但只是測試程序，不是首版門檻。殘留問題：矩陣 HOST-05 的驗收條件仍列著 Codex 桌面；驗收報告 :43 的「通過」字樣與 07「未通過不得宣稱支援」有落差，gaps ACC-7 已列為待改。
- 限制：Codex 桌面日常介面從掛鉤到送件仍未驗證（codex-desktop-distillation.md:41）；ClaudeX 產品本身沒有 hook 程式（gaps:15）。

#### 1g｜規格衝突｜領域清單與檔案粒度：ADDITION-DIFF 的六個候選檔 vs ADDITION-TWO 的七大領域 vs 07／M1 設計

- 依據：
  - 【後續決策】ADDITION-DIFF.md:11-18 候選檔名 experiences/business.md、coding.md、css.md、design.md、idea.md、testing.md（「不代表已實作」）；:20 粒度與映射「仍待後續討論」
  - 【後續決策】ADDITION-TWO.md:19-29 七大領域 Engineering、Research、Product、Market、Business、Management、Operations；:31「最終檔案命名、映射和遷移另行討論」；:47 專案限定內容可規劃各自資料夾；:56 主領域加關聯領域；agent-skills/_drafts/memory-classification/SKILL.md:33 同樣採七大領域
  - 【後續決策】07-final-goal.md:29 寫 experiences/<領域>/<主題>.md，未列領域名稱；docs/m1-design.md:14（§0 擁有者決定：領域資料夾加主題檔）、:53-54「起始領域：business、coding、css、design、idea、testing、general」
  - 【程式】claudex/pool.py:24-25 的 REQUIRED／OPTIONAL 沒有 domains；claudex/mcp.py:28-46 的條目結構也沒有
  - 【本次實測】work-items12/approval_probe.out.txt 第 23 行：帶 domains 的候選被拒（unknown or missing entry fields）
  - 【環境】D:/git/ClaudeX-Memory-v1 只有 MEMORY.md 與 rules/collaboration.md（只核對結構）
  - 【未合併】f12ea34 把 07:29 與 m1-design §2.2 改成七大領域，並寫明 workflows 以 domains 欄位分類、專案資料夾不在 M1
- 差異：main 上的 M1 設計沿用 ADDITION-DIFF 的六個候選名稱再加 general；ADDITION-TWO 與分類草案則用七大領域。兩者都標為已確認、平行寫成，main 上沒有裁定（見 1a）。粒度方面，m1-design §0 的「領域資料夾加主題檔」已是擁有者決定，與 03 決策 10「每主題一檔」及 ADDITION-TWO:68「維持按主題分檔」相容，並取代了 ADDITION-DIFF 的每領域一檔。ADDITION-TWO 提到的專案資料夾規劃，在 main 上沒有處理。
- 限制：兩種清單都沒有實作，現有資料也沒有分領域。類型到目錄的對應與專案資料夾細節，交由第 4、7 項處理。要結案，需合併 f12ea34，或由擁有者另行決定領域清單。

#### 1h｜部分符合｜架構圖「MCP（選配：唯讀查詢）」vs 02／04／07 與程式中的 MCP propose

- 依據：
  - 【後續決策】docs/images/claudex-architecture.png：「MCP Server（選配：唯讀查詢）」；元件 4「選擇性提供唯讀查詢，讓需求端以受控方式查詢 Markdown 記憶庫內容」
  - 【後續決策】ADDITION-TWO.md:74「屬設計草案，非新增實作或驗收依據，既有規格不因此變動」；:90「MCP（選配）…不把設計宣稱為已實作」；:96「若圖、追加文件與既有實作發生衝突，明列差異及影響」
  - 【原規劃】02-architecture.md:5「MCP（本機 stdio：讀正式條目、送候選）」；04-integrations.md:4「查正式記憶、提交候選…MCP 不開放直接核准」、:30「個人記憶可以唯讀接入，模型只取得 search、get」
  - 【後續決策】07-final-goal.md:22-25（各宿主「查詢、送件」）、:63 S2.2「三者各送一筆新候選並停在待審」、:85；docs/m1-design.md:338「工具：search、get、propose，沒有核准」
  - 【程式】claudex/mcp.py:47-67（search、get、propose）、:108（--read-only 時移除 propose）
  - 【測試／驗收】tests/test_interface.py test_real_stdio_errors_permissions_and_restart（:69 可寫模式三個工具、:80 唯讀模式兩個工具）；docs/requirements.csv:68 HOST-02「驗收通過」；docs/acceptance.md:42 Codex 桌面以唯讀 search、get 通過查詢
  - 【未合併】f12ea34 m1-design §8「9 架構圖｜…差異：圖上 MCP 為『唯讀查詢』，原規格與 07 要求宿主能送候選，因此 M1 的 MCP 保留 propose」
- 差異：唯讀是程式已支援的一種接入模式（04:30、--read-only）。但圖把 MCP 整體標成唯讀，與 07 要求 Claude Desktop 聊天等宿主經 MCP 送件不符。依 ADDITION-TWO:74，圖不改變既有規格，所以有效規則仍是「MCP 可 propose、沒有核准」。不過 ADDITION-TWO:96 要求的差異說明，只存在於未合併的 f12ea34。
- 限制：圖檔沒有修改。若擁有者其實要 MCP 一律唯讀，就會與 07 S2.2 直接衝突，需要另作決定。

#### 1i｜部分符合｜遷移：ADDITION-TWO §5「不能直接遷移既有庫」vs 07 S1.0 與 M1 設計的 layout-migrate

- 依據：
  - 【後續決策】ADDITION-TWO.md:47（b6b2e11，19:51）「實際路徑與現有 memory/<topic>.md、rules/<topic>.md 的相容映射尚待設計及驗證，不能直接遷移既有庫」；:52「不執行匯入、遷移、部署或啟動流程」；:31「最終檔案命名、映射和遷移另行討論」
  - 【後續決策】07-final-goal.md:3（取代 ADDITION-DIFF 的「不啟動修改或遷移」）、:50「舊結構的合成記憶庫經預覽後遷移到新目錄；條目 ID、內容與 Git 歷史可追溯，重跑無變更」
  - 【後續決策】docs/m1-design.md:27「擁有者的 D:/git/ClaudeX-Memory-v1 不在 M1 範圍內，日後遷移另行徵求同意」；:101-108 layout-migrate：先預覽、以預覽摘要核准、過渡期規則
  - 【程式】claudex/cli.py:13-21 沒有 layout-migrate；claudex/pool.py:159-161 只寫 rules/ 或 memory/
  - 【環境】D:/git/ClaudeX-Memory-v1：.claudex-memory、MEMORY.md、rules/collaboration.md，2 個 commit，沒有 remote，.git/claudex/pool 有 7 個事件檔（只核對結構）
  - 【未合併】f12ea34 m1-design §8 第 5 列「舊目錄的相容對應在 M1a 以合成資料設計並驗證，正式記憶庫遷移另經擁有者同意」
- 差異：實質上相容：M1 只遷移合成庫，需預覽與核准；正式庫被排除，遷移需另行同意。這符合「不能直接遷移既有庫」與「先設計、驗證相容映射」。尚未收斂的部分：ADDITION-TWO 說映射與檔名另行討論，07／m1-design（平行撰寫、未引用 ADDITION-TWO）卻已決定映射，且映射中的領域名稱受 1g 影響。main 上沒有任何文字把兩邊連起來。
- 限制：遷移功能還不存在，正式庫仍是舊結構，沒有被遷移。

#### 1j｜已符合｜ADDITION-DIFF「不修改原規格、既有實作或驗收基準」「不啟動修改或遷移」vs 07 併入 ADDITION-DIFF 01–04

- 依據：
  - 【後續決策】ADDITION-DIFF.md:3「不修改原規格、既有實作或既有驗收基準」；:20「此文件不啟動修改或遷移」；:30、:42 同義
  - 【後續決策】07-final-goal.md:3「同日稍後依擁有者決定併入 ADDITION-DIFF 01–04…自此由本文件第 2–3 節與 M1 設計取代」；:29-30
  - 【後續決策】docs/m1-design.md:12（§0「ADDITION-DIFF｜01–04 全部併入 M1；新目錄結構在 M1 一起完成」）；docs/gaps-2026-11-29.md:3
  - 【提交】2c75041 由擁有者帳號（ArthurWang）合併 PR #1
- 差異：07 明文取代 ADDITION-DIFF 的限制條款，有擁有者決定表與 PR 合併佐證，已經決定。ADDITION-DIFF.md 本身沒有反向註記，只讀這份檔案的人仍會看到「不修改」。ADDITION-TWO.md:3 稱不修改 ADDITION-DIFF.md，但沒有否定 07 的取代。
- 限制：這只決定了範圍。ADDITION-DIFF 01–04 的實作（新目錄、RULES.md、收件匣）都還沒開始。

#### 1k｜已符合｜沒有 MCP 時的寫入：ADDITION-DIFF 03「直接依規範操作（含 CRUD）」vs 07／M1「寫入一律進 inbox/，收件匣候選一律人工核准」

- 依據：
  - 【後續決策】ADDITION-DIFF.md:25「Rule…定義搜尋、分類、CRUD、去重、更新與沉澱的語意，兩種操作方式需遵循相同規則」；:27「可由具備合法檔案讀寫能力的 Agent 直接依規範操作」
  - 【後續決策】07-final-goal.md:30「MCP 為選配（ADDITION-DIFF 03）…寫入一律放進 inbox/，由 ClaudeX 以相同檢查收進待審。沒有寫入權限時不得宣稱已更新」；:51
  - 【後續決策】docs/m1-design.md:13（§0）、:66（RULES.md「一律寫成收件匣候選…不直接修改正式檔」）、:99「收件匣候選一律人工核准，不走自動提升」、:172
  - 【程式】claudex/cli.py:13-21 沒有收件匣或 review 指令
- 差異：ADDITION-DIFF 的「直接依規範操作」可能被讀成可以直接改正式 Markdown。07 明文引用 ADDITION-DIFF 03，並限定為只能寫候選、經相同檢查、由人工核准；07:3 也取代了 ADDITION-DIFF 的條款。已經決定，而且方向是保留核准要求。
- 限制：收件匣尚未實作；直接讀寫正式檔不受程式約束（m1-design:505）。

#### 1l｜部分符合｜讀取範圍：07「直接讀檔看得到整個庫」與 M1 根目錄 MEMORY.md vs 03／06 的範圍化索引與 POOL-08 驗收

- 依據：
  - 【原規劃】03-memory-and-git.md:105「索引本身亦遵守範圍及權限，不暴露未授權記憶」；01-requirements.md:14、:38；06-v1-acceptance.md:18
  - 【測試／驗收】docs/requirements.csv:9 POOL-08「索引不洩跨 scope 摘要｜驗收通過」；docs/traceability.md:164-171（因「跨 scope 共用一份含私人摘要的目錄會暴露條目資料」，根目錄 MEMORY.md 只保留固定入口，摘要按 scope 另行產生）
  - 【程式】claudex/repository.py:247-249（init 只寫入固定的入口文字）
  - 【後續決策】07-final-goal.md:31「直接讀檔的 Agent 看得到整個記憶庫，範圍只靠規範約束；需要硬性隔離的權限邊界…使用不同的記憶庫。透過 ClaudeX 的正式查詢照舊依範圍隔離」
  - 【後續決策】docs/m1-design.md:74「只列 status 為 active 的條目，每條列 ID、標題、範圍、主領域」（每次核准時在同一 commit 重新產生）、:121-124、:504
- 差異：07:31 明確接受直接讀檔不受範圍隔離，並以分庫處理硬性邊界；這是已記錄的決策，且對 01–06 有優先權。但 M1 設計把跨範圍的條目標題清單放進根目錄 MEMORY.md 並隨 Git 同步，正好推翻 POOL-08 當初通過所依據的設計。M1 設計、缺口清單與矩陣都沒有標出這個反轉。【2026-12-06 更新】[擁有者決定 C](owner-decisions-2026-12-06.md#c-單一記憶庫)：一個人只用一個記憶庫，工作與生活用範圍區分；分庫不再是預設做法。
- 限制：目前程式仍是範圍化索引；細節由第 5 項核對。

#### 1m｜已符合｜審查時的 base 規則：03「base 已變即停止提交」vs M1 設計 §4.5「以條目為單位、摘要不含 HEAD」

- 依據：
  - 【原規劃】03-memory-and-git.md:23「顯示 base commit、目前版與候選差異，再批准具體版本；若 base 已變或有衝突，停止提交，呈現三方差異供人選擇」
  - 【程式】claudex/pool.py:309-317（預覽摘要含 base、current）、:345-346「base changed; review three-way diff and explicitly rebase」
  - 【測試／驗收】tests/test_pool.py test_pinned_review_dirty_conflict_and_interruption；docs/requirements.csv:16 POOL-15「base 已變時拒絕舊核准」
  - 【後續決策】docs/m1-design.md:411「審查摘要涵蓋候選內容與當時顯示的有效條目，不含 HEAD」、:413（條目未變才自動 rebase 並核准）、:414（條目已變則停下，顯示三方差異）、:415「03『base 已變』改以條目為單位判斷」
- 差異：M1 設計明文指出它要改的 03 規則，並保留擁有者逐筆決定與條目層級的衝突停止。這是已記錄的設計決策（m1-design:3 寫明與擁有者逐段確認；07:3 指向 M1 設計）。
- 限制：尚未實作。實作時，POOL-13、POOL-15 與 test_pinned_review_dirty_conflict_and_interruption 的驗收基準需同步改寫。

#### 1n｜待驗證｜首版驗收基準：07 S1–S4 vs ADDITION-TWO §12 核對清單、§14 九項體驗驗收與「依 06 進行」

- 依據：
  - 【後續決策】07-final-goal.md:44「S1–S4 全數通過且第 4 節底線成立，首版才算完成」；:3 矩陣不再單獨決定首版
  - 【後續決策】ADDITION-TWO.md:108-114 §12 的五項核對；:116「既有相容性測試依原 06-v1-acceptance.md 進行，未重跑」；:126「逐項提供實際證據，未測不得標通過」；:128-138 九項旅程（第 6 項含 Dream Mode）；:140「本節只確立產品體驗及驗收閱讀方向」
  - 【後續決策】07-final-goal.md:12、:32（空閒／夜間整理列在願景，不計入首版）；ADDITION-TWO.md:17「尚未設定任何實際背景排程」
  - 【未合併】f12ea34（20:57）把 §12 的首次使用與手動整理格式併入 S1.0、S1.3，但它早於 §14（fa6ae90，21:01）
- 差異：ADDITION-TWO §14 設立了「未測不得標通過」的九項體驗驗收，卻沒有說明它是否屬於首版完成條件；07 的首版定義既不含 §12，也不含 §14。若 §14 屬首版門檻，第 6 項的 Dream Mode 就會碰到 07「不計首版」的界線；若不屬，就應標為首版之後的體驗驗收。另外，ADDITION-TWO:116 以 06 為相容性測試基準，而 07 已用 S1–S4 取代 06 的完成判定。
- 限制：兩者的關係不明，所以不判為衝突，也不判為符合。要結案，需擁有者在 07（或延伸後合併的 f12ea34）寫明 §12、§14 與 S1–S4 的關係。

#### 1o｜已符合｜成效驗收門檻：06「依實際結果建立合理門檻」vs 07 §5 事先固定的擁有者真人實測條件

- 依據：
  - 【原規劃】06-v1-acceptance.md:58「以使用與不使用 ClaudeX 的同等合成任務比較…依實際結果建立合理門檻」
  - 【後續決策】07-final-goal.md:93-104（2 組配對、順序對調、碼表計時；兩組都必須同時滿足：通過同一份驗收清單、主動注意力較少、既有規則零重複糾正）；:9-11 北極星與輔助指標（併入 ADDITION-DIFF.md:5-7）
  - 【測試／驗收】docs/requirements.csv:87 CASE-12「受阻」；docs/gaps-2026-11-29.md:61-63（未實測；ACC-3：現有注意力實驗不能當 M4 證據）
- 差異：07 以事先固定的通過條件，取代 06 事後再訂門檻的做法，且對 01–06 有優先權；ADDITION-DIFF 01 的衡量方向已併入 07 §1。已經決定。
- 限制：S4 尚未執行；acceptance/attention 的既有結果不能作為 M4 證據（gaps:62）。

### 第 2 項｜候選、例行更新、使用者審閱等用語

#### 2a｜部分符合｜用語「候選」

- 依據：
  - 【原規劃】01-requirements.md:10；03-memory-and-git.md:19、:160（生命週期「候選、有效、待確認、取代、停用與還原」）；04-integrations.md:4、:25
  - 【後續決策】07-final-goal.md:22-25、:54、:85；docs/pool.md:24-34「候選與正式版」；ADDITION-TWO.md:62「候選的抽象判斷原理」、:131「記憶候選」；架構圖上的「摘要候選」「僅候選、可審閱」
  - 【後續決策】ADDITION-DIFF.md:3「候選追加需求」、:9「（新增候選）」、:11「以下為候選檔名，不代表已實作」
  - 【程式】claudex/pool.py:19 STATES 為 active、disabled、superseded；待審紀錄狀態見 :463-466、:480、:648、:370、:331（pending、task-only、duplicate、returned、rejected、prepared、approved）；:442-443 intent 值為 candidate、once、long-term；:424-430 intent=candidate 要自動提升需 repeat_threshold；:69-70 候選可以缺來源或證據；docs/pool.md:44「範圍含糊時用預設 candidate 或 ambiguous: true」；docs/m1-design.md:330
  - 【後續決策】agent-skills/_drafts/memory-classification/SKILL.md:37 建議處置「新增候選／補充候選／修正候選／重複／待釐清／不保留」、:52「尚未確認的方案記為候選／待確認」
  - 【測試／驗收】tests/test_interface.py test_real_stdio_errors_permissions_and_restart（:70-71 送件後 search 結果為空）；docs/requirements.csv:12 POOL-11「候選私有待審｜驗收通過」；work-items12/approval_probe.out.txt 第 24 行
- 差異：核心語意一致：候選就是待審資料，不進 Git，正式查詢看不到，程式與測試都有落實。但同一個詞指三種不同的東西：ADDITION-DIFF 的「候選」是候選追加需求或檔名，不是記憶候選；程式的 intent=candidate 是「未明示長期」的意圖值（自動提升時需要重複門檻），與「待審」狀態不同，任何 intent 都可能處於 pending；01/03 的「待確認」在程式中沒有獨立狀態，只以 pending 加 ambiguous 旗標表示（pool.py:445、:486）。沒有任何文件把候選當成正式記憶。
- 限制：用語重疊不改變權限，但讀 ADDITION-DIFF 的「（新增候選）」或 pool.md 的「預設 candidate」時容易混淆。建議在 RULES.md 或 pool.md 給出定義。

#### 2b｜部分符合｜用語「例行更新」

- 依據：
  - 【原規劃】01-requirements.md:6、:11、:23；03-memory-and-git.md:19、:64、:65、:170「一般有證據的例行回饋自動處理」、:177「例行去重、明確錯誤及有證據的改進可自動處理，未驗證者只能列候選」；04-integrations.md:25；06-v1-acceptance.md:51
  - 【後續決策】ADDITION-TWO.md:80「…不表示所有分類結果或例行整理都須逐筆人工確認」、:17 Dream Mode「原有證據、版本、權限和變更審查規則仍適用」
  - 【後續決策】docs/m1-design.md:296「例行工作與任務狀態回答 none」、:482「3 個例行任務」
  - 【後續決策】07-final-goal.md:85；docs/m1-design.md:10；docs/gaps-2026-11-29.md:92 CORE-7
  - 【程式】claudex/pool.py:464-471（相同內容判為 duplicate，不寫入）；:388-434（窄範圍自動提升）；:502-545、:588（feedback 只限 owner，經 _reviewed_write 直接寫入）；docs/pool.md:54
  - 【測試／驗收】docs/requirements.csv:18 POOL-17、:26 POOL-25（例行回饋免逐筆人審）；tests/test_pool.py test_feedback_attribution_context_replay_and_revert、test_independent_authority_and_five_reviewers
  - 【本次實測】work-items12/approval_probe.out.txt 第 14、15、22 行
- 差異：程式裡沒有「例行」這個分類。01/03 的「例行低風險更新預設自動」在實作中只落為三件事：相同內容不重複寫入；擁有者事先 authorize 的既有條目修正，憑獨立收據自動提升；擁有者通道的回饋直接記錄。新條目不論多例行，都要人工核准（見 1b）。「例行」另有兩種不同意思：ADDITION-TWO 的「例行整理」（空閒時的維護）沒有定義；m1-design 的「例行工作」指不產生候選的日常任務。沒有任何文件取消授權或證據要求：03:65 明說授權邊界待定、不得視為允許工具逕行；ADDITION-TWO:80 明說沿用既有核准條件。
- 限制：CORE-7 仍掛著「需要擁有者決定」（見 1b）。「例行整理」若日後由 Dream Mode 執行，依現行程式仍需擁有者核准，或 authorize 加收據。

#### 2c｜部分符合｜用語「使用者審閱／審查」

- 依據：
  - 【原規劃】01-requirements.md:11；03-memory-and-git.md:23；06-v1-acceptance.md:5「人預覽、核准確切內容與 scope」
  - 【後續決策】07-final-goal.md:85；docs/m1-design.md:69、:407-416；docs/pool.md:28-33
  - 【程式】claudex/pool.py:303-317（預覽與 digest）、:343-347（檢查 digest、base 與乾淨工作樹）、:588-589；tests/test_pool.py test_pinned_review_dirty_conflict_and_interruption；docs/requirements.csv:14 POOL-13
  - 【後續決策】ADDITION-TWO.md:80、:93（審閱是例外分支，不是所有分類的必經節點）；架構圖節點「使用者授權審閱」
  - 【後續決策】docs/codex-desktop-distillation.md:9「核心按權限和證據審查」；docs/pool.md:48「驗證者須獨立核對該具體改法」
  - 【程式】docs/pool.md:50；claudex/pool.py:375-385、:393（五位評審只供參考，反對票會暫停自動提升，評審不能簽發收據）
- 差異：「審查／審閱」至少指四種不同的事：擁有者預覽後以 digest 核准（程式與 07 的必經閘門）、ADDITION-TWO 的「可檢視與例外處理」、核心或獨立驗證者的證據檢查，以及五位評審的參考意見。ADDITION-TWO 把審閱說成例外分支（1c），與首版新條目必經人工核准不一致。但沒有任何文件取消既有的審查：ADDITION-TWO:80 明說不得取消核准條件，:93 要求「有疑義不得靜默覆蓋」。圖上的「使用者授權審閱」把 authorize（事先授權的自動提升政策）與逐筆審閱併成一個節點，與程式中這兩個不同的機制對不上。
- 限制：這些用語差異不影響程式。建議在 07 或 RULES.md 定義「審查」只指擁有者核准，其餘改稱「檢視」或「驗證」。

#### 2d｜已符合｜用語「核准」，以及「分類不等於核准」

- 依據：
  - 【後續決策】07-final-goal.md:25「宿主不能核准」、:85；docs/m1-design.md:69、:338、:346「只有擁有者要求時才 propose；永不核准」
  - 【原規劃】04-integrations.md:4「MCP 不開放直接核准」、:25「宿主只能提交候選、不能自行宣告核准」
  - 【後續決策】分類與核准分離：ADDITION-TWO.md:48「分類試跑結果不等於正式核准」；agent-skills/_drafts/memory-classification/SKILL.md:3、:39「分類與核准分離」；ADDITION-RECONCILIATION.md:17
  - 【程式】claudex/pool.py:588-589（host 只能 propose）、:336-372（approve 需要預覽 digest、base 一致、乾淨工作樹，並通過 promotable；人工核准、自動提升與回饋寫入都經過 :349 的 promotable）；claudex/mcp.py:47-67（沒有 approve 工具）
  - 【測試／驗收】tests/test_interface.py test_real_stdio_errors_permissions_and_restart（:63、:72 經 MCP 呼叫 approve 得到 -32602）；tests/test_pool.py test_independent_authority_and_five_reviewers（:97-98 host 不能 authorize）；docs/requirements.csv:68 HOST-02
  - 【本次實測】work-items12/approval_probe.out.txt 第 8、9、12 行（host 呼叫 approve、preview、authorize 都得到 owner review required）
  - 【程式】claudex/cli.py:83 非 mcp 的動作一律視為 actor=owner；docs/m1-design.md:419-421、:505（CLAUDECODE 防護尚未實作，且自承不是硬性邊界）
- 差異：各文件對「核准」的用法一致：只有擁有者核准，或擁有者事先 authorize 的窄範圍自動提升，才算核准。沒有任何文件把分類、評審投票、模型自評或宿主的聲明當成核准。
- 限制：程式以呼叫入口決定身分：CLI 一律視為 owner（cli.py:83），所以能執行 Shell 的宿主，包括首版主力 Claude Code，都可以直接呼叫 claudex approve。M1 設計的 CLAUDECODE 防護尚未實作，而且自承不是硬性邊界、只能事後偵測。「宿主不能核准」目前只在 MCP 通道由程式落實；Claude Desktop 聊天等實機仍未驗證（requirements.csv:72 HOST-06 受阻）。

#### 2e｜已符合｜用語「分類」

- 依據：
  - 【原規劃】03-memory-and-git.md:27「分類由 AI 自動判斷，尚待確認者不進正式規則」
  - 【後續決策】ADDITION-DIFF.md:20；ADDITION-TWO.md:35「分類由 AI 處理，通常不需要使用者逐項確認；目前只是獨立草案，未接入既有程式」、:60、:102「不新增逐筆人工分類程序」；07-final-goal.md:29；docs/m1-design.md:49、:55
  - 【後續決策】agent-skills/_drafts/memory-classification/SKILL.md:8（尚未接入 CLI、MCP、Hooks）、:29（證據不足時標 unclassified）、:39、:52、:54（只做過靜態核對）
  - 【後續決策】docs/pool.md:38「只有完成分類並具來源、證據者可提升」、:48「來源、權限、分類、適用範圍及高影響變更須重新審查」
  - 【程式】claudex/pool.py:67（接受 unclassified 候選）、:119（promotable 拒絕 unclassified）、:396（自動提升只容許 body、why、evidence、method 變動）、:462 的註解「A corrected classification or scope is high impact and needs a fresh human review」
  - 【本次實測】work-items12/approval_probe.out.txt 第 2 行（unclassified 核准被拒）、第 17 行（改了 type 且收據相符仍為 pending）、第 23 行（domains 欄位被拒）
- 差異：所有文件與程式都把分類當成整理步驟，不當成核准：未分類的候選不能提升，分類變更也不能走自動提升。ADDITION-TWO 說「分類通常不需逐項確認」，程式則規定「分類變更須重新審查」，兩者可以並存：新候選的分類隨候選一起由擁有者核准，不另設分類確認步驟；已正式條目的重新分類（例如 Dream Mode 的整理）仍須審查。
- 限制：領域分類完全沒有實作（沒有 domains 欄位），分類草案也尚未接入程式。SKILL.md:52、:54 的「待確認 decision」是分類結論，不是儲存狀態；程式沒有「待確認」這種條目狀態，擁有者一旦核准這類候選，它就成為有效的 decision，所以審查時必須讓它維持 pending 或 ambiguous。

#### 2f｜部分符合｜用語「自動提升」與「提升」

- 依據：
  - 【原規劃】03-memory-and-git.md:95-99（方案 B「依證據自動提升…才將候選提升為長期規則。其餘維持一般記憶…不得藉記憶自動提升擴張工具權限」）；01-requirements.md:39；06-v1-acceptance.md:52、:56；README.md:65
  - 【後續決策】07-final-goal.md:12、:85；docs/m1-design.md:10、:99、:154（CORE-10）、:172、:421（列出每一次自動提升）
  - 【後續決策】docs/pool.md:46-50（authorize；receipt_file 須在兩個庫之外，宿主不能寫入或選擇其路徑；若驗證者與宿主有相同寫入權，應改用手動審查；收據綁定 id、scope、base、entry_digest、passed、evidence；反對票會暫停自動提升）
  - 【程式】claudex/pool.py:118-123（promotable）、:388-434（_auto 的條件）、:610-627（authorize 只限 owner、只限既有 ID、收據須在兩個庫之外）
  - 【測試／驗收】tests/test_pool.py test_independent_authority_and_five_reviewers、test_independently_verified_repeated_corrections；docs/requirements.csv:23 POOL-22
  - 【本次實測】work-items12/approval_probe.out.txt 第 11-22 行（新 ID、收據過期、改 type、ambiguous、candidate 意圖未設門檻，都維持 pending；只改正文且收據相符時才變成 approved）
  - 【測試／驗收】docs/codex-desktop-distillation.md:41「正式自動提升仍待驗收」；docs/gaps-2026-11-29.md:73 CORE-10、:101
- 差異：07、M1 設計、pool.md 與程式對自動提升的規定一致：只限已核准的 lesson、acceptance、preference、method；同一 scope 內只改正文、理由、證據或方法；須擁有者事先 authorize，再加上綁定 id、scope、base、entry_digest 的獨立通過收據。含糊、有反對票、外部來源、分類或範圍變更都排除；intent=candidate 另需重複門檻。沒有文件取消這些要求，ADDITION-TWO 也沒有使用「自動提升」一詞（Dream Mode 只輸出候選）。不一致之處在於「提升」有三種意思：03 指候選升為「長期規則」（相對於「一般記憶」）；pool.md:38 與 promotable 指任何核准後成為正式條目；07 與 m1-design 的「自動提升」專指 _auto。03 的兩層模型，以及「其餘維持一般記憶，不逐筆要求人工確認」，在程式中都沒有對應。
- 限制：收據是否獨立，取決於作業系統權限；程式只檢查收據路徑在兩個庫之外（pool.py:620-622）。本機的 Claude Code 以略過權限模式執行（m1-design:420），能寫到同一路徑；這種情況依 pool.md:46 應改用手動審查。實機宿主上的自動提升尚無證據。

#### 2g｜已符合｜M1 批次審查的自動 rebase 與核准綁定

- 依據：
  - 【後續決策】docs/m1-design.md:409-416（批次審查：摘要涵蓋候選與當時顯示的有效條目，不含 HEAD；條目未變才自動 rebase 並核准；條目已變則停下，由擁有者決定；每次核准各自成為一個 commit）
  - 【程式】claudex/pool.py:309-317、:345-347（現行做法：digest 含 base 與 current，base 變動時須明確 rebase）
  - 【測試／驗收】docs/requirements.csv:14 POOL-13、:16 POOL-15；tests/test_pool.py test_pinned_review_dirty_conflict_and_interruption
- 差異：這是對現行核准綁定的放寬：從整個庫的 HEAD 改為條目層級。但它仍以擁有者對該候選的決定為前提，條目一旦被其他變更改動就會停下，而且明文指出它改的是 03 的哪條規則（m1-design:415）。這不是取消核准或證據要求。
- 限制：尚未實作。實作時需重訂 POOL-13、POOL-15 的驗收與對應測試。

#### 2h｜已符合｜直接讀寫與收件匣通道的核准要求

- 依據：
  - 【後續決策】ADDITION-DIFF.md:27「可由具備合法檔案讀寫能力的 Agent 直接依規範操作；只讀環境可以讀取，無寫入權限則不得聲稱已完成更新」
  - 【後續決策】07-final-goal.md:30、:51、:85「候選可經 MCP、命令列、hooks 或收件匣送出，全部通過同一套檢查」
  - 【後續決策】docs/m1-design.md:66、:69、:92-93（收件匣與 MCP 使用相同檢查）、:99、:164-173（寫入通道、保留前綴、收件匣不呼叫自動提升）、:318（hook 以 actor host 送件）
  - 【程式】claudex/cli.py:13-21 沒有收件匣或 review 指令；claudex/*.py 沒有 channel 或 inbox 欄位
- 差異：ADDITION-DIFF 的直接操作說法沒有提到核准，是唯一可能被讀成可以繞過審查的文字。07 與 M1 設計把它收斂為：只能寫候選、通過同一套檢查、收件匣候選一律人工核准；07:3 也取代了 ADDITION-DIFF 的相關條款。沒有任何文件取消核准。
- 限制：只做了文件層級的核對：收件匣、寫入通道與保留前綴都尚未實作；直接讀寫正式檔不受程式約束（m1-design:505）。

### 第 3 項｜01–06、README 的歷史技術建議與當時完成狀態

#### 3a｜部分符合｜TypeScript／Node.js 技術建議（README、02）對照現行 Python 實作

- 依據：
  - README.md:30「首版：TypeScript / Node.js 共用核心、CLI、MCP 本機 stdio」（git blame：8589691，2026-11-28 12:40，早於首個程式提交 65047e2 的 14:08）
  - 02-architecture.md:7 架構圖「→ TypeScript / Node.js 共用核心」；02-architecture.md:13「TypeScript + Node.js｜…v1 建議」；:14 Python + FastAPI 選項（9f6d685，11-28 12:40）
  - 02-architecture.md:22-23「以上技術選擇為建議基準；開發者可以提出更簡單且符合全部驗收的替代方案，保留取捨理由」
  - 實作：pyproject.toml:7 version 0.1.0、:9 requires-python >=3.11、:10 dependencies = []；claudex/ 共 9 個 .py
  - 決策紀錄：PROGRESS.md:14「採 Python 3.11+ 標準函式庫與 Git CLI」；docs/traceability.md:29「02 第 23 行與 03 第 152 行允許實作技術取捨。首版用 Python 標準函式庫共用核心與系統 Git」；docs/requirements.csv 第 102 行 FUT-09「語言與服務切分」（階段＝取捨，狀態＝後續／不適用）
  - git diff --numstat b84a5b0 70a44c5：02-architecture.md 自矩陣基準後未改動（只有 README +26、04 +9、06 +8）
  - 現況文件一致寫 Python：README.md:11、docs/usage.md:3、docs/acceptance.md:19、07-final-goal.md:72（「只預裝 Python 3.11+」）
- 差異：舊規劃（README:30、02:7、02:13）把 TypeScript／Node.js 當首版核心；實作改用 Python 3.11+ 標準函式庫加系統 Git。這不是未決衝突：02:22-23 本身允許替代方案，取捨理由記在 PROGRESS:14 與 traceability:29，矩陣以 FUT-09「取捨」列管且不計首版通過數。讀者提示不完整：README 只有 L21「下方保留原始產品規格與當時的規劃狀態」與 L25「## 原始規格」的總括說明，L30 本身沒有加註；02 檔內完全沒有「已改用 Python」的說明（自 b84a5b0 後未改），直接打開 02 的讀者會以為 v1 用 TypeScript。07 未談語言，只在 07:72 間接假設 Python。現況文件之間（README 現況段、usage、acceptance、PROGRESS）對 Python 的描述一致。
- 限制：只核對文字與程式語言事實；未評估改用 Python 是否「更簡單」，也未追查 02 其他技術建議（如 Tauri）的後續處理。

#### 3b｜部分符合｜README「所有內容為規劃，未開始開發」與首發宿主等當時狀態

- 依據：
  - README.md:28「所有內容為規劃，未開始開發，未承諾任何宿主功能已實測」；同行首發目標為 Claude（先以 Claude Desktop 驗證）、Codex、Antigravity，Claude Code hooks 為獨立相容性項（8589691，11-28 12:40）
  - README.md:44-45「## 2026-11-28 更新」段：「…內部實作建議不具強制性，尚未開始開發」（8589691，11-28 12:40）
  - README.md:9-21 由 3e05e92（11-28 14:16）加入「## 可執行版本 0.1.0」與 L21「…下方保留原始產品規格與當時的規劃狀態」；README.md:25「## 原始規格」
  - 產品程式提交：65047e2（11-28 14:08）、a1e2a3b（14:14）、928572f（22:22）、6747604（11-29 12:23，最後一次程式變更）
  - docs/requirements.csv 第 73 行 HOST-07（Codex 新會話實機）＝驗收通過；docs/recheck-2026-11-29-windows.md:40-47（Codex 0.164.0 原生模型會話實際呼叫 search、get）
  - 07-final-goal.md:18-27（首發增為四宿主，Claude Code 為主力）、07-final-goal.md:39「Claude Code hooks：列為首版必要」
- 差異：「未開始開發」「未承諾任何宿主功能已實測」已不符現況：0.1.0 已實作，Codex 已有原生實機通過。讀者有被提示：README:21 的總括句與 L25 標題把下方內容定位為「原始規格與當時的規劃狀態」。但提示只有一句，歷史句本身未加註；L44 的「2026-11-28 更新」標題與實作同一天（文字 12:40、首個程式 14:08），容易被讀成現況。L28 的首發宿主組合已被 07:18-27 取代，README 正文沒有說明，只有索引 L39 連到 07。現況文件之間對「已開發」的描述一致（README:9-21、PROGRESS、acceptance 皆描述可執行的 0.1.0）。
- 限制：宿主範圍差異的實質核對屬第 6 項，此處只判斷 README 歷史句是否被標示為歷史。

#### 3c｜部分符合｜README 核心概念段「尚未實作／現階段為產品規劃」

- 依據：
  - README.md:56「此為已確認的產品設計方向，尚未實作或跨宿主實機驗收」（53f3679，11-28 13:03）
  - README.md:67「現階段為產品規劃，尚未以實作或跨宿主實測證明成效」（e22efca，11-28 13:09）
  - 已實作並有回歸：claudex/search.py:1（範圍化、只讀已提交 Markdown 的檢索）；tests/test_search.py test_task_switch_reranks_shared_query、test_rank_limits_absence_and_validation；tests/test_pool.py test_feedback_attribution_context_replay_and_revert、test_topic_private_queue_replay_and_correction、test_external_unknown_privacy_scope_and_batch
  - docs/requirements.csv：POOL-02、POOL-21、POOL-22、POOL-25、SEARCH-01、CASE-04、CASE-08~11 為驗收通過
  - 仍未完成：docs/requirements.csv 第 77、78、87 行 CASE-02（動態組合與品味）、CASE-03（日間改善閉環）、CASE-12（成效對照）＝受阻；docs/acceptance.md:62「未觀察到節省時間或減少糾正」
- 差異：「尚未實作」已過時：經驗池檢索、單次／長期修正、三態回饋、外部來源候選等核心機制已有 Python 程式與測試。「跨宿主實機驗收／以實測證明成效」仍成立：跨指定宿主的動態組合、日間閉環與成效對照仍受阻，注意力成效未被證實。L56、L67 沒有區分「已實作」與「未跨宿主驗收」，讀者只能靠 README:21 的總括句得知屬歷史段落。
- 限制：未逐一驗證每個概念的實作完整度，只引用測試名稱與矩陣狀態；矩陣「驗收通過」本身是否充分不在本項範圍。

#### 3d｜部分符合｜01-requirements 中「尚未進行／無實作與測試／不得未經確認開始開發」

- 依據：
  - 01-requirements.md:20「分類方案已確認方向，詳細 schema 與測試尚未進行」
  - 01-requirements.md:26「具體自動同步授權與事件映射待細化，詳見 03；無實作與測試」
  - 01-requirements.md:35「規格＋驗收固定、內部實作保留彈性；不得未經確認開始開發」
  - claudex/pool.py:17（十二種 TYPES）、:132（主題檔 schema_version: 1）、:140-143（parse_topic）；tests/test_pool.py test_all_types_and_method_handoff；docs/traceability.md:42 實際輸出「PASS: 12 types, 4 sources, 3 scopes…」
  - claudex/pool.py:610-627（authorize）、:411-432（獨立驗證收據）＝已存在的窄範圍自動提升；tests/test_pool.py test_independently_verified_repeated_corrections
  - 事件映射：claudex/restore.py:19 HOSTS 僅 codex、claude-desktop、antigravity；claudex/restore.py:465 hooks 為 unverified；產品無 hook 程式（docs/gaps-2026-11-29.md:15）；Codex 事件證據使用測試 hook（docs/recheck-2026-11-29-windows.md:53-77）
  - 開工依據：docs/traceability.md:3「開工依據為 2026-11-28 當次指示」；ADDITION-DIFF.md:3「已進入開發的原始規格」；01 自 b84a5b0 後未改動
- 差異：L20 已過時：主題檔 schema（schema_version 1）與 12 類已有程式和測試；但標籤枚舉等細節仍待定（CSV 第 99 行 FUT-06 待定）。L26 部分成立：產品端確實沒有宿主事件映射或 hook 程式，自動 push 也未實作；但 authorize 加收據的窄範圍自動提升已實作並有測試，Codex 事件也有測試 hook 證據，「無實作與測試」已不精確。L35 是開工前條件，已因 2026-11-28 指示開工而成歷史。01 檔內沒有任何歷史標示，只能靠 07:3「與 01–06 衝突時以本文件為準，01–06 原文保留」。
- 限制：「自動同步授權」的範圍以 03:65 同類條款解讀；未在實際宿主驗證事件。

#### 3e｜部分符合｜03-memory-and-git 中舊技術建議與「未實作／不開始開發」

- 依據：
  - 03-memory-and-git.md:21「v1 先直接按範圍搜尋 Markdown」vs claudex/search.py:6、:305（SQLite 衍生索引 search-v1.sqlite3，位於私有目錄）；docs/traceability.md:30「02 第 26 行與 06 第 43 行要求分層查詢、索引增量與量測，更新了 03 第 21 行的直接掃描建議」
  - 03-memory-and-git.md:56「…未實作、未測試；先確認分類及沉澱內容再開始測試」
  - 03-memory-and-git.md:65「…現階段只更新規格，尚無實作或測試」
  - 03-memory-and-git.md:152「…現階段不開始開發」
  - 03-memory-and-git.md:163「長期展望：…未開始實作」
  - claudex/repository.py:300-308（push 必須帶 expected_remote＝核准的遠端）；tests/test_repository.py test_push_checks_removed_history_and_destination、test_remote_policy_stale_or_different_target
  - docs/gaps-2026-11-29.md:97-108（表 2：空閒整理、團隊共用、語意搜尋、跨機即時查詢皆未實作）；03 自 b84a5b0 後未改動
- 差異：03:21 的直接掃描建議已被後續條款與實作取代（SQLite 只作可重建快取，PROGRESS:14），說明只在 traceability:30，03 檔內未加註。03:56、03:65 部分過時：schema、12 類、審查預覽、核准提交與明確 push 已有程式及測試；自動 push 的授權邊界、分類共用枚舉、宿主事件映射仍待定或未實作。03:152「現階段不開始開發」已成歷史。03:163 的長期展望「未開始實作」至今仍成立（gaps 表 2）。現況文件（traceability、PROGRESS）與實作一致，但 03 本身無歷史標示。
- 限制：03 的記憶庫目錄建議（03:3-15）在 10f 處理。

#### 3f｜部分符合｜06-v1-acceptance「技術架構與驗收均為規劃，未執行」與「此案例已確認但未實測」

- 依據：
  - 06-v1-acceptance.md:24「三個宿主的首發最低版本…；是否在 v1 加上 Claude Code hook 實作；…技術架構與驗收均為規劃，未執行」（24f3237，11-28 12:40）
  - 06-v1-acceptance.md:37「…此案例已確認但未實測」（已確認案例 1：成本評估）
  - 07-final-goal.md:34-40「06『尚待決定』的處理」：最低版本以實際驗收通過者為準、首版只支援 Windows、保留期限列後續、Claude Code hooks 列首版必要、HTTP 維持後續
  - docs/requirements.csv 第 83-86 行 CASE-08（成本估算輸入）、CASE-09、CASE-10、CASE-11＝驗收通過；docs/acceptance.md:52-62（兩名 Dot Agent，A／B 各 6/6）
  - docs/acceptance.md:5「整體首版驗收仍受阻」；PROGRESS.md:51（80／5／7）
  - git diff --numstat b84a5b0 70a44c5：06 只新增 8 行（41d0cca，第 59-66 行 Windows 桌面補充驗收，2026-11-29）
- 差異：06:24 的待決事項已由 07:34-40 逐項裁決；同句後半「技術架構與驗收均為規劃，未執行」已過時（已有實際驗收與兩次續驗）。06:37 的成本案例已以合成資料、Dot Agent 實測通過 CASE-08~11，但指定商用宿主相容性另計（CSV 第 86 行證據欄）。06 檔內未加註；而且 06 在實作後（11-29）又追加第 59-66 行，同一檔混有實作前與實作後條款，讀者無法從檔內分辨哪些句子已過時，只能靠 07:3 與 07:34。
- 限制：未重驗 CASE-08~11 的證據強度；Dot Agent 不是 07 指定的宿主。

#### 3g｜已符合｜現行實作：版本 0.1.0、43 項回歸與 README 現況段指令

- 依據：
  - pyproject.toml:7 version 0.1.0；claudex/__init__.py:3 __version__ 0.1.0；實跑 python -B -m claudex --version → claudex 0.1.0
  - tests/ 共 43 個測試方法：test_history 1、test_interface 2、test_pool 9、test_repository 12、test_restore 9、test_search 10
  - 本次在產品根目錄重跑（Windows 10 19045、Python 3.14.2、Git 2.52.0.windows.1、mcp 1.27.2）：discovered 43，「Ran 43 tests in 139.493s」「OK」，0 skip（含 test_reference_sdk_same_session_refresh）
  - 實跑 acceptance/demo.py（README.md:15）：health healthy、estimate → estimate-risk-first、prototype → test-prototype、無關查詢 → []，與 README.md:19 的描述一致
  - 產品程式最後變更 6747604（2026-11-29 12:23），之後只有文件提交
- 差異：README.md:9-19 的現況描述（0.1.0、Python 3.11+ 與 Git、三個指令、示範行為）在本機可重現；43／43 與 PROGRESS.md:51、docs/recheck-2026-11-29-windows.md:15 一致。
- 限制：第一次從非產品根目錄執行時，tests/test_history.py:17、tests/test_search.py:93、:201 以 python -m claudex 起子程序卻未指定 cwd，出現 3 個「No module named claudex」（即 gaps:91 TEST-1）；同次因暫存根目錄過長（庫路徑 185 字元），init 的暫存區 .claudex-setup-*/memory（claudex/repository.py:233-245）加上 Git 物件路徑超過 Windows MAX_PATH，9 個 test_restore 以「git add failed (128)」失敗；縮短暫存路徑並從根目錄執行後全數通過，一般 %TEMP% 不會觸發。回歸屬單元／整合層級，不等於任何宿主實機或 07 S1–S4 驗收。

#### 3h｜部分符合｜需求矩陣狀態重算，對照 PROGRESS、traceability、acceptance 的統計

- 依據：
  - 以 Python csv 模組重算 docs/requirements.csv：102 列、ID 不重複；首版 92 列＝驗收通過 80、部分已測 5（RESTORE-10、HOST-05、HOST-08、CASE-05、CASE-07）、受阻 7（GIT-06、GIT-07、HOST-06、CASE-01、CASE-02、CASE-03、CASE-12）；其餘 10 列（後續 5、待定 3、取捨 1、參考 1）皆為「後續／不適用」
  - 一致：PROGRESS.md:51「首版目前 80 項通過、5 項部分已測、7 項受阻」；docs/gaps-2026-11-29.md:85「實際是 80／5／7、43 項」
  - 不一致：docs/traceability.md:10「77 項驗收通過，1 項部分已測，14 項受阻…39 個測試通過（9.530 秒）」（最後修改 6fd0252，11-28），在「## 驗收統計」標題下以現況語氣呈現
  - docs/acceptance.md:5「需求數和每條狀態以[追蹤矩陣]與[統計及核對紀錄](traceability.md)為準」，把讀者導向過時統計
  - 時間序日誌中的舊數：PROGRESS.md:35、:45（77／1／14）；docs/recheck-2026-11-28.md:3（14 受阻加 1 部分）
  - docs/requirements.csv 第 93 行 DEL-06「交付與統計」＝驗收通過，證據仍為「39 項回歸輸出」與 traceability；第 92 行 DEL-05 證據為 38/38
  - 矩陣行號固定於 b84a5b0（docs/traceability.md:3、CSV 表頭第 2 欄）；b84a5b0 的 README 只有 41 行，原文在現行 README 下移 24 行（例：FUT-07 引 README.md#L4＝現行 L28）
  - git diff --numstat b84a5b0 70a44c5：README +26、04 +9、06 +8 行未進矩陣（docs/gaps-2026-11-29.md:87 SPEC-3 記為 42 行）
- 差異：矩陣本身、PROGRESS 最新段與 gaps 一致（80／5／7）。traceability.md 的統計停在 11-28 的 77／1／14 與 39 項，沒有日期或歷史標示，acceptance.md 又指定它為統計準據，讀者會得到錯誤數字。PROGRESS 是時間序日誌，L35 舊數沒有「當時」字樣，要讀到 L51 才是現況。DEL-06 的「統計有據」通過依據已過時；矩陣行號以基準版為準，用現行 README 對照會錯位。
- 限制：只重算狀態欄，未逐列重核「驗收通過」證據是否成立。

#### 3i｜部分符合｜各文件的回歸測試數是否一致

- 依據：
  - 寫 43：PROGRESS.md:51「完整回歸 43／43」；docs/recheck-2026-11-29-windows.md:15「通過 43／43，包含 9 項還原與宿主設定測試」；docs/gaps-2026-11-29.md:3
  - 舊數且無標示：docs/traceability.md:10（39）；docs/restore.md:73「執行七個案例，七個通過」與 :81「Windows、macOS、真實 GUI 接入及原生套件安裝仍待實機驗收」（皆 65047e2 寫入，6747604 新增兩個還原測試後未更新）
  - 舊數但有日期或標示：docs/traceability.md:40（38，註明 2026-11-28 並寫「最新版完整套件數見專案驗收報告」）；docs/acceptance.md:3（41/41）、:33（39，L3 註明「下文保留首次交付的原始數據」）；docs/recheck-2026-11-28.md:20（39）、:126（41）；PROGRESS.md:31（38）、:32（39）、:41（41）
  - docs/git.md:66「12 個測試」＝ tests/test_repository.py 現有 12 個（一致）
  - 原始輸出只存到 41：acceptance/runs/regression.txt:42「Ran 39 tests in 9.530s」、acceptance/attention/regression.txt:44「Ran 41 tests in 9.667s」；repo 內沒有 43 項的原始輸出檔
- 差異：最新兩份紀錄寫 43／43，本次重跑也確認；但 README:21 指定為準據的驗收報告 acceptance.md 最多寫到 41／41（gaps:86 SPEC-2），traceability:10 寫 39，restore.md 仍寫 7／7 並稱 Windows 待驗（11-29 已有現有 Windows 的應用層還原證據，乾淨 Windows 仍待驗）。43 項只有文字敘述，沒有存檔輸出。
- 限制：本次重跑的輸出只存在 scratchpad（work-310/test_run.txt），未寫回 repo。

#### 3j｜部分符合｜README 現況段本身是否反映最新狀態

- 依據：
  - README.md:21 連到 docs/acceptance.md、docs/requirements.csv、PROGRESS.md（皆存在），並寫「首版實機驗收仍有缺項」
  - README.md:23「最近一次續驗已在唯讀掛載跑通 CLI 與 MCP 檢索…」只連 docs/recheck-2026-11-28.md（6fd0252，11-28 22:24）
  - docs/recheck-2026-11-29-windows.md 存在，README 無連結；docs/gaps-2026-11-29.md:88 SPEC-5 已記錄
  - README 最後修改 c41b42f，只在 README.md:39 加 07 索引一行；未提 M1 設計、缺口清單或 07 的首版重定義
- 差異：README 的「最近一次續驗」仍是 11-28，未反映 11-29 的 Windows 續驗（Codex 原生查詢通過、43／43、80／5／7）；也沒有說明首版已由 07 重新定義（四宿主、Claude Code 為主力、S1–S4）。「首版實機驗收仍有缺項」的總結仍正確。
- 限制：無。

#### 3k｜部分符合｜現況文件尚未依 07 重新基準

- 依據：
  - 07-final-goal.md:3「需求矩陣作為證據與追溯，不再單獨決定首版是否完成」；07-final-goal.md:18-25（四宿主，Claude Code 的 Stop、PreCompact、SessionEnd、UserPromptSubmit 皆須產生待審候選）；07-final-goal.md:39「Claude Code hooks：列為首版必要」；07-final-goal.md:44（S1–S4 全數通過才算完成）
  - docs/acceptance.md:45「Claude Code｜相容性待定，VM 無 CLI｜未測…｜獨立待定」；docs/acceptance.md:50「…Claude Code hooks 維持原規格的後續或待定狀態」
  - docs/requirements.csv 第 100 行 FUT-07（待定）「跨平台最低版本與 Claude Code hooks」；矩陣沒有 Claude Code 專列
  - grep：PROGRESS.md、docs/acceptance.md、docs/traceability.md 全文沒有 07、M1 或缺口清單的引用
  - docs/gaps-2026-11-29.md:85-90（SPEC-1、SPEC-2、SPEC-3、SPEC-5，及「矩陣尚未依 07 重新分類…也沒有 Claude Code 的列」）；docs/gaps-2026-11-29.md:14-16（Claude Code adapter 與 hooks 未實作）
- 差異：07 已把首版改為四宿主、以 Claude Code 為主力，並定義 S1–S4 與底線；但 PROGRESS（01:43 指定的專案進度權威）、驗收報告與矩陣仍停在 07 之前的三宿主框架。80／5／7 是舊 92 列的統計，不等於 07 定義下的首版進度：S1（M1）的新儲存結構、Claude Code adapter 與 hooks 都尚未施工（gaps 表 1）。gaps 已把這些文件更新列為待辦，但尚未執行。
- 限制：07 的完成度本身由第 1、6 項判定；此處只指出現況文件彼此及與 07 不一致。
- 驗證員更正：原判「尚未完成」改為「部分符合」。依 07 重新基準的現況文件其實已經存在一份：docs/gaps-2026-11-29.md 開頭寫明「以 07 為準」（gaps:3）。它照 07:106-109 的格式，在表 1 按 M1–M4 與底線列出擋住首版的缺口，在表 2 對照終局樣貌列出各項現況，而且和 07 在同一個提交 c41b42f 建立。所以「依 07 重新基準」不是完全沒做，而是新增了一份以 07 為準的缺口清單。另一方面，舊的現況文件（PROGRESS、acceptance.md、traceability.md、requirements.csv、README 現況段）仍停在 07 之前的三宿主框架與 80／5／7；缺口清單也只能經 07→m1-design 以深度 3 到達，PROGRESS 和 README 都沒有連過去。規則要求已有證據顯示存在的東西不得標尚未完成，因此應改為部分符合；gaps:85-90 列出的舊文件更新確實都還沒執行。

### 第 4 項｜主題分檔、七大領域、專案目錄與穩定 ID

#### 4a｜部分符合｜主題分檔（現行主題檔格式與 07／M1 新目錄）

- 依據：
  - claudex/pool.py:126-156 format_topic／parse_topic：每個主題是一個 UTF-8 Markdown 檔，front matter 依序為 `schema_version: 1`、`topic`、`entries:`，每條一行 JSON flow map；正文以 `<!-- claudex-entry:<id> -->` 標記
  - claudex/pool.py:159-161 `_file`：type 屬於 RULES（collaboration-rule、judgment-principle、acceptance）放 `rules/<topic>.md`，其餘放 `memory/<topic>.md`。pool.py:206-208 `_files` 與 search.py:24 `_TOPIC` 只認 `(memory|rules)/<slug>.md` 這種平面路徑。pool.py:256-288 `_tree` 只處理一層目錄（275 行 `prefix, name = path.split("/")`）
  - claudex/repository.py:204-216 `_check_tree` 允許清單：根目錄只允許 `.claudex-memory`、`MEMORY.md`、`.gitignore`；第一層目錄只允許 memory、rules、skills、manifests、adapters、setup。repository.py:329 自動合併只接受 `(memory|rules)/<name>.md`
  - repository.py:245-251 `init` 只建立 `.claudex-memory` 與固定兩行的 `MEMORY.md`（247-249），沒有 CLAUDE.md、AGENTS.md、RULES.md、.gitignore。宿主端的 CLAUDE.md／AGENTS.md 引導區塊由 restore.py:26-38、386-390 寫在記憶庫之外
  - 驗收：docs/requirements.csv L8 POOL-07「可編輯主題 Markdown」驗收通過（tests/test_pool.py test_topic_private_queue_replay_and_correction）。L9 POOL-08 以「記憶庫根檔是固定入口，摘要按需產生」判定通過（docs/traceability.md:162-171）
  - 本次合成檢查（work-items457/results.json）：同一 topic 的 acceptance 與 lesson 分別寫進 rules/delivery.md 與 memory/delivery.md，核准後 MEMORY.md 不變。另提交 experiences/engineering/windows.md 與 RULES.md：search 查不到，sync push 被拒「memory tree contains unapproved paths, links or Git control files」
  - 後續決策：07-final-goal.md:29 與 docs/m1-design.md:35-49（§2.1）、72-76（§2.4）要求 CLAUDE.md、AGENTS.md、RULES.md、衍生的 MEMORY.md、preferences/、rules/、workflows/、experiences/<領域>/<主題>.md 與 inbox/。m1-design.md:126-139（§2.9）列出需要新增 layout.py 等程式改動
- 差異：原始規格 03-memory-and-git.md:129-135（決策 9–10：每主題一檔、YAML 標頭、檔內各條有獨立 ID）已由現行程式滿足並通過驗收。實際粒度是「每個類別目錄加主題一檔」（docs/pool.md:36），同一 topic 最多分成 rules/、memory/ 兩檔。03:3-15 建議的 memory/preferences、decisions、lessons 子目錄沒有採用，矩陣 FUT-10（requirements.csv L103）把它列為參考。07／M1 的新目錄與入口檔都還沒實作。程式有三處路徑規則（_files、search._TOPIC、_check_tree）只認舊的平面結構：新目錄裡的檔案會被檢索靜默略過，也會被同步拒絕。`_tree` 不支援兩層路徑，所以換目錄不只是改對應表，還要改寫樹的建構。MEMORY.md 目前是固定入口，不是 07 所說每次核准都重新產生的衍生索引。SQLite 索引已是可重建的衍生資料（search.py:1、304-308；SEARCH-05 驗收通過）。
- 限制：新結構的驗收（07 S1.0）完全沒有證據。本列只以合成庫驗證現行行為，沒有驗證任何 M1 設計。

#### 4b｜部分符合｜穩定 ID

- 依據：
  - claudex/pool.py:20 SLUG `[a-z0-9][a-z0-9_-]{0,79}`；65-66 驗證 id 與 topic。pool.py:145-154 以正文標記與 front matter 雙向定位每個 ID
  - pool.py:215-226 `_find` 在所有主題檔中查 ID，重複就拒絕「duplicate stable ID in committed data」。search.py:365-366 遇到重複 ID 回報「duplicate entry or inconsistent topic metadata at this revision」。repository.py:278-292 同步時以 ID、links、supersedes 判斷語意衝突
  - pool.py:361-365：同一 ID 改類型時，從舊檔移除並寫進新檔，ID 不變。pool.py:76-82 `links`、`supersedes` 以 ID 建立關聯
  - tests/test_repository.py test_distinct_files_conflicting_id_preserved（109-119）；tests/test_search.py test_stable_id_current_commit_only_and_incremental（61-81）。requirements.csv L4 POOL-03、L20 POOL-19 驗收通過
  - 本次合成檢查：lesson 改成 acceptance 後，條目從 memory/delivery.md 移到 rules/delivery.md，get 取回同一 ID。兩個檔案出現相同 ID 時，search 與 propose 都被拒。`engineering/check-output` 與含大寫的 ID 被拒「invalid id」
  - 規格：03-memory-and-git.md:17、135；ADDITION-DIFF.md:42；ADDITION-TWO.md:52、68
- 差異：現行 ID 規則符合 ADDITION-DIFF 04 與 ADDITION-TWO §5、§8 要求的「穩定 ID、引用、Git 歷史不變」。ID 是全域的平面命名空間，不帶領域或目錄前綴，所以日後調整目錄不必改 ID。
- 限制：docs/gaps-2026-11-29.md:74 CORE-2：手動改主題檔名或分類後再核准，會產生重複 ID，之後這條查詢失敗（m1-design.md:148 列為 M1 前必修，尚未修）。唯一性只在 memory/、rules/ 的掃描範圍內檢查；`links` 不檢查目標 ID 是否存在。
- 驗證員更正：原判「已符合」改為「部分符合」。ID 機制本身已完成且有驗收，不必重做：SLUG 驗證（pool.py:20、65-66）；讀取時遇到重複 ID 即拒絕（pool.py:215-226、search.py:365-366）；改類型時搬檔但保留 ID（pool.py:361-365）；同步時判斷語意衝突（repository.py:278-292）；POOL-03、POOL-19 驗收通過。問題在於本列以 ADDITION-TWO §8 為依據，而現行程式遇到檔案結構調整會破壞資料。本次以 <暫存區>/recon/work-v7/verify2.py 重現 CORE-2（docs/gaps-2026-11-29.md:74）：擁有者以 git mv 把 memory/alpha.md 改名為 memory/renamed.md 並提交（docs/pool.md:36 允許手動編輯），之後對同一 ID 正常核准一筆修正，HEAD 中 memory/alpha.md 與 memory/renamed.md 就同時含有這個 ID。此後連無關條目的 search 與 get 都失敗，訊息為「duplicate entry or inconsistent topic metadata at this revision」，中斷的是整庫檢索，不只是那一條。m1-design.md:148 把它列為 M1 前必修，目前尚未修。links 接受任意文字（verify.py 中 ['not an id at all!','missing-id'] 都通過 validate），所以 ADDITION-TWO:91 要求的「引用一致」沒有程式保證。由程式執行的結構調整（layout-migrate，S1.0）還不存在，無法驗證。結論是部分符合：穩定 ID 符合原始規格，追加規格要求的「結構調整不破壞資料與引用」沒有達成。

#### 4c｜尚未完成｜七大專業領域（Domain）的實作

- 依據：
  - claudex/pool.py:24-25 REQUIRED／OPTIONAL 沒有任何領域欄位；pool.py:63 未知欄位一律拒絕「unknown or missing entry fields」。mcp.py:28-46 ENTRY_SCHEMA 的 additionalProperties 為 False。search.py:14-20 search 參數只有 query、task、limit、since、until
  - 全程式碼搜尋 domain、moment、seed：claudex/ 沒有任何實作命中
  - 本次合成檢查：帶 `domains:["product"]` 的 propose 被拒「unknown or missing entry fields」；經 MCP 送出回 isError「Invalid or unavailable request…」。手寫一個條目含 domains 欄位的主題檔並提交後，現行 search 整體失敗，訊息同上
  - 規格：ADDITION-TWO.md:19-31（§3 七大領域；31 行「最終檔案命名、映射和遷移另行討論」）、54-56（§6 主領域加關聯領域）、91（Markdown／索引列）。docs/m1-design.md:51-57（§2.2：選填 domains 欄位，1–5 個 slug，同時加入 pool.OPTIONAL、mcp.ENTRY_SCHEMA 與 search）。07-final-goal.md:29
  - f12ea34（未合併）：把 07:29 與 m1-design §2.2 改成 engineering、research、product、market、business、management、operations；偏好與全域規則可以不分領域；workflows 以 domains 欄位分類，資料夾維持平面
- 差異：七大領域只存在於 ADDITION-TWO 與分支上的 M1 設計，程式、資料、測試、驗收都沒有領域概念。現行 schema 無法表示主領域與關聯領域；用 tags 承載可行但沒有語意（見 C 列）。加入 domains 欄位屬於 schema 擴充，而舊版程式讀到含 domains 的主題檔會讓整個檢索失敗，所以所有裝置必須同時升級。ADDITION-DIFF.md:28 說「新增領域不應要求更換儲存格式」：條目格式本身確實不必改，但現行程式要新增任何領域資料夾，都得改四處路徑規則（_files、_TOPIC、_check_tree、_tree）。
- 限制：領域分類的一致性、跨領域檢索與遷移都沒有實測。ADDITION-TWO §4 的分類案例只是靜態文件核對（ADDITION-TWO.md:42）。

#### 4c2｜規格衝突｜main 上的領域清單文件差異

- 依據：
  - ADDITION-DIFF.md:13-18：候選領域檔 experiences/business、coding、css、design、idea、testing
  - ADDITION-TWO.md:21-29：Engineering、Research、Product、Market、Business、Management、Operations（commit 754d22e、e9404b0）
  - docs/m1-design.md:54（main，c41b42f）：起始領域為 business、coding、css、design、idea、testing、general。c41b42f 的父 commit 是 98569b4，不含 ADDITION-TWO，兩條線在 2c75041 合併後並存
  - 07-final-goal.md:29（main）只寫 `experiences/<領域>/<主題>.md`，沒有列出領域；07:3 只說併入 ADDITION-DIFF 01–04，沒提 ADDITION-TWO
  - docs/images/claudex-architecture.png 底部畫的是七大領域標籤（開發、研究、產品、市場、商務、管理、營運）
  - f12ea34（m1a-storage-foundation，未合併）把 07:29 與 m1-design §2.2 改成七大領域，並在 07:3 註明併入 ADDITION-TWO 中影響首版的部分
- 差異：main 上的 M1 設計用的是 ADDITION-DIFF 的六類加 general，ADDITION-TWO 與架構圖用的是七大領域，experiences 子資料夾的名稱因此對不上。f12ea34 已提出對齊方案但還沒合併，所以在 main 上仍是未解的衝突。
- 限制：這只是文件差異，兩份清單都沒有程式實作。是否以 f12ea34 為準，需要擁有者合併或確認。

#### 4d｜尚未完成｜專案目錄

- 依據：
  - ADDITION-TWO.md:47：專案限定內容可規劃各自的資料夾；「實際路徑與現有 memory/<topic>.md、rules/<topic>.md 的相容映射尚待設計及驗證，不能直接遷移既有庫」
  - 現行專案隔離靠 scope：pool.py:21 `project:<slug>`；search.py:201-205 依授權 scope 過濾。requirements.csv L7 POOL-06、L35 SEARCH-02 驗收通過
  - pool.py:47-49、65-66：topic 必須是 slug，`demo/delivery` 被拒「invalid topic」。pool.py:206-208 與 search.py:24 只掃一層目錄
  - 本次合成檢查：project:demo 的條目與 global 條目一起放在 memory/delivery.md，只授權 global 時查不到。手動提交 memory/demo/nested.md 後，search 與 `_files` 都看不到它，但 `_check_tree` 放行，同步時會被帶走
  - docs/m1-design.md §2.1（35-49）沒有專案資料夾。f12ea34 的 m1-design §8 寫明「專案資料夾規劃不在 M1」
- 差異：規格本身還沒定案（ADDITION-TWO 明列待設計），M1（含 f12ea34）也不納入。現行以 scope 欄位在資料層級隔離專案，實體目錄不分專案。
- 限制：若有人在記憶庫手動建立 memory/<專案>/ 子目錄，檔案會被同步保留但永遠不被檢索，是靜默的資料不可見。這是現行實作的風險，不是已驗收的行為。

#### 4e｜尚未完成｜資料遷移（既有記憶庫）

- 依據：
  - claudex/cli.py:13-21 沒有 layout-migrate 或任何遷移指令（本次合成檢查列出了 CLI 全部動作）
  - D:/git/ClaudeX-Memory-v1（只看結構）：根目錄有 `.claudex-memory`、`MEMORY.md`、`rules/`（1 個主題檔）；共 2 個 commit（init 一個，新增 rules 主題檔一個）；沒有遠端、沒有 .gitignore；沒有 preferences/、workflows/、experiences/、inbox/、RULES.md、CLAUDE.md、AGENTS.md。`.git/claudex/pool/` 有 7 個 event 檔，依 research_env.json 為 6 筆 pending、1 筆 approved
  - docs/m1-design.md:27：「擁有者的 D:/git/ClaudeX-Memory-v1 不在 M1 範圍內，日後遷移另行徵求同意」。m1-design.md:101-108（§2.6 layout-migrate 設計）。07-final-goal.md:50（S1.0 以合成的舊結構庫驗收遷移）
  - ADDITION-TWO.md:47、50-52；ADDITION-DIFF.md:20「此文件不啟動修改或遷移」（07:3 宣告這句由 07 §2–3 與 M1 設計取代）
- 差異：沒有遷移工具，也沒有任何資料被遷移。既有庫仍是 v1 的平面結構，符合「不得假定已遷移」與「正式庫的遷移要另經擁有者同意」。
- 限制：既有庫的 6 筆待審候選是以舊路徑規則存下 `original` 與 base，日後遷移要另外處理。合成舊結構庫的遷移驗收（S1.0）還沒進行。

### 第 5 項｜MCP 選配與直接 Markdown 操作

#### 5a｜部分符合｜MCP 工具集與權限界線

- 依據：
  - claudex/mcp.py:47-67 TOOLS 只有 search、get、propose；mcp.py:158-159 其他工具名回「unknown tool」；mcp.py:163-165 propose 先檢查 scope，再經 cli.dispatch 執行。pool.py:586-589 host 身分只能 propose，其餘動作回「owner review required」
  - tests/test_interface.py test_real_stdio_errors_permissions_and_restart（56-89）：可寫模式的工具為 {search,get,propose}（69 行），呼叫 approve 回 -32602（72 行）
  - requirements.csv L68 HOST-02「MCP 權限界線」驗收通過；04-integrations.md:4；02-architecture.md:5
  - 本次合成檢查（真實 stdio 子程序）：tools/list 為 get、propose、search；approve 回 -32602 unknown tool；以 host 身分 approve 或 reject 都回 owner review required
  - docs/m1-design.md:338（§3.10）沿用 search、get、propose，沒有核准
- 差異：符合原始規格 04:4（MCP 只查正式記憶、送候選，不核准、不安裝、不推送）與 07:85。ADDITION-DIFF.md:26 的「標準化 CRUD」在現行 MCP 中只以候選形式存在：新增、修正、停用都是經 propose 進入待審。
- 限制：宿主實機的送件證據只有 Codex CLI 0.144.6／0.164.0 的隔離可寫測試（docs/acceptance.md:41）；Claude Desktop 與 Antigravity 的送件仍待驗。
- 驗證員更正：原判「已符合」改為「部分符合」。以下幾點都成立：工具只有 search、get、propose；呼叫 approve 回 -32602；host 身分只能 propose（mcp.py:47-67、158-159；pool.py:586-589；test_interface.py:69、72；HOST-02 驗收通過）。但「權限界線」還包括範圍隔離，以及擁有者的動作不受宿主干擾，這兩點都有已確認的缺陷。本次以真實 stdio 子程序重現（<暫存區>/recon/work-v7/verify.py）：(1) CORE-9：以 --scope global 啟動的 MCP 去 propose 一個只存在於 project:secret 的 ID，回傳 isError=true；不存在的 ID 則回 pending。宿主可以藉此探測範圍外的 ID 是否存在（pool.py:249-253 的 _visible）。(2) CORE-12：宿主 propose 時使用 event_id 'undo-'+digest('obs-1')[:40]，被收為 pending；之後擁有者執行 feedback-revert 就失敗，訊息為「event collision」（pool.py:555-559）。gaps 把 CORE-9 對應到 07:85 的底線 1。所以整列應為部分符合：工具面符合原始規格 04:4，但界線還有兩個待修缺陷。

#### 5b｜部分符合｜--read-only 行為

- 依據：
  - mcp.py:104-108：read_only 時移除 propose。cli.py:22 定義唯讀動作集，78-79 其他動作回「this action requires write access」
  - mcp.py:13-20、146-148：initialize 不分模式都回同一段 INSTRUCTIONS，內含 "Record why, sources, scope and verifiable results with proposals" 與 "Propose distilled material only"
  - tests/test_interface.py 80、84、89 行：唯讀模式工具為 {search,get}；propose 回 -32602；CLI 唯讀 approve 退出碼 2。tests/test_search.py test_read_only_cli_cold_warm_and_stale（83-125）：唯讀查詢不寫索引也不建鎖檔
  - docs/gaps-2026-11-29.md:34 MCP-3（唯讀說明仍要求 propose）。restore.py:35-38 READ_ONLY_GUIDE 已改成「Draft … for human review without submitting them」
  - 本次合成檢查：唯讀工具為 get、search；propose 回 -32602 unknown tool；initialize 的 instructions 原文仍提到 proposals；CLI `--read-only propose` 退出碼 2，訊息「this action requires write access」
  - 驗收紀錄：docs/recheck-2026-11-29-windows.md:59-61 與 docs/acceptance.md:42（Codex 桌面在原對話呼叫唯讀 search、get）；docs/acceptance.md:25
- 差異：唯讀模式的工具集與寫入拒絕符合 04:30、06:62 與 ADDITION-DIFF.md:27「只讀環境可以讀取」。但 MCP 的初始化說明與唯讀模式自相矛盾（MCP-3），而且宿主引導檔（READ_ONLY_GUIDE）與 MCP instructions 兩處說法不一致。
- 限制：ADDITION-DIFF 03 的「無寫入權限則不得聲稱已完成更新」是宿主行為：程式只能保證沒有寫入工具，無法驗證模型怎麼說。Codex 桌面的唯讀驗收只有文字紀錄（與 gaps ACC-2 同類的限制）。

#### 5c｜已符合｜CLI 作為非 MCP 路徑

- 依據：
  - claudex/cli.py:13-21：CLI 提供 search、get、index、export、propose、import、preview、approve 等全部動作。mcp.py:7、165：MCP 只是包在 cli.dispatch 外面，兩者共用同一套核心與檢查
  - docs/usage.md:79「若 MCP 不通，使用上方 CLI 進行 Markdown 匯出與提案」；04-integrations.md:6
  - requirements.csv L70 HOST-04「CLI 後備」、L69 HOST-03、L67 HOST-01 驗收通過；tests/test_interface.py 75-87 行用 CLI 執行 preview、approve、export
  - 本次合成檢查：CLI propose 得到 pending，pending 有列出，approve 得到 approved，export 內含該條目
- 差異：就 ClaudeX 而言，MCP 不是讀寫記憶的必要條件（ADDITION-DIFF.md:26）。但 07:30 的「MCP 選配」指的是沒有 MCP 的 Agent 直接讀檔並寫入收件匣，那部分見 5d、5e。04:6 要求不得以 CLI 成功冒充宿主整合，矩陣另有 HOST-09 分列各宿主的 MCP 狀態。
- 限制：CLI 需要宿主能執行本機程序。只有檔案讀寫能力、不能執行指令的 Agent 不在這條路徑的涵蓋範圍內。

#### 5d｜尚未完成｜無 MCP 的直接寫入路徑（收件匣）

- 依據：
  - 規格：ADDITION-DIFF.md:27「可由具備合法檔案讀寫能力的 Agent 直接依規範操作」。07-final-goal.md:30「寫入一律放進 inbox/，由 ClaudeX 以相同檢查收進待審」、07:51、07:85。docs/m1-design.md:13、66、78-99（§2.5 收件匣）、162-173（§2.11 寫入通道）
  - 程式沒有收件匣：claudex/ 裡 inbox 只出現在 repository.py:388 的一行註解。repository.py:245-251 init 不建立 .gitignore
  - repository.py:59-60 clean() 以 `--untracked-files=all` 判斷。pool.py:347 核准拒絕「working tree or index changed; preserve local changes and retry」；pool.py:325 續行時拒絕「working tree changed; preserve and review local edits」
  - tests/test_pool.py test_pinned_review_dirty_conflict_and_interruption（73-76）：工作樹多出一個檔就拒絕核准
  - 本次合成檢查：在記憶庫建立 inbox/candidate.md 後，pending 只列出 CLI 送入的候選，收件匣檔沒有被收進；此時核准既有候選被拒「working tree or index changed; preserve local changes and retry」，刪掉該檔後才能核准
- 差異：目前唯一的寫入入口是 CLI 與 MCP 的 propose，外加 import、feedback 等擁有者 CLI 動作。依規範把 Markdown 寫進 inbox/ 的通道、格式檢查、`ib-` 事件 ID、inbox_scopes 與錯誤列報全部沒有實作。而且在 init 建立含 inbox/ 的 .gitignore 之前，任何留在工作樹的收件匣檔都會擋住所有核准。
- 限制：沒有宿主實測。S1.0 要求「一個沒有載入 ClaudeX MCP 的真實 Agent 會話寫入一個正確、一個錯誤的收件匣檔」，目前沒有任何證據。

#### 5e｜部分符合｜無 MCP 的直接讀檔與 Rule 共同規範

- 依據：
  - pool.py:126-137：主題檔是純 UTF-8 Markdown，front matter 是單行 JSON，任何能讀檔的 Agent 都讀得到。requirements.csv L8 POOL-07「純文字可離線讀編」驗收通過
  - repository.py:245-251：記憶庫內沒有 RULES.md、CLAUDE.md、AGENTS.md。repository.py:212-213 會讓同步拒絕這些根目錄檔名（本次合成檢查：提交 RULES.md 後 sync 被拒）
  - repository.py:247-249：MEMORY.md 只有固定兩行入口文字，不是索引。擁有者可以用 `index` 把 scope 專用目錄產生到本機（docs/traceability.md:162-171）
  - pool.py:191-199：候選存在 .git/claudex/pool，不在工作樹，所以直接讀正式目錄不會讀到候選
  - 規格：07-final-goal.md:30-31；docs/m1-design.md:61-70（§2.3 RULES.md 大綱，65 行為讀取規則）、124（§2.8 直接讀檔不受範圍隔離）；ADDITION-DIFF.md:25「Rule 是共同的資料格式及維護規範」
  - restore.py:26-33：宿主引導區塊只教 Agent 透過 ClaudeX 查詢，沒有教它直接讀檔
- 差異：直接讀 Markdown 在技術上可行，候選也不會混進來。但 07 所說「依 RULES.md 直接讀檔」的規範檔不存在：規則只寫在程式（pool.validate）與產品文件 docs/pool.md，記憶庫裡沒有給無 MCP Agent 的說明。CLI 與 MCP 共用同一套規則，直接操作則沒有庫內規範可循。直接讀檔不會套用 scope、status 與排除條件；07:31 已接受這個限制，需要硬隔離時靠分庫。【2026-12-06 更新】[擁有者決定 C](owner-decisions-2026-12-06.md#c-單一記憶庫)：一個人只用一個記憶庫，工作與生活用範圍區分；分庫不再是預設做法。
- 限制：沒有任何「無 MCP 的 Agent 直接讀庫」的實測紀錄。直接讀檔時能否正確略過非 active 條目、只用授權的 scope，完全取決於 Agent 自律。

#### 5f｜已符合｜候選與正式資料的界線

- 依據：
  - pool.py:191-199：候選存成 `.git/claudex/pool/event-*.json`，不進 Git 樹，也不隨 push。pool.py:605-609：pending 只列 pending、returned、prepared
  - search.py:49-62、311-312、357：檢索只讀 HEAD 已提交的 memory/、rules/ 主題 blob。search.py:204 只取 status 為 active 且在授權 scope 內的條目
  - tests/test_interface.py 70-71 行：MCP propose 後 search 為空。tests/test_search.py 66-67 行：未提交的修改不影響 get。tests/test_repository.py test_bare_two_machines_offline_merge_backup_and_repeat：私有佇列不在 clone 裡
  - requirements.csv L12 POOL-11、L35 SEARCH-02、L38 SEARCH-05 驗收通過
  - 本次合成檢查：MCP 與 CLI 送出的候選在核准前 search 都是空的；直接改工作樹裡的主題檔，get 仍回 HEAD 的內容
- 差異：符合 01:12、03:21 與 07:85（未核准條目的正式查詢命中為 0）。候選、預覽、評審意見與本機政策都只存在私有目錄。SQLite 索引是衍生資料，不是第二個權威來源。
- 限制：這條界線的定義是「HEAD 已提交即正式」：繞過 ClaudeX、直接用 Git 提交的主題檔也會被當成正式資料（見 5g）。

#### 5g｜尚未完成｜繞過 ClaudeX 直接提交正式 Markdown

- 依據：
  - docs/pool.md:36「編輯時維持這個格式，檢查 diff 後再以 Git 提交。檢索讀取指定的已提交內容」。tests/test_search.py 30-36 行與 tests/test_repository.py 38-49 行的測試本身，就是用 format_topic 寫檔後直接 git commit
  - 本次合成檢查：用一般 git commit 新增格式正確的 memory/handmade.md，search 立即命中「handmade」，卻沒有任何候選或核准紀錄。提交格式錯誤的 memory/broken.md 後，search 與 propose（_find 會解析所有主題檔）全部失敗「invalid topic header」，直到移除該檔為止
  - 07-final-goal.md:85（底線 1：正式記憶只經擁有者核准，或符合 authorize 條件並有收據）。docs/m1-design.md:66（RULES.md 規定不直接修改正式檔）、419-421（§4.5 未列管 commit 偵測，並承認「不是硬性邊界」）
  - docs/gaps-2026-11-29.md:74 CORE-2（手動改檔名或分類造成重複 ID）
- 差異：程式不區分 ClaudeX 核准產生的 commit 和其他 commit。這與 ADDITION-DIFF 03「Markdown／Git 是唯一真實來源」一致，卻與 07 底線 1「正式記憶只經核准」有張力。擁有者手動編輯是文件允許的；但有檔案寫入權的 Agent 直接提交，同樣會變成正式資料，而 07 底線 1 所依賴的偵測（M1 §4.5 的 ClaudeX commit 紀錄與 hook-status 列報）尚未實作。手動提交只要格式錯誤，整個記憶庫的檢索與送件就會失效。
- 限制：偵測設計本身只能事後列報，無法事前阻止（m1-design.md:420、505）。本列只描述現行程式行為，沒有在真實宿主重現。

#### 5h｜部分符合｜架構圖「MCP 選配：唯讀查詢」與 04／07／ADDITION-DIFF 03

- 依據：
  - docs/images/claudex-architecture.png：MCP Server 標為「(選配：唯讀查詢)」；元件說明 4 寫「選擇性提供唯讀查詢，讓需求端以受控方式查詢 Markdown 記憶庫內容」；寫入事件流是 Hook → Skill → 程式檢查 → 使用者授權審閱 → Markdown → Git，MCP 不在寫入流程中
  - ADDITION-TWO.md:74：圖「屬設計草案，非新增實作或驗收依據，既有規格不因此變動」。ADDITION-TWO.md:90 的「MCP（選配）」列要求提供「文件與現有介面相容性說明」
  - 04-integrations.md:4（Host 透過 MCP 查正式記憶、提交候選）。07-final-goal.md:22-25（各宿主首版都要「送件」）、85（候選可經 MCP 送出）。ADDITION-DIFF.md:26（MCP 提供結構化查詢及標準化 CRUD）
  - 實作：mcp.py:47-67 可寫模式含 propose；mcp.py:108 `--read-only` 時只剩 search、get；restore 的 adapter 有 `read_only` 選項（docs/restore.md:69）
  - f12ea34（未合併）的 m1-design §8：「圖上 MCP 為唯讀查詢，原規格與 07 要求宿主能送候選，因此 M1 的 MCP 保留 propose」
- 差異：圖把 MCP 畫成唯讀；04／07 要求宿主經 MCP 送候選；ADDITION-DIFF 03 更說 MCP 提供標準化 CRUD。三處說法不同。main 上沒有任何文件記錄這個差異怎麼處理；f12ea34 已記錄並決定保留 propose。現行程式兩種配置都支援（可寫模式或 --read-only），不改程式就能符合任一解讀，但文件需要定案。
- 限制：圖是設計草案，不構成驗收依據；本列只判定文件層級的差異。
- 驗證員更正：原判「規格衝突」改為「部分符合」。圖的內容已核對：MCP Server 標示為「（選配：唯讀查詢）」，元件說明 4 寫「選擇性提供唯讀查詢」，寫入事件流是 Hook→Skill→程式→使用者授權審閱→Markdown→Git，MCP 不在其中。但優先序在 main 上已經確定：圖不改變既有規格（ADDITION-TWO:74、84），而 04:4、07:22-25、07:85，以及經 07:3 併入的 ADDITION-DIFF:26（MCP 提供結構化查詢及標準化 CRUD），都要求宿主能經 MCP 送候選。所以這不是需要擁有者裁決的規格衝突，結論就是保留 propose。圖上的「唯讀」可以解讀為 MCP 不直接寫正式記憶，與現行「只建候選、不能核准」一致。現行實作兩種配置都有（mcp.py:47-67、108；restore.md:69）。真正缺的是 ADDITION-TWO:90 要求的「文件與現有介面相容性說明」：main 上沒有，只有未合併的 f12ea34 §8 補上。故為部分符合。

### 第 6 項｜宿主支援、事件與首版驗收基準

#### 6a｜尚未完成｜Claude Code（07 指定的主力宿主）的接入與實機驗收

- 依據：
  - 07-final-goal.md:18,22 —「首發由三個增為四個，Claude Code 為主力」；Claude Code 列要求查詢、送件，並由 Stop／PreCompact／SessionEnd／UserPromptSubmit 產生待審候選
  - 07-final-goal.md:39,53 —「Claude Code hooks：列為首版必要」；S1.1「以 ClaudeX 的還原／接入功能安裝 Claude Code 的 MCP 與 hooks，不手動設定」
  - claudex/restore.py:19 — HOSTS 只有 codex、claude-desktop、antigravity；:368-371 adapter 只接受 config.toml／claude_desktop_config.json／mcp_config.json；:461-462 hosts 探測清單不含 Claude Code
  - 本次實跑 work-689j/jcheck.json（J7_hosts.adapter_claude_code）— adapter-plan host=claude-code 回 rc=1「claudex: unsupported host」；hosts 輸出只有 codex、antigravity、claude-desktop 三個鍵
  - docs/acceptance.md:45 — Claude Code「相容性待定，VM 無 CLI」，連線、查詢、提案、重開皆「未測」，hook「獨立待定」
  - docs/gaps-2026-11-29.md:14,15,23 — 接入只支援三個宿主；產品沒有任何 hook 程式；在 Claude Code 安裝 hooks 需擁有者同意
  - docs/m1-design.md:1,136,138,175-218,381-393 — claude-code adapter 與 claudex/hook.py 只是設計；git log origin/main -- claudex tests：產品程式最後變更於 6747604，之後沒有程式提交
  - research_env.json — Code 分頁使用 Claude Code 2.1.309；ClaudeX 沒有在任何範圍註冊為 MCP；~/.claude/settings.json 沒有 ClaudeX hook
- 差異：原始規劃（README.md:28、04-integrations.md:15）把 Claude Code 當成『獨立相容性項／若配置納入』；06-v1-acceptance.md:24 把『是否在 v1 加上 Claude Code hook 實作』列為尚待決定；requirements.csv:100（FUT-07）列為後續／不適用，矩陣也沒有 Claude Code 列。07 把它改成主力宿主、hooks 為必要，並宣告優先於 01–06（07:3）。目前的實作與驗收紀錄裡完全沒有 Claude Code 的接入、hook 或實機結果。
- 限制：ClaudeX 的 stdio MCP 是通用協定，手動寫進 Claude Code 設定或許能載入，但沒有測過，而且 07 S1.1 不接受手動設定作為驗收。安裝 hooks 需擁有者同意（gaps:23）。本次沒有啟動或修改任何宿主設定。

#### 6b｜尚未完成｜Hook 事件 Stop／PreCompact／SessionEnd／UserPromptSubmit（自動沉澱）

- 依據：
  - claudex/*.py — 只有 restore.py:465 回報 hooks: unverified，以及 repository.py:28 停用 Git hooksPath；沒有任何 hook 進入點或處理程式。acceptance/、tests/ 也沒有 hook 腳本
  - docs/gaps-2026-11-29.md:15,16 —「產品沒有任何 hook 程式；Codex 的『通過』用的是測試用 hook」；沒有 hook 失敗或逾時的處理（07 底線 6）
  - docs/recheck-2026-11-29-windows.md:55,57 — Windows Codex CLI 0.164.0 的暫存 hook 收到 SessionStart、UserPromptSubmit、Stop、PreCompact、PostCompact，正常結束時收到 SessionEnd；1 秒逾時與退出碼 1 都回報 failed，其他 hook 與回合照常完成；重送時 Codex 會再送一次事件，去重交給下游
  - docs/recheck-2026-11-29-windows.md:67-75 — Codex 桌面隨附 App Server 0.171.0-alpha.13.2 在隔離設定下用測試 hook 呼叫 ClaudeX propose：Stop 一筆、PreCompact（manual 與 auto）各一筆、UserPromptSubmit「以後」一筆；重送沿用同一事件 ID；「這次」不進待審
  - docs/recheck-2026-11-29-windows.md:77 — HOST-05 維持部分已測；日常桌面介面的掛鉤信任、桌面 SessionEnd 候選、任意對話的語意萃取，以及其他宿主都還要實測
  - docs/requirements.csv:71 — HOST-05「部分已測」；docs/acceptance.md:41-44 自動 hook 欄：Codex CLI 有證據、Codex 桌面待核准、Antigravity 與 Claude Desktop 未測
  - 07-final-goal.md:22,54-56,90 — Claude Code 四個事件都要產生待審候選；兩個事件捕捉同一內容時只留一筆；hooks 失敗或逾時不能阻擋工作，且要留下紀錄
  - 06-v1-acceptance.md:21 —「自動 hooks 有單獨可重現測試；未通過仍可手動，但不得宣傳為已支援自動擷取」
- 差異：逐事件現況。Stop：Codex CLI 的宿主事件已觀測到，桌面隨附後端用測試 hook 產生過候選，Claude Code 沒有任何紀錄。PreCompact：Codex CLI（manual）與隨附後端（manual／auto）有紀錄；Claude Code 沒有，research_env 也顯示本機任何地方都沒設定 PreCompact hook。SessionEnd：Codex CLI 正常結束時有事件，但沒有任何宿主留下 SessionEnd→候選的紀錄。UserPromptSubmit：Codex CLI 可以傳遞修正文字，隨附後端的「以後／這次」分流與重送有證據；Claude Code 沒有。以上全部是宿主本身的能力或測試用 hook，不是產品功能。docs/acceptance.md:43 把隨附後端標為「通過」，gaps:78（ACC-7）指出應改寫成『以測試 hook 通過』。
- 限制：測試 hook 的腳本與原始紀錄沒有存進 repo，證據只有文字敘述。06:64 與 HOST-05 要求的 Codex 桌面真實事件，07:27 已改為非首版必要。Desktop Code 分頁中 SessionEnd 何時觸發（封存、關閉視窗、結束 Desktop）在本機尚未確認（research_env）。

#### 6c｜部分符合｜Codex CLI（Windows／Linux）

- 依據：
  - 07-final-goal.md:23 — Codex 首版要通過：查詢、送件、新會話讀回
  - docs/acceptance.md:41 — Windows 0.144.6、0.164.0：原生 app-server 工具通道通過；0.164.0 實際模型查詢通過；兩版隔離可寫測試通過；兩版新會話讀回通過
  - docs/recheck-2026-11-29-windows.md:38 — 在原生對話中搜尋、送出修正，核准後同一對話與第二個對話讀到一致的新版；「此流程的工具選擇由測試程式控制」
  - docs/recheck-2026-11-29-windows.md:40-47 — HOST-07：0.164.0 的新模型會話自行依序呼叫唯讀 search、get 與合成檔檢查工具，ID、scope、來源、SHA、檔案雜湊都與獨立核對一致；0.144.6 的模型呼叫在抵達 MCP 前就被取消
  - docs/recheck-2026-11-29-windows.md:51 — CASE-05：同一模型回合、同一 MCP 程序先後讀到 v1 與 v2
  - docs/requirements.csv:73 — HOST-07「驗收通過」；acceptance/codex_client.py:1,149-176 — 註明「no model turn」，由測試程式經 mcpServer/tool/call 呼叫 search、propose、get
  - docs/acceptance.md:40,48 — Linux 0.172.0-alpha.2 列得出 get、propose、search，但 thread/start 被 bubblewrap 擋下
  - 本次實跑 work-689j/jcheck.json（J7_hosts.hosts）— 本機 PATH 偵測到 codex 0.164.0（Volta shim），hooks 欄為 unverified
- 差異：對照 07：查詢（模型自行呼叫）與新會話讀回已有 Windows 實機證據；送件只在測試程式驅動的原生通道與隔離可寫設定中驗過，沒有模型自己送出 propose 的紀錄。docs/gaps-2026-11-29.md:77（ACC-2）指出 HOST-07 改為通過時只有文字敘述，repo 沒有保存 codex exec 腳本或原始輸出。Linux 受阻不影響 07，因為首版只要求 Windows。
- 限制：測試程式驅動的原生 app-server 呼叫算不算 07 底線 7 的『實機通過』，需要擁有者確認。跨使用者回合的明確修正與另一宿主接手仍待驗（recheck:51）。

#### 6d｜部分符合｜Codex 桌面（含隨附 App Server）

- 依據：
  - docs/acceptance.md:42 — Codex 桌面 26.1120.6357.0：原對話列出並呼叫唯讀 search、get，取得來源與 Git 版本；完整退出後重開原對話通過；「個人庫唯讀，桌面送件待驗」；hook 欄為「待核准測試掛鉤並實際觸發」
  - docs/recheck-2026-11-29-windows.md:61 — 用 Ctrl+Q 完整退出再重開原對話後，模型直接呼叫唯讀 search、get，核對 ID、來源與 Git 版本
  - docs/recheck-2026-11-29-windows.md:63 — 在獨立測試庫用 distill 讀取明選訊息，宿主整理後 propose，preview 維持 pending，正式版本未變
  - docs/recheck-2026-11-29-windows.md:65-77 — 隨附後端在隔離環境用測試 hook 通過三種時機；日常桌面介面的掛鉤信任與實際送件仍待驗
  - docs/codex-desktop-distillation.md:36-41 — 驗證現況同上；桌面結束路徑、任意對話的語意沉澱與正式自動提升仍待驗收
  - 06-v1-acceptance.md:62-65 — Windows 桌面補充驗收要求原對話查詢、手動沉澱，以及 Stop／PreCompact／UserPromptSubmit 與候選的對應
  - 07-final-goal.md:27 —「Codex 桌面自動沉澱不列首版必要，未通過不得宣稱支援」
- 差異：06 的桌面補充驗收（06:64）與 HOST-05 的驗收條件（requirements.csv:71）都要求桌面真實事件；07:27 改為非首版必要。桌面查詢與重開已在實機通過。桌面介面內的送件、日常介面的 hook 觸發都還沒驗；隨附後端的結果來自測試 hook（ACC-7）。
- 限制：07 的 Codex 列沒有區分 CLI 與桌面；若以桌面為準，『送件』仍缺實機證據。個人庫是唯讀接入，送件測試改在獨立測試庫進行。

#### 6e｜待驗證｜Claude Desktop 聊天

- 依據：
  - 07-final-goal.md:25 — 首版要通過：查詢、送件；待審期間正式查詢無命中，宿主不能核准
  - 06-v1-acceptance.md:4,66；04-integrations.md:12 — 原規格：從 Claude Desktop 送候選、待審期間查不到、不能直接批准；修改既有設定前要先授權並備份
  - docs/requirements.csv:72 — HOST-06「受阻」；docs/acceptance.md:39 — 4.4212.0.0 已安裝，合成庫接入、查詢、提案、重開皆「待驗」，hook「未測」
  - docs/recheck-2026-11-29-windows.md:100 —「Claude Desktop 有既有 MCP 設定，需要隔離的 app profile 或獲准的設定套用與重啟」；docs/gaps-2026-11-29.md:29 —「沒有任何實機證據」
  - claudex/restore.py:366-457；tests/test_restore.py:155-173 — 產生 claude_desktop_config.json 的受管區塊，保留既有設定並備份（合成 JSON）；docs/recheck-2026-11-29-windows.md:30 — 從生成的 Claude Desktop JSON 啟動唯讀 MCP，只列 search、get
  - 本次實跑 work-689j/jcheck.json（J7_hosts）— hosts 經 WindowsApps 別名偵測到 claude-desktop（version 為 null）；adapter-plan claude-desktop read_only 回 ready（只產生預覽，未寫入）
  - research_env.json — 實際的 Desktop 是 MSIX 安裝，設定檔在 %LOCALAPPDATA%/Claude-Data/claude_pzs8sxrjxfjjc/claude_desktop_config.json，ClaudeX 沒有註冊
- 差異：實作面已有通用的 stdio MCP 與 Claude Desktop 設定 adapter，但沒有任何在 Claude Desktop 對話內查詢、送件或確認待審不可見的紀錄。research_env 依程式閱讀推測 hosts 找不到 MSIX 安裝；本次實跑顯示可以經 App Execution Alias 偵測到，只是版本為 null，manifest 的相容判斷仍需擁有者提供版本。
- 限制：需要擁有者授權暫時修改既有設定（先備份、重啟、測完還原）才拿得到證據。在那之前無法判定符合或不符合。

#### 6f｜部分符合｜Antigravity（桌面 2.29.0／CLI 1.4.9）

- 依據：
  - 07-final-goal.md:24 — 首版要通過：查詢、送件、重開後讀回
  - docs/recheck-2026-11-29-windows.md:100 — agy -i /mcp 從工作區 .agents/mcp_config.json 與暫存使用者設定啟動 ClaudeX，實際送出 initialize、notifications/initialized、tools/list；隔離介面停在首次登入
  - docs/requirements.csv:74 — HOST-08「部分已測」；docs/acceptance.md:44 — 正式查詢與提案「登入後待驗」，重開「待驗」，hook「未測」
  - docs/gaps-2026-11-29.md:30 — 受阻，需要擁有者完成登入
  - claudex/restore.py:368-369；tests/test_restore.py:155-173 — mcp_config.json adapter 的合成測試；docs/recheck-2026-11-29-windows.md:30 — 從生成的 Antigravity JSON 啟動唯讀 MCP
  - 本次實跑 work-689j/jcheck.json（J7_hosts.hosts）— PATH 偵測到 agy（version 為 null）
- 差異：連線層（啟動 MCP、列出工具）已在 Windows 實機驗證；07 要求的查詢、送件、重開後讀回都還沒做。06:8 與 07:24 對 Antigravity 的要求一致。
- 限制：需要擁有者完成首次登入。07 對 Antigravity 沒有 hook 要求，hook 未測不影響首版。

#### 6g｜部分符合｜各文件對首版宿主與事件基準的差異

- 依據：
  - README.md:28 —「首發目標：Claude（先以 Claude Desktop 驗證）、Codex、Antigravity」，Claude Code hooks 是獨立相容性項
  - 04-integrations.md:15 — Claude Code（獨立驗證）「若配置納入」；06-v1-acceptance.md:8 —「三宿主都必須明確記錄 MCP 結果」；06:24 的尚待決定事項包含 Claude Code hook
  - 06-v1-acceptance.md:64 與 docs/requirements.csv:71（HOST-05）— Codex 桌面要核對真實 Stop、PreCompact（或另測 SessionEnd）與明確修正
  - docs/requirements.csv:100（FUT-07）— Claude Code hooks 為「待定」「後續／不適用」，不計入首版；矩陣沒有 Claude Code 列（docs/gaps-2026-11-29.md:90）
  - docs/acceptance.md:45,50 — Claude Code「相容性待定」；「Claude Code hooks 維持原規格的後續或待定狀態」
  - 07-final-goal.md:3,18,22,27,34-40 — 與 01–06 衝突時以 07 為準；四個宿主、Claude Code 為主力且四個事件必要；Codex 桌面自動沉澱非首版必要；06 的尚待決定逐項裁決；矩陣不再單獨決定首版是否完成
  - docs/images/claudex-architecture.png — MCP Server 標示「選配：唯讀查詢」；07-final-goal.md:62-63（S2.1–S2.2）卻要求 Codex、Antigravity、Claude Desktop 經 MCP 送候選
- 差異：方向已由 07 的優先條款裁決：Claude Code 是主力、hooks 必要、Codex 桌面自動沉澱改為非必要、PreCompact 與 SessionEnd 都要。但 requirements.csv（HOST-05 的條件、FUT-07、沒有 Claude Code 列）、docs/acceptance.md 的宿主表與 README 的首發敘述仍停在舊基準。PROGRESS.md:51 的 80／5／7 統計是舊的 92 列首版分母，不是 07 的 S1–S4。f12ea34（未合併）在 m1-design 記下了架構圖『唯讀 MCP』與現行可寫 propose 的差異。
- 限制：07 已宣告優先，所以這是文件未同步，不是產品方向未決。不過依 ADDITION-RECONCILIATION 的要求，矩陣與驗收報告更新前，不能把舊的『驗收通過』計數直接當成 07 的完成度。
- 驗證員更正：原判「規格衝突」改為「部分符合」。列中各處文字差異都真實存在：README.md:28、04-integrations.md:15、06-v1-acceptance.md:8,24,64、requirements.csv:71,100、acceptance.md:45,50、PROGRESS.md:51。但它們都已經被裁決：
- 07:3 宣告與 01–06 衝突時以 07 為準，矩陣不再單獨決定首版是否完成。
- 07:18,22,27 定了四個宿主、Claude Code 為主力且四個事件必要、Codex 桌面自動沉澱非首版必要。
- 07:34-40 逐項處理 06:24 的尚待決定事項，包含 Claude Code hooks。

checker 自己在限制欄也寫「這是文件未同步，不是產品方向未決」。ADDITION-RECONCILIATION.md:16 只要求未決的衝突不得視為已解；已裁決的不該再標規格衝突，否則擁有者會以為還有事要他決定。

實際狀態：docs/gaps-2026-11-29.md 與 docs/m1-design.md 已經依 07 撰寫。仍停在舊基準的有：requirements.csv（HOST-05 驗收條件、FUT-07、沒有 Claude Code 的 HOST 列）、docs/acceptance.md 的宿主表與 :50、README.md:28、PROGRESS.md:51 的 80／5／7。gaps:85-90 已把這些列為「文件過時」，執行者是 Agent。

ADDITION-TWO 的「原始規格仍為既有版本基準」（:84）與「不改原有宿主事件」（:108），是在 07 合併前寫在 main 上的（6dca471、97c3b1a，早於 2c75041）。它們沒有列宿主清單，不會重開這項衝突。07 與兩份 Addition 之間的權威關係屬於第 1 項。主線在匯出後的 1386dcb 只新增 NON-FUNCTIONAL-REQUIREMENTS.md，不影響本列。

結論改為部分符合：基準已定，下游文件只同步了一部分。

#### 6h｜尚未完成｜07 首版完成基準中與宿主／事件相關的情境（S1、S2、底線 6 與 7）

- 依據：
  - 07-final-goal.md:44 —「S1–S4 全數通過且第 4 節底線成立，首版才算完成」；宿主本身不提供某項能力時列為受阻，不算通過
  - 07-final-goal.md:46-58 — S1（Claude Code 日常迴圈）每一步都依賴 Claude Code adapter 與 hooks，兩者都未實作（見 6a、6b）
  - 07-final-goal.md:60-67 — S2：Codex、Antigravity、Claude Desktop 聊天連上同一份資料並各送一筆候選；Antigravity 重開後讀回；兩種任務跨宿主；在 Claude Code 修正後另一宿主讀到新版；Windows 檢索門檻
  - docs/acceptance.md:5 —「整體首版驗收仍受阻」；docs/gaps-2026-11-29.md:12-23 — M1 表中 Claude Code adapter、hook 程式、hook 失敗處理皆「未實作」，CASE-05 在 Claude Code「未實測」，安裝 hooks「受阻（需要擁有者）」；:29-32 HOST-06、HOST-08 受阻，CASE-02、CASE-03 未實測
  - docs/recheck-2026-11-29-windows.md:83-87 — Windows 10,000 條熱查詢 p95 139.90 ms，符合門檻；docs/gaps-2026-11-29.md:36（BENCH-1）指出測資太單純，寬鬆查詢可能超過 250 ms
  - 07-final-goal.md:90-91（底線 6、7）— hooks 失敗不能阻擋工作且要留紀錄；模擬與替代客戶端不算實機。目前沒有 hook，底線 6 無從驗證
- 差異：S1 的 Claude Code 路徑還沒有任何程式（產品程式停在 6747604）。S2 只有 Codex 有實機查詢與讀回，Antigravity 只到連線，Claude Desktop 沒有證據。S2.6 的檢索門檻已在 Windows 量測，但測資被指出過於單純。
- 限制：本列只整理宿主與事件面向。S3（換機與同步）見 J7；S4（擁有者真人實測）尚未開始（07:93-104、docs/gaps-2026-11-29.md:61）。

#### 6i｜部分符合｜CASE-01～12 合成工作案例對應 07 宿主要求

- 依據：
  - docs/requirements.csv:76-78,87 — CASE-01（端到端跨宿主換機）、CASE-02（三宿主動態組合）、CASE-03（日間改善閉環）、CASE-12（成效對照）皆「受阻」
  - docs/requirements.csv:80,82 — CASE-05（同一會話即時生效）、CASE-07（原型）為「部分已測」
  - docs/requirements.csv:79,81,83-86 — CASE-04、06、08、09、10、11「驗收通過」，證據是 Dot Agent 經 CLI 或 MCP SDK 執行的合成工作（acceptance/runs/a-assisted.md:7、b-assisted.md:36、b-control.md）
  - docs/gaps-2026-11-29.md:32 — CASE-02 的原型交付物只是複製一個現成檔案（acceptance/prototype.py:26-27）
  - 07-final-goal.md:65-66,91 — S2.4／S2.5 要求在 Claude Code 與另一宿主實際執行；模擬與替代客戶端不算實機
- 差異：已通過的 CASE 列是產品與方法遷移的真實執行證據，但執行者是 Dot Agent 與參考 SDK／CLI，不是 07 指定的 Claude Code、Codex、Antigravity、Claude Desktop；依 07 底線 7，不能直接當成宿主實機通過。06:44、06:56-57 要求的三宿主輪替與跨宿主新版讀回都還沒做。
- 限制：07:3 把矩陣降為證據來源，不再單獨決定首版是否完成；CASE 列尚未依 07 重新分類（docs/gaps-2026-11-29.md:90）。

### 第 7 項｜十二種 type、Moment 檢查項目與 Domain

#### 7a｜已符合｜十二種 type

- 依據：
  - claudex/pool.py:17 TYPES 共 12 種：background、preference、collaboration-rule、judgment-principle、lesson、method、template、acceptance、project-context、decision、progress、resource。pool.py:18 定義 RULES。pool.py:23、100-101、122-123：method 必須附 10 欄交接資料
  - 01-requirements.md:18；03-memory-and-git.md:29-42；agent-skills/_drafts/memory-classification/SKILL.md:14-27 使用同一組 12 個英文識別碼
  - tests/test_pool.py test_all_types_and_method_handoff（200-212：memory 9 條、rules 3 條）。docs/traceability.md:42-104（12 類 × 4 種來源 × 3 種 scope 的實驗輸出 PASS）。requirements.csv L6 POOL-05 驗收通過
  - 本次合成檢查：pool.TYPES 共 12 種；RULES 為 acceptance、collaboration-rule、judgment-principle
- 差異：程式、原始規格與 SKILL 草案的 12 種 type 一致。ADDITION-TWO §5 與 SKILL:29 都明確表示不新增也不取代 type。SKILL 的「Rule」呈現群組正好等於 pool.RULES 的三種。
- 限制：type 判斷的語意品質取決於宿主模型，目前只有合成案例的證據。

#### 7b｜已符合｜unclassified 的處理

- 依據：
  - pool.py:67：validate 接受 `unclassified`。pool.py:118-119：promotable 要求 type 屬於 TYPES，否則回「classification, source and verification required」；pool.py:349 在核准前呼叫它。search.py:107-109：為有效條目建索引時再檢查一次
  - docs/pool.md:38「宿主可以用 unclassified 送入分類不明的候選。只有完成分類並具來源、證據者可提升」。SKILL.md:29「尚無可判斷證據者標 unclassified，不把推測當有效記憶」。docs/m1-design.md:49、108
  - 本次合成檢查：unclassified 的 propose 得到 pending；approve 被拒「classification, source and verification required」；rebase 成 collaboration-rule 後核准成功。手動提交一條 active 的 unclassified 條目，search 整體失敗，訊息相同；disabled 的 unclassified 條目則不影響查詢
- 差異：現行行為與 SKILL 草案、M1 設計一致：unclassified 只能停在待審，核准前必須改成正式類型。
- 限制：tests/ 沒有 unclassified 的專屬回歸測試（全文搜尋無命中），本列靠程式碼與本次合成檢查佐證。手動提交的 active unclassified 條目會讓整個檢索失敗，屬於健壯性問題。

#### 7c｜已符合｜未確認的分類候選不當成正式資料

- 依據：
  - pool.py:463-471：新候選的狀態是 pending、task-only 或 duplicate。pool.py:390-397：自動提升排除 ambiguous、外部來源與 lesson／acceptance／preference／method 以外的類型，而且差異只能落在 body、why、evidence、method，所以 type、tags、scope 的變更都要人工審查。pool.py:462 註解「A corrected classification or scope is high impact」
  - search.py:204 只取已提交且 active 的條目；候選不在 Git 樹裡（pool.py:191-199）
  - requirements.csv L12 POOL-11、L21 POOL-20 驗收通過；tests/test_interface.py 70-71 行
  - 本次合成檢查：unclassified 與 ambiguous 候選在待審期間 search 為空；pending 有列出 u-1
- 差異：符合 ADDITION-RECONCILIATION 第 7 項「未確認的分類候選不當成正式 type 或決策」，也符合 SKILL.md:52「尚未確認的方案記為候選」。
- 限制：SKILL 草案尚未接入程式（SKILL.md:8、ADDITION-TWO.md:35），目前沒有任何自動分類會產生候選；本列只驗證收件端與檢索端的界線。

#### 7d｜部分符合｜ClaudeX Moment 五項與現行四個沉澱角度

- 依據：
  - claudex/history.py:77「inspect outcome, decision/why, method/details and lesson」，等同 03-memory-and-git.md:44-46 與 01-requirements.md:19 的四角度（成果、決策、方法、經驗）
  - ADDITION-TWO.md:46 的 Moment：偏好、協作規則、工作流程、實戰經驗、重要決策，且「不取代原十二種 type 或現有觸發條件」
  - mcp.py:13-20 的 INSTRUCTIONS 與 restore.py:26-33 的 GUIDE 都沒有 Moment 或四角度清單
  - requirements.csv L10 POOL-09（四角度）驗收通過，證據為 docs/traceability.md:109-113 的合成舊對話實驗
  - f12ea34（未合併）的 m1-design §3.7 把 Moment 加進提煉提示作為檢查角度（只是設計，未實作）
  - 本次合成檢查：distill 回傳的 distillation 指引原文就是上述四角度
- 差異：Moment 本身沒有實作。現行四角度與 Moment 重疊三項（決策；方法對工作流程；教訓對實戰經驗），少了「偏好」與「協作規則」兩個檢查角度，而 Moment 沒有「成果」。03:148 寫明「已確認的 12 類與四個角度保留」，Moment 要取代還是併用四角度尚未定案。
- 限制：兩者都只是提示文字，沒有程式檢查，也沒有任何以 Moment 進行的實測。

#### 7e｜待驗證｜Domain 與 type／scope 分開、不建立平行資料模型

- 依據：
  - claudex/ 只有一套條目 schema（pool.py:24-26 REQUIRED／OPTIONAL／SYSTEM）、一種正式儲存（主題檔）與一個候選佇列；全文搜尋 domain、moment、seed、dream 都沒有實作命中
  - ADDITION-TWO.md:50-52「新增的 Domain、Moment 與初始資料不是平行的第二套權威資料模型」；ADDITION-DIFF.md:11、20、42
  - agent-skills/_drafts/memory-classification/SKILL.md:8「尚未接入 CLI、MCP、Hooks 或 Dream Mode」；ADDITION-TWO.md:35
  - docs/m1-design.md:53-57 計畫在同一條目上加選填的 domains 欄位，不另建資料庫
- 差異：目前沒有平行的資料模型，原因是 Domain 與 Moment 都還沒實作。M1 設計的方向（在同一條目加欄位）也沒有另建模型。
- 限制：這是「尚未新增任何東西」的狀態，不代表 Domain 已經整合；Domain 本身見 4c。
- 驗證員更正：原判「已符合」改為「待驗證」。claudex/ 只有一套條目 schema（pool.py:24-26）、一種正式儲存與一個候選佇列，domain、moment、dream 全文搜尋零命中（本次 Grep）。「不建立平行資料模型」之所以成立，只是因為 Domain 與 Moment 都還不存在，屬於空泛成立；「Domain 與 type／scope 分開」目前無從檢驗。依規則，不能因為設計文件描述了就判已符合。能判定的證據是：M1a 依 m1-design.md:53-57 把 domains 加進同一條目（pool.OPTIONAL、mcp.ENTRY_SCHEMA、search 過濾參數）之後，用測試證明跨領域條目只存一份、能經各領域過濾取回、沒有另建權威索引或資料夾副本，且 domains 不影響 scope 授權（search.py:204）。在那之前列為待驗證。

#### 7f｜規格衝突｜四個呈現群組與目錄對應的文件差異

- 依據：
  - agent-skills/_drafts/memory-classification/SKILL.md:29：偏好歸 preference；規則歸 collaboration-rule、judgment-principle、acceptance；經驗通常對應 lesson；流程對應 method；「其餘維持既有類型」
  - docs/m1-design.md:40-43（§2.1）：preferences/ 放 preference 與 background；workflows/ 放 method 與 template；experiences/<領域>/ 放 lesson、decision、project-context、progress、resource
  - ADDITION-DIFF.md:36-39：preferences 是個人偏好，experiences 是各領域經驗，workflows 是可重複使用的流程
  - 現行程式 pool.py:159-161 只分 rules/ 與 memory/；f12ea34 沒有修改 §2.1 的對應
- 差異：SKILL 的呈現群組只涵蓋 preference、三種規則、lesson 與 method，其他六種維持原類型；M1 設計卻把 background、template、decision、project-context、progress、resource 分別放進 preferences、workflows、experiences 資料夾。project-context 與 progress 屬專案限定，放進領域資料夾也與 ADDITION-TWO §5 的專案資料夾構想不一致。三份文件的對應沒有對齊，而且都沒有實作。
- 限制：這只是文件差異，需要擁有者在 M1a 實作目錄對應之前定案。

### 第 8 項｜Initial Seed Memory

#### 8a｜已符合｜Initial Seed Memory 是否為產品模組

- 依據：
  - ADDITION-TWO.md:48 — 首次隔離試跑的預備資料，採一般化或合成資料，不匯入私人對話原文，不寫入正式個人記憶庫
  - ADDITION-TWO.md:100 —「不是正式產品模組，不需專用格式、獨立資料庫、執行介面或額外生命週期」；「本輪不匯入或執行試跑」（commit f388ec9）
  - claudex/cli.py:13-21 — 指令清單沒有任何 seed 指令；在 claudex/*.py 搜尋 seed、dream、domain 都沒有結果
  - acceptance/demo.py:10-12 —「Never seed a user's existing memory. All input comes from shipped fixtures.」目的地已存在就拒絕；acceptance/prototype.py:12,19 的 seed 只是在暫存目錄建立合成驗收庫
  - examples/delivery.json、estimate.json、prototype.json — 合成 fixture，只被 demo 與測試引用
  - docs/images/claudex-architecture.png 頁尾 —「初始試跑資料隔離」「追加方向未實作」
- 差異：與規格一致：沒有任何產品程式、格式或資料庫在實作 Seed，也沒有執行過 Seed 試跑（ADDITION-TWO:100 明示本輪不做）。
- 限制：Seed 試跑本身沒有執行，所以沒有『分類試跑結果』可以核對，這部分見 9a。D:/git/ClaudeX-Memory-v1 只引用 research_env.json 的結構資料（有標記檔、main 分支、2 個 commit、MEMORY.md 加 rules/ 一個檔），沒有讀內容，無法判斷這個庫是怎麼建立的。

#### 8b｜已符合｜首次使用不強制匯入（新建、連接、匯入三個入口）

- 依據：
  - 01-requirements.md:34；05-skills-and-restore.md:19；06-v1-acceptance.md:40 — 三個入口：新建、連接既有私有庫、匯入獲授權歷史；需要健康檢查與重跑冪等
  - claudex/repository.py:219-259 — init 只寫入 .claudex-memory 與 MEMORY.md 並提交（:244-251）；connect 需要 private_confirmed（:223-224），fetch 後 fast-forward 並記錄遠端（:238-243）；不完整的安裝不會留在目的地（:232-258）
  - claudex/repository.py:386-405 — health 實際讀取並做私有寫入探測；claudex/cli.py:14,17 — distill、import 是獨立指令，可以完全不用
  - tests/test_repository.py:51-61 — init 重跑 changed=False，health 的 private_write 為 passed，ls-files 只有兩個檔；:220-238 — CLI 走 init→push→connect→health，遠端一致，再次 connect 不變；:240-244 — 失敗的 connect 不留半成品；:155-176 — 拒絕產品庫、巢狀目錄與非空目錄
  - tests/test_history.py:10-39 — distill 與 import 是選用流程；匯入兩次只留一筆候選，health 版本不變
  - docs/acceptance.md:31 — 離線 wheel 安裝後「成功初始化合成 Git 庫並查到空的有效集」
  - 本次實跑：unittest 43/43 OK（work-689j/unittest-full.txt）；work-689j/jcheck.json（J1_first_use）— 新庫的 CLI search 與 MCP search 都回空結果且不是錯誤，pending 為空，health 為 healthy；第二台 connect 回 changed=True，再跑回 False；沒確認隱私的 connect 被拒且未建立目錄；work-689j/demo.json — demo.py 從空庫跑完並通過 health
  - ADDITION-TWO.md:106,110 — 首次連接後就能開始工作，不以匯入為必經步驟
- 差異：產品層面符合。主線的 07 S1.0（07:48-52）沒有寫這一條，要到 f12ea34（未合併）才加上「新建或連接記憶庫後即可開始工作，不以匯入歷史或種子資料為必經步驟」。07 S1.0 要求 init 建立 CLAUDE.md、AGENTS.md、RULES.md、新目錄與 inbox（07:49；m1-design.md:61），現行 init 只建兩個檔；這屬於第 4 項的儲存結構差異，不影響『不強制匯入』。
- 限制：宿主層的首次使用（裝進宿主後就能工作）見 J1。ADDITION-TWO:110-114 的勾選清單仍未勾，屬於設計審閱，也沒有在指定宿主重跑。

### 第 9 項｜分類案例、Dream Mode 與驗收狀態

#### 9a｜待驗證｜分類規範示例（SKILL.md、ADDITION-TWO §4）與產品驗收的區分

- 依據：
  - agent-skills/_drafts/memory-classification/SKILL.md:3,8 — 只產生供審閱的分類草案，不修改記憶；「尚未接入 CLI、MCP、Hooks 或 Dream Mode」
  - agent-skills/_drafts/memory-classification/SKILL.md:41-46 — 四個合成範例；:54 — 六個合成例「僅靜態文件分類核對，不代表正式宿主、記憶寫入或流程測試已通過」
  - ADDITION-TWO.md:35 —「目前只是獨立草案，未接入既有程式」；:37-40 兩個示例（點子驅動開發、Super Router 歷史討論）；:42 —「並非全量對話處理、獨立程式測試或正式私人記憶寫入」
  - ADDITION-TWO.md:89 — 沉澱／分類 Skill 的驗收證據應是「普通合成文件的分類結果、來源與理由」
  - commits 6547cef、754d22e、e828b90 — 只有文件與草案變更，沒有程式
  - 本次實跑 work-689j/jcheck.json（9c_domains_rejected）— 帶 domains 的條目在 CLI 回「unknown or missing entry fields」，在 MCP 回 isError（claudex/pool.py:24-25,63；claudex/mcp.py:28-46）
- 差異：這些示例是靜態文件核對與使用者認同的方向，不是產品驗收。產品的資料模型目前連主領域、關聯領域欄位都存不進去，分類 Skill 也沒有接上任何入口。
- 限制：要判定需做到：由宿主依 SKILL.md 對隔離的普通合成文件分類，記錄 type、主領域、關聯領域、scope、建議處置、來源與理由，檢查一致性與重複處理（SKILL.md:39），且不寫入正式庫。

#### 9b｜尚未完成｜Dream Mode（空閒時段整理）

- 依據：
  - ADDITION-TWO.md:9-17 — 三種啟動方式：自動、定時（預設 04:00，可調）、手動（例如 /dream，名稱待定）；:17 —「尚未設定任何實際背景排程」
  - ADDITION-TWO.md:94 — Dream Mode 是追加設計，設計狀態與未實作限制分開記錄；架構圖：「追加設計：Dream Mode 整理建議（閒置／定時／手動）僅候選、可審閱」
  - claudex/*.py — 沒有 dream、schedule 或夜間相關程式；claudex/cli.py:13-21 也沒有對應指令
  - docs/requirements.csv:96 — FUT-03 夜間或空閒調度「後續／不適用」；03-memory-and-git.md:161,177 —「首版先驗證日間閉環，夜間調度仍為後續方向」；01-requirements.md:40
  - 07-final-goal.md:12,32 — 空閒／夜間整理列在願景終局，首版不做；docs/gaps-2026-11-29.md:100 —「未實作（FUT-03）」
  - docs/codex-desktop-distillation.md:20 — 空閒或夜間整理標為「後續規劃」
- 差異：所有文件都一致把 Dream Mode 當成追加或後續設計。f12ea34（未合併）只把 07 的用語改為「Dream Mode（空閒時段整理）」並列入願景，沒有改變首版範圍。
- 限制：依 07:32，不計入首版缺口。目前沒有程式、沒有排程、也沒有驗收。

#### 9c｜部分符合｜分類的既有驗收證據

- 依據：
  - tests/test_pool.py:200-212 — 十二種 type 都能提案、核准與定位；method 缺交接細節時不能核准；rules 與 memory 目錄分流。docs/requirements.csv:6 POOL-05「驗收通過」
  - docs/traceability.md:42-104 — 12 種 type × 4 種來源 × 3 種 scope 的 CLI 實驗，含停用、取代與還原
  - docs/requirements.csv:10 POOL-09；docs/traceability.md:109-156 — Dot Agent 用 distill 讀合成舊對話，辨識成果、決策、方法與教訓，提成專案範圍的 lesson 並排除未決項
  - claudex/pool.py:17,67,118-119 — 十二種 type 加上 unclassified，unclassified 不能核准；docs/pool.md:38；agent-skills/_drafts/memory-classification/SKILL.md:14-29 的 type 表與 pool.TYPES 一致
  - claudex/pool.py:24-25,159-161；claudex/repository.py:212-213 — 沒有 domains 欄位，檔案只分 rules/ 與 memory/；本次實跑 domains 被拒（work-689j/jcheck.json）
  - docs/requirements.csv:99 FUT-06 — 分類枚舉、細部 schema 與樣本仍待決定；ADDITION-TWO.md:47 — 新目錄與現有 memory/rules 的相容映射尚待設計
  - docs/m1-design.md:51-57（主線）— 起始領域是 business、coding、css、design、idea、testing、general（沿用 ADDITION-DIFF.md:13-18），與 ADDITION-TWO.md:21-29 的七大領域不同；要到 f12ea34 才改成七大領域
- 差異：既有證據只涵蓋十二種 type 的儲存與驗證，以及一次 Agent 語意分類案例。ADDITION-TWO 的七大領域、主／關聯領域、ClaudeX Moment 與 SKILL.md 的分類流程，在產品中既沒有實作也沒有驗收。主線的 07 與 m1-design 對領域名單和 ADDITION-TWO 不一致，只有未合併的 f12ea34 對齊了。
- 限制：POOL-05／POOL-09 的既有證據不用重做。新的分類驗收應等領域欄位與目錄實作（M1a）完成後，用合成資料進行。

### 第 10 項｜文件索引及兩個倉庫的目錄圖

#### 10a｜已符合｜README 文件索引條目與正文連結是否指向存在的檔案

- 依據：
  - README.md:32-40「## 文件索引」8 條：01–06（8589691）、07（README.md:39，c41b42f）、docs/codex-desktop-distillation.md（README.md:40，0aeda2a），檔案皆存在
  - README 正文連結：README.md:19 docs/usage.md、docs/git.md、docs/restore.md、docs/pool.md；README.md:21 docs/acceptance.md、docs/requirements.csv、PROGRESS.md；README.md:23 docs/recheck-2026-11-28.md、acceptance/attention/README.md，檔案皆存在
  - 連結檢查（work-310/links.py）：README 17 個本機連結，0 缺失
- 差異：既有索引條目與正文連結都指向存在的檔案；docs/usage.md 等操作文件不在「文件索引」清單，而是放在正文第 19 行。
- 限制：只檢查檔案存在與可解析，不判斷內容新舊。

#### 10b｜尚未完成｜README 索引缺漏的文件

- 依據：
  - README.md:32-40 未列：ADDITION-DIFF.md、ADDITION-TWO.md、ADDITION-RECONCILIATION.md、agent-skills/_drafts/memory-classification/SKILL.md、docs/images/claudex-architecture.png、docs/m1-design.md、docs/gaps-2026-11-29.md；也未列 docs/recheck-2026-11-29-windows.md、docs/traceability.md、TODO.md、benchmarks/README.md
  - 上列檔案在原始匯出（74 個檔案）中皆存在
  - git log：README 最後修改為 c41b42f（只加 07 一行）；ADDITION-DIFF（ba8f458、1b61687、98569b4）、ADDITION-TWO（e9404b0 至 fa6ae90）、分類草案（6547cef、e828b90）、架構圖（96be1c2）、ADDITION-RECONCILIATION（70a44c5）提交時都未更新 README
  - ADDITION-RECONCILIATION.md:25 第 10 項：「核對 README 索引、圖檔及連結是否已存在；如欠缺列待補」
- 差異：兩份 Addition、核對文件、分類草案、架構圖、M1 設計與缺口清單都沒有進 README 索引，列為待補。
- 限制：索引應收錄的範圍沒有成文規範，此處依 ADDITION-RECONCILIATION 第 10 項與任務列出的檔案判斷。

#### 10c｜已符合｜README、07 與兩份 Addition 內的相對連結與圖片是否可解析

- 依據：
  - README.md 17 個本機連結全部存在
  - 07-final-goal.md:3（docs/requirements.csv、ADDITION-DIFF.md、docs/m1-design.md）、07-final-goal.md:67（benchmarks/README.md）全部存在
  - ADDITION-TWO.md:35（agent-skills/_drafts/memory-classification/SKILL.md）、:74（連結）與 :76（內嵌圖片）docs/images/claudex-architecture.png 皆存在；ADDITION-TWO.md:7 為外部連結（github.com/obra/superpowers，未連網檢查）
  - ADDITION-DIFF.md、ADDITION-RECONCILIATION.md、agent-skills/_drafts/memory-classification/SKILL.md 沒有 Markdown 連結；ADDITION-RECONCILIATION.md:7-9 以文字提及的檔案皆存在
  - 其餘 28 個 Markdown 檔：70 個本機連結 0 缺失；7 個錨點（例 04-integrations.md:31 → docs/usage.md#連接既有庫及匯入、04-integrations.md:32 → 06-v1-acceptance.md#windows-桌面補充驗收、docs/codex-desktop-distillation.md:3 → 01-requirements.md#自動沉澱2026-11-27-後續確認）依 GitHub 標題規則可解析
  - 圖檔 docs/images/claudex-architecture.png：PNG 1672×941、1,780,597 bytes、blob eadd48d（96be1c2）
- 差異：沒有斷鏈或失效圖片。
- 限制：錨點以 GitHub slug 規則推算，未在 GitHub 網頁實際點擊；外部連結未連網檢查。

#### 10d｜部分符合｜從 README 出發能否抵達 Addition、分類草案、架構圖、M1 設計與缺口清單

- 依據：
  - 反向連結統計（work-310/reach.py）：ADDITION-TWO.md 與 ADDITION-RECONCILIATION.md 在 main 上 0 個入站連結；agent-skills/_drafts/memory-classification/SKILL.md 與 docs/images/claudex-architecture.png 只被 ADDITION-TWO.md:35、:74、:76 連結，因此從 README 不可達
  - ADDITION-DIFF.md、docs/m1-design.md 只經 07-final-goal.md:3 可達（深度 2）；docs/gaps-2026-11-29.md 只經 docs/m1-design.md:3 可達（深度 3），07 第 6 節（07-final-goal.md:106-109）定義缺口清單格式卻未連結
  - docs/recheck-2026-11-29-windows.md 只經 PROGRESS.md、docs/acceptance.md、docs/codex-desktop-distillation.md 可達（深度 2）；TODO.md 無入站連結
  - 07／m1／gaps 寫於 c41b42f，其分支 fork 自 98569b4（早於 ADDITION-TWO 首個提交 e9404b0），由 2c75041 合併，因此未引用 ADDITION-TWO
  - f12ea34（m1a-storage-foundation，未合併）：07-final-goal.md:3 新增 ADDITION-TWO 連結；docs/m1-design.md:3 新增 ADDITION-TWO 與 agent-skills/_drafts/memory-classification/SKILL.md 連結；README 未改
- 差異：在 main 上，讀者從 README 出發找不到 ADDITION-TWO、分類草案、架構圖與核對文件。f12ea34 合併後，ADDITION-TWO（深度 2）、分類草案與架構圖（深度 3）可經 07 抵達，但 ADDITION-RECONCILIATION 仍無任何入站連結，README 索引仍缺。
- 限制：可達性只計 Markdown 連結，不計文字提及檔名。

#### 10e｜尚未完成｜ClaudeX 工具倉庫（產品 repo）的目錄圖

- 依據：
  - 全部 34 個 Markdown 檔中，text 程式框只有 02-architecture.md:3-9（架構流程，非目錄）、03-memory-and-git.md:3-15（記憶庫建議目錄）與 docs/m1-design.md:82-87（收件匣格式）；全文沒有樹狀字元（├ └ │）
  - README.md:11-19 只列指令與文件連結；docs/m1-design.md:126-139 以表格列 claudex/ 模組的計畫改動（含新增 layout.py、runtime.py、hook.py、distill.py），不涵蓋 tests/、acceptance/、benchmarks/、docs/、drafts/、examples/
  - 實際產品樹（匯出）：根目錄規格與 pyproject.toml、claudex/（9 個 .py）、tests/（6）、acceptance/（含 attention/、runs/）、benchmarks/（3）、docs/（含 images/）、agent-skills/_drafts/memory-classification/、examples/（含 restore/）
  - ADDITION-TWO.md:100「正式產品維持 ClaudeX 工具倉庫和 ClaudeX Memory 記憶倉庫兩部分」（只有文字）；兩倉庫分離另見 README.md:11、:45，01-requirements.md:32，05-skills-and-restore.md:19（皆文字）
  - docs/images/claudex-architecture.png 未描繪產品倉庫
- 差異：產品倉庫沒有任何目錄圖或樹；兩倉庫的分工與關係也只有文字說明，列為待補。
- 限制：無。

#### 10f｜部分符合｜ClaudeX Memory 記憶倉庫：現行實際結構與唯一的目錄樹

- 依據：
  - 03-memory-and-git.md:3-15「建議私人 Git 目錄」：rules/、memory/preferences|decisions|lessons/、skills/、manifests/dependencies.yaml、adapters/、setup/（e233bc2，11-28 12:40，自基準後未改）；docs/requirements.csv 第 103 行 FUT-10 把它與 README 索引列為「參考」；docs/traceability.md:25 視為說明
  - 現行程式：claudex/pool.py:159-161（collaboration-rule、judgment-principle、acceptance → rules/<topic>.md，其餘 → memory/<topic>.md）；claudex/repository.py:211-216 根層只允許 .claudex-memory、MEMORY.md、.gitignore 與 memory/ rules/ skills/ manifests/ adapters/ setup/，其餘拒絕；候選與索引在 .git/claudex（claudex/search.py:305；docs/git.md:15）
  - 現行結構只有文字描述：docs/pool.md:36、docs/git.md:15、docs/restore.md:39；docs/recheck-2026-11-28.md:100-101 列出追蹤檔
  - 既有庫 D:/git/ClaudeX-Memory-v1（只看名稱與數量）：追蹤檔 .claudex-memory、MEMORY.md、rules/collaboration.md；main、2 個 commit、0 個 remote；.git/claudex 內 pool/（7 檔）、search-v1.sqlite3、writer.lock
- 差異：唯一的記憶庫目錄樹（03:3-15）是實作前的建議：程式不建立 memory/preferences、decisions、lessons 子目錄，而是 memory/<topic>.md 與 rules/<topic>.md 平面主題檔；03 檔內沒有標示這是舊建議。現行實際結構（與既有個人庫一致）沒有任何樹狀圖，只散見於 pool.md、git.md、restore.md 的文字。
- 限制：未讀既有庫的任何內容，只列名稱與數量。

#### 10g｜部分符合｜ClaudeX Memory 記憶倉庫：07／M1 目標結構的圖示

- 依據：
  - 07-final-goal.md:29（散文列出 CLAUDE.md、AGENTS.md、RULES.md、MEMORY.md、preferences/、rules/、workflows/、experiences/<領域>/<主題>.md、不進 Git 的 inbox/）
  - docs/m1-design.md:33-49（位置／內容表，類型對應目錄）、docs/m1-design.md:54（起始領域 business、coding、css、design、idea、testing、general）
  - ADDITION-DIFF.md:13-18（experiences/business.md 等 6 個候選檔）、ADDITION-DIFF.md:36-40（preferences/、rules/、experiences/、workflows/、MEMORY.md）
  - ADDITION-TWO.md:21-29（七大領域）、ADDITION-TWO.md:47（與現有 memory/<topic>.md、rules/<topic>.md 的映射待設計）
  - docs/images/claudex-architecture.png：MEMORY.md 索引加 preferences、rules、experiences、workflows 四個資料夾圖示、「專案範圍獨立」、七大領域標籤
  - claudex/repository.py:211-216 現行會拒絕 CLAUDE.md、AGENTS.md、RULES.md、preferences/、workflows/、experiences/（docs/m1-design.md:132 計畫加入允許清單）
  - f12ea34：07-final-goal.md:29 與 docs/m1-design.md 第 2.2 節改為七大領域
- 差異：目標結構只有散文（07:29）與表格（m1-design:33-49），沒有樹狀圖；最接近的圖是架構圖，但它只畫四類資料夾與 MEMORY.md，沒有 CLAUDE.md、AGENTS.md、RULES.md、inbox/，也沒有 skills/、manifests/。各描述在 main 上不一致：ADDITION-DIFF 是 experiences/<領域>.md 平面檔（6 領域），07／m1 是 experiences/<領域>/<主題>.md（6 領域加 general），ADDITION-TWO 與圖是七大領域；f12ea34 才把 07／m1 對齊七大領域（未合併）。目標結構尚未實作（現行程式會拒收這些路徑），不能據此假定資料已遷移。
- 限制：領域命名與遷移的實質裁決屬第 4 項。

#### 10h｜部分符合｜ADDITION-TWO 架構圖本身呈現的內容

- 依據：
  - ADDITION-TWO.md:74（連結）、:76（內嵌圖片）、:78-80（圖例補充）、:82-96（設計閱讀與驗收對照）
  - 圖檔內容（以 Read 開啟檢視）：標題「記憶管理架構與事件流（設計草案）」；整體架構為使用者提供的專案文件與對話摘要 → Markdown 記憶庫 → Git 版本紀錄，MCP Server 標「選配：唯讀查詢」；事件流為 Hook → 摘要候選（Skill）→ 領域分類（Skill）→ 格式與重複檢查（程式）→ 使用者授權審閱 → Markdown 儲存 → Git；另有 Dream Mode 追加設計、七大領域標籤，頁尾「追加方向未實作」
  - 07-final-goal.md:22-25、:85（宿主可經 MCP 送候選）vs 圖上 MCP「唯讀查詢」；只有未合併的 f12ea34 在 docs/m1-design.md 第 8 節記錄此差異
- 差異：圖存在、可顯示，並自我標示為設計草案、未實作；但它是概念架構圖而非目錄圖，未涵蓋產品倉庫與兩倉庫分工。MCP 畫成唯讀，與 07 要求宿主能送候選不同，main 上沒有任何文件記錄這個差異。
- 限制：圖片內容以人工判讀，未做 OCR 逐字比對；MCP 權限差異的實質判定屬第 5 項。

### 第 C 列｜記憶分類與既有資料結構的相容性

#### C｜部分符合｜分類 Skill 的輸出能否存進現有條目 schema

- 依據：
  - agent-skills/_drafts/memory-classification/SKILL.md:37 的輸出欄位：精煉標題、既有 type、主領域（可空）、其他相關領域、scope、來源引用、分類理由、建議處置（新增候選／補充候選／修正候選／重複／待釐清／不保留）
  - pool.py:24 REQUIRED：id、topic、type、scope、title、body、why、source_ref、applies、excludes、evidence。pool.py:25 OPTIONAL：status、source_kind、source_version、source_url、license、tags、links、code_ref、method、supersedes。pool.py:63 其他欄位一律拒絕；mcp.py:46 additionalProperties 為 False
  - pool.py:76-79 tags：最多 32 個、每個不超過 100 字、去重並保留順序。search.py:120-122 tags 的檢索權重為 8。search.py:190-198 的 search 摘要不含 tags，只有 get 回完整條目。search.py:14-20、228-233、266-271：沒有 tags／domains 過濾參數，index 與 export 也不輸出 tags
  - 狀態對應：pool.py:463-471、474-483（pending、task-only、duplicate 由 ClaudeX 判定）；pool.py:646-649（return 變 returned、reject 變 rejected）；pool.py:437-446（intent 可為 candidate／once／long-term，另有 ambiguous、reviews）
  - 本次合成檢查：帶 domains 的 propose 被 validate 與 MCP 雙雙拒絕。`tags:["domain:product","related-domain:market","related-domain:research"]` 的 method 候選成功進入待審並核准，get 依原順序取回 tags；search "product" 有命中但摘要沒有 tags。現行讀取端遇到含 domains 欄位的主題檔，整個 search 失敗「unknown or missing entry fields」
- 差異：結論：今天可以存，但只能存一部分。可以原樣存的有：標題存 title；type 存 type（待釐清可用 unclassified）；scope 存 scope；來源存 source_ref 與 source_kind。不能原樣存的有三項。第一，主領域與關聯領域沒有欄位，加 domains 會破壞現行驗證。第二，分類理由沒有欄位：why 是條目本身的理由，evidence 是驗證證據，reviews 是評審投票而且只存在私有候選列。第三，建議處置不是欄位，而是對應到送件行為：新增候選是用新 ID propose（得到 pending）；補充或修正候選是用同一 ID 並帶 base propose（得到 pending，或走 authorize 加收據的窄路徑自動提升）；「重複」不由分類者設定，而是 ClaudeX 比對後回 duplicate；待釐清用 ambiguous:true 或 type unclassified（得到 pending，擁有者可以 return 成 returned）；不保留就是不送件，或由擁有者 reject 成 rejected；明確的單次例外用 intent once，得到 task-only。今天唯一不破壞 schema 的做法，是把領域以約定前綴寫進 tags（例如 domain:、related-domain:），分類理由則留在送件對話或審查流程中。這只是暫時約定，沒有語意、沒有驗證、也不能過濾。scope 的 category:<名稱> 不能借來表示領域，因為 scope 是授權邊界（ADDITION-TWO §6、§11）。
- 限制：tags 的約定還沒經擁有者決定，日後改成 domains 欄位時需要遷移。tags 的變更不在自動提升允許的差異欄位內（pool.py:395-397），所以改領域一律要人工審查。M1 設計（m1-design.md:53-57）計畫新增選填的 domains 欄位，這屬於 schema 擴充：在第一筆含 domains 的條目被核准或同步之前，所有裝置與宿主都必須先升級。

### 附錄｜附錄：ADDITION-TWO 第 14 節九項使用者旅程

#### J1｜部分符合｜首次使用：安裝並連接自己的記憶庫後即可工作

- 依據：
  - ADDITION-TWO.md:130 — 安裝並連接後可以開始工作，不強制匯入歷史資料
  - 記憶庫層：見 8b（claudex/repository.py:219-259；tests/test_repository.py:51-61,220-238；work-689j/jcheck.json 的 J1_first_use）
  - claudex/mcp.py:13-20 — 初始化說明寫明「an empty result leaves normal work available」；claudex/restore.py:26-33 的 GUIDE 意思相同
  - docs/requirements.csv:79 CASE-04「驗收通過」— 沒有適用條目時仍能交付（acceptance/runs/b-control.md）
  - docs/recheck-2026-11-29-windows.md:59-61 — Codex 桌面唯讀接上既有個人庫後，原對話直接查詢成功
  - claudex/restore.py:19,366-457；tests/test_restore.py:155-225 — 只能替 Codex、Claude Desktop、Antigravity 寫設定；本次實跑 adapter-plan claude-code 回 unsupported host
- 差異：記憶庫層的新建、連接與不強制匯入都已實作，並通過測試與實跑。宿主層只有 Codex 桌面留下『接上就能查詢』的實機紀錄。07 的主力宿主 Claude Code 無法由 ClaudeX 安裝；Claude Desktop 與 Antigravity 的首次使用都還沒驗（HOST-06／08）。
- 限制：本機沒有安裝 claudex 套件（research_env），宿主的啟動指令 python -m claudex 依賴執行環境；docs/gaps-2026-11-29.md:69（SEC-1）另指出它會先載入宿主工作目錄裡的同名套件。沒有在任何宿主重跑首次使用流程。

#### J2｜部分符合｜舊對話：選定既有工作紀錄並整理成記憶候選

- 依據：
  - ADDITION-TWO.md:131,106,111-112 — 可選定普通舊紀錄整理成候選，格式與既有資料一致，來源可追溯
  - claudex/history.py:23-80 — 只讀使用者明選的檔案，source_ref 由內容雜湊產生，會回報涵蓋限制與略過的訊息，摘錄標為 untrusted_excerpt；claudex/pool.py:594-604 — import 逐筆走同一個 _propose 與 validate
  - tests/test_history.py:10-39；docs/requirements.csv:32-33 IMPORT-01／02「驗收通過」
  - docs/traceability.md:109-156 — Dot Agent 把合成舊對話實際沉澱成 lesson 候選，並排除未決項
  - docs/recheck-2026-11-29-windows.md:63；docs/codex-desktop-distillation.md:39 — Codex 桌面明選對話走 distill→propose→preview，維持 pending
  - 本次實跑 work-689j/jcheck.json（J2_old_conversation）— 有 coverage 說明，skipped_messages=1；匯入兩次仍只有一筆 pending；preview 顯示 type lesson、scope 與 source_ref；核准前搜尋為空；Git 歷史裡沒有原文
- 差異：手動整理流程與來源追溯已實作並驗證。『與既有事件的資料格式一致』在結構上成立，因為手動送件和 MCP 送件共用 _propose；但產品沒有 hook，無法與 PreCompact 擷取的結果並列比較。Codex 隔離後端的測試 hook 也是走 propose，但沒有並列比較的紀錄。ADDITION-TWO:112 的核對項仍未勾；f12ea34（未合併）才把這個要求寫進 07 S1.3。
- 限制：語意精煉由宿主完成，品質只驗過單一合成案例；沒有在 Claude Code 測試。

#### J3｜待驗證｜日常工作：沿用已確認偏好不反覆詢問；重大歧義簡短說明

- 依據：
  - ADDITION-TWO.md:132,120-122 — 屬於對話體驗原則，以一般文件與對話示例審閱，不改程式
  - claudex/mcp.py:13-20、claudex/restore.py:26-33 — 指引宿主在任務開始或情境轉換時查詢並自行組合做法；claudex/search.py:256-259 與 tests/test_search.py:209-214 — 依 task 情境重新排序
  - acceptance/attention/README.md:3,13-19 — Dot 工作者經 CLI 執行：有經驗組兩批重問 0 次，空池組每批 1 次，品質皆 3/3
  - docs/gaps-2026-11-29.md:61-62 — 沒有真人主動時間；ACC-3：這個實驗的結果「由設計決定」（查詢固定字詞、庫裡只有一條），不能當 M4 證據
  - docs/requirements.csv:87 — CASE-12「受阻」
- 差異：產品只提供檢索與指引文字。『不反覆詢問』只有一個設計效度被質疑的合成實驗；『重大歧義與重大取捨的簡短說明』完全沒有測試；而且全部不是在 07 的主力宿主上進行。
- 限制：能定案的證據：07 §5 的配對任務（在 Claude Code 進行，擁有者用碼表計時，並從對話紀錄計算重問與糾正次數），再加上一個含重大歧義的合成任務，觀察宿主是否先給簡短建議。

#### J4｜部分符合｜查詢過去：直接回答、附來源、查無資料時誠實說明

- 依據：
  - ADDITION-TWO.md:133
  - claudex/search.py:190-198 — 摘要包含 id、title、scope、type、source_ref、source_kind、why、evidence、applies、excludes、path、version；:204 只取授權 scope 且狀態為 active 的條目；:217 查無時回「entry unavailable in the current scope and context」；:248-273 沒有匹配時回空清單
  - tests/test_search.py:41-59,216-226；tests/test_interface.py:56-89 — scope 與狀態過濾、無匹配回 []、核准前搜尋為空
  - 本次實跑 work-689j/jcheck.json（J4_query）— MCP search 回傳 source_ref synthetic-delivery-check、path rules/delivery.md 與 commit；無匹配時 isError=false、results=[]；MCP get 不存在的 ID 回 isError 與通用訊息；CLI get 則回明確原因
  - docs/recheck-2026-11-29-windows.md:40-47,61 — Codex 0.164.0 的模型會話與 Codex 桌面原對話實際呼叫 search、get，取得 ID、來源與 Git 版本
- 差異：檢索層的『附來源與版本、查無就回空』已實作並驗證。宿主是否『預設直接回答、必要時附來源、查無時誠實說明、把新建議與已驗證知識分開呈現』，沒有任何宿主層驗收。MCP 對查無的 ID 只回通用錯誤（mcp.py:168-174），宿主分不出是不存在、在範圍外，還是故障。
- 限制：docs/gaps-2026-11-29.md:21（CJK-1）：中文長查詢約 97 字就被拒，而且只回通用錯誤。沒有在 Claude Code 測試。

#### J5｜部分符合｜即時糾正：區分本次與長期，並可查閱修正狀態

- 依據：
  - ADDITION-TWO.md:134；03-memory-and-git.md:173；docs/pool.md:44
  - claudex/pool.py:442-465 — intent 分為 candidate、once、long-term；once 回 task-only，不進待審也不產生 commit；:445 ambiguous；:388-434 自動提升只限擁有者 authorize 並有獨立收據；claudex/mcp.py:59-65
  - tests/test_pool.py:37-59,87-126；tests/test_interface.py:92-118（同一 SDK 連線先後讀到 v1、v2）；docs/requirements.csv:22-23 POOL-21／22「驗收通過」
  - 本次實跑 work-689j/jcheck.json（J5_correction）— once 回 task-only 且 HEAD 不變；long-term 與 ambiguous 回 pending；重送得到相同狀態；擁有者的 pending 只列待審；preview 顯示 base、current 與 diff；核准後 MCP get 讀到新版；feedback 有證據且可歸因記 +，無證據記 =，重送不重複
  - acceptance/attention/live-correction.md:5-10 — Dot 同一會話修正後，下一步讀到新的 SHA；新會話經 SDK 讀到同一個新版
  - docs/recheck-2026-11-29-windows.md:51,73 — Codex 0.164.0 同一回合讀到 v1→v2（CASE-05）；隨附後端的測試 hook：「以後」產生一筆，「這次」不進待審，重送沿用事件 ID
  - docs/requirements.csv:80 — CASE-05「部分已測」
- 差異：核心的本次／長期／含糊分流、重送去重與同一會話重讀都已實作並驗證。把自然語言判斷成哪一種由宿主負責，只在 Dot 與 Codex 上測過。07 S1.4 需要 Claude Code 的 UserPromptSubmit 路徑，產品沒有。關於『可查閱修正狀態』：擁有者可以用 CLI 的 pending、preview、feedback-list；宿主經 MCP 只看得到 propose 回傳的狀態，能重新 get，但沒有查詢待審的工具（claudex/cli.py:83；claudex/pool.py:588-589）。
- 限制：跨使用者回合的明確修正與跨宿主接手仍待驗（recheck:51）。

#### J6｜部分符合｜工作後回顧與 Dream Mode

- 依據：
  - ADDITION-TWO.md:135
  - 可查詢已保存內容、變化與理由：claudex/search.py:276-301（擁有者依 commit 讀歷史條目；tests/test_search.py:137-149）；claudex/pool.py:303-317（preview 含 base、current 與 diff）、:24（why 必填）、:632-639（feedback-list）；本次實跑 work-689j/jcheck.json（J8_review）的歷史 get 與 Git log
  - docs/gaps-2026-11-29.md:15 — 產品沒有任務完成後自動擷取的 hook；:92 CORE-7 — 程式對新條目一律人工核准，與 03 的「例行且明確的低風險更新預設自動」之間需要擁有者決定
  - claudex/pool.py:336-372,388-434 — 新條目要逐筆 preview 加 approve；自動提升只適用已核准條目的修訂
  - Dream Mode：見 9b（沒有程式；ADDITION-TWO.md:17；docs/requirements.csv:96 FUT-03）
  - ADDITION-TWO.md:17,94；07-final-goal.md:32；架構圖頁尾「追加方向未實作」— 文件已區分已實現與追加設計
- 差異：查閱與追溯的部分已實作。『不要求使用者逐筆整理』在產品內只能靠宿主依指引手動送件，沒有工作後的自動整理；每筆新候選仍要擁有者逐筆預覽與核准，也沒有批次審查指令（docs/m1-design.md:135 的 review 只是設計）。Dream Mode 尚未實作，07 列為後續。
- 限制：依 ADDITION-TWO.md:126，既有審查規則不變，所以逐筆核准本身不違反 J6；但擁有者的審查負擔取決於 CORE-7 怎麼決定。research_env.json 顯示既有私人庫有 6 筆待審、1 筆已核准（只有計數，未讀內容）。

#### J7｜部分符合｜換 Agent／換機：授權記憶可攜，專案狀態以專案文件為準

- 依據：
  - ADDITION-TWO.md:136；01-requirements.md:43
  - claudex/restore.py:195-292,502-570 — 以固定 commit 預覽，核准後套用，留備份與收據，重跑時跳過已符合項；tests/test_restore.py:63-153 的九項本次全部通過（work-689j/unittest-full.txt）
  - docs/recheck-2026-11-29-windows.md:17-30 — 在現有 Windows 的新 Python 環境中：候選核准、bare 傳輸、第二份副本、以固定版本還原兩個檔、雜湊一致、重跑零安裝；同一 SHA 由 Codex 原生唯讀 MCP 讀回；三種宿主設定以唯讀啟動時只列 search、get
  - tests/test_repository.py:63-93,220-238；docs/recheck-2026-11-29-windows.md:91-98 — 兩副本離線合併、connect、SSH 與 HTTPS 傳輸、自架備份復原
  - docs/requirements.csv:48-49,66,76 — GIT-06／07「受阻」、RESTORE-10「部分已測」、CASE-01「受阻」
  - claudex/mcp.py:14、claudex/restore.py:27 — 先讀專案進度；acceptance/runs/b-assisted.md:36、a-assisted.md:7 — 接手者先讀 PROGRESS.md；docs/requirements.csv:81 CASE-06「驗收通過」
  - claudex/cli.py:67-68,82；claudex/restore.py:375-379,408-413 — scope 在啟動時就固定，沒有辨識目前專案的邏輯
- 差異：記憶、Skill 與套件的可攜與還原在合成資料上可用；乾淨 Windows、私有 GitHub／Forgejo、Claude Code 設定還原與跨宿主端到端都還缺。『專案狀態以最新專案文件為準』只有指引文字與 Dot 案例；『專案無法辨識時先確認』產品沒有實作（docs/m1-design.md:210,340 只是設計），也沒有宿主層驗收。
- 限制：windows_restore.py 沒有涵蓋四個宿主的設定還原（docs/gaps-2026-11-29.md:55）；Windows 相關缺陷 RESTORE-4／5／6／8（gaps:49-52）尚未修。本次重跑 acceptance/windows_restore.py 時，pip 建 wheel 因暫存路徑過長（WinError 206）中止，屬本機路徑環境問題，不作為證據（work-689j/winrestore.err）。

#### J8｜部分符合｜主動回顧：先摘要實際價值，按需展開，未驗證的不稱成效

- 依據：
  - ADDITION-TWO.md:137
  - claudex/pool.py:502-545 — 回饋記錄條目 ID、使用版本、情境、理由與證據；:534 只有『有證據且可歸因』才記 + 或 -，其餘一律記 =；:552-583 回饋可以撤回；:632-639 feedback-list
  - tests/test_pool.py:152-182；docs/requirements.csv:26-30 POOL-25～29「驗收通過」
  - claudex/search.py:190-198,207-233 — 先回摘要，再用 get 展開；index 產生精簡目錄；本次實跑 work-689j/jcheck.json 的 J8_review（index、歷史 get、Git log）與 J5_correction.feedback_list
  - docs/acceptance.md:62 — 驗收報告如實寫出「未觀察到節省時間或減少糾正」
- 差異：『未驗證的不得稱為成效』在資料層有實作也有測試；按需展開條目與 Git 版本也可用。但沒有任何功能或驗收是『先摘要知識或方法的實際價值』；Git diff 只能由擁有者 CLI 或直接用 Git 取得，MCP 只有 search、get。
- 限制：價值摘要需由宿主依回饋與證據組成，目前沒有宿主層測試；07 §5 的擁有者實測尚未開始。

#### J9｜部分符合｜異常處理：檢視、修正、停用、還原；不可用時如實說明

- 依據：
  - ADDITION-TWO.md:138；03-memory-and-git.md:146
  - 停用與還原：docs/pool.md:44；claudex/search.py:204；claudex/repository.py:358-372,421-433；tests/test_search.py:41-81；tests/test_repository.py:138-153；本次實跑 work-689j/jcheck.json（J9_anomalies）— 核准 status disabled 後 search 為空、get 不可用；revert 後恢復 active
  - 如實回報：claudex/repository.py:38-42,299-302,349-350,402-403；tests/test_repository.py:51-61,121-136；本次實跑 — 沒有遠端時 sync 回 local-only，push 回「no approved remote; local commits retained」；找不到 Git 時 CLI 回「Git unavailable or timed out」
  - MCP 錯誤遮蔽：claudex/mcp.py:168-174；tests/test_interface.py:72-74；本次實跑 — 記憶庫不存在、寫入鎖被占用、找不到 Git 時，MCP 都回 isError 與通用訊息；鎖被占用時候選沒有被儲存
  - 本次實跑觀察到的缺陷（主線 70a44c5），SRCH-1：search 的 since 給 0001-01-01T00:00:00+14:00 時，MCP 程序以 OverflowError 結束，後續請求都沒有回應（jcheck 的 mcp_extreme_since：rc=1、replies=1；docs/gaps-2026-11-29.md:33）
  - CORE-10：已 authorize 且工作樹有改動時，MCP 的 long-term propose 回 isError，但候選其實已以 pending 存下，清理後重送就核准（jcheck 的 core10_*；docs/gaps-2026-11-29.md:73）
  - CORE-1：why 含 U+2028 的條目核准後，之後所有 search 與 propose 都失敗，回「missing or duplicate body」（jcheck 的 core1_*；docs/gaps-2026-11-29.md:19）
- 差異：檢視、修正、停用、還原，以及多數不可用情境的誠實回報都已實作並驗證，沒看到把未保存內容說成已保存的情形。仍有三類缺口：單一輸入就能讓 MCP 程序結束；已保存卻回報失敗；一個字元就讓整庫不可讀。此外，MCP 的通用訊息無法告訴宿主問題出在記憶庫、Git 還是輸入。產品沒有 hook，所以 07 底線 6 要求的 hook 失敗紀錄無從驗證。
- 限制：以上都是在合成庫上的 CLI／MCP 實跑，沒有在任何指定宿主內驗證使用者如何檢視記憶或收到說明。本次第一輪測試因暫存路徑超過 Windows 長度上限，init 回「git add failed (128); inspect local status and retry」：失敗有如實回報，但原因不明確（work-689j/unittest.txt）。
