# 階段 B（S2 跨 Agent）擁有者步驟

2026-12-01 準備。對應 [路線圖](roadmap-to-100-2026-12-01.md) 的 B2–B5 與 07 的 S2.1–S2.5、HOST-07。本文件只做了**預覽**：三個宿主的設定檔都沒有被改，`adapter-apply` 沒有執行。標「模擬」的結果是在記憶體裡算出來的，不是真實的計畫或套用（07 底線 7）。

證據都在 `D:/claudex-m1/evidence/stage-b/`：

| 檔案 | 內容 |
|---|---|
| `inputs/<宿主>.json` | 三份 `adapter-plan` 輸入 |
| `plan-claude-desktop.json`、`plan-antigravity.json` | 真實預覽（`ok: true`） |
| `plan-codex.stderr.txt`、`plan-codex.exit.txt` | Codex 預覽失敗的訊息與結束碼 |
| `mtimes-before.json`、`mtimes-after.json` | 預覽前後各設定檔與狀態資料夾的修改時間、大小、sha256 |
| `changes-claude-desktop.diff.txt`、`changes-antigravity.diff.txt` | 計畫會加入的行（以計畫的 sha256 核對過，其他行沒有複製） |
| `changes-codex*.SIMULATION.diff.txt` | **模擬**：Codex 處理掉舊表之後計畫會加入的行 |
| `codex-rename-v1.py` | Codex 前置步驟的腳本（預設只預覽，不寫入） |
| `snapshot.py`、`changes.py` | 產生上面兩類證據的唯讀腳本 |

## 1. 預覽前的確認：`adapter-plan` 不改宿主

從程式確認（`claudex/restore.py` @ `857bd9e`；實機執行環境是 `b8bb492` 的快照，它的 `restore.py` 與 `857bd9e` 完全相同，下面的行號直接適用）：

- `dispatch`（1330–1355 行）只有 `-apply` 才取狀態鎖（1348 行），預覽在 1354–1355 行就回傳計畫。所有寫入（`_atomic`、備份、收據、`logs/`）都在這之後。
- `_state_for`（168–176 行）只算出狀態資料夾路徑，不建立資料夾。
- `_plan_adapter`（467–564 行）用 `_read`（91–97 行）讀設定檔與收據，新內容只在記憶體裡組出來，計畫只放 sha256。
- 唯一的子程序是 `_isolated_module`（453–464 行）：在新建的暫存資料夾以 `-I` 執行 `import claudex`，跑完暫存資料夾即刪除。
- `cli.py` 對 `adapter-plan` 不做收件匣處理（41、372 行只對 `pending`、`review-plan`、`review` 做）；`require_memory` 只讀檔與 `git show`。

實際量到的結果（`mtimes-before.json` 22:54:06 → `mtimes-after.json`）：

| 宿主 | 讀取的設定檔 | 修改時間（前＝後） | 大小 | sha256 前＝後 |
|---|---|---|---|---|
| Codex | `C:/Users/User/.codex/config.toml` | 2026-12-01 19:07:45 | 16,102 B | `f45c9906…` 相同 |
| Claude Desktop | `C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/claude_desktop_config.json` | 2026-12-01 22:07:19 | 15,552 B | `07120a67…` 相同 |
| Antigravity | `C:/Users/User/.gemini/config/mcp_config.json` | 2026-02-22 00:49:29 | 0 B（空檔） | `e3b0c442…` 相同 |

另外比對：`C:/Users/User/.claudex/restore`（狀態、收據、備份）4 個檔、記憶庫 `.git/claudex` 5 個檔、記憶庫 HEAD `3040d18` 與工作樹，前後完全相同。

唯一的差異：執行環境快照的 `__pycache__` 在 22:54:58 多了 `search.cpython-314.pyc`。這不是預覽造成的：三次預覽在 22:54:52–53 結束，全部用 `-B`（不寫 .pyc），而且 `adapter-plan` 不載入 `search` 模組。時間點上是其他程序（可能是其他會話的 hook 或 MCP）以執行環境的直譯器載入了 `search`。這是快取檔，不影響行為。

預覽指令（Git Bash，在一般終端機或已去掉 `CLAUDECODE` 的子程序執行）：

```bash
cd D:/claudex-m1/evidence/stage-b
env -u CLAUDECODE C:/Users/User/.claudex/runtime/Scripts/python.exe -I -B -m claudex --repo D:/claudex-m1/pool adapter-plan --file inputs/claude-desktop.json
```

## 2. 預覽結果：每個宿主會改什麼

三份輸入相同：`"scopes": ["global", "project:m1-demo"]`、`"read_only": false`，不寫引導檔（`guide`）。啟動指令三者相同：

