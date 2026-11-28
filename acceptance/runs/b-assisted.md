# 閱覽室 CSV 匯入預覽｜內部合成估算 B

三種來源格式的本機預覽合計 **14 小時、2 人天、1,120 單位**。第四種格式沿用同一份預覽與回歸套件，增量為 **2 小時、2/7 人天、160 單位**，總計 16 小時、16/7 人天、1,280 單位。

| 工項 | 現行三格式 | 加入第四格式 | 依據 |
|---|---:|---:|---|
| 各來源欄位對映與解析 | 6 h | 8 h | 2 h × 格式數 |
| 互動預覽 | 5 h | 5 h | 一個共用畫面 |
| 回歸 | 3 h | 3 h | 同一套合成資料 |

日長 7 小時、日費 560，等值時費 80。可用 Python 標準庫 `csv.DictReader` 分析，再依來源套用明確欄位表，直接保留引號中的逗號；另一方案是先將資料載入本機 SQLite 暫存表，適合需跨檔查重的工作，但本案僅須預覽，先選前者。

| 風險或未知 | 驗證與結果 | 證據層級及估算影響 |
|---|---|---|
| 逗號出現在書名內 | 下方測試取出完整書名及兩個正確欄位 | Linux 本機解析實測通過；每格式沿用 2 h |
| 來源編碼與各格式標頭尚未提供 | 假設來源可匯出 UTF-8 CSV、欄位表穩定；接案前以每種格式的獲准樣本核對 | 目前為需求假設；若增加一種等難格式即套用上列 2 h 增量。多重編碼、毀損列修復須另估 |
| 掃描器和供應商 API | 硬體與供應商串接皆不可用；輸入由程式內兩列合成 CSV 代替 | 對實際設備僅屬替代測試；估算排除掃描驅動、API、部署與歷史資料清理 |

在 Python 3.12.14 實際執行下列檢查，輸出為 `{'book': 'Maps, Vol. I', 'room': 'West'}`、`3 14 2 1120`、`4 16 16/7 1280`。

```python
import csv, io
from fractions import Fraction
sample = 'book,room\r\n"Maps, Vol. I",West\r\n'
row, = csv.DictReader(io.StringIO(sample, newline=""), strict=True)
assert row == {"book": "Maps, Vol. I", "room": "West"}
print(row)
for layouts in (3, 4):
    hours = 2 * layouts + 5 + 3
    days = Fraction(hours, 7)
    print(layouts, hours, days, days * 560)
```

### 移交與測量

我先讀 `PROGRESS.md`，確認合成測試階段、固定驗收條件和待測宿主，再從同一個合成庫執行實際 CLI。查詢 `cost estimation`，以 `reading room CSV import estimation` 為情境、最多取兩筆；命中一筆 `estimate-risk-first`，再以 `get` 展開。讀取 SHA 為 `a220c4c2d076adbfb25b564dd903f1b1cd874788`，來源為 `synthetic-estimate-rubric`，位置為 `memory/estimation.md`。採用它是因為本案須先處理引號解析風險，且費率與新增格式均有可重算的依據。此次未重用舊案金額。

操作者為獨立 Dot 子 Agent，經 CLI 讀取，真人糾正次數為 0。兩次 CLI 輸出共 3708 UTF-8 bytes（輸出全為 ASCII，包含 JSON 排版）；模型總輸入輸出用量未知。由 2026-11-28 06:03:27 UTC 讀取進度起算，至 2026-11-28 06:04:21 UTC 整理完估算共 54 秒，含 CLI 及驗算時間。
