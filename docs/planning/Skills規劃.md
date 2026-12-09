# Skills 規劃

狀態：擁有者確認採以下分工作為規劃基準。職責與目錄方向已確認，輸入輸出細節、安裝與宿主接入方式仍待細化；尚未建立實際 skill。

## 完整工具的 Skills 地圖（後續補充）

擁有者確認將整體 6 個主 Agent 入口與 3 個 subagent 能力列入規劃。這是完整職責地圖，不表示九項都在第一版實作，也不表示新增人工逐筆審查。

| 角色 | Skill | 職責 | 交付定位 |
|---|---|---|---|
| 主 Agent | 安裝維護 install | 安裝、更新、檢查設定與服務狀態，使用共用管理 CLI | 安裝能力需規劃；具體 skill 包裝與交付順序待定 |
| 主 Agent | 沉澱 distill | 舊 session 直接觸發，協調萃取、分類、比對與保存 | 第一版優先細化 |
| 主 Agent | 載入 load | 依任務名稱／描述查找，摘要後按需讀全文 | 第一版優先細化 |
| 主 Agent | 調整 adjust | 使用者要求查來源、修正、停用與單筆還原 | 後續，依已確認 S06 |
| 主 Agent | 批次沉澱 batch-distill | 多個 session 的選取、處理、進度與中斷接續；排程觸發由外部排程入口負責 | 後續，依已確認 S08 |
| 主 Agent | 內容整理 organize | 整理已保存成果的重複、整併、衝突與過時；可手動或夜間觸發 | 後續，依已確認 S09 |
| Subagent | 萃取 extract | 從指定內容提取經驗、習慣與流程，保留原因、結果與來源 | 第一版優先細化 |
| Subagent | 分類 classify | 類型、領域、適用範圍判斷 | 第一版優先細化 |
| Subagent | 比對 compare | 語意去重、補充修訂與衝突建議 | 第一版優先細化 |

夜間整理是排程入口，不另設夜間專用 skill。批次沉澱不是另一套萃取管線，內容整理也不是重新讀對話。所有主 Agent skills 可以獨立觸發，按需使用共用 subagent 語意能力與 Python 資料操作。

「內容整理」不等於只能人工處理；依既定全自動方向執行，人按需介入。更新、精確去重、保存屬共用 API／核心操作，不為每次呼叫額外建立 skill。

完整原始碼目錄可在 mainagent/ 下逐步增加 install/、adjust/、batch-distill/、organize/；其餘沿用下方第一版目錄方向。這是規劃，不建立實際資料夾，也不假設宿主自動載入自訂巢狀目錄。

## 一、分工原則

主 Agent skills 面向完整使用情境，subagent skills 面向可獨立完成的語意工作。共用處理規範及 Python 核心，不在兩邊各實作一套資料操作。

主 Agent 讀取 skill 並使用宿主工具委派 subagent；Python 不啟動 subagent。AI 負責語意，API／Python 核心負責固定規則與保存。skill 以繁體中文撰寫。

## 二、第一版優先細化的技能清單

| 角色 | Skill | 責任 | 邊界 |
|---|---|---|---|
| 主 Agent | distill／沉澱 | 在舊 session 接受要求，安排萃取、分類、比對；核對後呼叫 API 保存並回報 | 不預設由 server 載入對話；上下文缺漏須說明，不直接改庫 |
| 主 Agent | load／載入 | 依任務名稱或描述查找，先摘要、再選擇展開正文 | 可自由組合 overview、find、get，不強制分類導覽；工作中自動調用先不做 |
| Subagent | extract／萃取 | 從指定對話提取經驗、習慣與流程／SOP，保留背景、原因、結果及來源 | 不把推論當實測，不負責資料庫寫入 |
| Subagent | classify／分類 | 判斷類型、領域及適用範圍 | 不因分類擴張適用性或授權，不強行將專案做法泛化 |
| Subagent | compare／比對 | 比較候選與既有成果，提出新增、補充、更新、略過或未解衝突的建議 | 語意去重與修訂建議屬此處；不自動刪除，不直接保存 |

本清單是兩個主 Agent skills、三個 subagent skills 的基準，不表示每次必須啟動三個 subagent。主 Agent 依工作量與上下文決定委派與組合；必要資料操作仍須遵循 API 契約。

每個 subagent skill 都有獨立的目標、輸入與輸出，不要求使用者或 Agent 先執行另一個 skill 才能呼叫。它們可以接受主 Agent 提供的適當資料，不把上一個 skill 的內部狀態當作隱藏前提。

## 三、目錄方向

```text
skills/
├─ mainagent/
│  ├─ distill/
│  │  └─ SKILL.md
│  └─ load/
│     └─ SKILL.md
└─ subagent/
   ├─ extract/
   │  └─ SKILL.md
   ├─ classify/
   │  └─ SKILL.md
   └─ compare/
      └─ SKILL.md
```

這是 hands 工具專案內的原始碼組織。名稱為規劃識別字；宿主實際安裝名稱、是否需前綴、如何讓 subagent 讀取對應指引仍須驗證。不能只因放入 subagent 資料夾就假設宿主會自動載入。既定 ~/.claude/skills/ 安裝目標不變，具體映射後定。

## 四、原五項能力的對應

- 萃取：subagent extract。
- 分類：subagent classify。
- 讀取：主 Agent load 組合資料 API；distill 在比對時也可查資料。
- 去重：compare 做語意判斷；Python 核心處理精確內容去重與請求重送識別。
- 更新：compare 提出修訂內容及建議，主 Agent 核對後呼叫 update；目前不另建只負責呼叫 API 的更新 skill。

## 五、與第一版 HTTP API 的關係

參見 [HTTP API 規劃](HTTP-API規劃.md)。health、overview、find、get、create、update 是目前推薦功能清單，具體契約仍待逐項確認。

- load 依需求使用 overview／find／get，並非每次都走固定順序。
- distill 查既有成果供語意比對，核對候選後提交 create／update。
- 固定程式規則包含範圍、結構、來源、精確去重、重送、預期版本、交易及快取失效。
- 不以 skill 替代資料一致性檢查，也不把語意判斷硬塞進通用 API。

## 六、範圍限制與後續

這些都是工具本身的 skills，不是自動從成果產生的新工作 skill。初期不生成沉澱出的 skill，不將 Mem0 的增刪改歷史設計照抄為自動刪除政策。

批次沉澱、夜間整理與已有內容整理仍保留其使用情境，後續由排程／主 Agent 組合共用能力；不因本清單只有五個 skill 就視為已取消，也不因此現在新增另一套管線。完整職責地圖已補在文件前段；安裝維護與調整的契約及交付階段另定。

## 七、接續細化

逐個定義目的、觸發、輸入與上下文範圍、輸出格式、必要約束及完成標準。先明確小操作，再回查整體情境；參數及提示細節依實際使用漸進調整。記錄本規劃不自動授權開始實作。
