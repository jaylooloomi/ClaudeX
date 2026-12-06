# Goal 驗收（G-01～G-08）：合成結果、真實宿主協定與擁有者步驟

日期：2026-12-07
依據：[擁有者決定 2026-12-07](owner-decisions-2026-12-07.md)（五題均採 A 與五項條件）、[對照文件](goal-2026-12-07-mapping.md)第 7 節。
證據層級逐列記在 [goal-acceptance.csv](goal-acceptance.csv)，矩陣列為 GOAL-01～08、GOALC-01～05（[requirements.csv](requirements.csv)）。

## 前提

- 全部在**獨立的 Goal 驗收庫**進行（條件 4）。正式私人記憶庫不動；未經擁有者另行同意，不改正式庫。
- G-01～G-08 是追加驗收，不取代 07 S1–S4、CASE-03、CASE-12 與既有驗收標準。
- 證據分開保存：合成（synthetic）、單元或功能層（unit）、獨立審查（independent-review）、真實宿主（real-host）。狀態分「未測」與「受阻」。
- **功能層與合成測試通過不算真人實測，Goal 達標也不等於 v1 完成**；v1 仍以 07 的 S1–S4 與第 4 節底線判定。

## 合成部分（已執行）

執行：`python -B acceptance/goal/run.py`（說明見 [acceptance/goal/README.md](../acceptance/goal/README.md)）。2026-12-07 的紀錄：[acceptance/goal/runs/](../acceptance/goal/runs/)，7 案通過、0 案失敗、1 案（G-08）未執行；條件 3、4 的檢查通過。另有 `tests/test_goal_retrieval.py`（情境檢索，17／17）與各模組單元測試。

| 案例 | 合成部分驗證了什麼 | 目前證據層級 | 尚缺 |
|---|---|---|---|
| G-01 成功沉澱 | 合成 Stop 視窗（改檔＋測試通過）過 G1 門檻，假提煉模型給 lesson，經 hook 通道當次生效、寫入 Markdown 並 commit；欄位齊全、`basis: observed`、證據含驗證結果、層級為暫定 | synthetic | 真實工作在 Goal 驗收庫當次沉澱（real-host）；獨立審查 |
| G-02 失敗沉澱 | 測試失敗的視窗以 `g1f` 通過、不被 `no-outcome` 丟掉；沒有結果的視窗仍丟棄（CC-02）；生效的 lesson 證據寫 `outcome: failed (verification-failed)`；失敗工作拒收 `inference` | synthetic | 擁有者在一次真實工作中實際糾正或失敗（real-host） |
| G-03 推論不誤升 | MCP 送出的推論只以暫定生效；`min_trust: confirmed` 查不到；一般查詢不排在擁有者規則前；提議者不能帶 `trust`；MCP 與 `agent-cli` 不能 `confirm`；同一情境重複成功不升級 | synthetic、unit | 真實宿主送件（real-host） |
| G-04 純知識不誤入 | 只讀資料、整理摘要的視窗不產生工作（程式門檻）；提煉提示含邊界規則，假模型回 none；未實踐的外部方法只成暫定候選，正式規則查詢查不到 | synthetic（部分） | **已知限制**：Agent 直接用 MCP／CLI 送出的摘要，程式不會擋，只會以暫定推論存在、不進 `min_trust` 查詢；拒收靠提煉提示與 remember.md。真實模型是否拒收未測（real-host）；獨立審查 |
| G-05 下一個 Agent 不重教 | Agent A 的 MCP 程序送出經驗；另一個新的 MCP 程序（Agent B）用換說法的中文查詢找到它，讀到 why、basis、trust；伺服器說明告訴 B 怎麼對待各層級。重教次數 0（合成） | synthetic | 換真實宿主（Code 分頁、Codex）做同類新任務並通過驗收清單（real-host）；獨立審查 |
| G-06 正例／反例／不適用 | 正例（字面、換說法、跨語言）命中；反例（中英「這次不用跑測試」）與不適用（宣告 pytest 的條目遇 unittest）被排除，並記下理由；`get` 標 `not_applicable` | synthetic、unit | 真實案例（real-host）；獨立審查 |
| G-07 新證據修正可追溯 | 同 ID 依新證據更新；舊版本的 why、證據可讀；`derived_from` 保留且不能被修正拿掉；沒有證據的規則修正停在待審，擁有者也無法核准；每次變更都是 commit | synthetic | 實際使用後的修正（real-host）；獨立審查 |
| G-08 有／無 CLAUDEX 對照 | 未執行 | blocked（需擁有者） | 見下方協定 |

條件檢查（`conditions`）：C-3 驗證 project-context 缺 `refs` 或超過 600 字元被拒、合規的生效、可復用教訓另成 lesson、兩種類型保留；C-4 驗證驗收腳本拒用 `~/.claudex`、`~/.claude`、`D:/claudex-m1` 與非空資料夾（正式庫路徑的拒用由 `tests/test_goal_acceptance.py` 驗證）。

## G-08 有／無 CLAUDEX 對照協定

沿用 07 §5 與對照文件 G-08 的原條件，不放寬：

1. **事先固定**：開始前寫下兩組配對真實任務（同類型、難度相近）與每組的驗收清單、計時規則；結果出來後不得改清單或門檻。
2. **兩臂**：CLAUDEX 臂使用 Goal 驗收庫（已沉澱前面案例的經驗）；對照臂使用空庫或不接 ClaudeX。兩組任務的臂別順序對調（第 1 組先 CLAUDEX，第 2 組先對照），減少學習效應。
3. **記錄**：宿主名稱與版本；擁有者主動注意力時間（碼表起停，只計看、打字、判斷的時間）；人工介入次數與重工次數（由對話紀錄計算）；已有規則的重複糾正次數；原始輸出與 Goal 驗收庫的 Git commit。
4. **通過**：兩組都要 CLAUDEX 臂通過同一份事先固定的驗收清單、主動注意力時間較少、已有規則零重複糾正（07 §5 原條件）；介入與重工次數另外比較。結果標「小樣本」。
5. **判定**：獨立審查員只看原始紀錄判定，不看模型自評。做不了的步驟標「受阻」並寫原因，沒做的標「未測」。

## 真實宿主部分：擁有者最小步驟

1. **指定 2–4 件可授權的真實日常工作**（給任務描述即可，不需私人資料）。G-08 需要其中兩組配對。
2. **指定 Goal 驗收庫位置**：一個新的空資料夾，不在正式庫、`%USERPROFILE%\.claudex`、`%USERPROFILE%\.claude` 或 `D:/claudex-m1` 之內。Agent 用 `claudex --repo <位置> init` 建庫（或以 `acceptance/goal/run.py --pool <位置> --keep` 先放入合成案例）。
3. **授權把宿主暫時指向 Goal 驗收庫**：Code 分頁或 Codex 的 MCP 設定改指 Goal 驗收庫，改前預覽與備份，驗收後改回。正式庫的設定與內容不動。
4. **G-02**：在一次真實工作中實際糾正一次（例：「以後不要這樣」），或讓一次驗證真的失敗。
5. **G-05、G-08**：在 Code 分頁或 Codex 實際下指令；G-08 以碼表起停記錄主動注意力時間。G-08 另需 07 §5 的原型布局與風格判斷（CASE-07 未完成部分）。
6. **涵蓋 S2 時**：Desktop、Antigravity 的首次登入與重開；不做則標受阻。

完成後由 Agent 整理原始紀錄（宿主版本、介入次數、原始輸出、Git commit）存到 `acceptance/goal/runs/`，證據層級標 `real-host`，再交獨立審查。在此之前，GOAL 列最多到「部分已測」。
