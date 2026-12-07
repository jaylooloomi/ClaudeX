# 安裝指南（Windows、Claude Code）

這份指南從一台新電腦開始，裝到 ClaudeX 會擷取你在 Claude app Code 分頁的工作、由排程任務提煉成經驗並直接生效為止（只有命中[審查關卡](pool.md#review-gates)的才等你決定）。裝完後照 [README 的試用教學](../README.md#trial)試用。

可以把這份指南交給 Claude Code，對它說「幫我照 https://github.com/jaylooloomi/ClaudeX 的 docs/install.md 安裝 ClaudeX」。分工如下：

- **Claude 可以代做**：clone、查版本、產生計畫（`runtime-plan`、`adapter-plan`）、寫計畫用的 JSON、檢查狀態（`hosts`、`health`、`hook-status`），以及幫你建立排程任務。
- **只有你能同意的步驟**：安裝與設定的寫入指令（`runtime-apply`、`init`、`connect`、`adapter-apply`、切換擷取模式的 `hooks-mode`），以及第一次設定 GitHub 遠端的 `remote-set`。Claude 直接執行這些會被拒絕（`refused inside Claude Code`），這是刻意的防護。2026-12-08 起不用開 PowerShell：Claude 會用一句白話告訴你會改什麼，附一個四個字母的代碼；你在對話框親手打「同意 代碼」（例如「同意 K7QM」），它才執行，10 分鐘內有效、只能用一次（[在對話中同意擁有者指令](pool.md#owner-approvals)）。只有 Claude 找不到這個對話的紀錄檔時，才會請你自己在一般 PowerShell 貼一行。
- **裝好之後不再需要 PowerShell**（[擁有者決定 E](owner-decisions-2026-12-06.md)）：匯入、推送、停用、撤銷、還原都由 Claude 替你執行；待審的候選你在對話裡打字決定（例如「第 1 筆核准」），Claude 再套用。

每個寫入步驟都分兩段：先「計畫」列出會寫到哪裡，你核對後再「套用」，套用時帶上計畫回傳的 `plan_id`。

## 0. 準備

| 需要 | 檢查 | 沒有時 |
| --- | --- | --- |
| Claude app（含 Code 分頁），已登入 | 開得了 Code 分頁 | 從 claude.ai 下載安裝 |
| Python 3.11 以上 | `python --version` | `winget install Python.Python.3.12`，或從 python.org 安裝並勾選 Add to PATH。只出現 Microsoft Store 頁面表示還沒裝 |
| Git for Windows（含 Git Bash） | `git --version` | `winget install Git.Git`。hooks 的指令會以 Git Bash 檢查語法，所以一定要有 |

裝完 Python 或 Git 後，關掉再重開 PowerShell，PATH 才會更新。

## 1. 取得程式

```powershell
git clone https://github.com/jaylooloomi/ClaudeX D:\ClaudeX
cd D:\ClaudeX
python -m claudex --version
```

應顯示 `claudex 0.1.0`。範例都用 D 槽；電腦只有 C 槽時，把本指南裡的 `D:` 一律換成 `C:`。資料夾可以換，但不要放在記憶庫裡面，也不要放在 `%LOCALAPPDATA%` 底下。

## 2. 建立執行環境

hooks 與 MCP 由一份固定版本的程式快照執行，不直接用你 clone 的資料夾，之後 `git pull` 不會影響已安裝的版本。在 `D:\ClaudeX` 執行：

```powershell
$sha = git rev-parse HEAD
python -m claudex runtime-plan --commit $sha
```

核對輸出：`items` 的三個目的地都在 `%USERPROFILE%\.claudex` 底下、`ok` 為 `true`。`warnings` 不是空的時先讀內容；最常見的是根目錄在 `%LOCALAPPDATA%` 底下，請改用預設的 `%USERPROFILE%\.claudex`（不要設定 `CLAUDEX_HOME`）。接著用輸出裡的 `plan_id` 套用：

```powershell
python -m claudex runtime-apply --commit $sha --plan-id <plan_id>
```

完成後執行環境的直譯器在 `%USERPROFILE%\.claudex\runtime\Scripts\python.exe`。為了少打字，後面的步驟先設一個變數（每開一個新的 PowerShell 都要重設）：

```powershell
$py = "$env:USERPROFILE\.claudex\runtime\Scripts\python.exe"
```

這一步不需要網路、pip 或 setuptools。

## 3. 建立記憶庫

記憶庫是一個獨立的 Git 資料夾，存放你核准的經驗。選一個只有你能存取、不在任何 Git checkout 裡的位置，上層資料夾要先存在，例如 `D:\claudex-pool`：

```powershell
& $py -I -m claudex --repo D:/claudex-pool init
& $py -I -m claudex --repo D:/claudex-pool health
```

`health` 的 `status` 要是 `healthy`。已經有記憶庫（例如另一台電腦推到私有 GitHub 庫的）時改用 `connect`，見[第二台電腦](#second-computer)。

## 4. 選擇要擷取的專案

ClaudeX 只擷取允許清單裡的專案資料夾，其他專案完全不受影響。每個專案給一個範圍名稱 `project:<名稱>`，名稱用小寫英數與連字號，例如 `D:\projects\my-app` 對應 `project:my-app`。專案資料夾必須已經存在，路徑大小寫要和實際資料夾完全一致，不能經過捷徑或連結，不能在 `%USERPROFILE%\.claude` 底下，也不能和記憶庫或 `.claudex` 重疊。

## 5. 接上 Claude Code

先找 Claude app 內建的 Claude Code 路徑與版本：

```powershell
& $py -I -m claudex hosts
```

在輸出的 `hosts.claude-code.bundled` 取**最後一筆**（版本號最大、最新）的 `path` 與 `version`。先建立資料夾（`mkdir D:\claudex-install`），把下面的內容以 UTF-8 存成 `D:\claudex-install\claude-code.json`，換成你的路徑。JSON 裡的路徑一律用正斜線 `/`；`hosts` 印出的是反斜線，要自己換掉。出現 `an absolute path without parent traversal is required` 時，多半是路徑裡還有反斜線。

```json
{
  "host": "claude-code",
  "config": "C:/Users/<你的帳號>/.claude/settings.json",
  "allowlist": [{"root": "D:/projects/my-app", "scope": "project:my-app"}],
  "claude": "C:/Users/<你的帳號>/AppData/Local/Claude-Data/claude_<…>/claude-code/<版本>/<build>/claude.exe",
  "code_version": "<版本>",
  "distill_mode": "scheduled",
  "mcp_scope": "user"
}
```

- `config` 是 Claude Code 的使用者設定檔，hooks 會加在這裡；檔案不存在時會建立。
- `claude` 只用來執行 `claude mcp add-json` 登記 ClaudeX 的 MCP，`hooks.json` 不會釘住它，hooks 與 MCP 照常運作。但之後每次重跑 `adapter-plan`／`adapter-apply`（加專案、改模式、移除）都需要這個檔案還在；Claude app 更新後舊版資料夾可能被刪，屆時先用 `hosts` 查新路徑，把 `claude` 和 `code_version` 一起換掉。
- `distill_mode` 一定要寫 `scheduled`：提煉交給 Claude app 的排程任務（第 7 步），不需要另外登入。
- `mcp_scope` 用 `user`（預設）：MCP 登記給整個帳號，任何資料夾、任何對話都能查詢與送出 `global` 經驗；自動擷取仍只在允許清單的專案。以前用 `local` 裝過的，改成 `user` 重跑時，計畫會一併移除舊的專案本機登記。

產生計畫：

```powershell
& $py -I -m claudex --repo D:/claudex-pool adapter-plan --file D:/claudex-install/claude-code.json
```

核對輸出：`settings` 是你的 `settings.json`、`hooks_config` 在 `%USERPROFILE%\.claudex\claude-code\` 底下、`items` 裡有 `mcp:project:<名稱>` 項目且它的 `cwd` 是你的專案資料夾、`ok` 為 `true`。`items` 還會有 `hooks-json`、`hooks`、`guide:project:<名稱>`，以及寫入記憶庫 `.git\claudex\config.json` 的 `inbox-scopes`（讓記憶庫接受這個專案範圍的候選）。把輸出的 `plan_id` 加進同一份 JSON（例如 `"plan_id": "…"`），再套用：

```powershell
& $py -I -m claudex --repo D:/claudex-pool adapter-apply --file D:/claudex-install/claude-code.json
```

套用後會有這些變化：

- `settings.json` 多了五組 ClaudeX hooks。
- 專案的 `CLAUDE.md` 多了一段 ClaudeX 說明。
- 專案登記了 `claudex` MCP。
- 記憶庫的 `.git\claudex\config.json` 加入這個專案範圍。
- `%USERPROFILE%\.claudex\claude-code\hooks.json` 建立，`mode` 為 `probe`。

原本的設定都會先備份，其他內容逐位元組保留。

<a id="capture"></a>

## 6. 探測，然後改成擷取

第一次安裝是探測模式（`probe`）：hooks 只記錄事件有沒有觸發，不碰記憶庫，也不提煉。先確認 hooks 在你的 Claude Code 上會觸發：

1. 在 Code 分頁開一個**新**會話，資料夾選允許清單裡的專案（hooks 在會話開始時讀取設定，已開著的會話不會生效）。
2. 隨便問一句話，等回答完，再關掉會話。
3. 執行 `& $py -I -m claudex hook-status`，`events` 底下的 `SessionStart`、`UserPromptSubmit`、`Stop` 都要有剛才時間的紀錄，`status` 為 `ok`。時間是 UTC（結尾有 `Z`），加 8 小時就是台灣時間。

確認後，請 Claude 把擷取模式切到 capture：它執行 `owner-plan {"action":"hooks-mode","args":{"mode":"capture"}}`，說明會改什麼並給代碼，你打「同意 代碼」後它執行 `owner-run`（只改最外層的 `mode`，`distiller` 裡的 `"mode": "scheduled"` 等其他欄位不動；自己在一般 PowerShell 也可以跑 `& $py -I -m claudex hooks-mode --json '{"mode":"capture"}'`，不用再用記事本改）。然後用第 5 步同一份 JSON 再跑一次 `adapter-plan`，把新的 `plan_id` 換進 JSON，再跑 `adapter-apply`。計畫會保留你改好的模式：重新計畫時各項目顯示 `satisfied`、`hooks-json` 的 `mode` 為 `capture`，套用回傳 `installed: []`，這是正常的。ClaudeX 每次事件都會重讀 `hooks.json`，改成 capture 後不必重開會話。

## 7. 建立排程提煉任務

擷取下來、值得提煉的工作會停在佇列裡，由 Claude app 的排程任務每小時提煉一次。

1. 建立空的工作資料夾 `%USERPROFILE%\.claudex\scheduled`。它必須在所有允許清單專案之外，排程會話自己的對話才不會被擷取。
2. 照[排程提煉的權限](scheduled-distill.md#權限)，在 `%USERPROFILE%\.claudex\scheduled\.claude\settings.json` 放入權限設定，只允許兩個 ClaudeX 指令。把 `<python>` 換成 `C:/Users/<你的帳號>/.claudex/runtime/Scripts/python.exe`、`<hooks.json>` 換成 `C:/Users/<你的帳號>/.claudex/claude-code/hooks.json`，用正斜線、大小寫一致。
3. 在 Claude app 的 Code 分頁建立排程任務（不是 Dispatch 排程）：名稱填「ClaudeX 排程提煉」、工作資料夾選上面的 `scheduled`、每小時一次、權限模式不要選略過權限，提示照貼[排程任務的提示](scheduled-distill.md#排程任務)並做同樣的替換。也可以在 Code 分頁請 Claude 幫你建立，把這段說明交給它。
4. 對任務按一次「立即執行」，確認兩個指令不需要核准就能跑完；沒有工作時它會回報 0 個。

## 8. 最後檢查

```powershell
& $py -I -m claudex hook-status
```

| 欄位 | 應該是 |
| --- | --- |
| `config.mode` | `capture` |
| `runtime.receipt` | `true` |
| `pool.available` | `true` |
| `distiller` | `{"mode": "scheduled", "login": "not-needed"}` |
| `events` | 最近的會話有 `SessionStart`、`UserPromptSubmit`、`Stop`，`status` 為 `ok` |
| `version.mismatch` | `false`；之後 Claude app 更新會變成 `true`，只是提醒，仍會擷取 |

全部符合就裝好了，接著照 [README 的試用教學](../README.md#trial)試用。想直接用說的操作（「記下來」「有什麼待審」「停用這條」「同步記憶」），再照 README 裝上 [claudex-memory skill](../README.md#skill)。ClaudeX 的 MCP 預設登記給整個帳號（`mcp_scope: "user"`），裝好後任何資料夾、任何對話都能查詢與沉澱 `global` 經驗；自動擷取仍只在允許清單的專案。

<a id="second-computer"></a>

## 第二台電腦：連接既有的私有 GitHub 記憶庫

第一台電腦已經把記憶庫推到私有 GitHub 庫（例如 `https://github.com/jaylooloomi/claudex-pool.git`）時，第二台電腦（例如公司電腦）不要 `init`，改用 `connect` 下載同一個庫，兩台之後透過 GitHub 互相同步。這裡用環境變數提供 token，不必在這台電腦的 credential manager 登入 GitHub；細節見[認證](git.md#git-auth)。

照[擁有者決定 E](owner-decisions-2026-12-06.md)，Claude 會先用白話說明每個只能由你做的步驟（做什麼、寫到哪裡、為什麼要你自己來），你在對話框打它給的「同意 代碼」之後由它執行（`owner-plan`／`owner-run`，見[在對話中同意擁有者指令](pool.md#owner-approvals)），包括只有你能做的 `runtime-apply`、`connect`、`adapter-apply` 與切換擷取模式的 `hooks-mode`（不用手改 `hooks.json`，也不用開 PowerShell）。只說「好」不算同意。token 一律由你自己處理，不要貼進對話。

1. **準備與取得程式**：照第 0、1、2 步（Python、Git for Windows、clone、`runtime-plan`／`runtime-apply`、設定 `$py`）。
2. **設定 token 環境變數**（你自己做）：在 GitHub 建一個只給記憶庫那個 repo、權限只有 **Contents: Read and write** 的 fine-grained token。這台電腦已經有同名變數就跳過。用 Windows 的視窗設定，token 不會留在任何指令紀錄裡：按「開始」，搜尋「編輯您帳戶的環境變數」並開啟，在上半部「使用者變數」按「新增」，變數名稱填 `GithubSelfToken`，變數值貼上 token，按「確定」兩次。

   想用 PowerShell 的話，用下面這段：它會等你貼上 token，畫面只顯示星號，token 不會出現在指令上，也不會被 PowerShell 寫進指令歷史檔。**不要**用把 token 直接寫在指令裡的寫法，Windows PowerShell 會把打過的每一行以純文字存進歷史檔（`%APPDATA%\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt`）。

   ```powershell
   $t = Read-Host "貼上 token" -AsSecureString
   [Environment]::SetEnvironmentVariable("GithubSelfToken", [Net.NetworkCredential]::new("", $t).Password, "User")
   Remove-Variable t
   ```

   然後**完全關掉 Claude app 再打開**，PowerShell 也重開。檢查變數有設好但不印出值：`[bool]$env:GithubSelfToken` 要是 `True`。
3. **連接記憶庫**（Claude 用 `owner-plan` 準備 `connect`，你打「同意 代碼」後它執行並接著跑 `health`、`sync`、`status`；下面是自己在一般 PowerShell 做的寫法）：選一個新的空資料夾（上層要存在、不在任何 Git checkout 裡），例如 `D:\claudex-pool`。把下面內容以 UTF-8 存成 `D:\claudex-install\connect.json`：

   ```json
   {"remote": "https://github.com/jaylooloomi/claudex-pool.git", "branch": "main", "token_env": "GithubSelfToken", "private_confirmed": true}
   ```

   `token_env` 填變數的**名稱**，不是 token。`private_confirmed: true` 表示你確認這是你自己的私有庫。然後執行：

   ```powershell
   & $py -I -m claudex --repo D:/claudex-pool connect --file D:/claudex-install/connect.json
   & $py -I -m claudex --repo D:/claudex-pool health
   & $py -I -m claudex --repo D:/claudex-pool sync
   & $py -I -m claudex --repo D:/claudex-pool status
   ```

   `health` 要是 `healthy`，`sync` 的 `status` 要是 `synchronized`；`status` 的 `remote` 要有 `"token_env": "GithubSelfToken"` 和 `"token_env_set": true`。出現「環境變數 GithubSelfToken 未設定或是空的」表示這個程序看不到變數：確認是「使用者」變數，並重開 PowerShell 與 Claude app。
4. **接上 Claude Code、探測與擷取、排程提煉、最後檢查**：照第 4 到第 8 步，`--repo` 一律用 `D:/claudex-pool`。這台電腦的允許清單可以和第一台不同。
5. 之後兩台電腦的新 commit 都會自動推到 GitHub（[自動推送](pool.md#auto-push)），另一台在下次同步時取得。背景推送的程序（hooks 的 worker 和 MCP 啟動的 `sync-due`）只會多拿到 `token_env` 指定的那一個變數，交給蒸餾用 `claude -p` 的環境不會有它。`hook-status` 的 `push.error` 出現 `token-env` 時，表示 Claude app 是在設定變數之前開的：完全關掉 Claude app 再打開即可。

已經用 credential manager 登入的電腦也可以改用環境變數：先 `remote-preview` 加 `"token_env": "GithubSelfToken"`，再照預覽 `remote-set`（擁有者指令：Claude 用 `owner-plan` 說明，你打「同意 代碼」後它執行）。

## 之後的維護

- **加入或移除專案**：改 `claude-code.json` 的 `allowlist`，重跑第 5 步的 `adapter-plan`／`adapter-apply`。
- **更新 ClaudeX**：在 `D:\ClaudeX` 執行 `git pull`，再重跑第 2 步（新的 `$sha`）。已安裝的 hooks 會改用新的快照。
- **Claude app 更新後**：`version.mismatch` 變成 `true` 時，用 `hosts` 查新版本，把 `claude` 路徑和 `code_version` 都換掉，重跑第 5 步。
- **移除**：在 `claude-code.json` 加 `"remove": true`，跑 `adapter-plan`／`adapter-apply`，hooks、專案說明與 MCP 會移除，`settings.json` 恢復原狀；記憶庫不受影響。`hooks.json` 與 `%USERPROFILE%\.claudex` 會保留，排程任務要另外在 Claude app 刪除。安裝前沒有 `settings.json` 時，移除後會留下只剩原內容的檔案。

更細的欄位說明見[還原與宿主接入](restore.md#claude-code-setup)與[排程提煉](scheduled-distill.md)。
