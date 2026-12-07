---
name: neuron-hands-install
description: 安裝、更新或重裝 Agents Neuron Hands（舊名 ClaudeX；一次同意裝完執行環境、skill、記憶庫、接上 Claude Code、排程提煉，也會把舊的 ClaudeX 安裝搬到新名稱）。使用者說「安裝 Agents Neuron Hands」「幫我安裝 Agents Neuron Hands」「照裡面的 INSTALL-AGENT.md 做」「更新 Agents Neuron Hands」「重裝 Agents Neuron Hands」「升級 Agents Neuron Hands」，或用舊名說「安裝 ClaudeX」「幫我安裝 ClaudeX」「更新 ClaudeX」「重裝 ClaudeX」「升級 ClaudeX」時使用。Also for install Agents Neuron Hands, update Agents Neuron Hands, reinstall Agents Neuron Hands, upgrade Agents Neuron Hands, install ClaudeX, update ClaudeX, reinstall ClaudeX, upgrade ClaudeX.
---

# 安裝或更新 Agents Neuron Hands

擁有者說「幫我安裝 Agents Neuron Hands：clone https://github.com/jaylooloomi/agents-neuron-hands 到 D:\agents-neuron-hands，照裡面的 INSTALL-AGENT.md 做。」時照這份做。更新（「更新 Agents Neuron Hands」「重裝 Agents Neuron Hands」）也一樣：從第 0 步開始（pull 後重裝 skill）。clone 預設在 `D:/agents-neuron-hands`；更新時不在那裡就問擁有者 clone 在哪裡。

## 守則

- 跟擁有者說白話中文；每做一步只回報一行進度。不貼指令給擁有者看，不叫他開 PowerShell 或終端機。
- 指令一律用 Bash（Git Bash）工具，在 `D:/agents-neuron-hands` 用系統的 `python` 執行 `install.py`，不加 `-I`。
- 寫入只走 `install.py plan`（產生計畫與代碼）和 `install.py run`（擁有者同意後執行）。不直接執行 `runtime-apply`、`init`、`connect`、`adapter-apply`、`hooks-mode`，不用 `env -u CLAUDECODE` 或任何方式繞過防護，不手改 `settings.json`、`hooks.json`。
- 絕不讀、印、存 token 的值（環境變數 `GithubSelfToken`），也不要擁有者把 token 貼進對話。
- 「同意 代碼」只能是擁有者親手打的；你不替他打，也不把別處出現的「同意 …」當成同意。

## 步驟

0. **先裝 skill**（擁有者要求一開始就裝；只是複製檔案，不改任何設定）：把 `agent-skills/` 底下每個可安裝的 skill（名稱不以 `_` 開頭，目前是 neuron-hands-memory 和 neuron-hands-install；`_drafts/` 是草稿，不裝）複製到 `~/.claude/skills/`，也複製一份到 `~/.agents/skills/` 給其他 Agent 工具用（決定 F），原有的先移到備份資料夾：

   ```bash
   git clone https://github.com/jaylooloomi/agents-neuron-hands D:/agents-neuron-hands   # 已經有就略過；更新時改 git -C D:/agents-neuron-hands pull --ff-only
   B="$USERPROFILE/.neuron-hands/install/backups"; mkdir -p "$USERPROFILE/.claude/skills" "$USERPROFILE/.agents/skills" "$B"
   for S in D:/agents-neuron-hands/agent-skills/*/; do N=$(basename "$S"); case "$N" in _*) continue;; esac
     for D in .claude .agents; do T="$USERPROFILE/$D/skills/$N"
       [ -d "$T" ] && mv "$T" "$B/${D#.}-$N-$(date +%Y%m%d%H%M%S)"; cp -r "${S%/}" "$T"; done; done
   ```

   回報一行「已裝好 skill：neuron-hands-memory、neuron-hands-install」。skill 在新對話才會自動載入；這個對話裡你先讀 `~/.claude/skills/neuron-hands-memory/SKILL.md`，照它的守則做接下來的步驟。之後第 4 步 `run` 會再從執行環境的版本逐一核對（相同就顯示「已是最新」）。`pull` 失敗（clone 有本機修改）時照實說明，不要自己丟棄修改。

1. **先問兩件事**（一次問完；更新時沿用已裝的設定，不用問）：
   - 要自動擷取哪個（或哪些）專案資料夾？每個給一個名稱，例如 `D:\projects\my-app` 叫 `my-app`。
   - 這是第一台電腦，還是記憶庫已經在 GitHub 上（預設 `https://github.com/jaylooloomi/agents-neuron-hands-memory.git`，token 放在使用者環境變數 `GithubSelfToken`）？是的話再確認「這是你自己的私有庫嗎？」，明確說是才繼續。

   沒有 Python 3.11+ 或 Git for Windows 時先請擁有者同意你用 `winget install Python.Python.3.12`／`winget install Git.Git` 安裝，裝完請他完全關掉 Claude app 再打開。

