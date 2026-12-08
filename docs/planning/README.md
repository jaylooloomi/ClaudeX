# 最新規劃入口

本資料夾集中本次重構討論的規劃與圖片。只記錄設計，不代表已實作。分支：codex/core-architecture。

產品定位：[核心價值](核心價值.md)。

沉澱內容：[經驗、習慣與流程](沉澱對象.md)。

## 閱讀順序

1. [已確認決策](confirmed-decisions.md)：固定下來的設計基準。
2. [待確認提案](pending-decisions.md)：接下來逐項討論的選擇。
3. [整體規劃摘要](current-plan.md)：已確認方向與推薦細節的背景整理。
4. [憲法與討論清單](memory-constitution.md)：核心價值、已確認原則與逐題討論紀錄。
5. [沉澱 MVP 方案](distillation-mvp-plan.md)：流程、資料表、更新規則與驗收案例。

討論紀錄保留過程，後段修訂可能取代前段。以 confirmed-decisions.md 判定已確認內容；其餘文件保留方案與背景，避免將推薦細節當成定案。依摘要辨別當前狀態，不把早期五表方案當成目前要求。

## 系統架構

- [通用系統架構（待確認）](通用系統架構.md)：元件責任與互動關係。
- [萃取到保存流程範例](萃取到保存流程範例.md)：已確認圖示正確的三階段範例。

## 圖片

- [通用系統架構 v2](images/general-system-architecture-v2.png)：元件關係與快取命中／未命中查詢路徑。

- [被動沉澱流程](images/passive-distillation-mvp.png)：目前主流程；圖中的 skill 是操作指引，不是另一個獨立系統。
- [情境、工具 skills 與沉澱成果](images/scenarios-skills-memory.png)：整體職責規劃，不表示首版全部交付。
- [Mem0 與我們的結構對照](images/mem0-vs-our-schema.png)：Mem0 欄位為查閱當時 main；右側為候選欄位，並非最終 schema。
- [早期五表設計](images/memory-five-tables.png)：歷史候選，已被兩表起步方向收斂，僅供回查。

## 更新原則

新規劃集中放在此資料夾，優先更新現有文件，避免各處出現多份相互衝突的正文。實作前仍須完成設計確認；不因整理文件自動開始開發。
