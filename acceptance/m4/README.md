# M4 擁有者實測套件

07 第 5 節的 2 組配對任務。操作步驟、紀錄規則與評分方式見 [docs/m4-owner-kit.md](../../docs/m4-owner-kit.md)。

| 檔案 | 用途 |
|---|---|
| `kit.json` | 任務、固定驗收清單、執行順序、庫中規則與干擾條目（唯一來源，實測開始後不得修改） |
| `setup.py` | 在新資料夾建立兩個記憶庫、四個任務資料夾與擁有者紀錄表 |
| `retrieval.py` | 事前檢查：多種說法走真實搜尋，規則在前五名、其他範圍零命中（ACC-3） |
| `check.py` | 核對宿主交付的 `prototype.html` 或 `estimate.json` |
| `score.py` | 依 07 第 5 節的三個條件為紀錄表評分；`timing.csv` 各段加總須等於紀錄表 |
| `transcript.py` | 從 Claude Code 對話紀錄列出擁有者每一句並建議標記（`extract`），確認後計數並對照紀錄表（`tally`） |

照著做的完整步驟見 [docs/owner-steps-d-s4.md](../../docs/owner-steps-d-s4.md)。