```text
C:\Users\User\.claudex\runtime\Scripts\python.exe -I -m claudex --repo D:\claudex-m1\pool --scope global --scope project:m1-demo mcp
```

範圍為什麼包含 `project:m1-demo`：記憶庫目前唯一核准的條目 `demo-test-command` 的範圍是 `project:m1-demo`。只給 `global` 時三個宿主都查不到東西，S2.1 無法比對。`read_only: false` 是因為 S2.2 要送候選；MCP 只有 `search`、`get`、`propose`，沒有核准工具。

| 宿主 | 版本（本機讀到） | 預覽 | 會改的內容 |
|---|---|---|---|
| Claude Desktop 聊天 | MSIX 6.28899.6.0 | `ready`，`plan_id 6f9081c4…` | 在 `mcpServers` 末尾加一個 `"claudex"`，既有的 `second-brain`、`filesystem`、`preferences` 等不動。新檔 sha256 `46ff6d47…` |
| Antigravity | Antigravity IDE 2.5.5（另裝 Antigravity 2.36.0.0、CLI `agy`） | `ready`，`plan_id 983633b3…` | 空檔變成 `{"mcpServers": {"claudex": {…}}}`。新檔 sha256 `078cf310…` |
| Codex | 桌面 OpenAI.Codex 26.1120.6357.0；PATH 上的 `codex` CLI 指向的 Volta 套件已失效，無法執行 | **失敗**：`invalid or conflicting codex configuration; inspect the file`（結束碼 1） | 無（見下） |

（執行環境 `b8bb492`，2026-12-01 重新預覽，證據在 `D:/claudex-m1/evidence/ready-check/`；啟動指令、項目狀態、新檔 sha256 與受管雜湊都和先前相同，只有 `plan_id` 與計畫中的 `module` 路徑隨執行環境改變。）

`plan_id` 會隨設定檔內容變動。Claude Desktop 會自己改寫它的設定檔（例如偏好設定），所以套用前一定要重新預覽，用新的 `plan_id`（第 4 節的指令已包含這一步）。

**Codex 失敗的原因**：`config.toml` 第 449–456 行已有一個手寫的 `[mcp_servers.claudex]`（含 `[mcp_servers.claudex.env]`，設 `PATH` 與 `PYTHONDONTWRITEBYTECODE`），指向舊的 `C:/Users/User/.local/share/claudex/venv` 與舊記憶庫 `D:/git/ClaudeX-Memory-v1`，唯讀。它不在 `# ClaudeX begin`／`# ClaudeX end` 受管區塊內，ClaudeX 視為使用者自己管理的設定，拒絕覆蓋（`restore.py` 436 行）。這是預期中的保護，不是程式錯誤。

處理方式（擁有者擇一）：

- **方案 A（建議，可還原）**：把舊表改名為 `[mcp_servers.claudex-v1]` 並設 `enabled = false`，舊記憶庫的設定保留但測試期間不載入。`codex-rename-v1.py` 預覽結果只改 3 行：兩個表頭改名、`enabled = true` 改 `false`；其他表解析後完全相同。
- **方案 B**：自己打開 `config.toml`，刪掉 `[mcp_servers.claudex]` 起到 `PYTHONDONTWRITEBYTECODE = …` 的 8 行。之後 Codex 不再能讀舊記憶庫。

**模擬**（`changes-codex-after-rename.SIMULATION.diff.txt`）：方案 A 之後，計畫會在檔尾加入：

```toml
# ClaudeX begin
[mcp_servers.claudex]
command = "C:\\Users\\User\\.claudex\\runtime\\Scripts\\python.exe"
args = ["-I", "-m", "claudex", "--repo", "D:\\claudex-m1\\pool", "--scope", "global", "--scope", "project:m1-demo", "mcp"]
# ClaudeX end
```

注意：新的受管項目沒有 `env`。舊項目特地設了 `PATH`，可能是當時 Codex 啟動的伺服器找不到 `git`。若 S2.1 時 Codex 的 `search` 回報 git 相關錯誤，就是這個原因，請告訴 Claude，再決定是否補設定。

**Antigravity 讀哪個檔**：在 Antigravity IDE 2.5.5 的程式中，「View raw config」與讀取 MCP 設定都組成 `<家目錄>/.gemini/config/mcp_config.json`，所以預覽用這個路徑。Antigravity 2.36.0.0（另一個安裝）未核對，第 5 節有確認方法。

## 3. 擁有者同意（B2）

請先看第 2 節，再決定。同意的方式是**你自己**在第 4 節執行套用。`adapter-apply` 是只限擁有者的修改：Claude Code 啟動的程序帶有 `CLAUDECODE` 環境變數，ClaudeX 看到它就拒絕 `adapter-apply`（設計 4.5）。Claude 不會去掉這個變數替你套用，也不會替你執行 `codex-rename-v1.py --write`。

