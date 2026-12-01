# 缺口處理狀態（2026-11-30）

對照 [缺口清單（2026-11-29）](gaps-2026-11-29.md)，逐項列出目前狀態。原清單保留不改。狀態分四種：

- 已修正：本輪 gap/core、gap/search-mcp、gap/restore、gap/acceptance 分支修正並併入，附 commit。
- 先前已修正：11-29 之後的 M1 工作已處理，附 commit 與測試。
- 需要擁有者：需要實機宿主、VM、私有遠端、擁有者登入或真人實測，Agent 不代做。
- 未處理：本輪未處理，附原因。

## M1｜Claude Code 日常迴圈

| 編號 | 狀態 | 說明 |
|---|---|---|
| 新（Claude Code adapter） | 先前已修正 | 5dbb987 新增 claude-code adapter，MCP 設定與 hooks 一起預覽、備份、套用；0afd671 依設計 3.3 安裝 hook 群組 |
| 新、HOST-05（hooks） | 先前已修正 | 00ba907、7befd37 等實作 Claude Code hooks、spool 與提煉送件；Codex 原生 hooks 仍只在隔離後端以測試 hook 通過 |
| 新（hook 失敗處理） | 先前已修正 | 00ba907 以 watchdog 包住 hook；73c6299、7d0f95b 記錄失敗並由 `hook-status` 查詢 |
| CORE-6 | 先前已修正 | dde4c65 寫入鎖有上限的等待；test_pool、test_repository |
| CORE-5 | 先前已修正 | 9d68baf 同內容一律視為重複，無變更的核准不建 commit |
| CORE-1 | 先前已修正 | 0471f59 跳脫 U+2028／U+2029／U+0085，解析只認 `\n` |
| CORE-4 | 先前已修正 | 8abdb33 拒絕 Windows 保留名 |
| CJK-1 | 先前已修正 | 6f20885 長查詢保留前 256 個詞並回報 `truncated_terms` |
| CASE-05 | 需要擁有者 | 同一會話下一個動作照新版，須在擁有者的 Claude Code 實機驗收 |
| —（安裝 hooks 同意） | 需要擁有者 | 在 Claude Code 安裝 hooks 需擁有者同意，先在測試專案驗收 |

## M2｜跨 Agent

| 編號 | 狀態 | 說明 |
|---|---|---|
| HOST-06 | 需要擁有者 | 須授權暫改 Claude Desktop 的 MCP 設定 |
| HOST-08 | 需要擁有者 | Antigravity 須擁有者完成首次登入 |
| CASE-03 | 需要擁有者 | 宿主輪替驗收依賴 HOST-06／HOST-08 |
| CASE-02、ACC-6 | 已修正（跨宿主實跑需要擁有者） | 830362a、e889ca1、c41e834、f1b013f、20282bd、fc77bf5、02361e9：`acceptance/prototype.py` 改為核對宿主實際交付物，複製檔案判定失敗；跨宿主實跑仍待擁有者 |
| SRCH-1 | 先前已修正 | d0284b5 OverflowError 轉為 ValueError，MCP 伺服器不退出 |
| MCP-3 | 已修正 | 182eb01 唯讀模式改用不要求 `propose` 的說明 |
| MCP-2 | 已修正 | 3c81d29 協商 2025-03-26 時支援批次，其他版本明確拒絕 |
| BENCH-1 | 已修正（2026-12-01 Windows 通過） | e3c533e、6b56349、7641647 補寬鬆查詢量測並優化排序；12-01 重開機後在安靜的 Windows 於 `b6aaf76` 重跑（不含 tokenizer），三種規模都 `passed: true`，10,000 條暖查詢 p95：完全相符 114.52 ms、寬鬆 223.15 ms，寬鬆查詢傳回的 ID 與預期五筆相同（`D:/claudex-m1/evidence/bench-windows-loose-1201.json`）；`benchmarks/results.json` 重產需下載 tiktoken，仍待擁有者同意 |
| RO-1 | 先前已修正 | 752a159 每個程序保留一份索引，只刷新變動的主題 |
| IDX-1 | 先前已修正 | 752a159 損壞索引自動重建，被鎖住的檔案只回報不刪除 |

## M3｜換機與同步

| 編號 | 狀態 | 說明 |
|---|---|---|
| RESTORE-10（矩陣） | 需要擁有者 | 須擁有者提供乾淨 Windows VM |
| GIT-06、GIT-07 | 需要擁有者 | 須授權私有 GitHub／Forgejo 合成測試庫 |
| CASE-01 | 需要擁有者 | 依賴上列三項 |
| RESTORE-1 | 先前已修正 | a4b0d8b adapter 使用 CLI 的範圍規則 |
| RESTORE-3 | 已修正 | e7ee809、2155311 依收據列出並移除孤兒檔案，只看同一記憶庫的收據 |
| RESTORE-5 | 已修正 | 162fab7 接受 autocrlf 前雜湊的 CRLF Skill |
| RESTORE-8 | 已修正 | 4c50b01 架構別名表並寫進 `docs/restore.md` |
| RESTORE-4 | 已修正 | 049b9df CRLF 的 AGENTS.md／CLAUDE.md 不再誤判為本機修改 |
| RESTORE-6 | 已修正 | 6a7fff2、dd04432 收據鍵正規化，舊收據在下次套用時搬到新鍵 |
| CORE-11 | 已修正 | 1149de9 同一本機路徑的不同寫法都可作為 push 遠端 |
| RESTORE-7 | 已修正 | 4c50b01、37db3f2 在 Python 3.11 以 lstat 偵測 junction（還原與核准都涵蓋） |
| RESTORE-10（審查） | 已修正 | cbbdff2 Windows 還原驗收在沙箱環境跑四個宿主的 `adapter-plan`／`adapter-apply`；Codex 原生讀回（`--codex`）需擁有者的 Codex 執行檔 |

