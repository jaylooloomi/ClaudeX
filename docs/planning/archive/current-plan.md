# 最新決策與待決項目

本頁彙整截至目前對話的狀態。已確認方向、推薦細節與後續擴充分開，不以推薦方案冒充定案。

## 已確認方向

- 核心價值：把已有工作經驗、流程、SOP 與固定操作習慣沉澱下來，供後續工作重用。
- 長期目標：全自動與 recursive self-improvement，人按需介入調整。
- 起步環境：Claude App 裡的 Claude Code；手動觸發工具 skill，不接 hooks，不自動產生新的工作 skill。
- MVP 正式資料來源：SQLite。Python 封裝例行流程、驗證及資料庫操作，AI 負責語意提煉與比對，不直接修改資料庫或自行拼 SQL。
- Markdown 作可讀匯出，不是第二份正式來源；文字快照與 GitHub 匯出、同步的交付階段待定。
- 對話處理：先假設完整紀錄可讀，分段覆蓋、整體核對、按需回讀；實際讀取能力仍須驗證。
- skill 文字以繁體中文撰寫，各工具 skill 職責獨立。
- 唯一主流程：手動觸發 → 讀完整對話 → AI 提煉與核對 → 查既有記憶 → AI 比對 → Python 驗證保存 → 讀回回報。
- 以 memories、memory_revisions 兩表為設計基準；主表含 status。新增、更新、重複略過、衝突與版本規則見 MVP 方案。
- 六個操作介面為設計基準：read_conversation、search_memories、get_memory、save_memory、disable_memory、export_memories。

## 推薦細節，尚未全部確認

- 第一階段只交付前四個操作，停用與匯出放後續。
- 記憶欄位：id、title、kind、content_md、applies_when、domain、project、basis、verification_status、source_ref、status、created_at、updated_at。
- 版本欄位：memory_id、revision、snapshot_json、change_reason、created_at；MVP 方案另建議 request_id 與 request_hash 支援重送識別。
- source_ref 固定 JSON 結構、資料型別、限制、驗證門檻、錯誤契約與快照游標仍待落實規格。
- Mem0 可借鏡記憶／歷史／上下文分離，以及提煉前查相關記憶；不照搬向量儲存與完整執行歷程摘要作為 SOP。

## 最近新增的架構選項：常駐服務與快取

本機常駐服務已確認採 CLI 按需背景啟動、已運行沿用，初期不做開機自啟。快取、服務框架與實作契約仍待確認，Python 仍為既定後端方向。

建議拓撲：skill → CLI 薄入口 → 單一本機常駐服務 → 記憶體快取／SQLite。

- 所有視窗共用單一服務與快取，SQLite 仍是正式資料。
- 保存交易提交成功後，清除被修改的單筆快取及全部搜尋快取，再回覆成功。
- 第一版序列化資料操作，避免舊讀取在失效後重新填回快取；模型推理不持有資料庫交易。
- 快取鍵包含資料庫、可讀範圍與完整查詢條件；容量有上限，TTL 只作清理，不取代失效規則。
- 服務重啟可丟棄快取。外部直接修改資料庫的支援與一致性邊界需另定。
- Agent 已讀入上下文的資料不會隨快取清除；回傳版本與更新前的預期版本檢查仍必要。
- Python 與 Node.js 都能承擔服務；常駐服務按需啟動已確認；語言是否改成 Node.js／TypeScript 仍需另行定案，不因提出選項即開始移植。

## 下一步

1. 定義已確認按需啟動服務的就緒、框架與快取細節；維持只選一套後端。
2. 審查 MVP 方案的沉澱準則、欄位與操作契約，確認「已有驗證」的證據門檻。
3. 選定一段合成長對話與預期成果作為驗收依據。
4. 設計確認後才開始實作；目前未建立新資料庫、服務或新 skill。

## 最新修訂：SQLite 快照版控

擁有者已確認資料庫本身要進 Git。正式工作庫位於 ~/.hands/data/hands.sqlite，成功保存後產生一致快照至資料專案 snapshots/hands.sqlite，連同 manifest 自動 commit、push；推送失敗記錄待補推，不撤銷本機保存。此修訂取代本文較早關於 SQLite 不進 Git、僅文字匯出或同步一律延後的描述。完整目錄及界線見 [雙專案結構](../雙專案結構.md)。