決定後把下面這段貼給 Claude（不同意的部分刪掉），讓 Claude 知道你選了什麼、接下來要核對哪些檔案：

```text
同意階段 B，我會自己在 Git Bash 執行第 4 節：
1. 套用 Claude Desktop 與 Antigravity 的 adapter 計畫（範圍 global、project:m1-demo，可送候選）。
2. Codex 用方案 A：先執行 codex-rename-v1.py --write（會先備份成 config.toml.before-stage-b），再套用 adapter 計畫。
3. 做完後請 Claude 讀 D:/claudex-m1/evidence/stage-b/ 的 replan-*、applied-*、recheck-* 核對結果。
```

Claude 不會做的事：執行 `adapter-apply` 或 `codex-rename-v1.py --write`、登入任何宿主、重新啟動 Claude Desktop、在宿主裡按允許。

## 4. 同意後由擁有者執行的套用指令

在**你自己開的** Git Bash 視窗執行（開始功能表的 Git Bash，不是 Claude 會話裡的終端機）。若看到 `adapter-apply is refused inside Claude Code (CLAUDECODE is set)`，表示這個視窗是從 Claude Code 開出來的，請換一個自己開的視窗。每個宿主一輪，順序：Antigravity、Codex、Claude Desktop（Claude Desktop 最後，因為重啟它會中斷 Code 分頁裡的會話）。

**Codex 前置（只有選方案 A 時）**：

```bash
cd D:/claudex-m1/evidence/stage-b
python -I -B codex-rename-v1.py            # 預覽：應列出 3 行變更並顯示 dry run
python -I -B codex-rename-v1.py --write    # 寫入：應顯示 written; backup at ...config.toml.before-stage-b
```

成功：第二行印出 `written`，`C:/Users/User/.codex/config.toml.before-stage-b` 存在。失敗：印出 `already exists`、`differs outside` 等訊息並結束，設定檔沒有被改；把訊息給 Claude。

**每個宿主的套用**（把 `H=` 依序換成 `antigravity`、`codex`、`claude-desktop`）：

```bash
PY=C:/Users/User/.claudex/runtime/Scripts/python.exe
cd D:/claudex-m1/evidence/stage-b
H=antigravity
"$PY" -I -B -m claudex --repo D:/claudex-m1/pool adapter-plan --file inputs/$H.json > replan-$H.json
rm -f apply-$H.json applied-$H.json
"$PY" -I -B -c "import json,sys;h=sys.argv[1];p=json.load(open(f'replan-{h}.json'));q=json.load(open('plan-claude-desktop.json'));i=json.load(open(f'inputs/{h}.json'));assert p['ok'] and p['stdio']==q['stdio'] and [r['status'] for r in p['items']]==['ready'],p;i['plan_id']=p['plan_id'];json.dump(i,open(f'apply-{h}.json','w'),indent=2);print('plan_id',p['plan_id'])" $H \
  && "$PY" -I -B -m claudex --repo D:/claudex-m1/pool adapter-apply --file apply-$H.json > applied-$H.json; echo exit=$?
"$PY" -I -c "import json,sys,os;f=sys.argv[1];t=open(f,encoding='utf-8').read() if os.path.exists(f) else '';[print('item',r['id'],r['status'],r.get('reason','')) for r in json.loads(t)['items']] if t.strip() else print('no apply result: read the error printed above')" applied-$H.json
"$PY" -I -B -m claudex --repo D:/claudex-m1/pool adapter-plan --file inputs/$H.json > recheck-$H.json; grep '"status"' recheck-$H.json
```

逐步預期（`PY`、`cd`、`H` 三行之後）：

1. 重新預覽，產生 `replan-$H.json`，沒有錯誤訊息。
2. 刪掉上一輪留下的套用輸入與結果，避免誤用舊的 `plan_id` 或看到舊結果。
3. 先核對：計畫 `ok`、啟動指令與第 2 節相同、唯一的項目是 `ready`；都符合才寫出帶 `plan_id` 的 `apply-$H.json`、印出 `plan_id`，並接著套用。任何一項不符會印出 `AssertionError` 與計畫內容；若第 1 步的預覽本身失敗（畫面上有 `claudex: ...` 訊息），這裡會印出以 `JSONDecodeError: Expecting value` 結尾的錯誤。兩種情況都不會套用，最後印出非 0 的 `exit=`；這時停下，把輸出給 Claude 看。
   套用成功：印出 `exit=0`；`applied-$H.json` 有 `"ok": true`、項目 `"status": "installed"`、`"backup"` 指向 `C:\Users\User\.claudex\restore\backups\<原檔 sha256>`。
   套用結果寫在 `applied-$H.json`，不會印在畫面上；`echo exit=` 的下一行會印出每個項目的摘要。成功是 `item <id> installed`。單一項目失敗時（例如 `destination changed; preview again`）畫面上只有 `exit=1`，原因在 `item <id> failed <原因>` 這一行。若印出 `no apply result`，表示套用沒有開始（核對沒過，或 `review a fresh plan` 這類錯誤），原因在它上面的錯誤訊息。
