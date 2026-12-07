# 安裝指南（Windows、Claude Code）

這份指南從一台新電腦開始，裝到 Agents Neuron Hands 會擷取你在 Claude app Code 分頁的工作、由排程任務提煉成經驗並直接生效為止（只有命中[審查關卡](pool.md#review-gates)的才等你決定）。裝完後照 [README 的試用教學](../README.md#trial)試用。

<a id="one-step-install"></a>

## 一句話安裝（建議）

在 Claude app 的 Code 分頁對 Claude 說：

> 幫我安裝 Agents Neuron Hands：clone https://github.com/jaylooloomi/agents-neuron-hands 到 D:\agents-neuron-hands，照裡面的 INSTALL-AGENT.md 做。

Claude 會照 [INSTALL-AGENT.md](../INSTALL-AGENT.md) 指向的 [neuron-hands-install skill](../agent-skills/neuron-hands-install/SKILL.md)：先把 `agent-skills/` 裡可安裝的 skill（neuron-hands-memory、neuron-hands-install）複製到 `%USERPROFILE%\.claude\skills\`，也複製一份到 `%USERPROFILE%\.agents\skills\` 給其他 Agent 工具（原有的先備份），然後：

1. 先問你要自動擷取哪個專案資料夾，以及這是第一台電腦、還是記憶庫已經在 GitHub 上（第二台電腦要先照[第二台電腦](#second-computer)第 2 步設好 `GithubSelfToken` 環境變數）。
2. 在 clone 的資料夾用系統 Python 執行 `python install.py plan --project <資料夾>=project:<名稱>`（第二台電腦再加 `--remote https://github.com/jaylooloomi/agents-neuron-hands-memory.git`；記憶庫預設 `D:/agents-neuron-hands-memory`，可用 `--pool` 換）。這一步只檢查與規劃：Python 3.11+、Git、Git Bash、token 變數有沒有設（只看有沒有，不讀出值）、Claude app 內建最新的 `claude.exe`，決定沿用、下載（`connect`）或新建（`init`）記憶庫，把整份計畫寫到 `%USERPROFILE%\.neuron-hands\install\plan-<時間>.json`，再列出會改什麼、改在哪裡，附一個代碼。
3. 你打一次「**同意 代碼**」，Claude 執行 `python install.py run --code 代碼`：依序裝好執行環境、再從執行環境的版本核對並複製一次 `agent-skills/` 底下每個可安裝的 skill（neuron-hands-memory、neuron-hands-install，`_drafts/` 不裝）到 `%USERPROFILE%\.claude\skills\<名稱>` 和 `%USERPROFILE%\.agents\skills\<名稱>`（舊的先備份；先裝 skill，後面哪一步失敗都還有它可用）、建立或下載記憶庫（有遠端時同步一次）、接上 Claude Code（掛鉤、[預先允許的 Agents Neuron Hands 指令](#agent-permissions)、專案 `CLAUDE.md`；以前登記過的 Agents Neuron Hands MCP 會一併移除）、切到擷取模式、建立排程資料夾與它的權限設定。遇到第一個失敗就停下並說明原因；修好後重新規劃再同意一次，已完成的項目會略過。最後回報一張表：執行環境、skill、記憶庫、GitHub 同步、Claude Code 接上、擷取模式、排程資料夾，各是正常、失敗或略過。
4. Claude 用排程任務工具建立「Agents Neuron Hands 排程提煉」並執行一次（提示與[排程任務](scheduled-distill.md#排程任務)相同，路徑已代入）。
5. 請你在專案資料夾開一個新對話說一句話，Claude 跑 `hook-status` 確認掛鉤有觸發。

**更新**：說「更新 Agents Neuron Hands」（neuron-hands-install skill 會接手）。Claude 先 `git pull` 並重裝 skill，再跑一次 `install.py plan`（不帶 `--project` 就沿用已裝的專案清單與記憶庫），你同意一次即可；執行環境換成新版本，其他設定不變。

<a id="from-claudex"></a>

**從舊名 ClaudeX 更新（2026-12-08 改名）**：產品原名 ClaudeX，2026-12-08 改名為 Agents Neuron Hands（Python 套件 `neuron_hands`、執行環境 `%USERPROFILE%\.neuron-hands`、skill `neuron-hands-memory` 與 `neuron-hands-install`、環境變數 `NEURON_HANDS_*`）。裝過舊版的電腦說「更新 ClaudeX」或「更新 Agents Neuron Hands」都可以，一樣只同意一次：`install.py plan` 會找到 `%USERPROFILE%\.claudex`（或 `CLAUDEX_HOME`）、舊的 `hooks.json`、`settings.json` 裡舊的掛鉤與預先允許的指令、`%USERPROFILE%\.claude\skills` 與 `%USERPROFILE%\.agents\skills` 裡的 `claudex-memory`、`claudex-install`，以及以前登記的 `claudex` MCP；沿用舊的專案清單、記憶庫位置、擷取模式與自動帶入設定，計畫多一列「舊版搬遷」。執行時新版裝在新的名稱下，舊掛鉤、舊指令許可、舊 MCP 登記與專案 `CLAUDE.md` 裡舊的說明段落換成新的，舊 skill 先備份到 `%USERPROFILE%\.neuron-hands\install\backups` 再移除；`%USERPROFILE%\.claudex` 不刪，結果裡列為「可以刪除的舊資料夾」，確認新版正常後你可以自己刪。記憶庫預設留在原位置照常使用；想搬到新的預設位置時規劃加 `--move-pool D:/agents-neuron-hands-memory`：只在同一顆磁碟改名，目的地已存在、或有程式正在寫入記憶庫時會停下來不搬，記憶庫內容不變。排程資料夾改在 `%USERPROFILE%\.neuron-hands\scheduled`；輸出的 `scheduled_task` 會註明 Claude app 裡舊的「ClaudeX 排程提煉」任務要改成新名稱、資料夾和提示，Claude 在安裝完成後更新它。

一句話安裝做的事和下面的手動步驟相同（只是直接切到擷取模式，不先停在探測模式）；下面保留作為參考與排錯用。

<a id="decision-f"></a>

**2026-12-08 起（[擁有者決定 F](owner-decisions-2026-12-08.md)）**：Agents Neuron Hands 不再有 MCP 伺服器，只用 skill、掛鉤和 Python 指令。完整的 MCP 程式保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`。在已裝過的電腦上更新時，計畫會列出「移除舊的 ClaudeX MCP 登記」，跟其他項目同一次同意。

<a id="agent-permissions"></a>

**預先允許的 Agent 指令**：安裝時在 `%USERPROFILE%\.claude\settings.json` 的 `permissions.allow` 加上 Agents Neuron Hands 自己的幾條規則，格式是 `Bash('<執行環境的 python>' -I -m neuron_hands --repo '<記憶庫>' <動作>:*)`，所以 Claude 查詢、送出、同步、停用、撤銷時不會每次跳出權限詢問。允許的動作和理由見[還原與宿主接入](restore.md#agent-permissions)；整庫還原 `revert` 刻意不在裡面，Claude Code 仍會先問你。你原有的允許規則不動；移除掛鉤時這些規則一併移除。

<a id="auto-recall"></a>

**自動帶入記憶**：擷取模式下，你每送出一則訊息，掛鉤會用那則訊息查記憶庫，把最相關的 3 筆（ID、標題、信任層級、一行內容）交給 Claude 當參考；同一個對話不重複帶同一筆。允許清單以外的資料夾只帶 `global` 的經驗。要調整或關掉，請 Claude 說明 `%USERPROFILE%\.neuron-hands\claude-code\hooks.json` 的 `"recall"`：預設 `{"limit": 3, "max_chars": 1200}`，`{"off": true}` 關閉。查詢超過時間或出錯時這則訊息就不帶，不影響其他功能。

**JSON 一律用檔案**（Windows 規則）：Claude 在 Windows 上把 JSON 參數用 Write 工具寫成 UTF-8 檔，再用 `--file <路徑>` 傳入；下面有些例子為了好讀寫成 `--json '…'`，Claude 執行時照 neuron-hands-memory skill 改用檔案。

## 手動步驟（參考）

把這份指南交給 Claude Code，對它說「幫我照 https://github.com/jaylooloomi/agents-neuron-hands 的 docs/install.md 安裝 Agents Neuron Hands」。**你不用開 PowerShell 或任何終端機**（[擁有者決定 E](owner-decisions-2026-12-06.md)，2026-12-08 再確認）。分工如下：

- **Claude 做**：clone、查版本、產生計畫（`runtime-plan`、`adapter-plan`）、寫計畫用的 JSON、檢查狀態（`hosts`、`health`、`hook-status`）、建立排程任務，以及在你同意後執行只有你能同意的步驟。
- **只有你能同意的步驟**：安裝與設定的寫入（`runtime-apply`、`init`、`connect`、`adapter-apply`、切換擷取模式的 `hooks-mode`），以及第一次設定 GitHub 遠端的 `remote-set`。Claude 直接執行這些會被拒絕（`refused inside Claude Code`），這是刻意的防護。所以每到這種步驟，Claude 會先用一兩句白話告訴你會改什麼，附一個四個字母的代碼，例如：

  > 把 Agents Neuron Hands 執行環境安裝到預設位置 ~/.neuron-hands；會寫入或更新：…。如果同意，請在對話框輸入：同意 K7QM（10 分鐘內有效）

  你在對話框親手打「**同意 K7QM**」（整則訊息只有這一句），它才執行，再用一句話回報結果。只說「好」「ok」不算；代碼 10 分鐘內有效、只能用一次（[在對話中同意擁有者指令](pool.md#owner-approvals)）。
- **只有你自己做的**：在 Claude app 登入；需要時在 Windows 的視窗裡設 GitHub token 環境變數（第二台電腦）。token 一律不要貼進對話。
- **裝好之後**：匯入、推送、停用、撤銷、還原都由 Claude 替你執行；待審的候選你在對話裡打字決定（例如「第 1 筆核准」），Claude 再套用。

每個寫入步驟都分兩段：Claude 先「計畫」列出會寫到哪裡並核對，再請你同意「套用」，套用時帶上計畫回傳的 `plan_id`。

下面每一步先寫「你會看到什麼」，再寫給 Claude 的技術細節（指令都由 Claude 在它的 Bash 執行，你不用照打）。

## 0. 準備

| 需要 | 檢查 | 沒有時 |
| --- | --- | --- |
| Claude app（含 Code 分頁），已登入 | 開得了 Code 分頁 | 從 claude.ai 下載安裝 |
| Python 3.11 以上 | Claude 跑 `python --version` | 請 Claude 用 `winget install Python.Python.3.12` 安裝（Claude Code 會先問你要不要允許），或自己從 python.org 下載安裝並勾選 Add to PATH。只出現 Microsoft Store 頁面表示還沒裝 |
| Git for Windows（含 Git Bash） | Claude 跑 `git --version` | 從 git-scm.com 下載安裝，或請 Claude 用 `winget install Git.Git`。hooks 的指令會以 Git Bash 檢查語法，所以一定要有 |

裝完 Python 或 Git 後，**完全關掉 Claude app 再打開**，Claude 才看得到新裝的程式。

## 1. 取得程式

你會看到：Claude 下載 Agents Neuron Hands 並回報版本 `neuron-hands 0.1.0`。

```bash
git clone https://github.com/jaylooloomi/agents-neuron-hands D:/agents-neuron-hands
cd D:/agents-neuron-hands && python -m neuron_hands --version
```

範例都用 D 槽；電腦只有 C 槽時，把本指南裡的 `D:` 一律換成 `C:`。資料夾可以換，但不要放在記憶庫裡面，也不要放在 `%LOCALAPPDATA%` 底下。

## 2. 建立執行環境

hooks 與 Agents Neuron Hands 指令由一份固定版本的程式快照執行，不直接用你 clone 的資料夾，之後 `git pull` 不會影響已安裝的版本。

你會看到：Claude 說明要把執行環境裝到 `%USERPROFILE%\.neuron-hands`，給一個代碼；你打「同意 代碼」，它安裝並回報。

這時執行環境還不存在，Claude 在 clone 的資料夾用系統 Python 執行（**不加 `-I`**，否則找不到資料夾裡的 `neuron_hands`）。`runtime-plan`、`owner-plan`、`owner-run` 都能這樣在 Claude Code 裡執行，所以第一次 `runtime-apply` 也是在對話裡同意：

```bash
cd D:/agents-neuron-hands && python -m neuron_hands runtime-plan --commit "$(git rev-parse HEAD)"
```

核對輸出：`items` 的三個目的地都在 `%USERPROFILE%\.neuron-hands` 底下、`ok` 為 `true`。`warnings` 不是空的時先讀內容；最常見的是根目錄在 `%LOCALAPPDATA%` 底下，請改用預設的 `%USERPROFILE%\.neuron-hands`（不要設定 `NEURON_HANDS_HOME`）。接著把 commit 與 `plan_id` 交給 `owner-plan`，轉告 `tell_owner`，擁有者打「同意 代碼」後執行 `owner-run`：

```bash
cd D:/agents-neuron-hands && python -m neuron_hands owner-plan --json '{"action":"runtime-apply","args":{"commit":"<完整 SHA>","plan_id":"<plan_id>"}}'
cd D:/agents-neuron-hands && python -m neuron_hands owner-run --json '{"code":"<代碼>"}'
```

完成後執行環境的直譯器在 `%USERPROFILE%\.neuron-hands\runtime\Scripts\python.exe`。後面的步驟都用它（在 Git Bash 裡）：

```bash
PY="$USERPROFILE/.neuron-hands/runtime/Scripts/python.exe"
```

這一步不需要網路、pip 或 setuptools。

## 3. 建立記憶庫

記憶庫是一個獨立的 Git 資料夾，存放你的經驗。選一個只有你能存取、不在任何 Git checkout 裡的位置，上層資料夾要先存在，例如 `D:\agents-neuron-hands-memory`。

你會看到：Claude 說明要在 `D:\agents-neuron-hands-memory` 建一個新的空白記憶庫，給一個代碼；你打「同意 代碼」。

```bash
"$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory owner-plan --json '{"action":"init"}'
"$PY" -I -m neuron_hands owner-run --json '{"code":"<代碼>"}'
"$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory health
```

`health` 的 `status` 要是 `healthy`。已經有記憶庫（例如另一台電腦推到私有 GitHub 庫的）時改用 `connect`，見[第二台電腦](#second-computer)。

## 4. 選擇要擷取的專案

告訴 Claude 哪些專案資料夾要自動擷取。Agents Neuron Hands 只擷取允許清單裡的專案資料夾，其他專案完全不受影響。每個專案給一個範圍名稱 `project:<名稱>`，名稱用小寫英數與連字號，例如 `D:\projects\my-app` 對應 `project:my-app`。專案資料夾必須已經存在，路徑大小寫要和實際資料夾完全一致，不能經過捷徑或連結，不能在 `%USERPROFILE%\.claude` 底下，也不能和記憶庫或 `.neuron-hands` 重疊。

## 5. 接上 Claude Code

你會看到：Claude 說明要在你的 Claude Code 設定加上 Agents Neuron Hands 的掛鉤和預先允許的 Agents Neuron Hands 指令、在專案說明加一段，給一個代碼；你打「同意 代碼」。

先找 Claude app 內建的 Claude Code 路徑與版本：

```bash
"$PY" -I -m neuron_hands hosts
```

在輸出的 `hosts.claude-code.bundled` 取**最後一筆**（版本號最大、最新）的 `path` 與 `version`。建立 `D:/neuron-hands-install`，用 Write 工具把下面的內容以 UTF-8 存成 `D:/neuron-hands-install/claude-code.json`，換成實際的路徑。JSON 裡的路徑一律用正斜線 `/`；`hosts` 印出的是反斜線，要換掉。出現 `an absolute path without parent traversal is required` 時，多半是路徑裡還有反斜線。

```json
{
  "host": "claude-code",
  "config": "C:/Users/<你的帳號>/.claude/settings.json",
  "allowlist": [{"root": "D:/projects/my-app", "scope": "project:my-app"}],
  "claude": "C:/Users/<你的帳號>/AppData/Local/Claude-Data/claude_<…>/claude-code/<版本>/<build>/claude.exe",
  "code_version": "<版本>",
  "distill_mode": "scheduled"
}
```

- `config` 是 Claude Code 的使用者設定檔，hooks 和[預先允許的 Agents Neuron Hands 指令](#agent-permissions)會加在這裡；檔案不存在時會建立。
- `claude` 只在要移除以前登記的 Agents Neuron Hands MCP 時用來執行 `claude mcp remove`（決定 F），`hooks.json` 不會釘住它。但之後每次重跑 `adapter-plan`／`adapter-apply`（加專案、改模式、移除）都需要這個檔案還在；Claude app 更新後舊版資料夾可能被刪，屆時先用 `hosts` 查新路徑，把 `claude` 和 `code_version` 一起換掉。
- `distill_mode` 一定要寫 `scheduled`：提煉交給 Claude app 的排程任務（第 7 步），不需要另外登入。
- 不要再寫 `mcp_scope`：決定 F 移除了 MCP，`adapter-plan` 看到它會拒絕。以前登記過的 Agents Neuron Hands MCP（整個帳號的或專案本機的），計畫會列成 `action: remove` 的項目一併移除。

產生計畫：

```bash
"$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory adapter-plan --file D:/neuron-hands-install/claude-code.json
```

核對輸出：`settings` 是 `settings.json`、`hooks_config` 在 `%USERPROFILE%\.neuron-hands\claude-code\` 底下、`permissions` 列出預先允許的規則、`ok` 為 `true`。`items` 會有 `hooks-json`、`hooks`（含 `permissions`）、`guide:project:<名稱>`，以及寫入記憶庫 `.git\claudex\config.json` 的 `inbox-scopes`（讓記憶庫接受這個專案範圍的候選）。把輸出的 `plan_id` 加進同一份 JSON（`"plan_id": "…"`），再請擁有者同意套用（`owner-plan` 會先重跑一次 `adapter-plan`，計畫變了就先拒絕）：

```bash
"$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory owner-plan --json '{"action":"adapter-apply","file":"D:/neuron-hands-install/claude-code.json"}'
"$PY" -I -m neuron_hands owner-run --json '{"code":"<代碼>"}'
```

套用後會有這些變化：

- `settings.json` 多了五組 Agents Neuron Hands hooks，和 `permissions.allow` 裡預先允許的 Agents Neuron Hands 指令。
- 專案的 `CLAUDE.md` 多了一段 Agents Neuron Hands 說明。
- 以前登記過的 `claudex` MCP 移除了（有的話）。
- 記憶庫的 `.git\claudex\config.json` 加入這個專案範圍。
- `%USERPROFILE%\.neuron-hands\claude-code\hooks.json` 建立，`mode` 為 `probe`，`agent_call` 是 Claude 執行 Agents Neuron Hands 指令要用的開頭，`recall` 是[自動帶入記憶](#auto-recall)的設定。

原本的設定都會先備份，其他內容逐位元組保留。

<a id="capture"></a>

## 6. 探測，然後改成擷取

第一次安裝是探測模式（`probe`）：hooks 只記錄事件有沒有觸發，不碰記憶庫，也不提煉。先確認 hooks 在你的 Claude Code 上會觸發：

1. 你在 Code 分頁開一個**新**會話，資料夾選允許清單裡的專案（hooks 在會話開始時讀取設定，已開著的會話不會生效）。
2. 隨便問一句話，等回答完，再關掉會話。
3. 回到原本跟 Claude 安裝的對話，說「檢查 Agents Neuron Hands 的掛鉤有沒有觸發」。Claude 跑 `"$PY" -I -m neuron_hands hook-status`：`events` 底下的 `SessionStart`、`UserPromptSubmit`、`Stop` 都要有剛才時間的紀錄，`status` 為 `ok`。時間是 UTC（結尾有 `Z`），加 8 小時就是台灣時間。

確認後，你會看到：Claude 說明要把擷取模式從「只檢查掛鉤」改成「開始擷取」，給一個代碼；你打「同意 代碼」。不用自己改 `hooks.json`。

```bash
"$PY" -I -m neuron_hands owner-plan --json '{"action":"hooks-mode","args":{"mode":"capture"}}'
"$PY" -I -m neuron_hands owner-run --json '{"code":"<代碼>"}'
```

`hooks-mode` 只改最外層的 `mode`，`distiller` 裡的 `"mode": "scheduled"` 等其他欄位不動。然後用第 5 步同一份 JSON 再跑一次 `adapter-plan` 確認：計畫會保留改好的模式，各項目顯示 `satisfied`、`hooks-json` 的 `mode` 為 `capture`，這是正常的。有項目不是 `satisfied` 時，才把新的 `plan_id` 換進 JSON，照第 5 步請擁有者同意再套用一次（回傳 `installed: []` 也是正常的）。Agents Neuron Hands 每次事件都會重讀 `hooks.json`，改成 capture 後不必重開會話。

## 7. 建立排程提煉任務

擷取下來、值得提煉的工作會停在佇列裡，由 Claude app 的排程任務每小時提煉一次。可以請 Claude 照下面幫你準備；在 Claude app 建立任務、按「立即執行」由你在畫面上點。

1. 建立空的工作資料夾 `%USERPROFILE%\.neuron-hands\scheduled`。它必須在所有允許清單專案之外，排程會話自己的對話才不會被擷取。
2. 照[排程提煉的權限](scheduled-distill.md#權限)，在 `%USERPROFILE%\.neuron-hands\scheduled\.claude\settings.json` 放入權限設定，只允許兩個 Agents Neuron Hands 指令。把 `<python>` 換成 `C:/Users/<你的帳號>/.neuron-hands/runtime/Scripts/python.exe`、`<hooks.json>` 換成 `C:/Users/<你的帳號>/.neuron-hands/claude-code/hooks.json`，用正斜線、大小寫一致。
3. 在 Claude app 的 Code 分頁建立排程任務（不是 Dispatch 排程）：名稱填「Agents Neuron Hands 排程提煉」、工作資料夾選上面的 `scheduled`、每小時一次、權限模式不要選略過權限，提示照貼[排程任務的提示](scheduled-distill.md#排程任務)並做同樣的替換。也可以在 Code 分頁請 Claude 幫你建立，把這段說明交給它。
4. 對任務按一次「立即執行」，確認兩個指令不需要核准就能跑完；沒有工作時它會回報 0 個。

## 8. 最後檢查

說「Agents Neuron Hands 有在跑嗎」，Claude 跑：

```bash
"$PY" -I -m neuron_hands hook-status
```

| 欄位 | 應該是 |
| --- | --- |
| `config.mode` | `capture` |
| `runtime.receipt` | `true` |
| `pool.available` | `true` |
| `distiller` | `{"mode": "scheduled", "login": "not-needed"}` |
| `events` | 最近的會話有 `SessionStart`、`UserPromptSubmit`、`Stop`，`status` 為 `ok` |
| `version.mismatch` | `false`；之後 Claude app 更新會變成 `true`，只是提醒，仍會擷取 |

全部符合就裝好了，接著照 [README 的試用教學](../README.md#trial)試用。想直接用說的操作（「記下來」「有什麼待審」「停用這條」「同步記憶」），用一句話安裝時 neuron-hands-memory 和 neuron-hands-install 兩個 skill 已經一起裝好；手動安裝時再照 README 裝上 [skill](../README.md#skill)。裝好後任何資料夾、任何對話都能透過 neuron-hands-memory skill 查詢與沉澱 `global` 經驗，掛鉤也會[自動帶入](#auto-recall)相關的記憶；專案範圍和自動擷取只在允許清單的專案。

<a id="second-computer"></a>

## 第二台電腦：連接既有的私有 GitHub 記憶庫

第一台電腦已經把記憶庫推到私有 GitHub 庫（例如 `https://github.com/jaylooloomi/agents-neuron-hands-memory.git`）時，第二台電腦（例如公司電腦）不要 `init`，改用 `connect` 下載同一個庫，兩台之後透過 GitHub 互相同步。這裡用環境變數提供 token，不必在這台電腦的 credential manager 登入 GitHub；細節見[認證](git.md#git-auth)。

照[擁有者決定 E](owner-decisions-2026-12-06.md)，你不用開 PowerShell：每個只有你能同意的步驟（`runtime-apply`、`connect`、`adapter-apply`、切換擷取模式的 `hooks-mode`），Claude 都會先用一兩句白話說明會改什麼並給代碼，你打「同意 代碼」它才執行（見本頁開頭）。只說「好」不算。token 一律由你自己在視窗裡設定，不要貼進對話。

1. **準備與取得程式**：照第 0、1、2 步（Python、Git for Windows、clone、`runtime-plan`，然後你同意 `runtime-apply`）。
2. **設定 token 環境變數**（你自己做，不經過對話）：在 GitHub 建一個只給記憶庫那個 repo、權限只有 **Contents: Read and write** 的 fine-grained token。這台電腦已經有同名變數就跳過。按「開始」，搜尋「編輯您帳戶的環境變數」並開啟，在上半部「使用者變數」按「新增」，變數名稱填 `GithubSelfToken`，變數值貼上 token，按「確定」兩次。不要用指令設定（指令和歷史檔會以純文字留下 token）。

   然後**完全關掉 Claude app 再打開**（系統匣也要結束），回到對話說「token 設好了」。Claude 會確認變數看得到，但不印出值：

   ```bash
   [ -n "$GithubSelfToken" ] && echo set || echo missing
   ```

3. **連接記憶庫**：你會看到 Claude 說明要把私有記憶庫下載到 `D:\agents-neuron-hands-memory`、用環境變數 `GithubSelfToken` 登入（只記名稱，不記 token），給一個代碼；你打「同意 代碼」。

   給 Claude 的細節：選一個新的空資料夾（上層要存在、不在任何 Git checkout 裡），例如 `D:/agents-neuron-hands-memory`。用 Write 工具把下面內容以 UTF-8 存成 `D:/neuron-hands-install/connect.json`（`private_confirmed: true` 前先問擁有者「這是你自己的私有庫嗎？」，明確回答是才寫）：

   ```json
   {"remote": "https://github.com/jaylooloomi/agents-neuron-hands-memory.git", "branch": "main", "token_env": "GithubSelfToken", "private_confirmed": true}
   ```

   `token_env` 填變數的**名稱**，不是 token。然後：

   ```bash
   "$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory owner-plan --json '{"action":"connect","file":"D:/neuron-hands-install/connect.json"}'
   "$PY" -I -m neuron_hands owner-run --json '{"code":"<代碼>"}'
   "$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory health
   "$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory sync
   "$PY" -I -m neuron_hands --repo D:/agents-neuron-hands-memory status
   ```

   `health` 要是 `healthy`，`sync` 的 `status` 要是 `synchronized`；`status` 的 `remote` 要有 `"token_env": "GithubSelfToken"` 和 `"token_env_set": true`。出現「環境變數 GithubSelfToken 未設定或是空的」表示這個程序看不到變數：請擁有者確認是「使用者」變數，並完全關掉 Claude app 再打開。
4. **接上 Claude Code、探測與擷取、排程提煉、最後檢查**：照第 4 到第 8 步，`--repo` 一律用 `D:/agents-neuron-hands-memory`。這台電腦的允許清單可以和第一台不同。
5. 之後兩台電腦的新 commit 都會自動推到 GitHub（[自動推送](pool.md#auto-push)），另一台在下次同步時取得。背景推送的程序（hooks 的 worker 和 Agent 執行的 `sync-due`）只會多拿到 `token_env` 指定的那一個變數，交給蒸餾用 `claude -p` 的環境不會有它。`hook-status` 的 `push.error` 出現 `token-env` 時，表示 Claude app 是在設定變數之前開的：完全關掉 Claude app 再打開即可。

已經用 credential manager 登入的電腦也可以改用環境變數：你照上面第 2 步設好變數，跟 Claude 說「推送改用 token 登入」；它用 `remote-preview` 加 `"token_env": "GithubSelfToken"` 預覽，再用 `owner-plan` 說明 `remote-set` 並給代碼，你打「同意 代碼」後它執行（見 neuron-hands-memory skill 的 sync.md 第 5 節）。

## 之後的維護

都是跟 Claude 說一句話，遇到只有你能同意的步驟再打「同意 代碼」：

- **加入或移除專案**：說「把 D:\projects\xxx 加進 Agents Neuron Hands 的擷取清單」。Claude 改 `claude-code.json` 的 `allowlist`，重跑第 5 步的 `adapter-plan`，再請你同意 `adapter-apply`。
- **更新 Agents Neuron Hands**：說「更新 Agents Neuron Hands」。建議照[一句話安裝](#one-step-install)：Claude `git pull` 後重跑 `install.py plan`，你同意一次。手動時，Claude 在 `D:/agents-neuron-hands` 執行 `git pull`，用新的 commit 重跑第 2 步（`runtime-plan` 後請你同意 `runtime-apply`；這時執行環境已存在，但仍照第 2 步用 clone 資料夾的系統 Python 規劃與套用）。已安裝的 hooks 會改用新的快照。
- **Claude app 更新後**：`version.mismatch` 變成 `true` 時，Claude 用 `hosts` 查新版本，把 `claude` 路徑和 `code_version` 都換掉，重跑第 5 步並請你同意。
- **移除**：說「移除 Agents Neuron Hands 的掛鉤」。Claude 在 `claude-code.json` 加 `"remove": true`，跑 `adapter-plan`，再請你同意 `adapter-apply`；hooks、預先允許的 Agents Neuron Hands 指令與專案說明會移除，`settings.json` 恢復原狀；記憶庫不受影響。`hooks.json` 與 `%USERPROFILE%\.neuron-hands` 會保留，排程任務要另外在 Claude app 刪除。安裝前沒有 `settings.json` 時，移除後會留下只剩原內容的檔案。

Claude 回報「找不到這個對話的紀錄檔」（transcript cannot be found）時，在這台電腦 Claude app 的 Code 分頁開一個新對話，再說一次要做的事；仍然不行時 Claude 會照實說明，不會自己繞過防護。

更細的欄位說明見[還原與宿主接入](restore.md#claude-code-setup)與[排程提煉](scheduled-distill.md)。
