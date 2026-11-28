# ClaudeX
獨立的跨 Agent 記憶與工作環境還原工具。換電腦或換 Agent，已確認的工作規則、專案決策、踩雷教訓和核准工具仍能用，不必重講或重新找套件。

**首發目標：Claude（先以 Claude Desktop 驗證）、Codex、Antigravity。** Claude Code 的 hooks 是獨立相容性項，不用 Desktop 的測試代替。所有內容為規劃，未開始開發，未承諾任何宿主功能已實測。

首版：TypeScript / Node.js 共用核心、CLI、MCP 本機 stdio；Markdown 為可攜內容，標準 Git 記版本（純本機、GitHub 私有庫或自架 Git；不綁 GitHub）。先跑通「提案 → 依證據審查 → 版控 → 乾淨 Windows 還原 → 新 Agent 查到並使用」。桌面介面和遠端服務等核心通過再做。

## 文件索引
- [01｜產品需求](01-requirements.md)
- [02｜架構與技術選擇](02-architecture.md)
- [03｜記憶、Markdown 與 Git](03-memory-and-git.md)
- [04｜Agent 接入與 hooks](04-integrations.md)
- [05｜Skills 與換機還原](05-skills-and-restore.md)
- [06｜v1 驗收與未決項](06-v1-acceptance.md)

規劃日期：2026-11-25（台北）。

## 2026-11-28 更新
產品程式與規格從第一天獨立於私人記憶庫，公開產品庫只放程式、通用規格與合成範例。安裝採新建、連接既有、匯入歷史三入口；完成健康檢查才能稱可用。需求與驗收明確，內部實作建議不具強制性，尚未開始開發。以下 01–06 包含詳細需求、架構建议、使用流程與驗收。