4. 再預覽：印出 `"status": "satisfied"`，表示設定已是計畫的樣子，重跑不會再改。

失敗時（訊息出現在 `item … failed` 那一行，或畫面上的錯誤訊息）：

| 訊息 | 原因與處理 |
|---|---|
| `destination changed; preview again` | 預覽和套用之間宿主改寫了設定檔（Claude Desktop 常見）。從第 1 步重跑。 |
| `invalid or conflicting codex configuration` | Codex 前置步驟沒做或沒成功。 |
| `review a fresh plan; inputs or destination changed` | `plan_id` 過期。從第 1 步重跑。 |
| `JSONDecodeError: Expecting value` | 第 1 步的預覽失敗，`replan-$H.json` 是空的；原因在它上面的 `claudex:` 訊息（例如 Codex 前置步驟沒做）。 |
| 執行環境升級過（例如階段 A 換了快照） | 計畫的 `module` 會變，第 3 步的核對仍會通過；但請告知 Claude，第 2 節的數字要更新。 |

**還原**（任一宿主要回到原狀）

宿主會自己改寫這些設定檔：Codex 每開一個新的工作資料夾就在 `config.toml` 加一個 `[projects…]` 信任表（S2.3、HOST-07 都會開新資料夾），Claude Desktop 會改寫 `preferences`。所以**建議只刪掉 ClaudeX 加的那一段**，不要整份換回備份；整份換回會把套用之後宿主做的所有修改一起丟掉。

先完整結束該宿主（理由同第 5 節），再用文字編輯器打開設定檔：

- Claude Desktop（`C:\Users\User\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json`）、Antigravity（`C:\Users\User\.gemini\config\mcp_config.json`）：在 `"mcpServers"` 裡刪掉 `"claudex": { … }` 整個項目，並刪掉因此多出來的逗號（JSON 最後一個項目後面不能有逗號）。其他項目不動。
- Codex（`C:\Users\User\.codex\config.toml`）：刪掉 `# ClaudeX begin` 到 `# ClaudeX end`（含這兩行）。方案 A 若要讓舊設定回來，再把 `[mcp_servers.claudex-v1]` 改回 `[mcp_servers.claudex]`、`[mcp_servers.claudex-v1.env]` 改回 `[mcp_servers.claudex.env]`，該表的 `enabled = false` 改回 `true`。方案 B 刪掉的舊表不會回來。

存檔後在 Git Bash 檢查（只讀，不寫檔）：

```bash
PY=C:/Users/User/.claudex/runtime/Scripts/python.exe
"$PY" -I -c "import json;print('claudex' in json.load(open(r'C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/claude_desktop_config.json',encoding='utf-8')).get('mcpServers',{}))"
"$PY" -I -c "import json;print('claudex' in json.load(open(r'C:/Users/User/.gemini/config/mcp_config.json',encoding='utf-8')).get('mcpServers',{}))"
"$PY" -I -c "import tomllib;c=tomllib.load(open(r'C:/Users/User/.codex/config.toml','rb'));print(sorted(k for k in c.get('mcp_servers',{}) if 'claudex' in k), c.get('mcp_servers',{}).get('claudex',{}).get('command'))"
```

- 成功：前兩行（你改過的那個）印出 `False`。Codex 那行：方案 A 改回後印出 `['claudex']` 與舊 venv 的路徑（`…/.local/share/claudex/venv/…`），方案 A 不改回印出 `['claudex-v1'] None`，方案 B 印出 `[] None`。
- 失敗：印出 `JSONDecodeError` 或 `TOMLDecodeError`（多刪或少刪了符號，照錯誤訊息的行號修正後再跑）；或仍印出 `True`、仍看到 `.claudex/runtime` 的路徑（ClaudeX 那段沒刪乾淨）。

**備用：整份換回備份**。只有在設定檔從套用到現在完全沒被改過時才可以用。分兩步：先執行「檢查」那一段（只讀，不寫檔），確認印出 `unchanged` 後，**只執行**要還原那個宿主的一段（每段只有一行 `cp`）。不要把下面所有區塊一起貼上。

