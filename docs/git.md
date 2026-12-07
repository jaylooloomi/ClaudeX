# 個人 Git 記憶庫

每個工作或個人權限邊界使用獨立的本機記憶庫，由擁有者選擇是否連接私有遠端。需要 Python、標準 Git CLI 及一個與產品分開的資料目錄。在產品根目錄執行下列指令，或安裝套件後使用 `neuron-hands`。CLI 的 JSON 參數也可用 `--file path.json` 提供。本頁的寫入指令 `init`、`connect`、`remote-set`、`layout-migrate`（帶 `digest` 的套用）是擁有者指令：在 Claude Code 裡由 Agent 用 `owner-plan` 說明、擁有者在對話裡打「同意 代碼」後以 `owner-run` 執行（[在對話中同意擁有者指令](pool.md#owner-approvals)），擁有者不用開終端機；直接執行會被拒絕。只有 `layout-migrate` 的預覽還不在這條路上，仍要在 Claude Code 以外的終端機執行（只有 M1 之前的舊記憶庫需要）。Claude Code 啟動的程序（環境有 `CLAUDECODE`）可以執行 `status`、`health`、`remote-preview`、`revert-preview` 等唯讀動作，以及 Agent 替擁有者做的 `sync`、`sync-due`、`revert`（擁有者決定 E，見[安裝與操作](usage.md#誤操作防護)）。

<a id="git-init"></a>

## 初始化與健康檢查

以下 POSIX shell 範例請先把本機路徑改成自己的新目錄。初始化只接受空目錄或尚不存在的目錄。上層目錄必須已存在且位於其他 Git 工作樹以外。

```sh
python -m neuron_hands --repo /absolute/path/personal-pool init
python -m neuron_hands --repo /absolute/path/personal-pool health
python -m neuron_hands --repo /absolute/path/personal-pool status
```

`--repo` 指向一般 Git repo（有 `.git`、沒有 `.claudex-memory`）時，錯誤會寫「this folder is a Git repository but not an Agents Neuron Hands memory repository (no .claudex-memory marker); check --repo」；這時不提示 `init`，因為在既有 checkout 裡 `init` 會被拒為巢狀。資料夾不存在或沒有 Git 資料時則提示「run init to create one, or check --repo」。

初始化建立 main 分支與第一個 commit：含庫身分識別碼的 `.claudex-memory`、入口檔 `CLAUDE.md` 與 `AGENTS.md`（內容相同）、規範 `RULES.md`、精簡索引 `MEMORY.md`，以及列出 `inbox/` 的 `.gitignore`。`preferences/`、`rules/`、`workflows/`、`experiences/` 與 `inbox/` 只建在磁碟上；Git 不記錄空資料夾，第一筆條目寫入後才出現在版本中。私有設定 `.git/claudex/config.json`（目前只有 `inbox_scopes`，預設 `["global"]`）與 commit 紀錄 `.git/claudex/commits.jsonl` 不進 Git。新建與連接先在同一檔案系統暫存，驗證完成才移入目的地。重跑會報告 `changed: false`。候選、授權、快取及寫入鎖均位於本機 Git 管理目錄。其他 Agent 透過配置給它們的 MCP 共用此工作副本；同一 OS 帳號底下具有完整檔案權限的其他程式仍能存取檔案。各帳號及企業邊界須由 OS 權限分隔。

`health` 檢查庫身分、乾淨的工作樹、正式 Markdown 讀取及待審儲存區的實際寫入／讀回。建立下游候選的功能有獨立的收件流程測試。配置遠端後，加上 `--json '{"remote":true}'` 可核對遠端分支是否真的指向目前 commit。保留的工作樹修改、無法讀寫或遠端不一致時 CLI 傳回非零狀態。

<a id="git-sync"></a>

## 配置與同步

需要遠端時，先由擁有者確認該儲存庫的可見性、權限、完整版本歷史及資料邊界。公開產品 repo 與私人記憶 repo 分開。Agents Neuron Hands 使用標準 Git 傳輸，保留 SSH host key 與 HTTPS TLS 檢查。認證由 OS 管理的 Git credential helper 或 SSH agent 提供；HTTPS 遠端也可以改從一個環境變數讀 token（`token_env`，見[認證](#git-auth)）。在 CLI、設定檔及遠端 URL 中只填目的地，`token_env` 只填環境變數的名稱。

```sh
python -m neuron_hands --repo /absolute/path/personal-pool remote-preview \
  --json '{"remote":"/absolute/path/private-backup.git","branch":"main"}'
```

將預覽回傳的 `expected_head`、`expected_old`、`remote` 及 `branch` 複製到本機 JSON 檔案，加上 `"private_confirmed": true` 後套用。變更只影響本機目的地設定。同一個網址或路徑必須在明確要求 push 時再提供一次。

```sh
python -m neuron_hands --repo /absolute/path/personal-pool remote-set --file approved-remote.json
python -m neuron_hands --repo /absolute/path/personal-pool sync
python -m neuron_hands --repo /absolute/path/personal-pool sync \
  --json '{"push":true,"expected_remote":"/absolute/path/private-backup.git"}'
```

沒有遠端時，`sync` 只報告本機版本。有遠端時會 fetch，檢查識別碼及歷史，再快轉或合併可判斷為獨立的變更。合併不使用 `git merge`：以 `git merge-tree --write-tree` 計算合併樹，只有 `MEMORY.md` 是唯一衝突時才接受，再以合併後的主題檔重新產生 `MEMORY.md`，用 `commit-tree` 建立有兩個父版本的 commit 後快轉；失敗時工作目錄與 HEAD 都不變。取得與接受的樹只能含記憶庫的已知位置：入口與規範檔、`MEMORY.md`、`.gitignore`、`preferences/`、`rules/`、`workflows/`、`experiences/<領域>/` 的主題檔、舊的 `memory/` 與 `rules/` 底下的任何檔案，以及 `skills/`、`manifests/`、`adapters/`、`setup/`。推送會檢查送出的歷史版本是否含未核准的檔案位置。此限制無法辨認所有寫進合法 Markdown 或 Skill 的敏感資料，擁有者需在提交前審查內容。一般 push 完成後另讀遠端 SHA，只有與本機 SHA 相同才報告已同步。離線、遠端拒絕或新的競爭寫入都會保留本機 commit。恢復連線時可重跑同一批次。

設好遠端之後，新的 commit 會自動推送（[擁有者決定 E](owner-decisions-2026-12-06.md)）：寫入動作只留下 `.git/claudex/push-due.json` 標記，之後由背景程序、MCP 另開的子程序或 `sync-due` 用同樣的 `sync` 規則推送。失敗時保留標記與本機 commit，只記代碼；合併被拒時不自動重試，等擁有者用 `sync` 處理，手動推送成功後標記也一併清掉。見[自動推送](pool.md#auto-push)。

遠端必須是空的 repo，或已經是同一個記憶庫：在 GitHub、Forgejo 新建 repo 時不要勾 README、.gitignore 或 License。遠端分支沒有 `.claudex-memory` 時，`connect` 與 `sync` 會回報「the remote branch … is not an Agents Neuron Hands memory pool」並且不做任何變更。

在另一台裝置上選擇一個新路徑以連接同一個庫。另可使用獲授權的 `ssh://`、SSH 的 `git@host:path` 或 `https://` 目的地。私有性是擁有者確認的前提，Git 傳輸本身無法證明主機權限或加密狀態。

```sh
python -m neuron_hands --repo /absolute/path/second-pool connect \
  --json '{"remote":"/absolute/path/private-backup.git","branch":"main","private_confirmed":true}'
python -m neuron_hands --repo /absolute/path/second-pool health --json '{"remote":true}'
```

<a id="git-auth"></a>

## 認證：credential helper、SSH agent 或環境變數

預設不需要設定什麼：HTTPS 遠端由 OS 的 Git credential helper（Windows 是 Git Credential Manager）提供帳密，SSH 遠端由 SSH agent 提供金鑰。Agents Neuron Hands 執行 Git 時關掉終端機提示，所以用 credential helper 時，第一次登入要在 Claude Code 以外的終端機自己跑一次 `git ls-remote <遠端網址>`，讓登入視窗出現。不想開終端機時改用下面的環境變數：設變數用 Windows 的視窗，其餘由 Claude 在對話裡請你同意後設定。

不想把 token 存進 credential manager，或第二台電腦（例如公司電腦）不方便登入時，可以讓記憶庫在**每次**連到遠端時從一個環境變數讀 token：

1. 在 GitHub 建一個 fine-grained personal access token：Repository access 只選記憶庫那一個 repo（例如 `jaylooloomi/agents-neuron-hands-memory`），權限只給 **Contents: Read and write**（Metadata: Read 會自動帶上）。其他權限都不要給。
2. 把 token 存成**使用者環境變數**，名稱自己取，例如 `GithubSelfToken`：按「開始」搜尋「編輯您帳戶的環境變數」，在「使用者變數」按「新增」，名稱填 `GithubSelfToken`、值貼上 token，按「確定」兩次。這一步由擁有者自己在視窗裡做，不經過對話，也不要用指令設（指令列與殼層歷史檔會以純文字留下 token）。token 只放在這裡，不要貼進對話、JSON 檔或遠端網址。
3. **完全關掉 Claude app 再打開**（系統匣也要結束）。環境變數只有在程序啟動時讀進來；hooks、MCP 與排程任務都是 Claude app 啟動的程序，舊的程序看不到新變數。一般終端機也要重開。
4. 在 `remote-preview`／`remote-set` 或 `connect` 的 JSON 加上 `"token_env": "GithubSelfToken"`（變數的**名稱**）。在 Claude Code 裡由 Claude 寫好 JSON、用 `owner-plan` 說明（說明會寫「用環境變數 GithubSelfToken 裡的 token 登入（只記名稱，不記 token）」），擁有者打「同意 代碼」後執行。

```json
{"remote": "https://github.com/jaylooloomi/agents-neuron-hands-memory.git", "branch": "main", "token_env": "GithubSelfToken"}
```

規則與行為：

- `remote.json`（`.git/claudex/remote.json`）只存名稱：`{"remote": "...", "branch": "main", "token_env": "GithubSelfToken"}`。token 不會出現在命令列、檔案、磁碟上的 Git 設定、`remote.json`、紀錄或錯誤訊息裡。
- 名稱必須是英文字母或底線開頭、只含英數與底線、最多 64 字元；不能以 `GIT_` 開頭（Agents Neuron Hands 執行 Git 前會清掉 `GIT_*` 變數）。看起來像 token 本身的值（`ghp_`、`github_pat_` 開頭、32 字元以上的十六進位，或 30 字元以上同時有大寫、小寫和數字）會被拒絕，名稱請取短一點，錯誤訊息不會重複你填的內容。只能搭配 `https://` 遠端。
- 每次 fetch、push、`ls-remote`（`sync`、`sync-due`、`health` 的遠端核對、`connect` 的下載）都會在當下讀這個變數，並只對那一次 Git 指令加上 `-c credential.helper= -c credential.https://<遠端主機>.helper=!f() {...}; f`：先清掉繼承的 helper（不問 credential manager，也不會把 token 存進去），再只對核准遠端的 https 網址設一個只回應 `get` 的 helper 從變數讀 token（使用者名稱 `x-access-token`）。helper 自己也會核對 Git 問的 `protocol=https` 與主機，和核准遠端不同時（例如被轉址到別的主機，或 proxy 要登入）什麼都不回，token 只會送到核准的主機。Windows 上由 Git for Windows 的 sh 執行，Linux 一樣。
- 變數不存在或是空的時，立刻失敗並說出變數名稱：「環境變數 GithubSelfToken 未設定或是空的 (environment variable GithubSelfToken is not set or is empty)」，不會連線。背景推送（`sync-due`）把它記成代碼 `token-env`，和離線一樣保留標記與本機 commit、依間隔重試，不會讓 hooks 出錯。
- 背景推送的程序（hooks 的 worker、MCP `propose` 啟動的 `sync-due`）用白名單環境執行，只額外帶上 `token_env` 指定的那一個變數；worker 交給蒸餾 `claude -p` 的環境仍是原本的白名單，不含 token。Claude app 要在設定變數之後啟動，背景程序才拿得到。
- `status` 與 `remote-preview` 顯示 `token_env`（名稱）和 `token_env_set`（現在有沒有設定，`true`／`false`），從不顯示值。
- 清除：`remote-preview` 傳 `"token_env": null`，再照預覽 `remote-set`，之後回到 credential manager／SSH agent。`remote-preview` 沒有帶 `token_env` 時，同一個遠端沿用原本的名稱；這時 `remote-set` 要把預覽回傳的 `token_env` 一起送回（整個預覽物件原樣送回即可），否則會被拒；換到別的遠端則不沿用，token 不會跟著送到另一台主機。
- token 過期或換新時，只要更新環境變數的值並重開 Claude app，不必改 Agents Neuron Hands 的設定。

<a id="git-revert"></a>

## 衝突與回復

同一 topic 檔案兩端都變動時，CLI 保留兩版，回報 base、本機與遠端三個 commit 以及檔名。不同檔名中的相同穩定 ID、相同範圍與標題、交叉連結／取代關係也會停在審查；跨檔文字語意仍由擁有者判斷。查閱差異可在記憶庫執行 `git diff BASE LOCAL -- <path>` 和 `git diff BASE REMOTE -- <path>`。若擁有者確定如何整合，可用標準 Git 合併、解決差異、檢查與提交，回到乾淨的工作樹後重跑 `sync`。本機未提交變更會列出檔名，Agents Neuron Hands 不會代為丟棄。

要將記憶內容回復為特定舊版本，先以 `revert-preview` 和完整 commit SHA 取得差異及待核准摘要，把回傳的 JSON 供 `revert` 使用。只要復原一條條目時，用 `undo` 比較單純，見[停用與撤銷](pool.md#disable-undo)。

```sh
python -m neuron_hands --repo /absolute/path/personal-pool revert-preview --json '{"version":"FULL_COMMIT_SHA"}'
python -m neuron_hands --repo /absolute/path/personal-pool revert --file reviewed-snapshot.json
```

回復會在目前分支產生新的 commit。先前歷史仍可查詢，撤銷無法抹除歷史中的資料。選定內容已符合目前樹時不會新增提交。回復到相同版本的新快照和取得授權的環境還原可分開執行。

<a id="layout-migrate"></a>

## 版面遷移

M1 之前的記憶庫把規則類放在 `rules/`、其餘放在 `memory/`。`layout-migrate` 把條目搬到新目錄（見[記憶審查](pool.md)），補上入口、規範檔與 `.gitignore` 的 `inbox/`，並重新產生 `MEMORY.md`，全部在一個 commit 中完成；commit 訊息附每條條目的舊路徑到新路徑對照表。

```sh
python -m neuron_hands --repo /absolute/path/personal-pool --read-only layout-migrate
python -m neuron_hands --repo /absolute/path/personal-pool layout-migrate --digest REVIEWED_DIGEST
```

不帶 `--digest` 是預覽：列出每條條目的舊路徑、新路徑、受影響檔案與 `digest`；`entries` 也列出已在正確位置的條目（`from` 等於 `to`），真正要搬的條目數看 `moves`，已遷移過的記憶庫是 `moves: 0`、`files` 為空。預覽不寫任何 Git 物件或檔案，所以可在 `--read-only` 下執行；但它不在 `CLAUDECODE` 允許的動作之列，預覽仍要在 Claude Code 以外的終端機執行。核對後帶入同一份 `digest` 套用（在 Claude Code 裡用 `owner-plan` 的 `{"action":"layout-migrate","args":{"digest":"…"}}`，擁有者打「同意 代碼」後 `owner-run`）；
記憶庫在預覽後有變動時摘要不符，需重新預覽。重跑沒有變更時不建 commit。套用時也刪除不再使用的舊搜尋索引 `.git/claudex/search-v1.sqlite3`。尚未遷移的條目仍可查詢，並會在下一次核准時移到新目錄。

## Agents Neuron Hands 自己的 commit

核准、回饋、自動提升、回復、同步取得與合併、版面遷移與初始化建立的 commit 都記入 `.git/claudex/commits.jsonl`。手動提交、其他工具或 Agent 直接執行 git 產生的 commit 不在紀錄中；`review-plan` 與 `hook-status` 會把動到記憶目錄的這類 commit 列為 `unlisted_commits`，Claude Code 的新鮮度通知也不採用它們帶來的條目。紀錄只在本機；另一台裝置上的手動 commit 經同步取得後記為已取得，只在原裝置列出。

## 可重現的實測

```sh
python -B -m unittest discover -s tests -p test_repository.py -v
```

2026-11-28 Dot Linux VM，Git 2.56.1。測試建立獨立暫存目錄、合成條目、兩個工作副本及本機 bare remote。12 個測試在 1.789 秒通過，含真正的 CLI 子程序。驗收條件和證據保存在 `tests/test_repository.py` 的具名案例中。

| 實測輸入／操作 | 預期與實際結果 |
|---|---|
| 新建、重跑、離線新增 | 已核准本機 commit 保留；重跑不多一個 commit |
| CLI 預覽、設定、push、另一目錄連接、比對與重跑 | 根 commit 相同，健康檢查核對遠端 SHA；第二次連接沒有改動 |
| 兩個工作副本在離線期間各改獨立 topic，恢復本機路徑後同步 | 自動整合，合併 commit 有兩個原父版本；兩端再同步得到相同 SHA |
| 本機 bare remote 的獨立 bare 備份，再從備份還原 | 新工作副本取回同一 SHA 和兩份合成內容，待審檔留在來源機器 |
| 同 topic 競爭、不同 topic 同 ID、工作樹有修改 | 保留兩版 SHA 或本機未提交文字；不自動覆蓋 |
| 遠端拒絕、離線、無效 URL、目的地被重新導向或不同庫身分 | CLI／核心回報失敗，明確禁止不安全的傳輸，原工作副本保留 |
| 送出歷史含已刪除的不受管理檔案 | 整批拒絕，遠端 commit 不變 |
| 過時的回復批准、有效的回復及重跑 | 過時摘要失敗，有效快照保留中間版本且可讀取；符合時零額外提交 |
| 第二個寫入者、持鎖程序中斷、建立途中失敗 | 鎖競爭可重試，程序退出後解除；失敗連接不留下半安裝目錄 |

此處實測的是 Linux、本機路徑、標準 Git 與本機 bare 備份。SSH／HTTPS 做了輸入驗證，未登入遠端實測。私有 GitHub、私有 Forgejo 的認證／同步、自架主機本身的備份還原、Windows 及 macOS 需在獲授權的對應環境另驗。
