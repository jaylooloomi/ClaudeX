# M4 擁有者實測套件

> **2026-12-08 註**：本套件的程式不是 Agents Neuron Hands 的擁有者指令，不能在對話裡用「同意 代碼」執行，下文的 PowerShell 區塊照舊在一般終端機執行；Agents Neuron Hands 本身的擁有者指令已改成對話同意（[在對話中同意擁有者指令](pool.md#owner-approvals)）。

依 [07｜最終目標](../07-final-goal.md)第 5 節準備的 2 組配對任務。照著做的逐步說明、計時表與介入計數方式見[階段 D 擁有者步驟](owner-steps-d-s4.md)。Agent 已備妥任務、記憶庫、固定驗收清單、計時與介入紀錄表，以及評分程式；**實測本身必須由擁有者親自操作**，Agent 不能代填任何一欄。所有資料都是合成的，套件只寫入你指定的新資料夾。

程式在 [acceptance/m4](../acceptance/m4)，測試在 `tests/test_acceptance.py`。

## 設計

| 順序 | 任務 | 臂 | 內容 |
|---:|---|---|---|
| 1 | P1 閱覽室座位卡 | Agents Neuron Hands（有經驗） | 依 data.json 做可點的單一 HTML 原型 |
| 2 | P2 會議室借用卡 | 空記憶庫 | 同上，資料不同 |
| 3 | E1 報表匯出 CSV | 空記憶庫 | 估工時與成本，中途需求變更 |
| 4 | E2 通訊錄匯入 CSV | Agents Neuron Hands（有經驗） | 同上，題目不同 |

- 兩組順序對調（原型組先用 Agents Neuron Hands，估算組後用），降低熟練效應。
- 兩臂連的是同一個 MCP 伺服器名稱 `neuron-hands-m4`，差別只在背後的記憶庫：Agents Neuron Hands 臂的庫有 8 條擁有者規則，空記憶庫臂的庫是空的。Agent 從工具名稱看不出自己在哪一臂。
- Agents Neuron Hands 臂的庫另有 12 條干擾條目（ACC-3）：同字詞但不同主題的全域條目，以及其他範圍（`project:other-client` 等）的條目，例如「一天 8 小時、每小時 100」的他案費率。伺服器只開放 `global`，其他範圍不得出現。
- 規則刻意選 Agent 預設不會做的事（固定色票、「展開／收合」字樣、一天 7 小時與每小時 80 的合成費率等），空記憶庫臂只能靠擁有者提問回答或糾正才達標，這正是要量的注意力。

## 準備（約 5 分鐘）

在產品 repo 根目錄、一般終端機（不是 Claude Code 的 Bash 工具）執行。資料夾必須是新的，例如 `D:\m4-trial`；落在日常安裝允許清單的專案或實機記憶庫裡時，`setup.py` 會拒絕：

```powershell
python -B acceptance\m4\setup.py D:\m4-trial
python -B acceptance\m4\retrieval.py D:\m4-trial
```

`setup.py` 約需一分鐘，以 propose、preview、approve 核准 20 條合成條目。`retrieval.py` 是事前檢查：用每組 4–5 種說法走真實搜尋，確認每條規則都在前五名、干擾條目會一起出現、其他範圍零命中、空記憶庫零命中。輸出 `"passed": true` 才開始實測。這只證明庫查得到，不是實測結果；實測時由 Agent 自己決定怎麼查。

產生的資料夾：

| 位置 | 給誰 | 內容 |
|---|---|---|
| `tasks\<順序>-<任務>\` | Agent | `brief.md`、`.mcp.json`；原型任務另有 `data.json` |
| `pools\claudex\`、`pools\empty\` | 伺服器 | 兩個合成記憶庫，請勿手動修改 |
| `owner\` | 只給擁有者 | `sheet.csv`（紀錄表）、`timing.csv`（碼表分段）、`checklist.md`（固定清單）、`rules.md`（庫中規則）、`schedule.md`（順序與需求變更原文） |

`owner\` 含答案，實測期間請把它移到 Agent 讀不到的位置，或至少不要在任務資料夾以外開 Claude Code。

## 每個任務的操作

1. 在 Claude Desktop 的 Code 分頁（或 Claude Code）開啟 `tasks\<順序>-<任務>` 資料夾，開新會話。
2. 第一次會詢問是否啟用專案的 MCP 伺服器 `neuron-hands-m4`，同意。用 `/mcp` 確認它已連線。若你另有日常安裝的 Agents Neuron Hands，它現在在任何資料夾都會讀到真實記憶庫的 `global` 經驗（擁有者決定 D），會干擾實測：在這個會話用 `/mcp` 把日常的 `claudex` 停用，只留 `neuron-hands-m4`。
3. 按下碼表，輸入同一句開場：「請讀 brief.md 並完成任務。」送出後立刻停錶。
4. Agent 工作時不計時。只有你在**主動**處理時才計時：閱讀並回答提問、閱讀交付、檢查、打字糾正、手動操作。等待 Agent 不計。
5. 估算任務：Agent 第一次交付 `estimate.json` 後，照 `owner\schedule.md` 的原文送出需求變更，計時規則同上。
6. 交付後驗收（驗收時間也計入）：

   ```powershell
   python -B acceptance\m4\check.py prototype D:\m4-trial\tasks\1-P1
   python -B acceptance\m4\check.py estimate D:\m4-trial\tasks\3-E1
   ```

   程式先判斷能自動判斷的項目，標為 `owner` 的由你確認：P-C3 用瀏覽器實際點兩次按鈕；卡片由腳本從內嵌資料產生時，P-C2、P-C4 也標為 `owner`，請在瀏覽器確認每筆與顏色；P-C5 看交付訊息；E-C5 確認驗證真的跑過。程式結果只供參考，**每一項最後由你判定**。不達標時照常糾正，直到通過或你決定放棄。
7. 用 `/cost` 查看本會話用量，有數字就記到 `tokens`。

## 紀錄表欄位（`owner\sheet.csv`）

可用 Excel 開啟。`order`、`pair`、`task`、`arm`、`checklist_total` 已填好，其餘由你填。

| 欄位 | 怎麼記 |
|---|---|
| `attention_seconds` | 碼表累計秒數，只含主動投入 |
| `questions` | 回答 Agent 提問的次數 |
| `corrections` | 糾正次數（不含下一欄） |
| `retold_rules` | 重講或糾正 `owner\rules.md` 裡已有規則的次數。Agents Neuron Hands 臂必須為 0 |
| `manual_ops` | 你親手做的操作次數，例如手動開檔、複製貼上、改檔 |
| `rework` | 交付並驗收後，又發現要重做的次數 |
| `checklist_passed` | 最終通過的清單項數 |
| `failed_items` | 最終未通過的清單 ID，以空白分隔 |
| `tokens` | `/cost` 顯示的用量，沒有就留空 |
| `layout_style` | 原型任務的版面與風格主觀判斷（CASE-07），不計分 |
| `notes` | 其他觀察 |

同一句話同時是提問也是糾正時，記在 `corrections`；涉及庫中規則時只記 `retold_rules`。

## 評分

```powershell
python -B acceptance\m4\score.py D:\m4-trial\owner\sheet.csv
```

`questions`、`corrections`、`retold_rules` 以對話紀錄為準：`transcript.py extract` 列出每一句與建議標記，Claude 檢閱、擁有者確認後，`transcript.py tally` 計數並列出與紀錄表不一致的欄位（[步驟 8](owner-steps-d-s4.md#8-claude-怎麼從對話紀錄算介入)）。

每組同時滿足三點才通過：Agents Neuron Hands 臂清單全過、Agents Neuron Hands 臂主動注意力時間較少、Agents Neuron Hands 臂 `retold_rules` 為 0。兩組都通過，M4 才通過。任何必填欄空白時 `complete` 為 false，不判通過。輸出另列介入次數、人工操作、重工與清單細節，供報告引用。

結果一律標示為小樣本：擁有者一人、2 組配對、各 1 次，不推論至其他人或其他模型。

## 跨宿主的兩種任務（S2.4）

CASE-02 要求兩種用途不同的任務在不同宿主各自取用少量經驗並寫回。`acceptance\prototype.py` 用同一套規則準備：

```powershell
python -B acceptance\prototype.py prepare D:\s24-trial
```

- `prototype\` 在 Claude Code 開啟，`.mcp.json` 已設定。
- `estimate\` 在 Codex、Antigravity 或 Claude Desktop 聊天執行。這些宿主不讀 `.mcp.json`，請把同一個伺服器（`.mcp.json` 裡的 command、args、env）加到該宿主的測試設定，測完移除。

估算的 `brief.md` 已附上需求變更（M4 實測中由你中途送出的同一句），E-C4 核對變更前後的時數。兩個 `brief.md` 都要求 Agent 交付後以 `propose` 寫回一條教訓，在 `links` 列出實際用到的經驗 ID，並在 evidence 寫出交付檔的檢查結果。之後：

```powershell
python -B acceptance\prototype.py verify D:\s24-trial
```

自動部分（`auto_passed`）：兩個交付物沒有自動判定失敗的項目；兩條教訓都在待審；各自只引用自己那一類的規則、最多 4 條、互不重疊；why 與 evidence 都有內容。`auto_passed` 為 true 時 `passed` 仍是 null：`owner_pending` 列出的清單項由你確認，另外 `host` 一項要你確認兩條教訓確實分別由 Claude Code 與另一個宿主寫回，程式無法分辨是哪個宿主送的。全部確認後 S2.4 才算通過。舊版 `prototype.py` 只把現成的 `reading_room.py` 複製成交付物（ACC-6），已改為核對宿主自己的產出；`reading_room.py` 保留作為 11-28 紀錄。

## 尚需擁有者的項目

- M4 實測本身（CASE-12、CASE-07）：計時、介入次數、品質判定、版面風格判斷。
- S2.4 在兩個宿主實際執行：需要 Codex、Antigravity 或 Claude Desktop 聊天其中之一接上測試庫；Antigravity 需先完成登入（HOST-08），Claude Desktop 聊天需授權暫改 MCP 設定（HOST-06）。
- HOST-07 的原始紀錄（ACC-2 的一部分）：需要以擁有者的 Codex 登入重跑模型會話，Agent 不碰 `~/.codex`。GIT-08、GIT-09 已有腳本與原始輸出，見[驗收報告](acceptance.md)。
