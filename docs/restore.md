# 還原與宿主接入

還原由記憶庫擁有者發起：Claude Code 啟動的程序（環境有 `CLAUDECODE`）可以執行 `hosts`、`restore-plan`、`adapter-plan`、`runtime-plan` 等預覽；直接執行 `restore-apply`、`adapter-apply`、`runtime-apply`、`distiller-login` 與 `distiller-check` 會以結束碼 2 拒絕（排程提煉的 `distill-next`、`distill-submit` 例外，見[排程提煉](scheduled-distill.md)）。其中 `restore-apply`、`adapter-apply`、`runtime-apply` 由 Agent 用 `owner-plan` 說明、擁有者在對話裡打「同意 代碼」後以 `owner-run` 執行，擁有者不用開終端機（[在對話中同意擁有者指令](pool.md#owner-approvals)）；`distiller-login`、`distiller-check` 不在這條路上，排程提煉也用不到它們。選擇完整 Git commit，預覽目的地、來源、版本、雜湊、相容條件及待處理差異，再以同一份輸入和 `plan_id` 套用。記憶和規則由指定的私人／本機 Git checkout 提供。Skill 與套件可還原到一個獨立環境。宿主路徑另由擁有者選定。

<a id="restore-cli-example"></a>

## 從 CLI 重現合成範例

以下 Bash / Python 指令從產品 repo 根目錄執行。Python 3.11+ 與 Git 必須可用。範例只會建立新的臨時目錄，內含記憶庫、套件來源、安裝目的地和私人收據。主機版本 `1.2` 是測試輸入。

```sh
demo_dir=$(mktemp -d)
python -m neuron_hands --repo "$demo_dir/memory" init
cp -R examples/restore/memory/. "$demo_dir/memory/"
cp -R examples/restore/artifacts "$demo_dir/artifacts"
git -C "$demo_dir/memory" add -- skills manifests
git -C "$demo_dir/memory" -c user.name=Synthetic -c user.email=demo@synthetic.invalid commit -qm 'Synthetic approved environment'
python - "$demo_dir" <<'PY'
import json, pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1]).resolve()
repo = root / "memory"
rev = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
args = {"revision": rev, "destination": str(root/"env"), "artifacts": str(root/"artifacts"),
        "host": "codex", "host_version": "1.2", "state": str(root/"state")}
def call(action, inputs):
    p = subprocess.run([sys.executable, "-m", "neuron_hands", "--repo", str(repo), action, "--file", "-"],
                       input=json.dumps(inputs), text=True, capture_output=True, check=True)
    return json.loads(p.stdout)
for run in (1, 2):
    plan = call("restore-plan", args)
    print("Preview", [(row["destination"], row["status"]) for row in plan["items"]])
    result = call("restore-apply", dict(args, plan_id=plan["plan_id"]))
    print("Run", run, result["installed"])
PY
```

Windows 通常只有 `python`（或 `py -3`）；macOS 與部分 Linux 只有 `python3`，請把上面的 `python` 換成 `python3`。

第一次安裝 `skills/check-delivery/SKILL.md` 與 `packages/checklist/checks.json`，第二次兩者皆為 `satisfied`。實際作業請先閱讀 preview，再執行 apply。輸出欄位 `ok` 表示整次是否成功。部分成功或阻塞的退出碼為 1，仍可讀到每項狀態與已安裝清單。

## Manifest 與可復原性

使用 `manifests/dependencies.yaml`。首版讀取 YAML 1.2 的 JSON 子集，範本在 [合成 manifest](../examples/restore/memory/manifests/dependencies.yaml)。每個檔案一筆，依賴以先列出的 ID 指定。自寫 Skill 和附檔放在版本化 `skills/`。第三方套件從擁有者選定的本機 `artifacts` 目錄取得，依 manifest 逐檔安裝至 `packages/<名稱>/`。同套件的多個檔案使用不同 ID。這個 provider 可部署已備妥的檔案型套件，沒有網路下載、封裝管理器或執行安裝 script 的步驟。

| 欄位 | 契約 |
| --- | --- |
| `id`, `kind`, `source`, `destination` | 穩定 ID、`skill` 或 `package`、相對來源、專用目的地內的相對路徑。每個 ID、目的地唯一。 |
| `version`, `sha256` | 固定數字版本或完整 commit，以及檔案內容 SHA-256。每檔上限 16 MiB。在 `core.autocrlf` 下撰寫的 Skill：Git 存的是 LF，若 `sha256` 是 CRLF 工作檔的雜湊，也視為相符並安裝 CRLF 版本；其他內容差異仍是 `hash-mismatch`。 |
| `os`, `arch`, `hosts` | OS／架構清單，可明示 `any`。架構名稱不分大小寫，並視為同一架構：`x86_64`＝`amd64`＝`x64`（Windows 回報 `AMD64`）、`arm64`＝`aarch64`、`x86`＝`i386`～`i686`。宿主對應含端點的 `min` 與 `max` 數字版本。缺資料、未知版本及 pre-release 均需審查。 |
| `approved`, `login_required`, `requires` | 必須明示核准，需登入的項目停下。相依項目失敗時，後續項目也會停下。 |

CLI 比對 VM 實際 OS、CPU 與擁有者輸入的目標宿主版本。可先從 `hosts` 核對能取得的版本；GUI 或預覽版缺少可驗證版本時，維持未驗。上例的合成版本只用來測試比對機制。新來源、新 commit、權限、雜湊、配置、執行目的地或現有檔案一旦變更，就需要重新預覽。包在同一份已核准 manifest 的操作，會依項目逐一報告。

備份、收據、安裝日誌皆放在 `state` 指定的私人目錄。預設為 Agents Neuron Hands 根目錄下的 `restore`（根目錄見[執行環境](#runtime)）。安裝目的地與 state 皆置於 Git 之外。備份可能含擁有者原有的宿主設定，請依該環境的私人資料規則保管。產品以原子替換寫檔，套用前重新檢查目的地，安裝後重算雜湊。使用同一 state 的安裝程序共用鎖。收據以正規化後的路徑為鍵，Windows 上同一檔案換大小寫或斜線寫法仍找得到同一張收據。此規則之前的收據以當時的寫法為鍵，只有同一寫法找得到；下次以該寫法套用時會改寫到正規化鍵並刪除舊檔，之後任何寫法都找得到。部分失敗後重新預覽並重跑，已相符項目直接跳過。保留手動編輯的目的檔；請自行比較及解決 `local-changes`。若需回復，選舊的 Git commit 重新預覽或從日誌指出的 backup 取回確認過的原檔。收據記下每個還原檔案、其目的地與記憶庫身分（`.claudex-memory`）；選舊 commit 預覽時，收據顯示由同一記憶庫較新版本裝入、舊 manifest 已不列的檔案會列為 `orphan:<路徑>`：內容與收據相符者為 `remove`，套用時先備份再刪除檔案及變空的資料夾（結果列於 `removed`）；已被修改者為 `local-changes`，保留待擁有者處理。其他記憶庫還原到同一目的地的檔案不會列出，也不會刪除。此規則之前寫下的收據沒有記錄檔案路徑或記憶庫身分，這類檔案不會列出。

<a id="host-setup"></a>

## 設定宿主

`hosts` 查可見的可執行檔與常見 GUI 安裝路徑，回傳 OS、架構、已知版本及待驗證能力，不需要 `--repo`。PATH 查找略過目前目錄與相對路徑。Claude Code 的偵測包含 PATH 上的 `claude`、Desktop 的 MSIX 套件、WindowsApps 的 `claude-desktop` 別名，以及 `Claude-Data/claude_*/claude-code/<版本>/<build>/claude.exe` 的每個內建版本（舊的在前，最後一筆最新）；只讀名稱，不執行任何程式。

2026-12-08 起（[擁有者決定 F](owner-decisions-2026-12-08.md)），`adapter-plan`／`adapter-apply` 只接 `claude-code`（見下方 [Claude Code](#claude-code-setup)）。Codex、Claude 桌面聊天與 Antigravity 的 MCP 設定隨 MCP 伺服器一起移除，給其他 `host` 會回 `unsupported host: the adapter serves claude-code only`；完整程式保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`。其他 Agent 工具改讀 `%USERPROFILE%\.agents\skills` 裡的 skill，照 skill 執行同一個 CLI。

<a id="runtime"></a>

## 執行環境

Claude Code 的 hooks 與 Agent 執行的 Agents Neuron Hands 指令由專用執行環境啟動，不直接指向開發中的 checkout。先在 checkout 中以系統 Python 預覽並套用（在 Claude Code 裡：Agent 在 checkout 資料夾用系統 Python 跑 `python -m neuron_hands runtime-plan`，再用同樣的 `python -m neuron_hands owner-plan`／`owner-run` 讓擁有者在對話裡同意 `runtime-apply`；不加 `-I`，否則找不到 checkout 裡的 `neuron_hands`）：


```sh
python -m neuron_hands runtime-plan --commit FULL_REVIEWED_SHA
python -m neuron_hands runtime-apply --commit FULL_REVIEWED_SHA --plan-id REVIEWED_PLAN_ID
```

可加 `--checkout`（預設為目前產品）與 `--root`（預設為 Agents Neuron Hands 根目錄：有設定 `NEURON_HANDS_HOME` 時用它；否則 Windows 為 `%USERPROFILE%/.neuron-hands`，其他系統為 `XDG_STATE_HOME/neuron-hands` 或 `~/.local/state/neuron-hands`）。不用 `%LOCALAPPDATA%`：Claude Desktop 是 MSIX 套件，它啟動的 Claude Code、hooks 與 Bash 工具寫入 `%LOCALAPPDATA%` 會被導向套件資料夾，與一般終端機看到的不同。根目錄位於 `%LOCALAPPDATA%/Packages` 內會被拒絕；在 Windows 上位於 `%LOCALAPPDATA%` 其他位置時，計畫以 `warnings` 提醒。套用以 `git -c core.autocrlf=false archive` 把該 commit 匯出成 `<root>/product/<commit>`，以 `python -m venv --without-pip` 建立 `<root>/runtime`，寫入指向快照的 `neuron_hands.pth`，再從狀態資料夾以 `-I` 確認匯入位置在快照內，並在快照寫入 `neuron_hands/_origin.json`（原始 checkout 與 commit）。收據記錄 commit、tree、`.pth` 摘要與逐檔摘要；不需要網路、pip 或 setuptools。產品目錄的檢查（拒絕把狀態、目標或記憶庫放進產品）同時涵蓋快照與它來自的 checkout。`--root` 與 checkout、執行中的 Agents Neuron Hands 產品或記憶庫重疊時，錯誤會說明是哪一個、怎麼重疊，例如「the root is inside the checkout」或「the root contains the memory repository」，不回顯路徑；換一個不在這些資料夾裡、也不包住它們的 `--root` 即可。

<a id="claude-code-setup"></a>

## Claude Code

`claude-code` 宿主以執行環境的直譯器執行 `adapter-plan`／`adapter-apply`；有執行環境收據時，啟動指令必須是收據中的直譯器。沿用上方的 `plan_id`、狀態鎖、備份、意圖與最終收據。`adapter-plan` 是唯讀的，Agent 可以在 Claude Code 裡代跑；`adapter-apply` 會改 `settings.json`，所以要擁有者同意：Agent 把加了 `plan_id` 的 JSON 交給 `owner-plan`（`{"action":"adapter-apply","file":"…"}`），把一句白話說明和代碼轉告擁有者，擁有者在對話裡打「同意 代碼」後 Agent 執行 `owner-run`（2026-12-08，[在對話中同意擁有者指令](pool.md#owner-approvals)）。`owner-plan` 會先重跑一次 `adapter-plan`，計畫變了就先拒絕，不會去問擁有者。這樣[擁有者決定 E](owner-decisions-2026-12-06.md)「不需要 PowerShell」在安裝、升級與改設定時也成立。

```json
{
  "host": "claude-code",
  "config": "C:/Users/me/.claude/settings.json",
  "allowlist": [{"root": "D:/projects/my-app", "scope": "project:my-app"}],
  "claude": "C:/absolute/path/to/claude.exe",
  "code_version": "2.1.335",
  "distill_mode": "scheduled"
}
```

新安裝請照[安裝指南](install.md)的順序做，並保留 `"distill_mode": "scheduled"`：省略它時，第一次安裝會設成需要另外登入的 `claude -p` 提煉程序。

`mcp_scope` 已移除（決定 F），給了會被拒絕。選填 `root`（預設為 Agents Neuron Hands 根目錄，檢查同上）、`distill_mode`（`scheduled` 或 `claude-p`，見下方[提煉程序](#distiller)）、`code_version`、`claude_json`（預設 `~/.claude.json`，只讀取，用來找以前登記的 Agents Neuron Hands MCP）、`read_only`、`remove`。計畫拒絕位於記憶庫、產品或狀態資料夾內的目標，拒絕與這些資料夾重疊、位於 `~/.claude` 底下或 scope 不是 `project:*` 的允許清單根目錄。項目：

| 項目 | 內容 |
| --- | --- |
| `hooks-json` | 寫入 `<root>/claude-code/hooks.json`：第一次套用時 `mode` 為 `probe`，之後保留既有的 `probe` 或 `capture` 與未知欄位；設定 `repo`、`allowlist`、`state_dir`、`runtime`、`agent_call`（Agent 指令的兩個開頭，見[預先允許的 Agent 指令](#agent-permissions)），沒有 `recall` 時寫入預設的 `{"limit": 3, "max_chars": 1200}`（擁有者改過的值保留），移除舊的 `mcp_scope`；`distill_mode` 為 `scheduled`（或已存的模式為 `scheduled` 且未給 `distill_mode`）時 `distiller` 寫成 `{"mode": "scheduled"}`，不釘選 claude；否則給了 `claude` 時另寫 `distiller` 區段（執行檔、sha256、版本、設定資料夾、工作與暫存目錄；`distill_mode` 為 `claude-p` 時加上 `mode`）；給了 `code_version`（Code 分頁回報的 claude 版本，例如 `2.1.309`；不是提煉程序的版本）時寫入 `verified_version`。Code 分頁回報的版本與它不同時，`hook-status` 顯示 `mismatch`，capture 模式的 hook 紀錄 `version-mismatch`。升級 claude 後以新執行檔重跑 `adapter-plan`／`adapter-apply` 只重新釘選提煉程序，`verified_version` 不變；Code 分頁升級並重跑探測清單後，再以新的 `code_version` 重跑一次。 |
| `inbox-scopes` | 把每個允許清單的專案範圍加入記憶庫 `.git/claudex/config.json` 的 `inbox_scopes`。 |
| `guide:<scope>` | 在專案的 `CLAUDE.md` 寫入 Agents Neuron Hands 區塊（記憶庫路徑、先讀 `<記憶庫>/RULES.md`、專案範圍），其他位元組不變。 |
| `mcp` 或 `mcp:<scope>`（只會移除） | 決定 F：給了 `claude` 時，找出以前登記的 Agents Neuron Hands MCP（使用者範圍的 `claudex` 項目，或收據記錄過、裝在專案本機範圍的項目），列成 `action: remove`，套用時執行 `claude mcp remove --scope <範圍> claudex`，和其他項目同一次同意。名為 `claudex` 但啟動參數不是 Agents Neuron Hands 的項目、又沒有收據時不動。收據只存先前的項目，從不複製 `~/.claude.json`；移除失敗時以 `add-json` 放回。 |
| `hooks` | 在 `settings.json` 的 SessionStart、UserPromptSubmit、Stop、PreCompact、SessionEnd 各加一組只含 Agents Neuron Hands 指令的群組：`'<python>' -I -X utf8 -m neuron_hands.hook --config '<hooks.json>' --event <事件>`。以 JSON 位置插入，其他位元組（含 CRLF）不變；同一個項目也把[預先允許的 Agent 指令](#agent-permissions)加到 `permissions.allow` 最後（擁有者原有的規則不動、順序不變；舊的 Agents Neuron Hands 規則換成新的）。寫入前檢查「新檔去掉 Agents Neuron Hands 群組與規則＝舊檔去掉 Agents Neuron Hands 群組與規則」、Agents Neuron Hands 群組等於預期，並以 Git for Windows 的 `bash -n -c` 檢查每個指令。路徑含單引號或控制字元時拒絕。 |

<a id="agent-permissions"></a>

#### 預先允許的 Agent 指令（決定 F）

Agent 在 Claude Code 裡照 neuron-hands-memory skill 執行 Agents Neuron Hands 指令。為了不每次跳出權限詢問，`hooks` 項目在使用者的 `settings.json` 加上 Claude Code 的 Bash 前綴規則，每個動作一條：

```text
Bash('<python>' -I -m neuron_hands --repo '<記憶庫>' <動作>:*)
Bash('<python>' -I -m neuron_hands <動作>:*)
```

`<python>` 是執行環境的直譯器、`<記憶庫>` 是記憶庫，都是加單引號的正斜線路徑（和 hooks 指令同一種寫法）。`hooks.json` 的 `agent_call` 記下這兩個開頭（`repo`、`plain`），`hook-status` 的 `config.agent_call` 也回報它們；skill 要求 Agent 一字不差照抄開頭，動作名稱緊接在後，其他旗標（`--scope`、`--read-only`、`--file`）放在動作後面，所以呼叫和規則一定對得上。`:*` 是 Claude Code 的前綴比對，只能放在結尾；用 `&&`、`;`、`|` 串接的指令每一段都要符合規則才會自動放行。

- **帶記憶庫的動作**：`search`、`get`、`index`、`export`、`status`、`health`、`preview`、`pending`、`review-plan`、`feedback-list`、`remote-preview`、`revert-preview`、`propose`、`feedback`、`settle`、`sync`、`sync-due`、`disable`、`undo`、`owner-plan`。
- **不帶記憶庫的動作**：`hook-status`、`decide`、`owner-plan`、`owner-run`。

**擁有者動作的取捨**：`owner-plan` 只產生說明和代碼；`owner-run` 本身就要擁有者在這個會話親手打「同意 代碼」，`decide` 只套用擁有者親手打的決定，所以預先允許它們不會少掉擁有者的同意，只是不再多問一次。**刻意不預先允許**：`revert`（整個記憶庫回到某一版，Claude Code 會再問一次）、`import`（擁有者終端機的動作，Agent 本來就被拒）、`hosts`、`restore-plan`、`adapter-plan`、`runtime-plan`（安裝時才用，問一次無妨）、`distill-next`、`distill-submit`（只在排程資料夾用，由它自己的 `settings.json` 允許），以及所有受防護的擁有者指令（它們在 Claude Code 裡本來就被拒）。

這些規則跟 hooks 一樣有收據與備份：更新時舊的 Agents Neuron Hands 規則（任何直譯器或記憶庫路徑）換成新的，`remove` 與 `read_only` 一併移除；只剩 Agents Neuron Hands 規則的 `allow`、`permissions` 會整個拿掉，`settings.json` 逐位元組恢復。

`read_only` 與 `remove` 只刪除 Agents Neuron Hands 的 hooks 群組與預先允許的規則；`remove` 另移除專案指引區塊（以前登記的 claudex MCP 項目也會列成移除），`settings.json` 逐位元組恢復，`hooks.json` 與 `inbox_scopes` 保留。與其他 hook 共用群組的 Agents Neuron Hands hook、收據不認得的群組或區塊都列為 `local-changes`，不會覆蓋。

探測模式下 hooks 只記錄事件與欄位類別、不碰記憶庫，也不提煉；停在這個模式時看起來一切正常，卻什麼都不會保存。確認探測結果後（最簡單的確認方式見[安裝指南第 6 步](install.md#capture)），由擁有者把 `hooks.json` 的 `mode` 改為 `capture`，再重跑 `adapter-plan`／`adapter-apply`（計畫會保留已改的模式）。

<a id="hooks-json-fields"></a>
### hooks.json 欄位

`hooks.json` 是 hooks、背景程序與 `hook-status` 共用的設定，一般由 `adapter-apply` 的 `hooks-json` 項目產生。欄位：

| 欄位 | 必要 | 內容 |
| --- | --- | --- |
| `repo` | 是 | 記憶庫的絕對路徑。 |
| `allowlist` | 是 | `[{"root": "<專案絕對路徑>", "scope": "project:<名稱>"}]`；清單外的資料夾不自動擷取，Agent 只能查詢與送出 `global`，自動帶入記憶也只帶 `global`（[擁有者決定 D](owner-decisions-2026-12-06.md#d-舊對話也能沉澱neuron-hands-是全域產品)）。單一項目可加 `candidate_scope`，只對該專案覆蓋下一欄。 |
| `candidate_scope` | 否 | 自動擷取的候選放哪個範圍。`global`（預設，[擁有者決定 A](owner-decisions-2026-12-06.md#a-經驗預設是全域可用)）或 `project`（舊做法：全部留在擷取的專案範圍）。值不對時整份設定視為無效。 |
| `mode` | 是 | `probe`（只記事件類別，不碰記憶庫）或 `capture`。 |
| `agent_call` | 否 | `{"repo": "…", "plain": "…"}`：Agent 執行 Agents Neuron Hands 指令要用的開頭，和[預先允許的規則](#agent-permissions)一致；由 `adapter-apply` 寫入。 |
| `recall` | 否 | 掛鉤[自動帶入記憶](install.md#auto-recall)（決定 F）：`{"limit": 3, "max_chars": 1200}` 為預設；`limit` 1–10 筆、`max_chars` 200–4000 字；`{"off": true}`、`{"enabled": false}` 或 `false` 關閉。 |
| `mcp_scope` | — | 已移除（決定 F）；`adapter-apply` 會把舊值拿掉。 |
| `state_dir` | 否 | 狀態與紀錄的上層資料夾，預設 `<Agents Neuron Hands 根目錄>/hooks`；實際狀態放在其下以記憶庫路徑雜湊命名的子資料夾。 |
| `state` | 否 | 直接指定狀態資料夾，覆蓋上一欄的推導。 |
| `runtime` | 否 | 執行環境（虛擬環境）資料夾；背景程序以其中的 `pythonw.exe` 啟動。 |
| `distiller` | 否 | 排程模式為 `{"mode": "scheduled"}`；`claude -p` 模式為 `exe`、`sha256`、`version`、`config_dir`、`workdir`、`tmp`（可加 `"mode": "claude-p"`）。 |
| `verified_version` | 否 | 探測清單核對過的 Code 分頁 claude 版本。 |
| `budgets` | 否 | 覆蓋 `daily_candidates`（預設 8）、`daily_calls`（40）、`pending_pause`（10）。 |
| `headless_human` | 否 | 預設不設（`false`）：`claude -p`、`--print` 與 Agent SDK 等非互動執行的訊息不算擁有者，不產生糾正。設為 `true` 時才算（M1 設計 3.6）。 |
| `choice_window` | 否 | 擁有者在對話中打的決定（「第 1 筆核准」）可以被 `decide` 套用多久，單位秒，30–86400，預設 600。見[在對話中決定](pool.md#owner-choices)。 |

`hook-status` 找不到 `hooks.json` 時會回報「尚未安裝」，訊息寫出查找的位置 `<NEURON_HANDS_HOME>/claude-code/hooks.json`（未設定 `NEURON_HANDS_HOME` 時，Windows 為 `%USERPROFILE%/.neuron-hands`），並提示執行 `adapter-plan`／`adapter-apply` 或以 `--config` 指定路徑；為了不在錯誤裡回顯本機路徑，訊息只寫這個樣式，不寫展開後的實際路徑。所有其他欄位都來自這個檔案，所以不會有部分報告。

### 在沙箱試用（不改真實宿主）

`claude-code` 的計畫可以全部指向沙箱：`config` 可以是任何名為 `settings.json` 的絕對路徑，`hooks.json` 寫在 `root`（或 `NEURON_HANDS_HOME`）底下，收據寫在 `state`。**省略 `claude`** 時不檢查以前的 MCP 登記，因此不會執行 `claude mcp`，也不會讀寫 `~/.claude.json`。計畫拒絕位於 `~/.claude` 底下的允許清單根目錄。以下步驟只在沙箱資料夾內寫檔（Git Bash；`$SB` 換成新的空資料夾的絕對路徑）。

Git Bash 只會改寫命令列參數裡的 `/d/...`，不會改寫檔案內容；Windows 上的 Python 把 `/d/x` 視為非絕對路徑，計畫會以「an absolute path without parent traversal is required」拒絕。因此在 Windows 上，**寫進 JSON 或 `.pth` 檔的每個路徑都要用 `D:/...` 形式**，可用 `cygpath -m` 轉換；其他系統的路徑本來就是絕對路徑，去掉 `cygpath -m` 即可。

```sh
SB=$(cygpath -m /d/neuron-hands-sandbox)         # 得到 D:/neuron-hands-sandbox；任意新的空資料夾，不在任何 Git checkout 內
export NEURON_HANDS_HOME="$SB/home"              # hooks.json 與 restore 收據都留在沙箱
mkdir -p "$SB/host" "$SB/project"
python -m venv --without-pip "$SB/venv"     # adapter-plan 要求直譯器能以 -I 匯入 Agents Neuron Hands
cygpath -m /d/path/to/neuron-hands-checkout > "$SB/venv/Lib/site-packages/neuron_hands.pth"   # 寫入 D:/... 形式；其他系統為 lib/python3.X/site-packages
PY="$SB/venv/Scripts/python.exe"            # 其他系統為 $SB/venv/bin/python
"$PY" -m neuron_hands --repo "$SB/pool" init
cat > "$SB/plan.json" <<JSON
{"host": "claude-code", "config": "$SB/host/settings.json",
 "allowlist": [{"root": "$SB/project", "scope": "project:sandbox"}], "distill_mode": "scheduled"}
JSON
"$PY" -m neuron_hands --repo "$SB/pool" adapter-plan --file "$SB/plan.json"
# 核對各項目的目的地都在 $SB 內，再把回傳的 plan_id 加進同一份 JSON 後執行 adapter-apply
"$PY" -m neuron_hands hook-status
```

套用後，`$SB/home/claude-code/hooks.json`、`$SB/host/settings.json`、`$SB/project/CLAUDE.md` 與沙箱記憶庫的 `inbox_scopes` 會更新，其他位置不變。Windows 上沙箱位於 `%LOCALAPPDATA%` 底下（例如系統暫存資料夾）時，計畫會以 `warnings` 提醒 MSIX 虛擬化，沙箱測試可以忽略。

只想讓 `hook-status`、`distill-next` 讀到設定時，也可以手寫最小的 `hooks.json`，以 `--config` 指定。以下是 Windows 的寫法；其他系統改用 `/absolute/path/to/sandbox/...` 這類絕對路徑：

```json
{
  "repo": "D:/neuron-hands-sandbox/pool",
  "allowlist": [{"root": "D:/neuron-hands-sandbox/project", "scope": "project:sandbox"}],
  "mode": "probe",
  "distiller": {"mode": "scheduled"},
  "state_dir": "D:/neuron-hands-sandbox/hooks"
}
```

<a id="distiller"></a>

### 提煉程序

依擁有者 2026-11-30 的決定，新安裝以 `"distill_mode": "scheduled"` 執行 `adapter-plan`／`adapter-apply`：擷取模式的背景程序不啟動 claude，把工作停放進只含指標的佇列，由 Claude app 的排程任務（已透過 app 登入的一般 Claude Code 會話）以 `distill-next`／`distill-submit` 提煉。不需要專用設定資料夾、`distiller-login` 或 `distiller-check`（兩者在此模式拒絕執行），`hook-status` 的登入狀態為 `not-needed`。給了 `claude` 時只用它移除以前登記的 Agents Neuron Hands MCP（決定 F）。指令與排程提示見[排程提煉](scheduled-distill.md)。

既有設定（沒有 `mode` 或 `mode` 為 `claude-p`）沿用以下的 `claude -p` 模式：擷取模式的背景程序以隔離的 `claude -p` 提煉候選，使用自己的設定資料夾 `<root>/distiller/config`（`settings.json` 設 `disableAllHooks: true`，`.claude.json` 設 `autoUpdates: false`）、空的工作與暫存目錄。

- `neuron-hands distiller-login`：建立上述資料夾，以 `CLAUDE_CONFIG_DIR` 與 `DISABLE_AUTOUPDATER=1` 在空的工作目錄啟動 claude，擁有者在其中執行 `/login` 再 `/exit`；Agents Neuron Hands 不經手密碼或權杖，結束後刪除登入會話的紀錄資料夾。
- `neuron-hands distiller-check`：透過背景程序的環境以合成資料呼叫一次，檢查 sha256 是否與固定值相同、已登入、呼叫成功、輸出格式正確、沒有觸發 hook、沒有留下紀錄、工作或暫存檔、`history.jsonl` 不變、呼叫後 sha256 仍相同；寫入 `<root>/distiller/check.json`，有任何一項失敗時結束碼為 1。`hook-status` 會讀這份收據判斷登入狀態。

兩者都可用 `{"claude": "...", "root": "..."}` 指定執行檔與根目錄，不需要 `--repo`；省略 `claude` 時使用 `hooks.json` 記錄的執行檔。

## 已執行驗證

Linux x86_64、Python 3.12.14。以 `python3 -B -m unittest discover -s tests -p test_restore.py -v` 執行七個案例，七個通過。資料來自 [合成 fixtures](../examples/restore/)；[測試程式](../tests/test_restore.py) 留下輸入、預期、CLI 呼叫與斷言。

| 路徑 | 已觀察結果 |
| --- | --- |
| 真實 CLI、Git、檔案系統 | 固定 commit 還原兩個檔案；工作樹中的未提交修改不影響內容。重跑零安裝與零新增提交。升級前備份可重讀。 |
| 驗證／失敗 | 雜湊不符時只套用相容項目；修正來源後只補缺項。審核、登入、錯誤版本、路徑、依賴及自訂修改各自阻擋。過期預覽套用失敗。 |
| 中斷故障注入 | 以受控例外中止最後收據寫入，實際 CLI 重試，再升級同一檔案。 |
| 設定檔整合 | 真實讀寫合成 JSON、TOML 和 AGENTS.md。既有內容、其他 server 與備份保留；重跑零變更。 |
| 可用環境 | VM 的 Codex CLI 回傳 `0.172.0-alpha.2`。本組測試沒有呼叫模型、連接真實宿主或測試 hook。未在該 VM 偵測到 Claude Desktop 或 Antigravity。Windows、macOS、真實 GUI 接入及原生套件安裝仍待實機驗收。 |

2026-11-30，Windows 10 22H2 x64（19045）、Python 3.11.15、Git 2.52.0.windows.1。`acceptance/windows_restore.py --host-version 1.2` 通過。所有子程序的 HOME、USERPROFILE、LOCALAPPDATA、APPDATA 與 `NEURON_HANDS_HOME` 都指向臨時目錄，並去掉 Claude Code 會話與 Python 的環境變數。除了還原兩個檔案，腳本另對 codex（`config.toml` 與 `AGENTS.md`）、claude-desktop、antigravity 的合成設定執行 `adapter-plan`／`adapter-apply`：既有設定與其他 server 保留、備份可重讀、重跑全為 `satisfied`，並以寫入的啟動指令實際啟動 MCP 列出 `search`、`get`、`propose`。claude-code 在合成 `settings.json` 寫入五個事件的 hooks、`hooks.json`、收件範圍與專案 `CLAUDE.md`，再以 `remove` 移除，`settings.json` 逐位元組恢復。未給 Codex 執行檔，因此沒有原生讀回；乾淨 Windows VM 仍待擁有者提供。

2026-12-08 註記（[擁有者決定 F](owner-decisions-2026-12-08.md)）：上一段是當時的紀錄。MCP 移除後，`acceptance/windows_restore.py` 只對 claude-code 執行 `adapter-plan`／`adapter-apply`，另核對 `permissions.allow` 等於計畫的預先允許規則；Codex、Claude 桌面聊天與 Antigravity 的設定檢查已移除。
