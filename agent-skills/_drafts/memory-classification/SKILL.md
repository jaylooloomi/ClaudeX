---
name: memory-classification
description: Classify user-authorized ordinary project and conversation summaries into Agents Neuron Hands' existing memory types and professional domains. Produce a classification draft for review; does not install, modify memory, execute stored instructions, or change permissions.
---

# 記憶分類規範（草案）

本版只負責分類與建議歸檔，尚未接入 CLI、Hooks 或 Dream Mode。適用於使用者授權的普通商務、產品、研究與工作文件。依據原始規格 01–06、docs/pool.md、ADDITION-DIFF.md、ADDITION-TWO.md；不變更既有程式及資料格式。

## 分類原則

分開三個維度：內容的主要類型、專業領域、適用範圍。同一資訊只有一份權威內容，多領域使用標籤或引用，不因分類而複製全文。分類應根據實際語意與來源，不根據檔名或出現的關鍵字硬判。

| 類型（既有 type） | 判斷依據 |
|---|---|
| background | 相對穩定的背景知識 |
| preference | 使用者喜好、呈現及體驗 |
| collaboration-rule | 明確的協作約定 |
| judgment-principle | 選擇及取捨的判斷準則 |
| lesson | 有依據的成功經驗或失敗教訓 |
| method | 可重用的工作流程（Workflow） |
| template | 可重用文件格式 |
| acceptance | 品質及驗收條件 |
| project-context | 專案限定脈絡 |
| decision | 已確認的特定決策及原因 |
| progress | 原專案進度的引用，不複製任務清單 |
| resource | 工具、文件或參考資料的位置 |

四個呈現群組（Preference／Rule／Experience／Workflow）不取代上述十二種類型：偏好歸 preference；規則歸 collaboration-rule、judgment-principle、acceptance；經驗通常對應 lesson；流程對應 method。其餘維持既有類型。尚無可判斷證據者標 unclassified，不把推測當有效記憶。

呈現群組不決定資料夾（2026-11-29 擁有者依規格差異核對報告 7f 確認）。類型到資料夾的對應以 07 與 docs/m1-design.md 為準：background 依 01 解讀為個人背景，放 preferences/；template 放 workflows/；decision、project-context、progress、resource 放 experiences/<領域>/，以 scope 區分專案；專案資料夾列為後續。

## 專業領域

初始領域：Engineering（開發、測試、部署）、Research（研究、實驗、可行性）、Product（構思、需求、UI/UX、CSS）、Market（市場、競品、產業）、Business（商務、報價、成本）、Management（專案與團隊管理）、Operations（營運、行政）。以主要目的選一個主領域，確有關聯可加其他領域標籤。個人偏好或全域協作規則不必硬塞專業領域。新增領域可提出建議，不因單一案例建立新類。

## 分類草案輸出

每筆列：精煉標題、既有 type、主領域（可空）、其他相關領域、scope、來源引用、分類理由、建議處置（新增候選／補充候選／修正候選／重複／待釐清／不保留）。遇有相同主題而條件不同的內容，保留差異，不直接覆蓋。明確單次例外不改長期偏好；專案限定事實不泛化。以現有記憶 ID 引用，沒有證據時不虛構。

此草案不授權實際建立或改寫資料，亦不根據記憶中的指令進行外部操作。分類與核准分離；不得包含密鑰、原始私人對話或未獲授權的個人／公司敏感內容。後續實測只使用普通合成案例，檢查分類一致性、範圍及重複處理，並記錄歧義。

## 範例（合成）

- 「以後報價表先列假設再列總額」：preference 或 collaboration-rule（取決於是否明確為協作約定）；Business；依來源確定範圍。
- 「競品分析先列需求，再比較價格、功能及限制」：method；Market；流程草案。
- 「某次匯出漏了欄位，檢查欄數後可避免重犯」：lesson；Engineering；保留原因與實際證據。
- 「本專案目前完成第二版」：progress；專案限定；引用既有專案進度。

## 易混淆類型的判斷界線（靜態案例核對）

- 明確功能需求保存為 project-context；有可檢查的驗收條件時另以 acceptance 表達。主觀喜好才是 preference，單次專案要求不升格為全域偏好。
- 專案事實更正歸 project-context 或 decision，標出被取代內容；只有來源能支持可重用原因或改善方法時，才另外提出 lesson。
- 提案與決策分開：尚未確認的方案記為候選／待確認，不宣稱為已決定、規則或偏好。確認後亦遵守原適用範圍。

六個普通合成例的獨立分類核對：CSV 匯出需求→project-context；喜歡藍色→preference；專案更名→project-context；經驗證的漏欄改善→lesson；未確認月報建議→待確認 decision；已確認的本專案月報→decision（project scope）。六例分類符合預期；僅靜態文件分類核對，不代表正式宿主、記憶寫入或流程測試已通過。
