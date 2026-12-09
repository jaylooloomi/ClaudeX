# 六表 Schema 關係

完整欄位、候選列舉與未決事項見 [Schema 規劃](Schema規劃.md)。本頁作關係圖摘要。

狀態：使用者已選擇六張表的方向；本圖供確認關係，欄位型別、約束、分類選項仍待討論。未建立資料庫。

![六張表 Schema 關係圖](images/six-table-schema.png)

箭頭由外鍵所在表指向被引用表，表示多對一；不是執行流程。

| 表 | 責任 | 外鍵 |
|---|---|---|
| domains | 領域目錄 | 無 |
| memories | 目前的經驗、偏好與習慣、規範、流程內容；類型仍待最終確認 | domain_id → domains.id |
| memory_revisions | 每筆成果的完整版本，聯合主鍵 (memory_id, revision) | memory_id → memories.id |
| memory_relations | 成果彼此的有向關係，例如規範源自經驗 | from_memory_id、to_memory_id → memories.id |
| sources | 來源對話，包含 agent_tool、session_id；session_title、agent_name 選填 | 無 |
| memory_sources | 某版本依據哪些對話及訊息位置 | (memory_id, revision) → memory_revisions；source_id → sources.id |

這是先前兩表方案的明確擴充，不將新增表假稱為原本已含功能。Soul 不納入本次範圍。

來源不再只用 memories.source_ref 單欄表示，而由 memory_sources 按版本保存完整來源集合。snapshot_json 保存當版業務內容；來源關聯以該版本的 memory_sources 為準。更新目前內容、新增版本與版本來源關聯需在同一筆交易完成。

目前按一筆一個主領域繪製；多領域尚未確認。domains 的 code/name/status、關聯表代理主鍵為候選；領域空值含義、來源唯一範圍、locator 格式、關聯去重與成果關聯的版本追溯仍待定義。current_revision 的一致性與外鍵策略亦待建表前明定。

圖片產生來源：[render-six-table-schema.ps1](images/render-six-table-schema.ps1)。

本輪同步：memories 增加 use_count，調用統計不改內容版本／修改時間；status 收斂為啟用／停用，不另設 enabled。來源工具由 agent_type 改名 agent_tool；來源標題 session_title 與內容標題 title 分開，不另設 topic。

後續已確認新增 memories.summary，供 Agent 快速判斷是否讀全文，與正文同次保存並納入版本快照；六張表的關係不變。

後續已確認移除成果 project，不改名或新增專案表；必要情境保留於正文與 applies_when。圖片同步移除該欄位。

keywords 已確認加入 memories，以單欄 JSON 字串陣列保存輔助搜尋線索；AI 產生、使用者可修改，隨正文保存版本。六表數量與關係不變，圖片同步。
