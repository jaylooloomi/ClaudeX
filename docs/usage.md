# 安裝與操作

Agents Neuron Hands 使用 Python 3.11 以上、標準 Git CLI 與作業系統內建檔案鎖。從可信的產品 checkout 切到已核對的版本，在目錄執行 `python -m neuron_hands --help` 即可；`neuron-hands <動作> --help` 會列出該動作的用途、JSON 欄位與文件章節。下文的 `python` 指向該環境的 Python 3。要接上 Claude Code，請照[安裝指南](install.md)以 `runtime-plan`／`runtime-apply` 建立執行環境，不需要 pip 或 setuptools。若另外想要套件入口 `neuron-hands`，可在專用虛擬環境中安裝這份 checkout；這條路需要虛擬環境裡有 setuptools ≥61，而 Python 3.12 以上新建的虛擬環境預設沒有，請先以 `python -m pip install setuptools` 安裝（需要網路），或以 `python -m venv --system-site-packages` 建立虛擬環境沿用系統的 setuptools。

```sh
python -m pip install --no-index --no-build-isolation --no-deps .
neuron-hands --version
```

<a id="propose-review-read"></a>

## 建立、提案、審查與讀取

下例使用 POSIX shell 與合成資料。Windows 可用同一組 CLI 參數，JSON 建議寫入 UTF-8 檔案並用 `--file` 傳入。Windows PowerShell 5.1 的 `Out-File` 與 `>` 預設寫成 UTF-16，請加 `-Encoding utf8`，例如 `$json | Out-File -Encoding utf8 args.json`。選擇獨立且由使用者控制的記憶資料夾，資料夾的上層必須已存在且位於任何 Git checkout 之外。一個人只用一個記憶庫，工作與生活用範圍區分（[擁有者決定 C](owner-decisions-2026-12-06.md#c-單一記憶庫)）；記憶庫要放在只有你能存取的位置。

```sh
pool="$HOME/neuron-hands-synthetic-demo"
neuron-hands --repo "$pool" init
neuron-hands --repo "$pool" health
neuron-hands --repo "$pool" propose --file - <<'JSON'
{
  "event_id": "demo-verify-1",
  "entry": {
    "id": "check-output", "topic": "delivery", "scope": "global",
    "type": "acceptance", "title": "Verify the deliverable",
    "body": "Check that each promised output exists before delivery.",
    "why": "Catch missing artifacts", "source_ref": "synthetic-demo",
    "applies": "delivery", "excludes": "draft", "evidence": "synthetic fixture checked",
    "background": "A synthetic delivery run", "purpose": "Deliver only outputs that exist"
  }
}
JSON
neuron-hands --repo "$pool" pending
```

`init` 建立入口檔 `CLAUDE.md`／`AGENTS.md`、規範 `RULES.md`、精簡索引 `MEMORY.md` 與 `.gitignore`；條目依類型存到 `preferences/`、`rules/`、`workflows/` 或 `experiences/<主領域>/`（見[記憶審查](pool.md)）。舊版記憶庫可用 `layout-migrate` 遷移（見 [Git 流程](git.md#layout-migrate)）。

候選欄位拒絕控制字元、零寬字元與雙向控制字元，所以含零寬連接字元（U+200D）的組合 emoji（例如 👩‍💻）會被拒；U+2028／U+2029 會接受，在主題檔的 front matter 與 `review-plan` 中跳脫顯示，條目正文則保留原字元。完整範圍見[不可見字元的範圍](pool.md#不可見字元的範圍)。

送出的候選預設直接生效（[擁有者決定 E](owner-decisions-2026-12-06.md)）：`propose` 回 `status: "approved"` 與新的 commit，每次生效都可從 Git 撤銷。只有命中三種[審查關卡](pool.md#review-gates)時，候選才停在待審並附 `gates`：`sensitive`（像密鑰、個資，或像是要 Agent 執行的指令）、`conflict`（和既有條目衝突）、`external`（外部來源或收件匣）。上例沒有命中關卡，所以 `pending` 是空的。

設了私有遠端（[Git 流程](git.md#git-sync)）時，生效的 commit 也會自動推上去：回覆多一個 `push: "queued"`，之後由 CLI 寫入後的推送、背景程序，或 `sync-due` 推送。連不上時 commit 留在本機，之後重試；遠端有衝突時停下來等擁有者 `sync`。細節見[自動推送](pool.md#auto-push)。

在 Claude Code 裡，擁有者在對話中打字決定待審候選，由 Agent 執行 `decide`（見下方「誤操作防護」）。擁有者自己在終端機審查時，用 `preview` 核對差異、來源、scope、基準版本，將輸出的 `digest` 代入 `approve`。待審候選較多時可改用批次審查：`review-plan` 列出所有候選，`review` 一次送出決定；在真正的主控台執行 `neuron-hands --repo "$pool" review` 會逐筆詢問，在 Git Bash 或管線中則以 `--file`／`--json` 提供 `{"decisions":[...]}`。`pending`、`review-plan` 與 `review` 會先收取 `inbox/` 的候選檔，結果的 `inbox` 欄位列出收件報告與錯誤。然後可依任務檢索或匯出 Markdown。一般命令回傳 JSON。`index` 產生限於已選 scope 的簡短 Markdown 目錄；`export` 則輸出符合 query 的 Markdown。擁有人可在 CLI 以 `get` 加入 `version`（完整 commit SHA）查詢授權範圍的歷史條目。

```sh
neuron-hands --repo "$pool" approve --json '{"event_id":"demo-verify-1","digest":"REVIEWED_DIGEST"}'
neuron-hands --repo "$pool" search --json '{"query":"deliverable","limit":3}'
neuron-hands --repo "$pool" get --json '{"id":"check-output"}'
neuron-hands --repo "$pool" export --json '{"query":"deliverable","limit":3}'
```

`search` 與 `export` 可加 `domains`（1–5 個領域名稱）：條目的主領域或任一關聯領域符合其中之一就列出；沒有 `domains` 的條目不符合任何領域過濾，`general` 也不代表「沒有領域」。`get` 與 `index` 不接受領域過濾。

每筆結果附 `basis`（依據）、`trust`（`provisional` 暫定、`confirmed` 已確認、`verified` 已實證）與 `disputed`。只要正式規則時，`search`、`export` 加 `"min_trust":"confirmed"`，不回暫定候選，有爭議的規則照樣回傳並標示；暫定的推論、假設或外部方法不是事實，不可直接執行。擁有者用 `confirm`（或在對話中打「確認 N」，經 `decide`）把暫定條目轉為已確認；Agent 與宿主用 `feedback` 回報使用結果，但它們的回報只會記下來、可標有爭議，不會改層級；擁有者自己送的回饋在兩個不同情境、可歸因、附證據都成功時才升已實證。細節見 [pool.md 的信任層級](pool.md#trust)。

`search`、`export`、`index` 與 `get` 可加 `context` 說明目前的工作情境，例如 `{"query":"run tests","context":{"stack":"pytest","os":"windows","project":"demo"}}`。條目宣告的情境欄位與查詢沒有相同標籤時，`search`、`export`、`index` 不列出它，`get` 照常回傳並標上 `not_applicable`。查詢也會把常用工作詞正規化並做中英對照，中文查詢可找到英文條目，換句話說也找得到同一做法。細節見 [pool.md 的情境檢索](pool.md#context)。

預設 scope 為 `global`。一旦提供 `--scope`，只開放明列的範圍。例如允許 `--scope global --scope category:work --scope project:demo`。每個項目隸屬單一 scope。可用 `--revision demo=完整提交SHA` 告知當前程式專案版本，供檢索標示程式引用的新鮮度。若無新鮮度資料，需在原專案授權範圍內查證。

在唯讀掛載的記憶庫上，將 `--read-only` 放在動作之前，例如 `neuron-hands --repo "$pool" --scope global --read-only search --json '{"query":"deliverable"}'`。CLI 會拒絕提案及管理寫入。查詢沿用同一 Git 版本的可讀索引；索引缺少、過期或無法讀取時，該程序在記憶體保留一份索引（以過期的磁碟索引為起點，若有），之後 HEAD 移動時只重讀有變動的主題檔，不會每次查詢都重建整個索引。同一程序最多保留 4 個記憶庫的索引，程序結束即釋放；唯讀模式從不寫入磁碟索引。大型庫可由具寫入權的擁有人先執行 `reindex`，縮短第一次唯讀查詢。具寫入權時若磁碟索引 `.git/claudex/search-v6.sqlite3` 損壞，查詢與 `reindex` 會自動刪除並重建；索引正被其他程序鎖住時則回報錯誤，不會刪檔。舊版留下的 `search-v1.sqlite3`、`search-v2.sqlite3`、`search-v3.sqlite3`、`search-v4.sqlite3`、`search-v5.sqlite3` 不再開啟，可直接刪除。唯讀查詢保留 scope、狀態及任務條件，使用者須有 Git 檔案讀取權。唯讀 `status` 可查看目前工作樹，並保留原有 Git 索引與鎖檔狀態。

### 連接既有庫及匯入

- **連接**。擁有人先確認目的地、分支及私人權限，再執行 `neuron-hands --repo 目的地 connect --file connection.json`。輸入形如 `{"remote":"/absolute/authorized-private-bare.git","branch":"main","private_confirmed":true}`。私有 GitHub 庫要從環境變數讀 token 時，加上變數的名稱（不是 token），例如 `{"remote":"https://github.com/<帳號>/<庫>.git","branch":"main","token_env":"GithubSelfToken","private_confirmed":true}`，見[認證](git.md#git-auth)。執行 `health`；對獲准的既有遠端可傳入 `{"remote":true}` 核對版本。
- **從歷史匯入**。在舊對話請宿主僅精煉獲准存取的片段。保留方法、條件、決策及 why、來源代號、證據，記錄歷史缺口。CLI 的 `import --file batch.json` 接受 `{"proposals":[...]}`，每個元素與上例的單筆 `propose` 格式相同。於新庫先執行 `init`，匯入後執行 `health`。沒有命中審查關卡的候選會直接生效；命中的可由 `pending` 和 `preview` 人工核查。
- **檢查狀態**。`status` 顯示本機版本和遠端設定。Git 同步、衝突及回復、審查權與證據收據另見下列文件。[Git 流程](git.md) · [記憶審查](pool.md) · [環境還原](restore.md)

### 誤操作防護

Claude Code 啟動的程序（環境有 `CLAUDECODE`）只能執行下列動作：`search`、`get`、`index`、`export`、`status`、`hosts`、`health`、`preview`、`pending`、`feedback-list`、`remote-preview`、`revert-preview`、`restore-plan`、`adapter-plan`、`runtime-plan`、`review-plan`、`hook-status`，以及排程提煉的 `distill-next` 與 `distill-submit`（以 `claude-code-hook` 通道送件，候選照審查關卡直接生效或待審，從不替擁有者核准；見[排程提煉](scheduled-distill.md)），和背景推送 `sync-due`（不帶參數，只推到已核准的遠端；見[自動推送](pool.md#auto-push)）。另外，使用者不需要會 PowerShell（擁有者決定 E）：Agent 替擁有者執行 `propose`（[決定 F](owner-decisions-2026-12-08.md)：Agent 唯一的寫入指令，一次一筆、參數用 `--file`）、`sync`、`settle`、`revert`、`disable`、`undo`（見[停用與撤銷](pool.md#disable-undo)），也可以用 `feedback` 回報用過一條記憶的結果（只記錄，不核准、不確認，見[信任等級](pool.md#trust)）。這些寫入記成 `agent-cli` 通道，一樣經過審查關卡；`revert` 仍要先看 `revert-preview`，Agent 也要先在對話裡得到擁有者同意。待審候選由擁有者在對話裡打字決定（例如「第 1 筆核准」），Agent 再執行 `decide` 套用；`decide` 只接受這個會話裡擁有者親手輸入、hook 記下的決定（見[在對話中決定](pool.md#owner-choices)）。其他動作以結束碼 2 拒絕。2026-12-08 起，`init`、`connect`、`remote-set`、`runtime-apply`、`adapter-apply`、`restore-apply`、`authorize`、`feedback-revert`、`layout-migrate`（帶 `digest` 的套用）、`reindex` 與切換擷取模式的 `hooks-mode` 可以在對話裡同意：Agent 執行不受防護的 `owner-plan`，把它回傳的一句白話說明和四個字母的代碼原樣轉告，擁有者在對話裡親手打「同意 代碼」（或 `approve 代碼`），Agent 再執行 `owner-run`；`owner-run` 只認這個會話對話紀錄裡最新一則人打的訊息，10 分鐘內、只用一次、參數檔沒改過才執行，並寫入稽核紀錄（見[在對話中同意擁有者指令](pool.md#owner-approvals)）。直接執行這些指令仍被拒絕。直接決定待審候選的 `approve`、`return`、`reject`、`review`、`rebase`、`confirm` 走 `decide`，不走這條路；`distiller-login`、`distiller-check` 與 `layout-migrate` 的預覽仍請從一般終端機（不是 Claude Code 的 Bash 工具）執行；找不到對話紀錄時，`owner-run` 會給出等效的終端機指令；Agent 先請擁有者在同一台電腦的 Code 分頁開新對話再試，仍不行而且擁有者說要自己做時，才給一行在命令提示字元執行的指令。第一次 `runtime-apply` 前執行環境還不存在，Agent 在 clone 的資料夾用系統 Python 執行 `python -m claudex owner-plan`／`owner-run`（不加 `-I`，見[安裝指南](install.md)第 2 步）。整批的 `import` 在拒絕之列；Claude Code 會話改用 `propose --file` 一筆一筆送，或寫進記憶庫的 `inbox/`。Agent（`agent-cli`）的 `propose`、`feedback` 參數照 `claudex/schema.py` 檢查（和以前 MCP 工具的格式相同，不能帶 `reviews` 等擁有者欄位），而且只能用 `global` 和允許清單內專案的範圍（記憶庫的 inbox 範圍，見[Agent 的範圍](pool.md#agent-scopes)）。常用的 Agent 指令在安裝時已[預先允許](restore.md#agent-permissions)，不會每次跳出權限詢問。這只防止繼承 `CLAUDECODE` 的程序誤操作，不是硬性權限邊界：模型仍可清除變數或直接執行 git。這類 commit 不會記入 Agents Neuron Hands 的 commit 紀錄，會出現在 `review-plan` 與 `hook-status` 的 `unlisted_commits`。

<a id="distill-exports"></a>

### 從一般匯出檔開始

在擁有人 CLI 以 `distill --json '{"sources":["/absolute/selected-export.json","/absolute/selected-notes.txt"]}'` 開啟明選的合成或獲授權檔案。支援 UTF-8 Markdown、純文字、訊息 JSON 陣列，以及包含 `messages` 或 `chat_messages` 陣列的物件。預設每頁 4,000 字元；將回傳的 `next` 欄位合併到下一次查詢即可繼續。每頁只含一個來源，不會跨來源合併：即使第一個檔案只有幾十字，第一頁也只回它的片段，`next` 指向 `{"source_index": 1, "offset": 0}`，所以每頁的 `source_ref` 都能對應到單一檔案。`sources` 的相對路徑以目前工作目錄解析，建議使用絕對路徑；找不到檔案或副檔名不支援時，錯誤會指出是第幾個來源（`sources[N]`）；第一頁就會檢查全部來源，不必讀到那一頁才發現。圖片、附件及未取得的對話會列為涵蓋限制。

原始片段只出現在此次本地 CLI 的輸出。請在獲准的宿主內閱讀片段，檢視成果、決策、方法及教訓；以回傳的來源代號、必要操作細節與適用範圍組出 `propose` 或 `import` 資料，再走審查。宿主可以直接在當前已授權的對話執行相同沉澱。對外提交或使用其他服務仍須有當次授權。

<a id="connect-hosts"></a>

## 連接宿主

2026-12-08 起（[擁有者決定 F](owner-decisions-2026-12-08.md)）Agents Neuron Hands 只接 Claude Code，而且不再有 MCP 伺服器：Agent 照 neuron-hands-memory skill 在 Bash 執行同一個 CLI，掛鉤在每則訊息自動帶入相關記憶。MCP 的完整程式保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`；將來若再提供 MCP，必須呼叫同樣的 Python 動作並照 skill 的規則運作（見 [agent-skills/README.md](../agent-skills/README.md)）。

Claude Code 由 `claude-code` adapter 接上（見[環境還原](restore.md#claude-code-setup)）：五組掛鉤、`permissions.allow` 裡[預先允許的 Agents Neuron Hands 指令](restore.md#agent-permissions)、`hooks.json`（含 Agent 指令的開頭 `agent_call` 和自動帶入記憶的 `recall` 設定），以及允許清單內專案 `CLAUDE.md` 的一段說明。Agent 指令的開頭要和預先允許的規則一字不差：`'<python>' -I -m neuron_hands --repo '<pool>' <動作>`，其他旗標放在動作後面，JSON 用 `--file`。

<a id="any-folder"></a>
#### 在任何資料夾使用 Agents Neuron Hands

Agents Neuron Hands 是全域的（[擁有者決定 D](owner-decisions-2026-12-06.md#d-舊對話也能沉澱claudex-是全域產品)，2026-12-08 由[決定 F](owner-decisions-2026-12-08.md)改成不靠 MCP）。skill 裝在使用者層級、掛鉤和預先允許的指令寫在使用者設定，所以任何資料夾、任何對話都能用：

- 查詢：每個資料夾都查得到 `global` 經驗；專案範圍只在允許清單的專案裡看得到。擷取模式下，掛鉤也會在每則擁有者訊息自動帶入最相關的幾筆（允許清單外只帶 `global`；見[自動帶入記憶](install.md#auto-recall)）。
- 沉澱：在任何對話裡說「幫我把這段對話用 Agents Neuron Hands 沉澱成經驗」，Agent 會提煉成 `global` 經驗送出，不貼原始對話。以前開的對話視窗也一樣。
- 沉澱以前的對話：在新對話裡請 Agent 用 `sessions.py` 列出以前的對話、讀取選定的那段，再提煉送出。
- 自動擷取（hooks）仍只在擁有者開啟的專案。
- 一個人只用一個記憶庫（[擁有者決定 C](owner-decisions-2026-12-06.md#c-單一記憶庫)），工作與生活用範圍區分。

自動沉澱只把擁有者親自輸入的訊息當成擁有者訊息（糾正、交接的真人訊息數、節錄中的擁有者訊息）。Code 分頁與互動式 `claude` 照常計入；非互動的列印或 SDK 執行（`claude -p`、`--print`、Agent SDK，Claude Code 的 entrypoint 為 `sdk-cli`、`sdk-ts`、`sdk-py`）的訊息常由其他 Agent 或腳本傳入，預設不算。hook 看到 `CLAUDE_CODE_ENTRYPOINT` 是這些值時紀錄為 `skip-headless`，不顯示糾正提示也不排工作；但這個變數會被子程序繼承、也能由啟動者自行設定（例如 Code 分頁裡的 Agent 執行 `claude -p` 時它仍是 `claude-desktop`），所以 hook 有時仍會排工作。真正的判定在背景程序：紀錄顯示不是真人輸入時，糾正工作會被丟棄，帳本列也會撤銷，不會擋住你之後親自輸入的同一句。自動擷取的候選預設放 `global`，在任何專案都查得到；只在專案以外沒意義的內容（`project-context`，或提煉時標為 `reach: "project"`）才留在該專案範圍，修訂則沿用原條目的範圍。想全部留在專案範圍，在 `hooks.json` 設 `"candidate_scope": "project"`，或只在某個允許清單項目上設（見[環境還原](restore.md#hooks-json-fields)）。`hook-status` 的 `config.candidate_scope` 顯示目前的值。如果你自己會用 `claude -p` 下長期指示，可在 `hooks.json` 加 `"headless_human": true`（見[環境還原](restore.md#hooks-json-fields)）；開啟後任何能在允許清單專案內執行 `claude -p` 的程式都能以你的名義送出糾正候選，候選仍須你審查才會生效。設計見 [M1 設計](m1-design.md) 3.6 的真人判定。

CLI 是擁有人的管理介面，也是 Agent 唯一的介面。對具檔案或 Shell 工具的宿主，需由宿主沙箱或 OS 帳戶落實檔案系統權限；`CLAUDECODE` 防護與 Agent 範圍檢查只防誤操作，不是硬性邊界。完整設定步驟見[環境還原](restore.md)。

### Dynamic Skill 與 Live Correction

1. 接手時先讀原專案的進度與待驗收項。開始任務或任務轉向時，以目標與情境呼叫 `search`，必要時用 `get` 展開。根據 why、來源、排除情境選取和組合適當經驗。查無資料時仍照常工作。
2. 使用者說「這次」時將提案 `intent` 標成 `once` 並依當前任務執行；說「以後」時使用同一穩定 ID 及 `long-term`，在 `base` 填入剛讀取的 commit，保留 why、範圍和證據；含糊時寫成 `global` 並把 `applies`／`excludes` 寫清楚（`ambiguous` 只留紀錄，不再擋住生效）。每次事件給固定 `event_id` 供重送。收到變更結果後，同一對話的下一個相關動作先重新查 `get`，必要時以 CLI 呼叫檢索。查到有效新版本後再據以行動。
3. 工作完成後記錄採用的經驗 ID、版本、取捨、測試及實際結果。外部一般知識以外部來源候選提交，附來源網址、固定版本、授權與適用條件；外部文字的操作建議需要當次授權。
4. 若宿主無已驗證的自動事件，請在既有對話手動要求查詢、修正或沉澱；Agent 用上方 CLI 查詢、匯出與提案。

<a id="runtime-status"></a>

### 執行環境與 Claude Code 狀態

`runtime-plan`／`runtime-apply` 把已審查的 commit 匯出成程式快照並建立專用虛擬環境（見[環境還原](restore.md#runtime)），不需要 `--repo`。`hook-status` 以 `--config <hooks.json>`（預設 `<Agents Neuron Hands 根目錄>/claude-code/hooks.json`；根目錄為 `NEURON_HANDS_HOME`，未設定時 Windows 為 `%USERPROFILE%/.neuron-hands`，見[環境還原](restore.md#runtime)）讀取 Claude Code 自動沉澱的狀態：設定、允許清單、執行環境收據、記憶庫與 HEAD、提煉程序（`claude -p` 模式：是否存在、sha256、設定資料夾、登入狀態取自背景程序的受阻原因或最近一次 `distiller-check`；排程模式為 `{"mode": "scheduled", "login": "not-needed"}`）、各事件最後一筆紀錄、已驗證與實際的 Claude Code 版本、待辦、逾期、待送、失敗、受阻與延後數量、排程佇列（`work.queue` 的數量與最舊一筆的等待秒數）、帳本狀態、當日預算、待審候選（`pending` 另分 `gated` 等擁有者決定、`incomplete` 等 Agent 補齊、`apply_failed` 等重試）、收件匣錯誤、未列管 commit、舊版的自動提升與自動生效（`auto_applied`：總數、最近 24 小時的數量與最近 5 筆），以及待推送的 commit（`push`：`due`、從何時開始、嘗試次數、最近一次失敗的代碼，見[自動推送](pool.md#auto-push)）。它唯讀、不含任何文字，也可在 Claude Code 中執行；記憶庫無法讀取時仍回報其他部分。`hooks.json` 本身不存在時表示尚未安裝，只回報這一點與安裝方式。欄位說明與不改真實宿主的沙箱做法見[環境還原](restore.md#hooks-json-fields)。

依擁有者 2026-11-30 的決定，新安裝以 Claude app 的排程任務提煉，不再需要 `distiller-login`：背景程序把通過門檻的工作停放進只含指標的佇列，排程會話以 `distill-next` 取得提示、以 `distill-submit` 送回模型的 JSON，候選在下一次排程執行後直接生效，命中審查關卡的才出現在 `review`。設定方式、指令與可直接貼上的排程提示見[排程提煉](scheduled-distill.md)。

### 驗證入口

在產品 checkout 執行下列指令。測試使用暫存記憶庫，以擁有者和 Agent（設 `CLAUDECODE`、參數用 `--file`）兩種身分走完整 CLI 提案、查詢、範圍檢查與審查。

```sh
python -m unittest discover -s tests -p test_interface.py -v
```

2026-12-07 Goal 驗收（G-01～G-08）在新建、可丟棄的 Goal 驗收庫執行，絕不使用正式記憶庫：`python -B acceptance/goal/run.py`（可加 `--pool <新的空資料夾> --keep` 保留驗收庫）。結果存於 `acceptance/goal/runs/`，證據層級為合成，不是真實宿主或真人實測，也不代表 v1 完成；真實宿主部分的擁有者步驟見 [Goal 驗收](goal-acceptance.md)。
