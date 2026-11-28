# 02｜架構與技術選擇

```text
Claude Desktop / Codex / Antigravity
          → MCP（本機 stdio：讀正式條目、送候選）
人 → CLI（差異、核准、版本同步、還原）
          → TypeScript / Node.js 共用核心
          → 私有待審區／核准後 Markdown + 私人 Git
```

| 選項 | 判斷 |
|---|---|
| TypeScript + Node.js | 一套核心處理 Markdown、驗證、Git、CLI 與 MCP，減少重複開發。v1 建議。 |
| Python + FastAPI | 適合服務優先或有大量 Python 資料處理；首版是本機還原與多宿主接入，先不多維護 HTTP 服務。Python 仍可做本機 MCP，並非能力不足。 |
| 只有 CLI | 能還原環境，Agent 還沒裝也能先用；但每個對話都要由宿主或人執行 CLI。 |
| 只有 MCP | Agent 有統一的資料入口，但不能替新電腦建立環境，也不能保證宿主自動使用或安裝 hooks。 |
| Plugin / Skill | Plugin 用於宿主專屬打包；Skill 教 Agent 何時查、何時提名。兩者不當共用資料或還原核心。 |
| Tauri | 後續包裝人用介面，透過受控本機介面或 CLI 呼叫核心；不是首版後端。 |

**選 CLI + MCP 的理由**：CLI 面向人和機器環境，MCP 面向 Agent。兩者共用核心，不假設每個宿主的 MCP、CLI、hooks 能力相同。Git 後端由共用核心操作標準 Git CLI，支援純本機、託管或自架 Remote；不依賴特定平台 API。首版不架公共 HTTP；確有跨裝置即時讀取需求才加具身分驗證、分權、稽核及撤銷機制的 HTTP 端點。

## 實作彈性
以上技術選擇為建議基準；開發者可以提出更簡單且符合全部驗收的替代方案，保留取捨理由。五個能力責任：記憶核心、沉澱、宿主適配、Git 同步、環境管理；不強制拆成五個服務。
