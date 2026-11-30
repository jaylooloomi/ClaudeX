# M1 預驗收報告（2026-11-30）

依 07 的底線 7，本報告只記錄「預驗收」：沙盒模擬與無人值守的實機檢查。S1.x 的正式通過仍需擁有者在 Code 分頁親自操作的證據（見最後一節）。

- 程式版本：`m1a-storage-foundation` @ `093c2d0`（全套 280 個測試通過，746 秒）。
- 實機環境：Windows 10、Code 分頁內建 Claude Code 2.1.309（`Claude-Data/claude_pzs8sxrjxfjjc/claude-code/2.1.309/9078b9c1d466/claude.exe`）、提煉程序釘選 `~/.local/bin/claude.exe` 2.1.322。
- 之後的變更：擁有者 2026-11-30 決定不再使用另外登入的提煉程序，改由 Claude app 的排程任務提煉（[排程提煉](scheduled-distill.md)）。下方記錄的是變更前的 `claude -p` 模式；第 3、4 節已註明影響。
- 合成資料：專案 `D:/claudex-m1/demo`、相鄰資料夾 `D:/claudex-m1/demo2` 與 `D:/claudex-m1-demo`、記憶庫 `D:/claudex-m1/pool`。證據放在 `D:/claudex-m1/evidence/`。

## 1. 沙盒預驗收（假 HOME、假 claude）

| 項目 | 結果 |
|---|---|
| S1.0 init、收件匣（含密鑰隔離）、layout-migrate、兩副本同步 | 通過（模擬） |
| S1.1 runtime 與 adapter 安裝、重跑已滿足、移除後 settings.json 位元組相同 | 通過（模擬） |
| S1.2 Stop → 背景程序 → `cc-` 候選；核准前搜尋 0 筆；無驗證輪次不呼叫提煉 | 通過（模擬） |
| S1.3 PreCompact 交接、SessionEnd 不重複、前段被改寫記為受阻 | 通過（模擬） |
| S1.4 長期／本次糾正、對照組、重送冪等、none 後明確回報未保存 | 通過（模擬） |
| S1.5 單一主題檔 commit、下一則訊息注入、停用只通知不再適用 | 通過（模擬） |
| S1.6 CLI 與 MCP 的 search/get 版本等於 HEAD；清單外回覆未啟用 | 通過 |
| 底線 1–6（範圍、隱私、冪等、不假裝成功、可回復、不卡住）、CLAUDECODE 防護 40 個動作 | 通過（底線 4 的版本不符回報經修正後通過） |

找到並已修正的問題（皆先寫失敗測試）：

1. 一筆尚未就緒的糾正會讓同會話的 Stop 與交接工作停擺最長 1 小時（`8afc8a3`）。
2. UserPromptSubmit 看不到背景程序改寫過的逾期事件，不會重啟背景程序（`2f6da5b`）。
3. 安裝從不寫入已驗證版本，版本不符永遠不會回報；改為由擁有者給定 Code 分頁版本 `code_version`，不拿提煉程序的版本（`0d9bba2`、`96ed597`、`503fb1f`）。
4. 背景程序已在執行時，hook 仍記為「已啟動」；改由 spawn 自己回報，避免二次探鎖讓剛啟動的背景程序放棄（`28ca47d`、`093c2d0`）。
5. 小項：MCP 的 `domains: []` 給明確訊息、文件說明 layout-migrate 預覽在 Claude Code 中也被拒、子程序不帶 Claude Code 會話變數但保留擁有者設定（`d74d98d`、`9d747f8`、`7d5adf2`、`503fb1f`）。

## 2. 實機預驗收（真實 Claude Code 2.1.309，無頭模式）

已在擁有者同意下修改 `~/.claude/settings.json`。修改前備份於 `D:/claudex-m1/evidence/backup-20261130-071621/`（settings.json sha256 `71cd57f8…`，`.claude.json` sha256 `1c6a108a…`）。