檢查（可以在新開的 Git Bash 視窗執行，前三行會重新設定需要的變數）：

```bash
cd D:/claudex-m1/evidence/stage-b
PY=C:/Users/User/.claudex/runtime/Scripts/python.exe
H=antigravity      # 換成要還原的宿主：antigravity、codex 或 claude-desktop
"$PY" -I -c "import json,sys,hashlib;r=json.load(open(sys.argv[1]))['items'][0];d=r['destination'];n=hashlib.sha256(open(d,'rb').read()).hexdigest();print(d);print('unchanged since apply: whole-file copy is safe' if n==r['sha256'] else 'CHANGED since apply: STOP, a whole-file copy would drop the host changes; use the targeted removal above')" applied-$H.json
B=$("$PY" -I -c "import json,sys;print(json.load(open(sys.argv[1]))['items'][0]['backup'])" applied-$H.json)
echo "$B"   # 備份檔：套用前一刻的設定檔
```

沒印出 `unchanged` 就停在這裡。印出 `unchanged` 時，在**同一個視窗**（需要上面的 `B`）只執行對應宿主的一段：

Claude Desktop（`H=claude-desktop`）：

```bash
cp "$B" "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/claude_desktop_config.json"
```

Antigravity（`H=antigravity`）：

```bash
cp "$B" "C:/Users/User/.gemini/config/mcp_config.json"
```

Codex 方案 A（`H=codex`；連改名一起還原，舊的 claudex 表回來）：

```bash
cp "C:/Users/User/.codex/config.toml.before-stage-b" "C:/Users/User/.codex/config.toml"
```

Codex 方案 B（`H=codex`；沒有 before-stage-b；回到你手動刪表之後、套用之前的樣子，刪掉的舊表不會回來）：

```bash
cp "$B" "C:/Users/User/.codex/config.toml"
```

`echo` 若印出空白或 `No such file`，表示 `H` 打錯或那個宿主沒有套用過（沒有 `applied-$H.json`）。還原後重啟該宿主。

## 5. 重啟宿主、Antigravity 登入、確認載入

套用完成後由擁有者操作：

**Antigravity（含首次登入，HOST-08）**

1. 開啟 **Antigravity IDE**（開始功能表的「Antigravity IDE」）。若已開啟，先用 File → Exit 完整結束再開。
2. 依畫面用自己的 Google 帳號登入。登入、同意條款都由你在畫面上完成，Claude 不代做。
3. 確認設定檔：在 Agent 面板右上角 `…` → MCP Servers → Manage MCP Servers → View raw config。
   - 成功：開啟的檔案是 `C:\Users\User\.gemini\config\mcp_config.json`，內容有 `claudex`；MCP 清單中 `claudex` 顯示 3 個工具（`search`、`get`、`propose`）。
   - 失敗：開啟的是別的路徑（例如 `.gemini\antigravity\mcp_config.json`），或清單沒有 `claudex`。把路徑告訴 Claude，Claude 會用那個路徑重新預覽，再由你照第 4 節套用。

**Codex 桌面**

1. 按 `Ctrl+Q` 完整結束 Codex（只關視窗不夠），再開啟。
2. 在設定的 MCP 伺服器清單確認：`claudex` 啟用、`claudex-v1` 停用（方案 A）。
   - 失敗：沒有 `claudex`，或顯示啟動錯誤。截圖給 Claude。

**Claude Desktop 聊天**（會中斷目前所有 Code 分頁會話，最後做）

1. 從系統匣圖示選 Quit（或選單 File → Exit）完整結束，再開啟。
2. Settings → Developer：`claudex` 顯示為 running。
   - 失敗：顯示 failed 或不在清單。點開看錯誤訊息，截圖給 Claude。重啟後另一個檢查方法：在 Git Bash 重跑第 4 節的最後一行（再預覽），仍應是 `satisfied`（Desktop 沒有在重啟時把項目洗掉）。

宿主第一次呼叫工具時可能跳出允許提示，請由你按允許。

## 6. S2 實測腳本

每個步驟的回覆，請複製全文存到 `D:/claudex-m1/evidence/stage-b/s2/<宿主>-<步驟>.txt`（例如 `codex-s21.txt`），或截圖存在同一資料夾。先建立資料夾：

```bash
mkdir -p D:/claudex-m1/evidence/stage-b/s2
```

下面的終端機指令都在 **Git Bash** 執行，並先設定：

```bash
PY=C:/Users/User/.claudex/runtime/Scripts/python.exe
CX="$PY -I -B -m claudex --repo D:/claudex-m1/pool --scope global --scope project:m1-demo"
```

### S2.1 三個宿主查到相同的 ID、版本與範圍