## M4｜擁有者真人實測

| 編號 | 狀態 | 說明 |
|---|---|---|
| CASE-12、CASE-07 | 需要擁有者 | 5e4f3e3、8ac3e83 已備妥 [M4 擁有者實測套件](m4-owner-kit.md)；實測、計時與評分由擁有者執行 |
| ACC-3 | 已修正 | 5e4f3e3、e889ca1 新實驗使用真實檢索與多條候選；舊注意力實驗標為不可作 M4 證據 |
| ACC-1 | 先前已修正 | 90f8610 子程序以 UTF-8 解碼；612a039 補回歸測試 |

## 底線

| 編號 | 狀態 | 說明 |
|---|---|---|
| SEC-1 | 先前已修正 | a4b0d8b 啟動指令加 `-I`，探測在中性目錄執行 |
| RESTORE-2 | 先前已修正 | 5dbb987 `_which` 略過目前目錄與相對 PATH |
| CORE-9 | 先前已修正 | a9f530b 無權限與不存在的 ID 回覆相同 |
| CORE-12 | 先前已修正 | 7ea377c 寫入通道分開，保留 `undo-` 前綴 |
| CORE-10 | 先前已修正 | 91463f4 自動提升失敗時回報「已存、待審」 |
| CORE-2 | 先前已修正 | fe6526a 只核准檔案與主題、類型一致的條目 |
| CORE-3 | 先前已修正 | eb54b01 rebase 一律帶入目前回饋 |
| CORE-8 | 已修正 | 754daba、444ecfc、8bfe5e2 回饋超過 64 KiB 時輪替最舊紀錄（保留 inapplicable 紀錄），預覽與摘要涵蓋輪替後的條目；舊紀錄仍在 Git 歷史 |
| ACC-2 | 已修正（部分需要擁有者） | d6cdbeb、9ee5100 新增 `acceptance/git_transports.py` 與 11-30 原始紀錄；11-29 原始輸出無法復原；HOST-07 的 Codex 會話紀錄須在擁有者的 Codex 登入下重跑；SSH 依指紋檢查的新紀錄尚未存檔 |
| ACC-7 | 已修正 | 4759f3f、88accbe 改寫為「隔離後端以測試 hook 通過」 |
| ACC-4 | 已修正 | 11420ba 修正事前登記的說法 |

## 文件、測試與決策

| 編號 | 狀態 | 說明 |
|---|---|---|
| SPEC-1 | 已修正（2026-12-01） | e9761e6 `docs/traceability.md` 統計改由 csv 實際計數（119 列，首版 107：通過 80、部分已測 16、受阻 11），測試數以腳本逐檔計算；新增 `tests/test_traceability.py` 核對統計與列 ID 清單 |
| SPEC-2 | 已修正（2026-12-01） | 12186f4 `docs/acceptance.md` 新增 12-01 狀態與「仍待擁有者」表，重跑指令改用 `python`，更新測試數、Claude Code 宿主列、排程提煉與 S2.6 Windows 量測，11-28 數據保留為原始紀錄；f8ebfd1 M1 預驗收報告補上 S2.6、實機切換排程提煉與排程任務執行紀錄 |
| SPEC-3 | 已修正（2026-12-01） | f53d6b3 基準之後新增的規格行逐行歸到矩陣列，traceability.md 新增對照表；b538314 更正 README 行號位移說明 |
| SPEC-5 | 已修正（2026-12-01） | 8422ea3 README「最近一次續驗」指向 12-01 的 M1 預驗收、首次使用者實測與本表，11-28、11-29 續驗改列為較早的紀錄 |
| SPEC-7 | 未處理 | 03、06 仍有 Cloudex 拼法與簡體字；屬基準規格，改動前宜由擁有者確認 |
| 新（矩陣依 07 重分類） | 已修正（2026-12-01） | e0f9b54 依 07 重分類（FUT-07、FUT-08、HOST-05 改為後續）；e66f925 新增 STORE-01～06 與 CC-01～10 首版列，需要擁有者 Code 分頁操作的列標為受阻 |
| TEST-1 | 先前已修正 | 3dac56c 子程序測試指定 cwd 與環境 |
| CORE-7 | 已決定 | 擁有者 2026-11-29 決定首版維持人工核准，無須處理 |
| —（git 身分） | 需要擁有者 | 新 commit 已使用 ArthurWang；已推上 GitHub 的舊身分 commit 是否改寫由擁有者決定 |
