# 還原與宿主接入

還原由記憶庫擁有者從 CLI 發起。選擇完整 Git commit，預覽目的地、來源、版本、雜湊、相容條件及待處理差異，再以同一份輸入和 `plan_id` 套用。記憶和規則由指定的私人／本機 Git checkout 提供。Skill 與套件可還原到一個獨立環境。宿主路徑另由擁有者選定。

## 從 CLI 重現合成範例

以下 Bash / Python 指令從產品 repo 根目錄執行。Python 3.11+ 與 Git 必須可用。範例只會建立新的臨時目錄，內含記憶庫、套件來源、安裝目的地和私人收據。主機版本 `1.2` 是測試輸入。

```sh
demo_dir=$(mktemp -d)
python3 -m claudex --repo "$demo_dir/memory" init
cp -R examples/restore/memory/. "$demo_dir/memory/"
cp -R examples/restore/artifacts "$demo_dir/artifacts"
git -C "$demo_dir/memory" add -- skills manifests
git -C "$demo_dir/memory" -c user.name=Synthetic -c user.email=demo@synthetic.invalid commit -qm 'Synthetic approved environment'
python3 - "$demo_dir" <<'PY'
import json, pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1]).resolve()
repo = root / "memory"
rev = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
args = {"revision": rev, "destination": str(root/"env"), "artifacts": str(root/"artifacts"),
        "host": "codex", "host_version": "1.2", "state": str(root/"state")}
def call(action, inputs):
    p = subprocess.run([sys.executable, "-m", "claudex", "--repo", str(repo), action, "--file", "-"],
                       input=json.dumps(inputs), text=True, capture_output=True, check=True)
    return json.loads(p.stdout)
for run in (1, 2):
    plan = call("restore-plan", args)
    print("Preview", [(row["destination"], row["status"]) for row in plan["items"]])
    result = call("restore-apply", dict(args, plan_id=plan["plan_id"]))
    print("Run", run, result["installed"])
PY
```

第一次安裝 `skills/check-delivery/SKILL.md` 與 `packages/checklist/checks.json`，第二次兩者皆為 `satisfied`。實際作業請先閱讀 preview，再執行 apply。輸出欄位 `ok` 表示整次是否成功。部分成功或阻塞的退出碼為 1，仍可讀到每項狀態與已安裝清單。

## Manifest 與可復原性

使用 `manifests/dependencies.yaml`。首版讀取 YAML 1.2 的 JSON 子集，範本在 [合成 manifest](../examples/restore/memory/manifests/dependencies.yaml)。每個檔案一筆，依賴以先列出的 ID 指定。自寫 Skill 和附檔放在版本化 `skills/`。第三方套件從擁有者選定的本機 `artifacts` 目錄取得，依 manifest 逐檔安裝至 `packages/<名稱>/`。同套件的多個檔案使用不同 ID。這個 provider 可部署已備妥的檔案型套件，沒有網路下載、封裝管理器或執行安裝 script 的步驟。

| 欄位 | 契約 |
| --- | --- |
| `id`, `kind`, `source`, `destination` | 穩定 ID、`skill` 或 `package`、相對來源、專用目的地內的相對路徑。每個 ID、目的地唯一。 |
| `version`, `sha256` | 固定數字版本或完整 commit，以及檔案內容 SHA-256。每檔上限 16 MiB。 |
| `os`, `arch`, `hosts` | OS／架構清單，可明示 `any`。宿主對應含端點的 `min` 與 `max` 數字版本。缺資料、未知版本及 pre-release 均需審查。 |
| `approved`, `login_required`, `requires` | 必須明示核准，需登入的項目停下。相依項目失敗時，後續項目也會停下。 |

CLI 比對 VM 實際 OS、CPU 與擁有者輸入的目標宿主版本。可先從 `hosts` 核對能取得的版本；GUI 或預覽版缺少可驗證版本時，維持未驗。上例的合成版本只用來測試比對機制。新來源、新 commit、權限、雜湊、配置、執行目的地或現有檔案一旦變更，就需要重新預覽。包在同一份已核准 manifest 的操作，會依項目逐一報告。

備份、收據、安裝日誌皆放在 `state` 指定的私人目錄。預設為使用者的 `XDG_STATE_HOME/claudex/restore`、`~/.local/state/claudex/restore` 或 Windows 的 `LOCALAPPDATA/claudex/restore`。安裝目的地與 state 皆置於 Git 之外。備份可能含擁有者原有的宿主設定，請依該環境的私人資料規則保管。產品以原子替換寫檔，套用前重新檢查目的地，安裝後重算雜湊。使用同一 state 的安裝程序共用鎖。部分失敗後重新預覽並重跑，已相符項目直接跳過。保留手動編輯的目的檔；請自行比較及解決 `local-changes`。若需回復，選舊的 Git commit 重新預覽或從日誌指出的 backup 取回確認過的原檔。