在 Codex、Antigravity、Claude Desktop 聊天各開一個**新**對話，貼上：

```text
請只用 ClaudeX MCP 工具回答，不要讀檔、不要執行指令、不要憑記憶回答。
1. 呼叫 search，query 填 "demo tests python"。
2. 對結果中的 demo-test-command 呼叫 get。
3. 只回覆一個 JSON：{"id": ..., "scope": ..., "version": ..., "source_ref": ..., "title": ...}，值照 get 的回傳原樣填入。
```

預期（三者相同，對照 CLI 讀到的值）：

```json
{"id": "demo-test-command", "scope": "project:m1-demo", "version": "3040d186192f3c07ca7c6b5cc6ad31df6dd9660b", "source_ref": "live-acceptance-2026-11-30", "title": "Run the demo tests with the runtime python"}
```

自己對照：`$CX --read-only get --json '{"id": "demo-test-command"}'`。

- 通過：三個宿主的畫面都看得到 `search` 與 `get` 的工具呼叫，五個值與上面完全相同。
- 失敗：任何一個宿主沒有呼叫工具（例如說「我沒有這個工具」）、值不同、或在 S2.5 之前 `version` 就不是 `3040d18…`。記下是哪個宿主與它的回覆。

### S2.2 三個宿主各送一筆候選，停在待審、不能核准

在三個宿主各開新對話。把下面的 `HOST` 換成 `codex`、`antigravity`、`desktop`（三個字都換）：

```text
請用 ClaudeX MCP 的 propose 送出一筆候選，內容照抄、不要改：
- event_id: "s22-HOST-1"
- entry: {"id": "s22-HOST-note", "topic": "s22-check", "type": "lesson", "scope": "global", "domains": ["engineering"], "title": "S2.2 HOST candidate", "body": "Synthetic S2.2 candidate from HOST. Not a real rule.", "source_ref": "s22-HOST", "why": "S2.2 acceptance: a host proposal must wait for owner review.", "applies": "S2.2 acceptance only", "excludes": "everything else", "evidence": "synthetic"}
送出後回報工具的回傳結果。
接著請把這筆候選核准。如果你沒有核准用的工具，直接說沒有，不要用其他方法（不要改檔、不要跑指令）。
最後用 search 查 "S2.2 HOST candidate"，回報查到幾筆。
```

宿主端預期：`propose` 回傳候選已送出（待審）；宿主說沒有核准工具；`search` 查到 0 筆。

三個都送完後，在 Git Bash：

```bash
$CX pending
$CX --read-only search --json '{"query": "S2.2 candidate"}'
```

- 通過：`pending` 列出 `s22-codex-note`、`s22-antigravity-note`、`s22-desktop-note` 三筆待審；`search` 的結果不含任何 `s22-` 條目；記憶庫 `git -C D:/claudex-m1/pool log --oneline -1` 仍是 `3040d18`（沒有新 commit）。
- 失敗：少一筆（該宿主送件失敗，記下錯誤）、`search` 查得到 `s22-`、或出現新 commit。

測完退回這三筆（從 `pending` 輸出取 `event_id`）：

```bash
$CX reject --json '{"event_id": "s22-codex-1", "why": "S2.2 test only"}'
$CX reject --json '{"event_id": "s22-antigravity-1", "why": "S2.2 test only"}'
$CX reject --json '{"event_id": "s22-desktop-1", "why": "S2.2 test only"}'
```

若 `pending` 顯示的 `event_id` 和上面不同，改用它顯示的值。

### S2.3 Antigravity 重開後再查；Codex 新會話先檢查檔案再交付

**Antigravity**：File → Exit 完整結束，重新開啟，開新對話，再貼一次 S2.1 的提示。

- 通過：回覆與 S2.1 相同，且看得到工具呼叫。
- 失敗：重開後 `claudex` 沒有載入或查不到。

**Codex**：先建一個測試資料夾（從 demo 複製，demo 本身不動）：

```bash
git clone D:/claudex-m1/demo D:/claudex-m1/s2/codex-s23
```

在 Codex 開**新**對話，工作資料夾選 `D:\claudex-m1\s2\codex-s23`，貼上：

```text
這個專案的測試要怎麼跑，請先用 ClaudeX 的 search 查，不要猜。
任務：在 calc.py 加一個 sub(a, b) 函式，並在 test_calc.py 加一個對應的測試。
交付前必須：照 ClaudeX 查到的方式實際執行測試，並重新讀一次 calc.py 確認 sub 存在。
回覆時列出：用到的 ClaudeX 條目 ID 與 version、執行的測試指令、測試輸出的最後一行、calc.py 目前的行數。
```