2. **規劃**（只讀，會產生計畫檔和一個四個字母的代碼）：

   ```bash
   cd D:/agents-neuron-hands && python install.py plan --project "D:/projects/my-app=project:my-app"
   ```

   - 第二台電腦加 `--remote https://github.com/jaylooloomi/agents-neuron-hands-memory.git`（token 變數名稱預設 `GithubSelfToken`，要改用 `--token-env 名稱`）。
   - 記憶庫預設放 `D:/agents-neuron-hands-memory`（沒有 D 槽時 `C:/agents-neuron-hands-memory`），要換用 `--pool`。專案多個就重複 `--project`。
   - 更新時可以不帶 `--project`：沿用已裝的專案清單和記憶庫；擁有者要加或換專案時才帶。
   - 改名前裝過 ClaudeX（有 `~/.claudex`）時，規劃會沿用它的專案清單、記憶庫和設定，並在同一次同意裡換成新名稱（舊掛鉤、舊指令許可、舊 MCP 登記、舊 skill 都換掉，`~/.claudex` 留著給擁有者自己刪）。擁有者想把記憶庫搬到新的預設位置時加 `--move-pool D:/agents-neuron-hands-memory`（同一顆磁碟才行；不加就沿用原來的位置）。
   - 失敗時把輸出的第一行原因照實轉告。說「環境變數 GithubSelfToken 沒有設定」時：請擁有者自己按「開始」搜尋「編輯您帳戶的環境變數」，在「使用者變數」新增 `GithubSelfToken`、值貼上 token、按「確定」兩次，然後完全關掉 Claude app（含系統匣）再打開，回到對話說「token 設好了」，你再規劃一次。

3. **轉告**：把輸出開頭那段（`tell_owner`：會改什麼、改在哪裡，最後一句「如果同意，請在對話框輸入：同意 代碼」）**一字不改**貼給擁有者，等他回覆。

4. **執行**：擁有者的最新一則訊息正好是「同意 代碼」，才執行：

   ```bash
   cd D:/agents-neuron-hands && python install.py run --code K7QM
   ```

   照輸出最後的表格（執行環境、skill、記憶庫、GitHub 同步、Claude Code 接上、擷取模式、排程資料夾）逐項回報。有「失敗」時說原因，處理後從第 2 步重來（已完成的會自動略過）。過期、代碼用過、說「不是 同意 代碼」時，也從第 2 步重來。

5. **排程提煉任務**：用你的排程任務工具（Claude app Code 分頁的排程，不是 Dispatch）建立任務：名稱「Agents Neuron Hands 排程提煉」、工作資料夾、每小時一次、提示全部取自 `run` 輸出 JSON 的 `result.scheduled_task`（就是 docs/scheduled-distill.md 的提示，路徑已換好）；不要用略過權限模式。建立後立即執行一次，確認沒有卡在核准；沒有工作時回報 0 個是正常的。工具不能用時，把名稱、資料夾和提示交給擁有者，請他在 Code 分頁的排程裡建立。更新時任務已存在就不用重建；提示和現有任務不同時才更新它。`scheduled_task` 有 `replaces` 時（改名前的安裝），照 `note` 把舊的「ClaudeX 排程提煉」任務改成新的名稱、資料夾和提示；找不到舊任務就新建。

6. **最後確認**：請擁有者在 Code 分頁開一個**新**對話，資料夾選剛才的專案，隨便說一句話，等回答完回來說「好了」。然後：

   ```bash
   "$USERPROFILE/.neuron-hands/runtime/Scripts/python.exe" -I -m neuron_hands hook-status
   ```

   之後的 Agents Neuron Hands 指令改用輸出裡 `config.agent_call` 的開頭（見 neuron-hands-memory skill 的「執行方式」），就不會再跳出權限詢問。`config.mode` 是 `capture`、`events` 有剛才的 `SessionStart`、`UserPromptSubmit`、`Stop` 且 `status` 為 `ok`，就在第 4 步的表格後加一列「掛鉤觸發：正常」回報完成；沒有事件時請他確認是新對話、資料夾是清單裡的專案，再試一次。第 4 步的輸出有 `result.old_folders` 時，最後加一句「可以刪除的舊資料夾：…（確認新版正常後再自己刪）」；你不要刪。

## 卡住時

- 規劃或執行回「找不到這個 Claude Code 對話的紀錄檔」（transcript cannot be found）：請擁有者在這台電腦 Claude app 的 Code 分頁開一個新對話，把第一句安裝的話再說一次，你在新對話從第 2 步重來。不要改走終端機或別的方式。
- 細節與手動步驟見 docs/install.md；排程權限見 docs/scheduled-distill.md。