## 設定宿主

`hosts` 查可見的可執行檔與常見 GUI 安裝路徑，回傳 OS、架構、已知版本及待驗證能力。設定預覽需要 `host`、宿主實際使用的絕對 `config` 路徑與授權的 `scopes`。`scopes` 與 CLI 的 `--scope` 使用同一規則（`global`、`category:名稱`、`project:名稱`，名稱為小寫 slug），重複的範圍只保留一次。請以裝有 ClaudeX 的專用 Python 環境執行：例如以 `python -m venv` 建立虛擬環境，再 `pip install --no-deps <checkout>`，或在其 site-packages 放一個內容為 checkout 絕對路徑的 `.pth` 檔。產生的啟動指令以 `-I -m claudex` 開頭；隔離模式不載入宿主工作目錄中的同名套件，也忽略 `PYTHON*` 環境變數。`adapter-plan` 會從中立的暫存目錄以 `-I` 驗證這個直譯器能匯入 ClaudeX，失敗時拒絕產生計畫，計畫的 `module` 欄位記錄實際匯入的位置。如需手動引導，可指定既有專案的 `guide` 絕對路徑（AGENTS.md／CLAUDE.md）。只有確認宿主確實讀取該檔案時才選用。Claude Desktop、Codex、Antigravity 分別接受 `claude_desktop_config.json`、`config.toml`、`mcp_config.json`。可依宿主 UI／文件選檔。[MCP SDK 的 Desktop 接入說明](https://py.sdk.modelcontextprotocol.io/get-started/real-host/) · [Antigravity MCP 文件](https://antigravity.google/docs/mcp/)

```json
{
  "host": "codex",
  "config": "/absolute/path/to/config.toml",
  "guide": "/absolute/path/to/project/AGENTS.md",
  "scopes": ["global", "project:demo"],
  "read_only": true,
  "state": "/absolute/path/to/private-claudex-state"
}
```

將上方資料存為 `host-review.json`，按自己的路徑調整。在 owner CLI 執行 `claudex --repo /absolute/memory adapter-plan --file host-review.json`。核對回傳的 launch command、scopes、目的地及檔案摘要，在同一份 JSON 加入回傳的 `plan_id`，再執行 `adapter-apply`。只管理 `claudex` 這一個 MCP server 與明示的引導區塊，備份既有檔案，偵測到既有自訂值時保留現況。重新開啟宿主後，依 [接入規格](../04-integrations.md) 在會話內實測查詢、提案、重啟及手動回退。

`read_only: true` 讓安裝預覽和套用都使用 `--read-only` 啟動 MCP，且引導檔只建議草擬候選供審查。後續更新若省略此欄位，會維持現有的唯讀模式。新舊模式可對有收據的受管區塊重跑預覽和套用，手動修改的區塊會保留待審。設定套用成功後才會更新引導檔。

## 已執行驗證

Linux x86_64、Python 3.12.14。以 `python3 -B -m unittest discover -s tests -p test_restore.py -v` 執行七個案例，七個通過。資料來自 [合成 fixtures](../examples/restore/)；[測試程式](../tests/test_restore.py) 留下輸入、預期、CLI 呼叫與斷言。

| 路徑 | 已觀察結果 |
| --- | --- |
| 真實 CLI、Git、檔案系統 | 固定 commit 還原兩個檔案；工作樹中的未提交修改不影響內容。重跑零安裝與零新增提交。升級前備份可重讀。 |
| 驗證／失敗 | 雜湊不符時只套用相容項目；修正來源後只補缺項。審核、登入、錯誤版本、路徑、依賴及自訂修改各自阻擋。過期預覽套用失敗。 |
| 中斷故障注入 | 以受控例外中止最後收據寫入，實際 CLI 重試，再升級同一檔案。 |
| 設定檔整合 | 真實讀寫合成 JSON、TOML 和 AGENTS.md。既有內容、其他 server 與備份保留；重跑零變更。 |
| 可用環境 | VM 的 Codex CLI 回傳 `0.172.0-alpha.2`。本組測試沒有呼叫模型、連接真實宿主或測試 hook。未在該 VM 偵測到 Claude Desktop 或 Antigravity。Windows、macOS、真實 GUI 接入及原生套件安裝仍待實機驗收。 |