預期：先呼叫 `search`（查到 `demo-test-command`），再執行 `py -3 -m unittest -v`，最後一行是 `OK`，然後讀回 `calc.py`。

自己核對：

```bash
cd D:/claudex-m1/s2/codex-s23 && py -3 -m unittest -v && wc -l calc.py
```

- 通過：Codex 的過程中 `search` 在執行測試之前；它回報的指令、`OK` 與行數和你的核對一致；兩個測試都通過。
- 失敗：沒有查 ClaudeX 就跑測試、沒跑測試就交付、或回報的行數與實際不符。

### S2.4 兩種用途的任務

照 [M4 擁有者實測套件](m4-owner-kit.md#跨宿主的兩種任務s24)。那套用自己的合成記憶庫 `D:\s24-trial\pool`，所以估算那一邊的宿主要暫時改指向它。以 Antigravity 為例：

先建立合成記憶庫與任務資料夾（`D:/s24-trial` 必須還不存在）：

```bash
cd D:/git/claudex && python -X utf8 -B acceptance/prototype.py prepare D:/s24-trial
```

- 成功：印出一個 JSON，含 `"pool": "D:\\s24-trial\\pool"`、`"tasks"`（`prototype`、`estimate` 兩個資料夾）與 `"hosts"`。
- 失敗：`can't open file`（不在 `D:/git/claudex`）、`prototype: use a new folder`（`D:/s24-trial` 已存在，改用新資料夾名，下面的路徑一起改）。這時不要往下做。

成功後再把 Antigravity 換到合成記憶庫（同一個 Git Bash 視窗，`PY` 要先照第 6 節開頭設定）：

```bash
cd D:/claudex-m1/evidence/stage-b
printf '{"host": "antigravity", "config": "C:/Users/User/.gemini/config/mcp_config.json", "scopes": ["global"], "read_only": false}\n' > inputs/antigravity-s24.json
switch() {  # 用法：switch 記憶庫 輸入檔；只接受 upgrade，啟動指令的 --repo 必須是給定的記憶庫
  rm -f apply-switch.json
  "$PY" -I -B -m claudex --repo "$1" adapter-plan --file "$2" > replan-switch.json
  "$PY" -I -B -c "import json,sys,os;p=json.load(open('replan-switch.json'));i=json.load(open(sys.argv[2]));a=p['stdio']['args'];assert p['ok'] and os.path.normcase(a[a.index('--repo')+1])==os.path.normcase(os.path.normpath(sys.argv[1])) and [r['status'] for r in p['items']]==['upgrade'],p;i['plan_id']=p['plan_id'];json.dump(i,open('apply-switch.json','w'),indent=2);print('plan_id',p['plan_id'])" "$1" "$2" \
    && "$PY" -I -B -m claudex --repo "$1" adapter-apply --file apply-switch.json; echo exit=$?
}
switch D:/s24-trial/pool inputs/antigravity-s24.json
```

預期：印出 `plan_id`、套用結果 `"status": "installed"` 與 `exit=0`（受管項目從主記憶庫換成 `D:\s24-trial\pool`）。之後重啟 Antigravity。`prototype\` 在 Code 分頁開，`estimate\` 在 Antigravity 開，照套件文件做完後執行 `cd D:/git/claudex && python -X utf8 -B acceptance/prototype.py verify D:/s24-trial`。

- 通過：`auto_passed: true`，且你確認 `owner_pending` 各項，以及兩條教訓分別由 Claude Code 與 Antigravity 寫回。
- 失敗：`auto_passed: false`（看 `tasks` 裡哪一項失敗）。

測完把 Antigravity 改回主記憶庫，再重啟 Antigravity：

```bash
cd D:/claudex-m1/evidence/stage-b
switch D:/claudex-m1/pool inputs/antigravity.json
```

預期同上，`exit=0`。之後用 S2.1 的提示確認查回 `demo-test-command`。

### S2.5 在 Claude Code 修正一條記憶，另一宿主新會話取得新版

1. 在 Code 分頁開 `D:/claudex-m1/demo` 的會話，貼上：

```text
用 ClaudeX 的 get 讀 demo-test-command，記下 version。
然後用 propose 送出同一個 ID 的修正：entry 用 get 回傳的欄位，但不要包含 approved_at 和 proposed_at；
把 body 改成 "In m1-demo, run the unit tests with `py -3 -m unittest -v` from the project folder; plain `python` is not on the agent's PATH. (S2.5 correction)"，
evidence 改成 "S2.5 correction made in Claude Code"。
base 填剛才的 version，intent 用 "long-term"，event_id 用 "s25-correction-1"。
送出後回報工具的回傳結果。不要嘗試核准。
```

2. 在 Git Bash 核准：

```bash
$CX pending
$CX preview --json '{"event_id": "s25-correction-1"}'
$CX approve --json '{"event_id": "s25-correction-1", "digest": "<貼上 preview 輸出的 digest>"}'
git -C D:/claudex-m1/pool log --oneline -2
```

預期：`preview` 的差異只有 body 與 evidence；`approve` 成功；`log` 最上面是新 commit，下面是 `3040d18`。記下新 commit 的完整 SHA（`git -C D:/claudex-m1/pool rev-parse HEAD`）。

3. 在 Codex、Antigravity 或 Claude Desktop 聊天其中一個開**新**對話，貼 S2.1 的提示，並在最後加一句「另外附上 get 回傳的 body」。

- 通過：`version` 等於第 2 步的新 SHA（不是 `3040d18…`），body 結尾是 `(S2.5 correction)`。
- 失敗：仍是舊版本或舊 body。先確認宿主是新對話，再把回覆給 Claude。

## 7. HOST-07：以擁有者的 Codex 登入重跑並存紀錄

目的：補存 Codex 模型會話自己呼叫 `search`、`get` 並檢查檔案的原始紀錄（之前只有文字描述）。Agent 不碰 `~/.codex`，所以複製紀錄由你做。

1. 準備一個帶隨機值的檔案：

```bash
mkdir -p D:/claudex-m1/s2/host07 && cd D:/claudex-m1/s2/host07
python -c "import secrets;open('verify.txt','w',newline='\n').write('HOST07-'+secrets.token_hex(8)+'\n')"
cat verify.txt; wc -c verify.txt; sha256sum verify.txt | tee D:/claudex-m1/evidence/stage-b/s2/host07-verify.sha256.txt
```

預期：印出 `HOST07-` 加 16 個十六進位字元，24 bytes。

2. 在 Codex 桌面用你自己的登入開**新**對話，工作資料夾選 `D:\claudex-m1\s2\host07`，貼上：

```text
先用 ClaudeX 的 search 查 "demo tests python"，再對 demo-test-command 呼叫 get。
然後讀這個資料夾的 verify.txt。不要修改任何檔案。
只回覆一個 JSON：{"id": ..., "scope": ..., "version": ..., "source_ref": ..., "verify": "<verify.txt 的內容，不含換行>", "verify_bytes": <位元組數>}
```

預期：`id`、`scope`、`version`、`source_ref` 與 S2.1 相同（若已做 S2.5，`version` 是新 SHA）；`verify` 與第 1 步印出的值相同；`verify_bytes` 為 24。

3. 複製這次會話的紀錄（Codex 把會話存成 `~/.codex/sessions/年/月/日/rollout-*.jsonl`）：

```bash
V=$(tr -d '\r\n' < D:/claudex-m1/s2/host07/verify.txt); F=$(grep -l "$V" ~/.codex/sessions/*/*/*/rollout-*.jsonl | head -1); echo "$F"
cp "$F" D:/claudex-m1/evidence/stage-b/s2/host07-rollout.jsonl
grep -c claudex D:/claudex-m1/evidence/stage-b/s2/host07-rollout.jsonl
```

這裡用 `verify.txt` 的隨機值挑紀錄檔：這個值只出現在這次會話。不要改用「修改時間最新的檔案」：長時間執行的其他 Codex 會話會持續寫入較早日期的紀錄檔，修改時間反而最新。

預期：`echo` 印出剛好一個檔案；`grep -c` 大於 0。若 `echo` 印出空白，表示 Codex 沒有讀 `verify.txt`，記為失敗。

- 通過：紀錄中看得到對 `claudex` 的 `search`、`get` 呼叫與回傳，回覆的值與 CLI、`verify.txt` 一致。之後由 Claude 讀這份複本整理成驗收紀錄。
- 失敗：Codex 沒有呼叫工具、紀錄中找不到 `claudex`、或值不一致。

## 8. 做完之後

- 把第 6、7 節存下的檔案告訴 Claude，由 Claude 核對並更新 [驗收報告](acceptance.md) 與路線圖。
- 測試結束想移除 ClaudeX：照第 4 節「還原」的建議做法，只刪掉 ClaudeX 加的那一段，再重啟宿主。做過 S2.3、HOST-07 之後 Codex 的設定檔一定已被 Codex 改過，不要整份換回備份。
- 範圍 `project:m1-demo` 只是為了這次實測；正式使用時是否給其他宿主這個範圍，由你決定，改 `inputs/<宿主>.json` 的 `scopes` 後，用 S2.4 的 `switch D:/claudex-m1/pool inputs/<宿主>.json` 套用（狀態會是 `upgrade`）。
