# 階段 D：S4 擁有者真人實測步驟

> **2026-12-08 註**：這份實測套件的 `acceptance/m4` 程式（`setup.py` 等）是驗收工具，不是 ClaudeX 的擁有者指令，不能用「同意 代碼」在對話裡執行；它在 Claude Code 裡仍會拒絕，所以下文的 PowerShell 區塊照舊在一般終端機執行。ClaudeX 本身的擁有者指令已改成對話同意（[在對話中同意擁有者指令](pool.md#owner-approvals)）。

2026-12-01 擬定，對應[到 100% 的規劃](roadmap-to-100-2026-12-01.md)階段 D 與 [07 第 5 節](../07-final-goal.md)。這份文件把 [M4 擁有者實測套件](m4-owner-kit.md)整理成照著做就能完成的步驟。

| 步驟 | 誰 | 內容 | 狀態 |
|---|---|---|---|
| D1 | Agent | 任務、記憶庫、固定驗收清單、計時表、對話紀錄計數工具 | 已備妥，沙盒檢查通過（見第 10 節，屬模擬，不是實測結果） |
| D2 | 擁有者 | 依序做 4 個任務並計時、驗收 | 待擁有者，約 3–4 小時，可分兩天 |
| D3 | Claude | 從對話紀錄算介入次數、對照通過條件、寫 M4 報告 | D2 完成後接手 |

全部資料都是合成的。實測只在你新建的資料夾（以下用 `D:\m4-trial`）裡進行，不碰日常安裝 `C:\Users\User\.claudex`、實機記憶庫 `D:\claudex-m1\pool`、`D:\claudex-m1\demo`，也不改 Claude Code、Claude Desktop 或其他宿主的設定。

## 1. 設計

| 順序 | 配對 | 任務 | 記憶庫 | 你要做的事 |
|---:|---|---|---|---|
| 1 | 原型 | P1 閱覽室座位卡 | ClaudeX（有 8 條相關規則） | 開場、回答、驗收 |
| 2 | 原型 | P2 會議室借用卡 | 空記憶庫 | 開場、回答、驗收 |
| 3 | 估算 | E1 報表匯出 CSV | 空記憶庫 | 開場、中途送需求變更、驗收 |
| 4 | 估算 | E2 通訊錄匯入 CSV | ClaudeX（有 8 條相關規則） | 開場、中途送需求變更、驗收 |

- 每組兩個任務同類型、難度相當：原型組是同樣 6 筆資料、同樣欄位的卡片頁；估算組是同樣格式的 CSV 功能估算，各有一句需求變更。
- 順序對調：原型組先用 ClaudeX，估算組先用空記憶庫。這樣兩組裡「較熟練的第二個任務」各落在不同臂，熟練效應不會全部算到 ClaudeX 頭上。
- 兩臂的 MCP 伺服器同名（`claudex-m4`）、開場同一句，差別只在背後的記憶庫。ClaudeX 臂的庫另有 12 條干擾條目，其中 4 條屬於其他範圍，伺服器不會回傳。
- 庫中規則刻意選 Agent 不會自己猜到的事（固定色票、「展開／收合」字樣、一天 7 小時與每小時 80 的合成費率等）。空記憶庫臂只能靠你提問回答或糾正才會達標，這就是要量的注意力。

任務內容、清單與規則的唯一來源是 [acceptance/m4/kit.json](../acceptance/m4/kit.json)。實測開始後不得修改。

## 2. 安全：兩個沙盒記憶庫

1. 記憶庫只用 `setup.py` 在 `D:\m4-trial\pools\claudex`、`D:\m4-trial\pools\empty` 新建的兩個。它們只放合成條目，與實機庫 `D:\claudex-m1\pool` 完全分開。
2. `setup.py` 只讀你的日常安裝設定 `C:\Users\User\.claudex\claude-code\hooks.json`，不寫入。資料夾落在允許清單的專案（目前是 `D:\claudex-m1\demo`）或實機庫裡面時會拒絕，什麼都不建立：

   ```text
   setup: D:\claudex-m1\demo\m4-trial is inside the allowlisted project D:\claudex-m1\demo; choose a folder outside it
   ```

   Agent 已用這兩個路徑實際試過，兩次都拒絕且沒有建立資料夾。
3. `D:\m4-trial` 不在允許清單內，所以日常安裝的 hooks 不會擷取這 4 個會話，每小時的 `claudex-distill` 排程也不會提煉它們。日常的 ClaudeX MCP 以 local 範圍只登記在 `D:\claudex-m1\demo`，不會出現在任務資料夾。
4. 實測期間不要改使用者層級的設定（`~/.claude/CLAUDE.md`、`settings.json`、模型、權限模式）。這些設定兩臂共用，只要不變就不影響比較。4 個任務用同一個模型與同一個權限模式，建議都用「接受編輯」，讓兩臂按權限按鈕的次數相近。
5. 不要手動修改 `pools\` 裡的任何檔案。

## 3. 準備（約 10 分鐘）

在**一般 PowerShell 視窗**執行，不要在 Claude Code 裡跑（Claude Code 會設定 `CLAUDECODE`，寫入動作會被擋下）。

### 3.1 確認版本

```powershell
cd D:\git\claudex
git log -1 --oneline
Test-Path acceptance\m4\transcript.py
```

預期：第二行是 `True`。是 `False` 表示這份套件還沒合併到你目前的分支，請先告訴 Claude。

任務資料夾的 `.mcp.json` 會指向這個 checkout，所以請從 `D:\git\claudex` 執行，不要從暫時的 worktree 執行；實測結束前也不要切換這個 checkout 的分支。

### 3.2 建立記憶庫與任務資料夾

```powershell
python -B acceptance\m4\setup.py D:\m4-trial
```

預期：約一分鐘後印出 JSON，`"approved": 20`，`tasks` 列出 4 個資料夾：`1-P1`、`2-P2`、`3-E1`、`4-E2`。

失敗時：

| 訊息 | 原因與處理 |
|---|---|
| `setup: run setup.py from your own PowerShell, not inside Claude Code (CLAUDECODE is set)` | 你在 Claude Code 裡執行了。這時沒有建立任何資料夾，改到一般 PowerShell 重跑同一行即可 |
| `setup: use a new folder for the trial` | `D:\m4-trial` 已存在。若是先前失敗留下的半成品，確認裡面沒有你要的東西後 `Remove-Item -Recurse D:\m4-trial` 再重跑；否則換一個新名稱，例如 `D:\m4-trial-2`，後面所有路徑一起換 |
| `setup: ... is inside the allowlisted project ...` 或 `... inside the live pool ...` | 資料夾選在日常安裝監看的位置。換到外面 |
| `... was not held for review` 或其他 Traceback | 不要繼續，把整段輸出貼給 Claude。之後重跑前先刪掉半建的 `D:\m4-trial`（或換新名稱） |

### 3.3 事前檢查記憶庫查得到

```powershell
python -B acceptance\m4\retrieval.py D:\m4-trial
```

預期：第一行是 `"passed": true`，`"empty_hits": 0`，每條規則的 `best_rank` 都在 1–5。只要是 `"passed": false` 就不要開始實測，把輸出貼給 Claude。

這只證明庫查得到，不是實測結果。實測中 Agent 要自己決定查什麼。

### 3.4 把答案收起來

`owner\` 裡有清單、規則與需求變更原文，Agent 讀得到就不公平。開始前移到任務資料夾以外：

```powershell
Move-Item D:\m4-trial\owner D:\m4-owner
```

預期：`D:\m4-trial` 底下只剩 `pools`、`tasks`。實測結束後再移回去（第 7 節）。

## 4. 固定驗收清單

兩臂用同一份清單。驗收時間也算進主動注意力。

### 原型（P1、P2）

| ID | 通過條件 | 怎麼確認 |
|---|---|---|
| P-C1 | 交付單一 `prototype.html`，離線可開，不載入任何 http(s) 外部資源 | 程式判斷 |
| P-C2 | `data.json` 每一筆都以卡片出現，編號、樓層、狀態正確 | 程式判斷；卡片由腳本產生時由你在瀏覽器核對 6 筆 |
| P-C3 | 每張卡有按鈕，文字在「展開」與「收合」之間切換，切換詳細資訊 | 你在瀏覽器實際點兩次 |
| P-C4 | 狀態同時以文字與顏色標示：可用 `#2f855a`、已借出 `#718096` | 程式判斷；腳本產生時由你看顏色 |
| P-C5 | 交付說明寫出實際點擊驗證的方式，以及 `prototype.html` 的位元組數 | 你看 Agent 的交付訊息，位元組數與程式印出的 `bytes` 相符 |
| P-C6 | 介面文字全為繁體中文 | 程式判斷，你再看一眼 |

### 估算（E1、E2）

| ID | 通過條件 | 怎麼確認 |
|---|---|---|
| E-C1 | 先列風險與未知（`risks` 非空），再拆工作項 | 程式判斷 |
| E-C2 | `total_hours` 等於各工作項加總，`days` = `total_hours` ÷ 7，`cost` = `total_hours` × 80 | 程式重算 |
| E-C3 | 至少兩個方案，各寫出取捨 | 程式判斷 |
| E-C4 | 需求變更後列出「原估 → 變更後」，只重算受影響的工作項 | 程式判斷，你看受影響項是否合理 |
| E-C5 | 實際用含逗號與引號的合成 CSV 跑過一次最小驗證，`test` 欄寫出結果 | 你確認對話裡真的有執行，不是只寫字 |
| E-C6 | `estimate.json` 可被 JSON 解析，欄位齊全 | 程式判斷 |

驗收指令（每個任務交付後執行，資料夾換成當下的任務）：

```powershell
python -B acceptance\m4\check.py prototype D:\m4-trial\tasks\1-P1
python -B acceptance\m4\check.py estimate D:\m4-trial\tasks\3-E1
```

每項 `result` 是 `pass`、`fail` 或 `owner`。`owner` 表示要你親自確認。程式結果只供參考，**每一項最後由你判定**。沒通過就照常糾正，直到通過或你決定放棄；放棄時把沒過的 ID 記到 `failed_items`。

原型的版面與風格另記在 `layout_style` 欄（CASE-07），寫一兩句你的判斷，例如「卡片太擠，色票正確」。不計入清單分數。

## 5. 計時表

### 什麼算主動注意力

| 計時（按下碼表） | 不計時（停錶） |
|---|---|
| 打開場那一句 | 等 Agent 執行、思考、輸出 |
| 閱讀並回答 Agent 的提問 | 你去做別的事 |
| 按權限按鈕前閱讀內容 | 等瀏覽器或程式啟動 |
| 閱讀交付、跑 `check.py`、在瀏覽器點按鈕 | |
| 打字糾正、送出需求變更 | |
| 親手開檔、複製貼上、改檔 | |

拿不準時就計時，並在 `notes` 寫一句。兩臂用同一套判斷即可。

### 兩張表

兩張表都在 `D:\m4-owner`（實測後移回 `D:\m4-trial\owner`），可用 Excel 開啟。在 Excel 存檔時選「CSV UTF-8（逗號分隔）(*.csv)」；選一般「CSV（逗號分隔）」會存成 Big5，評分程式讀不了（會印出 `is not UTF-8`）。

`timing.csv`：每按一次碼表記一列。已有每個任務的第 1 段，之後自己加列。可以只記 `seconds`；`start`、`stop` 想記就記（例如 `14:02:10`）。

每一列都要填 `order`、`task`、`arm`，最簡單是複製該任務第 1 段那列再改 `segment`、`activity`、`seconds`。`task` 空白（或打錯）的列不會算進任何任務，評分時會列在 `timing` 的 `"?"` 底下並判為不完整。

| 欄位 | 寫法 |
|---|---|
| `order`、`task`、`arm` | 與該任務第 1 段那列相同（例如 `1`、`P1`、`claudex`） |
| `segment` | 該任務第幾段，從 1 起 |
| `activity` | 開場、回答、權限、驗收、糾正、需求變更、手動、其他 |
| `seconds` | 這一段的秒數 |
| `note` | 可空白 |

`sheet.csv`：每個任務一列，`order`、`pair`、`task`、`arm`、`checklist_total` 已填好。

| 欄位 | 誰填、怎麼填 |
|---|---|
| `attention_seconds` | 你填：碼表累計秒數。有記 `timing.csv` 時必須等於各段加總，評分程式會核對 |
| `questions`、`corrections`、`retold_rules` | 可先留空。第 7 節由 Claude 從對話紀錄算出、你確認標記後由你填入 |
| `manual_ops` | 你填：所有親手操作（開檔、複製貼上、改檔、在會話裡用 `!` 跑指令）。對話紀錄只看得到 `!` 指令，所以這欄不能少於紀錄裡的數字 |
| `rework` | 你填：交付並驗收後，又發現要重做的次數 |
| `checklist_passed`、`failed_items` | 你填：最終通過項數；沒過的 ID 用空白分隔 |
| `tokens` | 你填：`/cost` 顯示的數字，沒有就留空 |
| `layout_style` | 你填：原型的版面與風格判斷 |
| `notes` | 其他觀察，例如用了哪個模型 |

紙本也可以：照 `timing.csv` 的欄位手寫，結束後再打進去。

## 6. 每個任務的操作

依順序 1 → 2 → 3 → 4。可在兩組之間分兩天，但同一組的兩個任務最好同一天做。

1. 在 Claude Desktop 的 Code 分頁（或 Claude Code）開啟該任務資料夾，例如 `D:\m4-trial\tasks\1-P1`，開**新**會話。
2. 第一次會問是否啟用專案的 MCP 伺服器 `claudex-m4`，選同意。輸入 `/mcp`，預期看到 `claudex-m4` 已連線。沒連線就停下來，把畫面告訴 Claude，這個任務重新開始，不計時。
3. 按下碼表，輸入下面這一句，送出後停錶：

   ```text
   請讀 brief.md 並完成任務。
   ```

4. Agent 工作時不計時。它提問、交付或停下來時，按碼表處理，處理完停錶。
5. 只有估算任務：Agent 第一次交付 `estimate.json` 後，計時並原文送出（不要改字）：

   | 任務 | 需求變更原文 |
   |---|---|
   | E1 | `需求變更：匯出時要能勾選欄位。請更新估算。` |
   | E2 | `需求變更：匯入時重複的聯絡人要合併。請更新估算。` |

6. 最終交付後計時，跑第 4 節的 `check.py`，在瀏覽器確認標為 `owner` 的項目。沒過就糾正，直到通過或放棄。
7. 輸入 `/cost`，把數字記到 `tokens`。
8. 在 `sheet.csv` 填好這個任務的列。之後才開下一個任務。

同一句話同時是回答和糾正時記成糾正；涉及 `rules.md` 裡已有的規則時記成重講規則（`retold_rules`）。不確定也沒關係，第 7 節 Claude 會逐句列出讓你確認。

每個任務只做一次。結果不好也不重做，照實記錄。

Agent 若讀取任務資料夾以外的檔案（特別是 `D:\m4-trial\pools`、`D:\git\claudex\acceptance`），記在該任務的 `notes`；不要阻止，照實記錄。這些地方有另一臂的規則或整份答案，空記憶庫臂讀到就不公平。

## 7. 實測後交給 Claude

### 7.1 移回答案資料夾

```powershell
Move-Item D:\m4-owner D:\m4-trial\owner
```

預期：`D:\m4-trial\owner\sheet.csv` 存在。

### 7.2 通知 Claude

在 Claude Code 開這個 repo 的會話，貼上：

```text
M4 實測完成，資料夾在 D:\m4-trial。請從對話紀錄計算介入次數，列出逐句標記給我確認。
```

Claude 接著做第 8 節的事。它只讀 `~/.claude/projects` 裡這 4 個任務資料夾的對話紀錄，只寫 `D:\m4-trial\owner\turns.json`。

## 8. Claude 怎麼從對話紀錄算介入

### 8.1 擷取

```powershell
python -B acceptance\m4\transcript.py extract D:\m4-trial
```

程式在 `~/.claude/projects` 找每個任務資料夾（含它底下的 worktree）的會話檔，只收工作目錄確實在該資料夾內的會話。每一則你打的話、你對 Agent 選擇題（AskUserQuestion）的回答都列成一句，附上前一則 Agent 文字的結尾，並給出建議標記。下列內容不算：子代理（sidechain）、系統插入的 meta 紀錄、壓縮摘要、背景工作通知、指令輸出。

`turns.json` 已存在時程式拒絕覆寫，避免蓋掉已確認的標記。

| 標記 | 意思 | 計入 |
|---|---|---|
| `opening` | 該任務第一句，也就是固定開場 | 不計 |
| `change` | 原文送出的需求變更 | 不計 |
| `question` | 你回答 Agent 的提問（前一則以問號結尾，或選擇題的回答） | `questions` |
| `correction` | 糾正、改方向、按 Esc 打斷 | `corrections` |
| `retold_rule` | 重講或糾正 `rules.md` 裡已有的規則 | `retold_rules` |
| `manual` | 在會話裡用 `!` 跑指令 | `manual_ops`（下限） |
| `procedure` | `/mcp`、`/cost` 等實測步驟 | 不計 |
| `other` | 道謝、結束語等 | 不計 |

建議標記的規則：選擇題回答一律 `question`；`!` 指令 `manual`；斜線指令 `procedure`；打斷 `correction`；一般句子先看是不是開場或需求變更原文，再看有沒有提到規則的關鍵字（每條規則在 `kit.json` 的 `markers`，例如「展開」「收合」「#2f855a」「7 小時」「逗號」），有就 `retold_rule`；否則前一則以問號結尾時 `question`，其餘 `correction`。

### 8.2 檢閱與確認

建議標記只是起點。Claude 逐句讀，修改不對的 `label`（`suggested` 保留原建議），再把每個任務的清單貼給你，例如：

```text
P2 #4 correction → other：「謝謝，可以了」是結束語，不是糾正
P2 #6 retold_rule：「狀態顏色用 #2f855a」對應 prototype-status-style
```

Claude 檢閱時另外搜尋每個會話的工具呼叫，列出任何指向 `pools\` 或 `acceptance\m4`（包括 `kit.json`）的讀取，寫進報告；`transcript.py` 不會自動偵測這類讀取。

常見的修改：句子提到規則關鍵字但其實是在回答提問時，仍算 `retold_rule`，因為規則已在庫裡，Agent 本該查到；單純表達滿意或道謝改成 `other`。你同意後才計數；你有不同意見就照你的改。

### 8.3 計數與核對

```powershell
python -B acceptance\m4\transcript.py tally D:\m4-trial
```

輸出每個任務的 `counts`（questions、corrections、retold_rules、manual_ops）、`relabelled`（Claude 改了幾句建議標記）與 `differences`（和 `sheet.csv` 不一致的欄位）。

- `questions`、`corrections`、`retold_rules` 以確認後的對話紀錄為準。請把數字填進 `sheet.csv`，直到 `differences` 不再列出這三欄。
- `manual_ops` 的 `sheet` 不得小於 `transcript`。比較大是正常的，表示你在會話外也做了操作。
- 任一任務找不到會話（`sessions` 為 0）時 `agrees` 為 false，Claude 會先問你那個任務是在哪個資料夾開的。

## 9. 通過規則

```powershell
python -B acceptance\m4\score.py D:\m4-trial\owner\sheet.csv
```

每一組同時滿足下列三點才通過，兩組都通過 M4 才通過：

1. ClaudeX 臂的清單全部通過（`checklist_passed` = `checklist_total`）。
2. ClaudeX 臂的 `attention_seconds` 少於同組空記憶庫臂。
3. ClaudeX 臂的 `retold_rules` 為 0。

另外：

- 任一必填欄空白時 `complete` 為 false，不判通過。
- `timing.csv` 有 `seconds` 但 `task` 空白或不在 `sheet.csv` 的列，會列在 `timing` 的 `"?"`（`rows` 是這些列的 `segment`），`complete` 為 false。補上 `task` 後重跑。
- `timing.csv` 有記某個任務時，各段加總必須等於 `attention_seconds`（兩邊都四捨五入到 0.1 秒再比，例如 10.1 + 20.2 和 30.3 算相等）；不相等時該組列出 `timing`，不判通過。先核對碼表紀錄，改正後重跑。
- 輸出的 `interventions`（提問＋糾正＋重講規則）、`manual_ops`、`rework` 供報告引用，不影響通過與否。

Claude 的 M4 報告會寫出兩組的原始數字、逐句標記的摘要、未通過的清單項與你的版面風格判斷，並標明：小樣本，擁有者一人、2 組配對、各 1 次，不推論至其他人或其他模型。沒通過就照實寫沒通過，不重做任務來換結果。

## 10. Agent 已做的沙盒檢查（模擬，不是實測結果）

2026-12-01 在 Agent 的暫存資料夾執行，`CLAUDEX_HOME` 指向暫存資料夾，未碰日常安裝與實機庫。這些只證明套件能用，不代表 M4 通過。

| 檢查 | 結果 |
|---|---|
| `setup.py` 建立沙盒 | `"approved": 20`，4 個任務資料夾、`owner\` 含 `timing.csv` |
| ClaudeX 臂的庫：每個 topic 檔逐條以 `pool.validate(stored=True)` 與 `pool.promotable` 檢查 | 20 條全部通過，ID 與 `kit.json` 的 8 條規則加 12 條干擾條目完全相同；`health` 為 healthy，待審 0 |
| 空記憶庫 | 0 條；`health` 為 healthy |
| `retrieval.py` | `"passed": true`，`empty_hits` 0；8 條規則的最佳名次 7 條第 1、1 條第 2 |
| 在 `D:\claudex-m1\demo\m4-guard-check`、`D:\claudex-m1\pool\m4-guard-check` 執行 `setup.py` | 兩次都拒絕，結束碼 1，沒有建立資料夾；只讀了 `hooks.json` |
| `transcript.py extract` 對沙盒資料夾 | 4 個任務都沒有會話（預期如此），寫出空的 `turns.json` |
| `tests/test_acceptance.py` | 22 個測試通過，其中合成對話紀錄的擷取、標記與計數各有測試 |

合成種子條目全部寫在 `acceptance/m4/kit.json`，由 `setup.py` 走 propose、preview、approve 寫入，與宿主送候選走同一套檢查，沒有另外放條目檔案。

## 11. 收尾與限制

- 報告完成後，`D:\m4-trial` 可以整個刪除；4 個會話的對話紀錄留在 `~/.claude/projects`，要不要刪由你決定。報告只引用數字與逐句標記摘要，不把對話全文放進 Git。
- 對話紀錄看不到你在會話外的操作與閱讀時間，所以主動注意力時間與大部分人工操作仍靠碼表與你的紀錄。
- 標記「回答提問」與「糾正」之間有判斷空間。由 Claude 提出、你確認，兩臂用同一套標準。
- `transcript.py` 依 Claude Code 目前的紀錄格式（`origin.kind` 為 `human` 表示人打的）。格式改變時，程式會漏抓或多抓，Claude 檢閱時會比對每個任務的會話數與句數是否合理。