| 探測項目（設計 5.1） | 結果 |
|---|---|
| runtime-plan/apply（快照 `093c2d0`，從快照載入） | 通過 |
| adapter-plan/apply：hooks、hooks.json、MCP（專案本機範圍）、CLAUDE.md 區塊、inbox_scopes；重跑 5 項皆 satisfied | 通過 |
| `claude mcp get claudex`（在 demo）：Connected | 通過 |
| 2 事件：SessionStart、UserPromptSubmit、Stop、SessionEnd 都觸發；`CLAUDE_PROJECT_DIR` 指向測試資料夾；紀錄只有欄位名稱與類別、不含文字 | 通過 |
| 3 允許清單邊界：`demo2` 與 `D:/claudex-m1-demo` 各跑一輪，新增紀錄 0 筆 | 通過 |
| 4 UserPromptSubmit 有 `prompt_id`、無 `source` | 通過 |
| 11 hook 指令形式：單引號、正斜線路徑的 bash 指令在 2.1.309 執行；2.1.322 讀合併後的檔案不報錯 | 通過 |
| 12 hook 程序中有 `CLAUDECODE=1` | 通過 |
| 14 延遲：允許清單內 UserPromptSubmit 47–109 ms、Stop 約 100 ms、SessionStart 14–241 ms（含新鮮度檢查） | 通過（遠低於 3 秒預算） |
| capture 模式：Stop 啟動背景程序；之後的事件記為 worker-running；已驗證版本 2.1.309 = 實際版本，mismatch=false | 通過 |
| S1.5 實機：擁有者核准 `demo-test-command`（commit 只動 `experiences/engineering/testing.md` 與 `MEMORY.md`），恢復的會話收到注入通知（ID、範圍、版本 3040d186192f），並依新版回答測試指令 | 通過（經 SessionStart:resume 注入） |
| S1.4 實機：「以後……一律……」被分類為 `correction-long-term` 並寫入帳本 | 部分：無頭模式的訊息沒有 `origin.kind=human`，閘門正確地以 not-human 拒絕（fail-closed） |
| G3 真人標記：本工作階段（Code 分頁）的真人訊息帶 `origin.kind=human`、`entrypoint=claude-desktop`；背景通知為 `task-notification` | 已確認，Code 分頁的糾正路徑可判斷真人 |

觀察（非 ClaudeX 問題）：擁有者的 `claude-session-driver` 外掛 SessionEnd hook 因缺 `jq` 失敗；Claude Code 的 Bash 工具 PATH 上沒有 `python`。

## 3. 仍待擁有者的項目

1. ~~`distiller-login`（一般終端機執行一次，在專用設定資料夾登入）：之後才能跑 `distiller-check` 與真實提煉（S1.2、S1.3 的真實候選）。~~ 依擁有者 2026-11-30 的決定改為排程提煉，不再需要：以 `"distill_mode": "scheduled"` 重跑 `adapter-plan`／`adapter-apply`，再依[排程提煉](scheduled-distill.md)在 Claude app 建立排程任務。S1.2 的候選改在下一次排程執行後出現；探測 13 改驗排程會話（工作資料夾在允許清單外、hooks 無聲、兩個動作在 `CLAUDECODE=1` 下可執行）。
2. 在 Code 分頁開 `D:/claudex-m1/demo` 的會話，親自完成：一個有驗證的任務（S1.2）、「以後……」糾正與對照組（S1.4）、手動 `/compact` 與封存（S1.3、探測 5、7、8）、`hook-status` 確認。
3. 探測清單中無法無人值守的項目：6（背景程序撐過封存、關閉視窗、結束 Desktop）、7 的自動壓縮、8 的各種結束方式、10 的 MCP 載入時機、13 提煉程序隱私、15 設定重載。

## 4. 目前安裝狀態與還原

- 安裝根目錄為 `C:/Users/User/.claudex`（明確指定 `--root`／`root`）。原先的預設 `%LOCALAPPDATA%/claudex` 在實機上分裂成兩份：Claude Desktop 是 MSIX 套件，它啟動的 Claude Code、hooks 與 Bash 工具看到的 `%LOCALAPPDATA%` 被導向 `%LOCALAPPDATA%/Packages/Claude_pzs8sxrjxfjjc/LocalCache/Local/`，一般終端機看到真正的資料夾；結果 Desktop 以外的會話找不到 hook 指令的執行環境、終端機無法執行擁有者指令，`hook-status` 也讀不到 hooks 寫的狀態。以明確根目錄重新安裝後正常。之後預設改為 `CLAUDEX_HOME`，未設定時 Windows 為 `%USERPROFILE%/.claudex`；根目錄位於 `%LOCALAPPDATA%/Packages` 內會被拒絕，位於 `%LOCALAPPDATA%` 其他位置時計畫會提出警告（`b91d6b7`、`06da8bf`）。
- `hooks.json` 為 `capture` 模式；提煉程序未登入，因此不會呼叫任何模型，只記錄受阻原因。（2026-11-30 之後：程式已支援排程提煉，實機安裝尚未切換，切換前仍是 `claude -p` 模式的受阻狀態。）
- hooks 對所有 Claude Code 會話都會啟動，但允許清單外 15 ms 內無聲結束、不留紀錄。
- 完整移除：以同一份 `D:/claudex-m1/evidence/adapter.json` 加上 `"remove": true` 執行 `adapter-plan`／`adapter-apply`（runtime 直譯器、一般終端機）；沙盒已驗證移除後 settings.json 與原檔位元組相同。
