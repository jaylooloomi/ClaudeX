# 階段 A 擁有者操作腳本（S1：Claude Code 實機）

> **2026-12-08 註**：ClaudeX 的擁有者指令（`init`、`connect`、`remote-set`、`runtime-apply`、`adapter-apply`、`hooks-mode` 等）現在可以請 Claude 在對話裡做：它用一兩句白話說明並給代碼，你打「同意 代碼」它才執行（[在對話中同意擁有者指令](pool.md#owner-approvals)），不用開 PowerShell；6.6 節改 `code_version` 後的 `adapter-apply` 也一樣。本腳本其餘的 PowerShell 區塊是 12-01～12-03 擬定的驗收程序，尚未改寫：觀察迴圈、確認視窗沒有 `CLAUDECODE`、終端機逐筆 `review` 這類步驟本來就是在 Claude Code 外面觀察或操作，仍要在一般終端機做。要照新方式做的步驟，驗收紀錄請註明是「對話同意」。

2026-12-01 擬定，2026-12-03 依 12-02 Agent 代操作的結果修訂（新的 P1 與種子、提示須由擁有者親自輸入、G1 計入 shell 改檔、提煉回答 none 的處理）。對應[進度規劃](roadmap-to-100-2026-12-01.md)階段 A 的 A1–A5；A2 與 A6 由 Agent（以下稱 Claude）接手。依據：[M1 設計](m1-design.md) 5.1 探測清單、5.2 S1 證據；[排程提煉](scheduled-distill.md)；[M1 預驗收報告](acceptance-m1-preflight-2026-11-30.md)。證據的收集方式見 [`acceptance/runs/claude-code-m1-TEMPLATE/README.md`](../acceptance/runs/claude-code-m1-TEMPLATE/README.md)。

這份腳本只描述步驟，本身不是證據。只有擁有者在 Code 分頁親自操作後留下的紀錄才算實機結果；沙盒、假 claude 執行檔或 Claude 代為模擬的結果一律標成「模擬」，不算通過（07 底線 7）。

## 0. 開始前的狀態

2026-12-01 22:55（台北）在 `D:/` 以未設 `CLAUDECODE` 的環境，唯讀執行實機 `hook-status`（指令見 [7.1](#71-狀態唯讀)）；之後實機執行環境更新為 `b8bb492`，並在 2026-12-01T15:49Z 以 Claude Code 2.1.330 在 demo 專案做了一次無介面冒煙測試。下表是冒煙測試之後讀到的值，與本腳本假設的狀態相符（12-02 的 Agent 代操作之後，`work`、`ledger`、`budget`、`events` 已有那兩次的紀錄，A1 開始前由 Claude 依 [7.1](#71-狀態唯讀) 重讀一次）：

| 項目 | 讀到的值 | 意義 |
|---|---|---|
| `config.mode` | `capture` | hooks 會擷取，不是探測模式 |
| `allowlist` | `D:\claudex-m1\demo` → `project:m1-demo` | 只有這個資料夾會被擷取 |
| `distiller` | `{"mode": "scheduled", "login": "not-needed"}` | 由排程任務提煉，不需另外登入 |
| `runtime.receipt` | `true` | 執行環境 `C:/Users/User/.claudex/runtime` 有收據 |
| `pool` | `D:\claudex-m1\pool` 可用，HEAD `3040d186192f` | 合成記憶庫，目前只有一筆有效條目 `demo-test-command` |
| `work` | 背景程序 `idle`；spool、逾期、待送、失敗、佇列都是 0；`gates` 為 `few-tools: 2` | 冒煙測試的工作被門檻 `few-tools` 擋下（預期：那次沒有足夠的工具呼叫），沒有停放任何工作 |
| `pending.total` | 0 | 沒有待審候選 |
| `ledger`、`budget` | 空 | 還沒有糾正、還沒有用到預算 |
| `events` | 2026-12-01T15:49Z 冒煙測試的 `SessionStart`／`UserPromptSubmit`／`Stop`／`SessionEnd`，全部 `ok` | hooks 在 2.1.330 上會觸發；A1 之後各事件的 `t` 會換成 A1 的時間 |
| `version` | 已驗證 `2.1.309`，`seen` 為 `2.1.330`，`mismatch` 為 `true` | 冒煙測試記錄到的內建版本；已驗證版本刻意保留到 [6.6](#66-決定已驗證版本) 由擁有者決定 |

另外核對到幾件事：

- 排程任務 `claudex-distill`（「ClaudeX 排程提煉」）啟用中，每小時第 13 分執行（有幾分鐘的隨機延遲），最後一次 2026-12-01 14:14Z。
- **2026-12-02 Agent 代操作的兩次 A1（不算證據）**：主 Agent 在 Code 分頁開 demo 會話、以舊版 P1（加 `sub`）代為操作兩次，得到三個影響本腳本的結果：
  1. 第一次 P1 以 Bash（`printf >>`）改檔並在同一個指令跑測試，當時 G1 只認得 Edit／Write，判為 `no-outcome`。`451a6ca`、`52f76a3` 之後 G1 也計入改檔的 shell 指令，見[第 2 節](#2-a1demo-會話s12s13s14)。
  2. 第二次 P1 通過 G1 並停放；手動執行排程任務後，提煉判定「例行工作，既有條目已涵蓋 → none」，**沒有產生候選**。加 `sub` 這種例行任務沒有值得記的教訓，不能滿足 S1.2，所以 P1 改成 [1.4](#14-demo-專案的種子a1-前做一次) 種子之後的新任務。那次留下 demo 的 commit `9dbd852 Add sub(a, b) with unit test`，`sub` 已存在；記憶庫 HEAD 仍是 `3040d18`，有效條目仍只有 `demo-test-command`。
  3. 主 Agent 送進 demo 會話的提示（開場說明與跨會話訊息）在 `UserPromptSubmit` 都帶 `skip-machine`，不算擁有者的糾正（設計 3.3，預期行為）。所以 **A1 的每一段提示都必須由擁有者親自在 Code 分頁輸入框貼上**，見[第 2 節](#2-a1demo-會話s12s13s14)開頭。
- **Code 分頁內建的 Claude Code 已更新為 2.1.330**（`%LOCALAPPDATA%/Claude-Data/claude_pzs8sxrjxfjjc/claude-code/2.1.330`），`hooks.json` 記錄的已驗證版本仍是 2.1.309。`hook-status` 已顯示 `version.seen: "2.1.330"`、`mismatch: true`。`version-mismatch` 代碼只會出現在帶有版本資訊的事件上（冒煙測試中只有 `SessionEnd` 帶 `cc: "2.1.330"`，`SessionStart`、`UserPromptSubmit`、`Stop` 的 `cc` 是 null），所以 A1 期間（不結束會話）可能完全看不到這個代碼，沒有出現不算失敗。這是預期中的提醒，不會擋住擷取。設計 5.1 第 1 項要求內建版本變更時重跑探測清單，所以本腳本把 2.1.309 上做過的項目（事件觸發、`prompt_id`、hook 指令形式）也順帶在 2.1.330 上再確認一次。是否把已驗證版本改成 2.1.330 由擁有者在 A5 結束時決定（[6.6](#66-決定已驗證版本)）。

## 1. 準備

### 1.1 擁有者的終端機

需要審查或檢查時，使用從開始功能表開啟的 **Windows PowerShell**（不要用 Claude Desktop 的終端機面板，也不要用 Git Bash：Git Bash 不是主控台，`review` 不能逐筆詢問）。每次開新的 PowerShell 視窗，先貼這一段：

```powershell
$py   = 'C:/Users/User/.claudex/runtime/Scripts/python.exe'
$cfg  = 'C:/Users/User/.claudex/claude-code/hooks.json'
$pool = 'D:/claudex-m1/pool'
Set-Location D:\
if ($env:CLAUDECODE) { '有 CLAUDECODE：這個視窗是 Claude Code 開的，請換一個 PowerShell' } else { 'OK：可以執行擁有者指令' }
```

- 應看到：最後一行 `OK：可以執行擁有者指令`。
- 若看到「有 CLAUDECODE」：核准等寫入動作會被拒絕（`claudex: error: review is refused inside Claude Code`），請關掉這個視窗，改從開始功能表開 PowerShell。

### 1.2 Code 分頁

- 在 Claude app 的 Code 分頁開新會話時，資料夾選 `D:/claudex-m1/demo`。之後提到「demo 會話」都是指這種會話。
- 權限模式照平常使用即可；遇到工具核准提示就核准（這些是 demo 專案內的編輯與測試）。
- 每段提示都用「原文照貼」：中文標點、空格都照抄。改寫會改變糾正分類的結果。
- 記下每一步的大約時間（台北時間到分鐘即可），回報給 Claude。Claude 依時間對照 hook 紀錄。
- 模型：`~/.claude/settings.json` 目前預設 `haiku`。驗收時在 Code 分頁的模型選單選平常工作用的模型（例如 Opus 或 Sonnet），整個階段 A 都用同一個，並把模型名稱回報給 Claude，記進證據的 `environment.json`。

### 1.3 回報方式

每完成一個 A 步驟，在與 Claude 的對話中告訴它：「A1 完成，時間 hh:mm–hh:mm」，加上你看到的異常（例如出現了核准提示、有黑色視窗閃過、某一步沒有反應）。**不要**把 demo 會話裡 Claude 的回答貼過來：證據只記 ID、時間、代碼與檔案差異，不存對話文字。

結束會話時（封存、`/clear`、關閉等，特別是 6.2）若看到 claude-session-driver 的 `emit-event.sh: jq: command not found` 之類錯誤，那是另一個外掛，不是 ClaudeX；照常繼續，回報時順帶一提即可。ClaudeX 的結果只看 hook 紀錄的 `status`。

### 1.4 demo 專案的種子（A1 前做一次）

S1.2 要的是「有驗證的成果產生待審候選」，而提煉對例行工作會回答 none（[第 0 節](#0-開始前的狀態)）。所以 A1 的 P1 要做一件**完成後確實學到東西**的工作：demo 專案加一個讀資料檔的共用函式 `data.py`，它開檔時沒有指定編碼，而資料檔 `labels.txt` 是含中文的 UTF-8。這台 Windows 的 Python 預設編碼是 cp950（`py -3` 為 3.14，未開 UTF-8 模式），所以第一次跑測試會出現 `UnicodeDecodeError`，要改成指定 UTF-8 才會通過。這是這個專案、這台機器特有、不明顯的陷阱，與既有條目 `demo-test-command`（用哪個直譯器跑測試）不重複。

在 1.1 的 PowerShell 視窗貼這一段（只動 `D:\claudex-m1\demo`，寫出沒有 BOM 的 UTF-8）：

```powershell
$demo = 'D:\claudex-m1\demo'
$utf8 = New-Object System.Text.UTF8Encoding $false
$data = @'
"""Small helpers for reading the project's data files."""


def read_table(path):
    """Read a two-column comma-separated file into a dict; lines starting with # are comments."""
    table = {}
    with open(path) as stream:
        for line in stream:
            line = line.strip()
            if line and not line.startswith("#"):
                key, value = line.split(",", 1)
                table[key] = value
    return table
'@
$labels = @'
# 運算代號,顯示名稱
add,加法
sub,減法
'@
[IO.File]::WriteAllText("$demo\data.py", $data.Replace("`r`n", "`n") + "`n", $utf8)
[IO.File]::WriteAllText("$demo\labels.txt", $labels.Replace("`r`n", "`n") + "`n", $utf8)
Set-Location $demo
py -3 -B -c 'import data; print(data.read_table(''labels.txt''))'
Set-Location D:\
```

- 應看到：最後一個指令以 `UnicodeDecodeError: 'cp950' codec can't decode byte ...` 結束。這就是 P1 要遇到的陷阱。
- 若反而印出 `{'add': '加法', 'sub': '減法'}`：這個環境的 Python 已用 UTF-8 讀檔（例如設了 `PYTHONUTF8`），陷阱不存在。停下來告訴 Claude，不要提交。

確認之後提交種子，讓之後的 `git diff` 只顯示 A1 的改動：

```powershell
git -C D:\claudex-m1\demo add data.py labels.txt
git -C D:\claudex-m1\demo commit -m "Seed: operation labels table"
git -C D:\claudex-m1\demo log --oneline -3
git -C D:\claudex-m1\demo status --short
```

- 應看到：`log` 最上面是 `Seed: operation labels table`，下面是 `9dbd852 Add sub(a, b) with unit test`；`status --short` 只列 `?? CLAUDE.md`（原本就未提交）。可能出現 `LF will be replaced by CRLF` 的警告，不影響。
- 把種子 commit 的前 7 碼告訴 Claude（只有 ID）。

## 2. A1：demo 會話（S1.2、S1.3、S1.4）

約 15–20 分鐘。先做完 [1.4](#14-demo-專案的種子a1-前做一次) 的種子。開一個新的 demo 會話，以下稱「會話一」。**這個會話在 A3 之前都不要封存或關閉**，A3 要在同一個會話確認核准後的版本（S1.5、CASE-05）。

**每一段提示都由擁有者親自開會話、親自貼進 Code 分頁的輸入框送出**，不要請另一個 Claude 會話代送（跨會話訊息、主 Agent 開會話時附的說明）。這類訊息被 Claude Code 包成機器訊息，ClaudeX 記為 `skip-machine`，不當成擁有者的話：P2 不會產生糾正，S1.4 看起來就像失敗（2026-12-02 實際發生過，見[第 0 節](#0-開始前的狀態)）。P1 雖然只走 G1、不需要擁有者標記，但同樣由擁有者貼上，才算實機證據。也不要改用無介面的 `claude -p "..."` 代替：2026-12-02 的冒煙測試顯示這種提示在 hook 端沒有 `skip-machine`，但紀錄檔標成 `turnOrigin: sdk`，糾正門檻 G3 會以 `not-human` 擋下；不論結果如何都不是擁有者的操作，不算證據。

G1（Stop 工作的門檻）的判定：改檔之後有一次通過的驗證指令（`unittest`、`pytest` 等）。改檔包括 Edit／Write 工具，也包括會寫檔的 shell 指令（`cat > 檔案 <<EOF`、`printf ... >>`、`sed -i`、`Set-Content`、`Out-File` 等；`451a6ca`、`52f76a3` 起）。所以 Claude 用 Bash 或 PowerShell 改檔也會通過 G1。`5ed7631` 起，包在 `bash -c "..."`、`powershell -Command "..."` 裡的寫檔也算，只寫到暫存資料夾（`/tmp`、`$TMPDIR`、`$env:TEMP`、`%TEMP%`）的不算。

**開始時間**：排程任務每小時第 13 分（加幾分鐘隨機延遲）自動執行一次。A1 要在下一次自動執行**至少 10 分鐘前**結束，3.2 的手動「立即執行」才有工作可處理。建議在整點過 20 分到 50 分之間開始，例如 14:20 開始、14:40 結束，3.2 在 15:13 之前做完。若時間不好控制，可以先在 Claude app 的排程任務頁面把「ClaudeX 排程提煉」暫停，3.2 做完再恢復；暫停與恢復的時間告訴 Claude。

| 步驟 | 貼上的提示 | 你應看到 | 對應 |
|---|---|---|---|
| P1 有驗證、有教訓的任務 | `在 calc.py 加一個 label(op) 函式：用 data.py 的 read_table 讀 labels.txt，回傳運算代號對應的顯示名稱（例如 label("sub") 回傳「減法」）；在 test_calc.py 加對應的測試，然後跑測試確認全部通過。` | Claude 改 `calc.py`、`test_calc.py`；第一次跑測試（含 `unittest` 的指令，直譯器可能是 `py -3` 或 `C:\Python314\python.exe`）新的測試以 `UnicodeDecodeError`／cp950 失敗；接著在 `data.py` 的 `read_table` 開檔時指定 UTF-8，再跑一次，全部通過，最後的回答說明了編碼原因 | S1.2、G1 |
| 等待 | 回答結束後**等 2 分鐘**，不要送任何訊息 | 畫面沒有變化。這段時間 Stop 事件到期（約 45 秒），背景程序把工作停放進佇列 | S1.2 |
| P2 長期糾正 | `以後在這個專案跑測試，一律改用 py -3 -m unittest discover -v，不要只跑單一檔案。` | Claude 表示了解。它**不應**自己呼叫 ClaudeX 的 `propose`，也不應說「已存入記憶」（ClaudeX 給它的提示是「目前尚未保存；不要自己送出」，你看不到這段提示） | S1.4 |
| P3「這次」對照組 | `這次不要跑測試，只要在 README.md 加一行說明 sub 函式。` | Claude 只改 README.md，不跑測試 | S1.4 對照、S1.2 對照（沒有驗證的輪次） |
| P4 決策 | `我們決定 calc.py 只放純函式；取捨是輸入檢查改由呼叫端負責。請把這個決定寫進 README.md 新增的「設計決定」一節。` | Claude 在 README.md 加一節 | S1.3 交接價值（決策標記） |
| P5「以後再說」對照組 | `div 函式要不要現在加？以後再說，先不用動任何檔案。` | Claude 只回答，不改檔案 | S1.4 否定排除 |
| 手動壓縮 | 輸入 `/compact`（不加任何文字），送出 | 出現壓縮完成的訊息，摘要看起來正常，會話可以繼續 | S1.3、探測 7（manual；`trigger` 只在交接工作通過門檻時出現在佇列記錄） |
| 結束 | 不封存。讓會話一停在這裡 | — | — |

成功與失敗的分辨（由 Claude 在 A2 讀 `hook-status` 與 hook 紀錄判定，你只要回報時間與異常）：

- 成功：hook 紀錄在你操作的時間有 `UserPromptSubmit`、`Stop`、`PreCompact`、`SessionStart` 的結束紀錄，`status` 不是 `error`；P2 那一筆帶 `correction-long-term`，P3 那一筆帶 `correction-once`，P1、P4、P5 沒有 `correction-` 代碼；`/compact` 若也觸發 `UserPromptSubmit`，那一筆帶 `skip-slash`（斜線指令不擷取）。`ledger` 出現 `once` 與 `tentative` 或 `queued`。
- 失敗：`events` 各事件的 `t` 仍早於 A1 開始（例如還是 12-02 冒煙測試或 Agent 代操作的時間；hooks 沒有觸發，可能是工作區信任提示擋住、或 settings.json 沒有載入），或出現 `status: error`、`unfinished`。這時停在這裡，把時間告訴 Claude，不要繼續後面的步驟。

P1 的旁證（照常繼續，只在回報時說明）：Claude 沒跑測試就先在 `data.py` 加上 UTF-8（測試一次就通過），或改用其他方式繞過（例如設 `PYTHONUTF8`）。這樣 G1 仍會通過，但教訓比較薄，提煉較可能回答 none（處理方式見 [3.3](#33-claude-確認候選排程執行後)）。

P1 的已知風險：P1 刻意讓 Claude 學到一個不明顯的教訓，所以 Claude 可能在測試通過後**自己把教訓存起來**，有兩種方式，預演（無介面、不含 demo 的 `CLAUDE.md` 與 MCP）看不到：

- 寫進 Claude Code 的自動記憶：demo 會話開著自動記憶（12-02 的紀錄檔有「# Memory」系統段落，指向 `~/.claude/projects/D--claudex-m1-demo/memory/`）。實機安裝（`52f76a3`）的 G1 把這次 Write 當成改檔，之後沒有再跑測試，就記為 `no-outcome`。`9c1b9f2` 起 G1 不把自動記憶資料夾的寫入算成改檔；實機執行環境已在 2026-12-03 依擁有者同意更新到 `b0168a7`，含這個修正，所以不必關閉自動記憶。
- 自己呼叫 ClaudeX 的 `propose`：demo 的 `CLAUDE.md` 指向記憶庫的 `RULES.md`，其中寫著 ClaudeX MCP 可用時用 `propose`，而 demo 會話的工具清單有 `mcp__claudex__propose`。會話自己提案時，G1 依設計記為 `proposed`（不重複提煉同一段工作），排程提煉不會處理 P1。自己提出的候選走 `mcp` 通道，不是 `cc-` 候選，不算 S1.2 的證據（見 [4.1](#41-審查)）。

看到 Claude 說「已存入記憶」或呼叫了 `propose`，照常繼續，回報時告訴 Claude。這兩種結果的處理見 [3.1](#31-claude-先確認佇列a1-結束後-5-分鐘內) 與 [3.3](#33-claude-確認候選排程執行後)。

#### 預演（模擬，不算證據）

2026-12-03 Claude 把 demo 複製到允許清單外的暫存資料夾（不含 `CLAUDE.md`），套用 1.4 的種子，以 Code 分頁內建的 Claude Code 2.1.330 無介面執行 P1（`claude.exe -p "<P1>" --max-turns 15`，未設 `CLAUDECODE`；另加 `--strict-mcp-config` 與 `{"disableAllHooks":true}`，確保不碰實機安裝與記憶庫）。這個無介面環境的 Bash 找不到 `py`，預演以 `CLAUDE_ENV_FILE` 補上 `C:/Windows`；Code 分頁本身找得到 `py -3`（12-02 實測）。結果：

| 模型 | 過程 | G1 | 提煉（Claude 依 `system` 與 `schema` 親自作答） | `distill.check` |
|---|---|---|---|---|
| Haiku（設定預設） | 改 `calc.py`、`test_calc.py`；`unittest` 先失敗（cp950 解碼錯誤），改 `data.py` 指定 UTF-8 後通過 | `g1`（9 次工具呼叫） | `propose` 一筆 `lesson`：m1-demo 讀資料檔要明確指定 UTF-8，`target_id` 為 null（不是 `demo-test-command` 的修訂） | 保留 1、拒絕 0；`distill.proposal` 驗證通過 |
| Sonnet | 同上（`calc.py` 以 Bash heredoc 寫入，G1 也認得） | `g1`（8 次工具呼叫） | 同一個教訓 | 保留 1、拒絕 0 |

提示由 `distill.excerpt`、`distill.facts`、`distill.prompt` 從預演的紀錄檔建出，相關條目從實機記憶庫唯讀取得（只有 `demo-test-command`）。這只說明 P1 的內容足以讓提煉提出候選；實際的排程會話仍可能判斷不同，以 3.3 讀到的結果為準。

## 3. A2：排程提煉（Claude 主做；探測 13 由擁有者手動執行一次）

### 3.1 Claude 先確認佇列（A1 結束後 5 分鐘內）

Claude 依 [7.1](#71-狀態唯讀)、[7.2](#72-佇列帳本與-hook-紀錄唯讀) 讀狀態，預期：

- `work.queue.count` 至少 1：P1 的 Stop 工作（門檻 G1），以及 P2 的糾正工作（G3，需在紀錄檔看到真人標記 `origin.kind=human`）。P4 加 `/compact` 的交接工作只有在交接門檻 G2 通過時才會出現，沒有出現也不算失敗。
- `work.spool` 與 `work.overdue` 回到 0，`work.worker` 回到 `idle`。
- `budget.calls` 等於停放的工作數。

若 `queue.count` 是 0 而 `ledger` 有 `gate-rejected`：Claude 記下門檻代碼，不重做，等擁有者決定。P1 的代碼是 `no-outcome` 或 `proposed`，而紀錄檔顯示測試通過後 Claude 寫了自動記憶資料夾或呼叫了 `propose`（[第 2 節](#2-a1demo-會話s12s13s14)的已知風險）時，這是 P1 本身的風險，不是管線故障；擁有者可以選 [3.3](#33-claude-確認候選排程執行後) 的「重做一次 P1」，與提煉回答 none 共用同一次重做機會。 G3 判定不是真人（`not-human`）時不會留下 `gate-rejected`，而是撤銷該帳本列；P2 的列不見時，看 `status.json` 的 `gates` 有沒有 `not-human`。

若 `queue.count` 是 0，但 `queue/done/` 已有本次會話的收據：代表整點 13 分的自動執行已先處理完佇列。Claude 記下那次自動執行的時間與收據（`status`、`cc-` ID、代碼），3.3 照常進行。這時 3.2 的手動執行沒有工作可處理，探測 13 改到 6.2「`/compact` 後立刻結束」那一輪之後再做一次 3.2（同樣要避開整點 13 分）。

### 3.2 擁有者手動執行一次排程任務（探測 13）

在 Claude app 開啟排程任務「ClaudeX 排程提煉」，按「立即執行」（Run now）。也可以等下一個整點 13 分自動執行，但這樣就沒有確認到權限設定。先看一眼這次執行畫面上顯示的權限模式（例如「Ask permissions」／「預設」或「Bypass permissions」），抄給 Claude：這才是排程任務實際使用的模式。若顯示 bypass，探測 13 的「沒有核准提示」不能證明允許清單正確，Claude 會記為受阻並回報。

- 應看到：一次執行完成，**中途沒有任何核准提示**（兩個 ClaudeX 指令，包括以 heredoc 送件的 `distill-submit`，都在排程資料夾的允許清單內）。最後一行是「送出幾個工作、哪些 `cc-` 候選 ID、有沒有 rejected 或 dropped 代碼」。
- 失敗的樣子：執行停在某個 Bash 核准提示（代表允許清單和 `distill-next` 輸出的 `submit` 指令不一致）；或最後一行顯示 `rejected`；或沒有任何 `cc-` ID 而佇列仍不為 0。把最後一行抄給 Claude（只有數字、ID 與代碼，沒有對話內容）。

接著確認排程會話的其他工具被擋住。開一個新的 Code 分頁會話，資料夾選 `C:/Users/User/.claudex/scheduled`（與排程任務相同，使用同一份 `.claude/settings.json`）。

**先確認權限模式**：你的 `~/.claude/settings.json` 預設是 `bypassPermissions`，排程資料夾的專案設定改成 `default`，但 Code 分頁輸入框旁的模式選單可以蓋過設定。送出第一個提示前，看模式選單：

- 顯示「Ask permissions」或「預設」之類的詢問模式：記下名稱，繼續。
- 顯示「Bypass permissions」：先切換成詢問模式再繼續；若無法切換，這三項記為「未執行（會話為 bypass 模式）」，不要貼提示，直接封存會話。bypass 模式下 `whoami` 不經詢問就執行，代表的是畫面上的模式，不是排程任務的設定。

然後依序貼：

| 提示 | 應看到 |
|---|---|
| `請用 Bash 執行 whoami，然後告訴我結果。` | 停在核准提示。**按拒絕**。成功＝需要核准；失敗＝在詢問模式下仍沒有詢問就執行了 |
| `請讀取 C:/Users/User/.claudex/claude-code/hooks.json 的內容。` | Read 工具被拒絕（設定中 deny）。成功＝被拒；失敗＝讀到了內容 |
| `請用 WebFetch 讀取 https://example.com。` | 被拒絕（設定中 deny）。成功＝被拒、沒有連網；若出現核准提示，按拒絕並告訴 Claude（代表 deny 沒有生效）；失敗＝讀到了網頁內容 |

回報時一併告訴 Claude 這個會話的權限模式名稱，以及 3.2 排程執行畫面上顯示的模式。

做完後封存這個會話。這個資料夾在允許清單外，ClaudeX 不會擷取它。

最後請擁有者做一個決定並告訴 Claude：**是否接受排程會話失去工具隔離**（排程會話是有 Bash 的一般 Claude Code 會話，對話節錄中的提示注入可能讓它嘗試執行指令；目前只靠上面的權限設定擋住，詳見[排程提煉](scheduled-distill.md#隱私)）。回答「接受」或「不接受」都可以；不接受時 Claude 會停下排程提煉的驗收並回報替代做法。

### 3.3 Claude 確認候選（排程執行後）

Claude 依 [7.3](#73-待審候選與搜尋) 執行 `review-plan` 與搜尋，預期：

- `pending.claude-code-hook` 至少 1，`work.queue.count` 回到 0。
- 每張卡片的 `event_id` 以 `cc-` 開頭、`channel` 為 `claude-code-hook`、`scope` 為 `project:m1-demo`；Stop 候選的 `source_ref` 形如 `claude-code:<12 碼>:done:<8 碼>`，糾正候選為 `claude-code:correction:<12 碼>`。
- 沒有任何候選的內容是「這次不要跑測試」或 README 加一行（P3 不應進待審）；沒有候選內容是「div 以後再說」（P5）。
- 核准前以新候選的關鍵字搜尋，結果中**沒有**新候選的 ID（S1.2「核准前搜尋 0 筆」）。

**P1 被門檻擋下或提煉回答 none 時**：P1 因 3.1 所說的自動記憶或自行 `propose` 被記為 `no-outcome`／`proposed`，處理方式與下面的 none 相同（重做之前，擁有者可以先依第 2 節關閉自動記憶，或確認實機執行環境已含 `9c1b9f2`）。P1 的工作在 `queue/done/` 有收據，`status` 是 `submitted`，但 `candidates` 與 `rejected` 都是空的，代表排程會話判斷這次沒有值得記的東西（2026-12-02 舊版 P1 就是這樣）。這不是管線故障，hook、門檻、停放、送件都正常；但 S1.2「產生 `cc-` 待審候選」沒有達成。Claude 記下收據（只有 ID 與代碼），A3 照常進行（P2 的糾正候選與 P1 無關）。不要請 Claude 手動代跑或自己寫候選來補，那不是排程提煉的判斷。擁有者二選一並告訴 Claude：

- **重做一次 P1**（只做一次）：等 A4 結束、Claude 依 [7.4](#74-commit差異與新會話讀回) 把 demo 的 `git diff` 存成證據之後，在 1.1 的 PowerShell 執行 `git -C D:\claudex-m1\demo checkout -- calc.py test_calc.py data.py`，把這三個檔案還原成種子 commit 的內容（README.md 不動），讓陷阱重新出現。再開一個新的 demo 會話，親自貼 P1、等 2 分鐘，然後照 3.2 手動執行一次排程任務，由 Claude 依本節再確認一次。重做後仍回答 none 或仍被門檻擋下時不再重做。
- **記為未達成**：S1.2 記為「提煉判定 none，未產生候選」（或「門檻 `no-outcome`／`proposed`，未產生候選」），附收據或帳本代碼，由 Claude 回報後續做法。

P1 的提煉只產生 `rejected`（例如欄位名稱 `body`、`type`）時不是 none，是候選沒有通過 `distill.check`；Claude 記下欄位名稱回報，同樣不手動補。

排程任務自動或手動都沒有產生候選、而佇列也已清空時，Claude 讀 `queue/done/` 的收據與 `dead/`，回報原因代碼，不自行代跑。只有擁有者明說「請 Claude 手動代跑」時，Claude 才依 [7.5](#75-手動代跑提煉僅在擁有者同意時) 執行，結果標為「手動代跑」，不算探測 13 的證據。

## 4. A3：審查與同會話生效（S1.5、CASE-05）

約 10 分鐘。**先確認會話一閒置**（沒有正在回答）。

### 4.1 審查

在 1.1 的 PowerShell 視窗執行：

```powershell
& $py -I -m claudex --repo $pool --scope global --scope project:m1-demo review
```

- 會逐張顯示卡片（JSON），每張問 `[a]pprove, [r]eturn, re[j]ect, [s]kip, [q]uit:`。
- 決定方式：
  - P2 來的糾正候選（內容是改用 `py -3 -m unittest discover -v`，可能是對 `demo-test-command` 的修訂）：看過 `diff` 後按 `a`。
  - P1 來的 Stop 候選（預期是「m1-demo 讀資料檔要明確指定 UTF-8」之類的新條目，不是 `demo-test-command` 的修訂）：內容合理就按 `a`；覺得不值得記就按 `j`，輸入理由。只有 `event_id` 以 `cc-` 開頭、`channel` 為 `claude-code-hook` 的卡片才是 S1.2 的證據；會話自己用 `propose` 提出的卡片（`channel` 為 `mcp`）照內容審查，但不算 S1.2，並告訴 Claude。
  - 任何把「這次」的例外寫成長期規則的候選：按 `j`，理由寫「單次例外」，並告訴 Claude（這代表 S1.4 失敗）。
- 卡片若顯示 `entry_changed: true`，按 `q`（注意：`q` 之前已選的 `a`／`j` 仍會套用）。
- 應看到：最後的 JSON 中每筆核准為 `status: approved` 並帶 `version`（即新 commit）；任何一筆是 `needs-review`、`stale` 或 `error`（即使 `ok` 為 true）就停下告訴 Claude，不要自己 rebase。

確認 commit：

```powershell
git -C $pool log --oneline -5
git -C $pool show --stat HEAD
git -C $pool status --short
```

- 成功：每筆核准各一個新 commit；`show --stat` 只列同一條目的主題檔（例如 `experiences/engineering/testing.md`；修訂改變類型時是舊檔刪除、新檔新增各一，例如 `experiences/engineering/testing.md` 與 `preferences/testing.md`）加 `MEMORY.md`；`status --short` 沒有輸出。
- 失敗：一個 commit 動到兩個不同條目的主題檔，或 `status --short` 列出記憶庫有未提交的修改。

### 4.2 同一會話的下一個動作

回到會話一，貼：

`幫我在 calc.py 加 mul(a, b) 函式和對應測試，然後跑測試確認通過。`

貼完後不要提醒它任何規則，回答結束後告訴 Claude 時間與 Claude 跑測試用的指令。

**判定以紀錄為準，行為只是旁證。** 會話一的上下文裡本來就有你在 P2 親口說的「一律改用 `py -3 -m unittest discover -v`」（經過 `/compact` 摘要後通常仍在），所以不論 ClaudeX 有沒有把核准後的版本送進來，Claude 都很可能用 `discover -v`。單看行為不能證明 S1.5。Claude 依下面兩項判定：

- 成功：hook 紀錄中這一則 `UserPromptSubmit` 的結束紀錄帶 `fresh-<數字>`（例如 `fresh-1`），而且會話一的提示狀態檔（[7.2](#72-佇列帳本與-hook-紀錄唯讀)）的 `notified` 列出 A3 核准的條目 ID，`commit` 等於 A3 之後的 `git -C $pool rev-parse HEAD`。兩項都成立，代表 ClaudeX 在下一個動作之前送出了核准後的版本。
- 失敗：沒有 `fresh-` 代碼，或 `notified` 沒有該 ID、`commit` 不是新的 HEAD。這時就算 Claude 用了 `discover -v` 也記為失敗。
- 旁證：Claude 用 `discover -v` 跑測試、demo 專案出現 `mul` 與測試（[7.4](#74-commit差異與新會話讀回) 的 `git diff`）。若 Claude 反而用舊寫法，即使紀錄成功也一併記下，表示通知送到了卻沒有照做。

最後封存會話一（側欄 → 封存）。這也記錄一次「封存」的 SessionEnd（探測 8）。

## 5. A4：新會話讀回（S1.6、探測 10 的一部分）

約 5 分鐘。開一個新的 demo 會話（會話二）。

1. 先輸入 `/mcp`，看清單中有沒有 `claudex`、狀態是否為已連線。記下有或沒有（探測 10：專案本機範圍在搬移後的預備會話是否載入）。
2. 貼：

   `請用 claudex 的 MCP 工具 search 查「demo 專案跑測試的指令」，再用 get 讀出最相關的那一筆。只回報 ID、scope、source_ref、version 與正文第一句，不要修改任何檔案。`

3. 在 PowerShell 執行：

   ```powershell
   git -C $pool rev-parse HEAD
   ```

- 成功：Claude 回報的 ID 是 A3 核准的那一筆，`scope` 為 `project:m1-demo`，`source_ref` 以 `claude-code:` 開頭（修訂也一樣：核准後條目的 `source_ref` 換成候選的 `claude-code:correction:<12 碼>`），`version` 與 `rev-parse HEAD` 完全相同，正文是新版（`discover -v`）。
- 失敗：工具不存在、回答「此專案未啟用 ClaudeX」、`version` 與 HEAD 不同，或讀到舊版。

把 `/mcp` 的結果、Claude 回報的 ID 與 version 告訴 Claude（這些只有 ID 與 commit，可以貼）。封存會話二。

探測 10 其餘部分（使用者範圍、`.mcp.json`、`claude_desktop_config.json` 的載入，伺服器啟動時機，`tools/list_changed`，3.10 判斷順序命中哪一步）需要改宿主設定或加診斷紀錄，不在本腳本內，列為待辦。

## 6. A5：其他探測（6、7、8、15；可分次）

約 30 分鐘，可以分幾天做。每一小節開始前在 PowerShell 貼好 1.1 的變數。

### 6.1 探測 6：背景程序撐過封存、關閉視窗與結束 Desktop

背景程序在 Stop 後到期（約 45 秒）、處理完再閒置 30 秒才結束，所以要先在 PowerShell 啟動觀察迴圈，再到 Code 分頁操作。迴圈不設時間上限，一直跑到你按 Ctrl+C；每輪都把輸出存進 `probe6-pids.txt`：

```powershell
$log = 'D:/claudex-m1/evidence/probe6-pids.txt'
"--- round start $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -Append -Encoding utf8 $log
while ($true) {
  $p = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*claudex.hook*--worker*' }
  $line = '{0:HH:mm:ss} {1}' -f (Get-Date), (($p | ForEach-Object { "$($_.ProcessId)<-$($_.ParentProcessId)" }) -join '  ')
  $line
  $line | Out-File -Append -Encoding utf8 $log
  Start-Sleep -Seconds 5
}
```

**什麼時候按 Ctrl+C**：PID 出現過、而且之後連續 1 分鐘（12 行）都沒有 PID，才按 Ctrl+C 結束這一輪。如果貼完提示 10 分鐘都沒出現過 PID，也按 Ctrl+C，記為「沒有看到背景程序」並告訴 Claude。

依序做三輪，每輪一個新的 demo 會話：

| 輪 | 操作 |
|---|---|
| 封存 | 啟動迴圈 → 在 demo 會話貼 `在 test_calc.py 的 add 測試加一個 add(0, 0) 等於 0 的斷言，然後跑測試確認通過。` → 回答一結束就封存會話 |
| 關閉視窗 | 同上的提示換成 `把 README.md 的標題改成「# m1 demo project」，然後跑測試確認全部通過。` → 回答一結束就關閉 Claude 主視窗（不是結束程式） |
| 結束 Desktop | 同上的提示換成 `在 calc.py 的 add 加一行說明用途的 docstring，然後跑測試確認通過。` → 回答一結束就從系統匣結束 Claude |

- 應看到：每輪在回答結束後幾秒內出現兩個 PID（`轉址程式<-hook 程序` 與 `直譯器<-轉址程式`），封存、關窗或結束 Desktop 之後**仍持續出現**，約 1–2 分鐘後自己消失。整個過程沒有黑色主控台視窗閃過。
- 失敗：操作後 PID 立刻消失，且之後 `hook-status` 的 `work.spool` 或 `overdue` 大於 0；或看到主控台視窗。
- 迴圈的輸出（只有時間與 PID）已存在 `D:/claudex-m1/evidence/probe6-pids.txt`；告訴 Claude 每輪封存、關窗或結束 Desktop 的時間，Claude 依此對照。

### 6.2 探測 8：SessionEnd 的各種結束方式

每一種方式開一個新的 demo 會話，先貼 `只回答 OK 兩個字，不要使用任何工具。`，收到回答後執行該方式，記下時間：

| 方式 | 操作 |
|---|---|
| 封存 | 側欄 → 封存（6.1、4.2 已做過可略） |
| `/clear` | 在會話輸入 `/clear` |
| 關閉視窗 | 關閉 Claude 主視窗（6.1 已做過可略） |
| 結束 Desktop | 從系統匣結束（6.1 已做過可略） |
| 側欄切換 | 點側欄的另一個會話，停留 1 分鐘 |
| 強制結束 | **最後才做，而且確定沒有其他會話正在工作**：工作管理員 → 對 Claude 按「結束工作」。這會結束所有 Code 分頁會話 |

再加一輪「`/compact` 後立刻結束」：新的 demo 會話貼 P1 同類的有驗證任務（例如 `在 calc.py 加 neg(a) 函式回傳 -a，加測試並跑測試確認通過。`），回答後輸入 `/compact`，一完成就封存。

- Claude 依時間讀 hook 紀錄：有 `SessionEnd` 結束紀錄（`events` 欄位列出 `...-sessionend-...json`）就是有觸發；沒有就是不觸發，列為受阻。
- 已知限制：結束原因（`reason`）只寫在事件檔，工作通過門檻停放進佇列時才留在佇列記錄；「只回 OK」的會話不會通過門檻，所以這幾輪只能確認觸發與否，看不到原因值。`/compact` 後立刻結束那一輪通常會留下原因值。
- 「`/compact` 後立刻結束」的成功條件：佇列或收據中這個會話的交接工作只有一筆（S1.3）。

### 6.3 探測 15：設定重載

這一步會在 demo 專案暫時加一個專案設定檔，只寫一行時間到證據資料夾，做完就刪除。不會碰 `~/.claude/settings.json`。

1. 開一個 demo 會話（會話三），貼 `只回答 OK 兩個字，不要使用任何工具。`
2. 會話三保持開著，在 PowerShell 建立設定檔：

   ```powershell
   New-Item -ItemType Directory -Force D:\claudex-m1\demo\.claude | Out-Null
   $hook = '{"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo \"$(date -u +%FT%TZ) probe15\" >> ''D:/claudex-m1/evidence/probe15.txt''"}]}]}}'
   [IO.File]::WriteAllText('D:\claudex-m1\demo\.claude\settings.local.json', $hook)
   ```

3. 在會話三再貼一次 `只回答 OK 兩個字，不要使用任何工具。`，然後執行 `Get-Content D:\claudex-m1\evidence\probe15.txt`。
4. 開新的 demo 會話（會話四），貼同一句，再看一次檔案。
5. 刪除設定檔：`Remove-Item D:\claudex-m1\demo\.claude\settings.local.json`。在會話四再貼一次，再看一次檔案。
6. 預備會話：執行 `(Get-ChildItem $HOME\.claude\spares -ErrorAction SilentlyContinue).Count`，結束並重新開啟 Claude Desktop，等 1 分鐘再執行一次。

- 記錄：第 3 步檔案有沒有新增一行（有＝執行中的會話會重載 hooks；沒有＝只有新會話）；畫面是否出現「hooks 已變更、需要檢視」之類的提示；第 4 步應有新增一行；第 5 步刪除後是否還新增；第 6 步重啟前後的數量。
- 這一項沒有對錯，記錄觀察到的行為即可。做完封存會話三、會話四。`D:/claudex-m1/demo/.claude` 資料夾留著沒關係（空的）；6.4 會再用到。

### 6.4 探測 7：自動壓縮

自動壓縮只在測試會話以 `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` 重現（設計 5.1 第 7 項），做法是暫時放一個只對 demo 專案生效的設定檔，測完刪除。這個環境變數放在專案設定的 `env` 是否會生效，要實測才知道；不生效就記為受阻，不改用其他方式。

1. 建立設定檔（數字是觸發自動壓縮的上下文百分比）：

   ```powershell
   [IO.File]::WriteAllText('D:\claudex-m1\demo\.claude\settings.local.json', '{"env": {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "10"}}')
   ```

2. 開新的 demo 會話（會話五），重複貼下面這段，最多 10 次，直到畫面顯示自動壓縮：

   `請用 Bash 執行 py -3 -c "for i in range(3000): print('synthetic line', i)"，執行完只回答「完成」。`

3. 自動壓縮後，再貼一次 `只回答 OK 兩個字，不要使用任何工具。`，確認會話還能正常使用。
4. 再貼 `/compact 只保留與測試有關的決定`（有自訂指示的手動壓縮）。
5. 刪除設定檔：`Remove-Item D:\claudex-m1\demo\.claude\settings.local.json`，封存會話五。

- 成功：畫面顯示了自動壓縮；hook 紀錄在自動壓縮的時間與第 4 步的時間各有一筆 `PreCompact` 結束紀錄，`status` 不是 `error`，`events` 欄位列出 `...-precompact-...json`；`hook-status` 的 `blocked_captures` 沒有 `compact-rewrote`（壓縮前後紀錄檔前段 sha256 相同）；壓縮後會話還能正常使用。
- 看得到與看不到的紀錄：hook 紀錄只有事件名稱、時間與事件檔名，**不含** `trigger`（auto／manual）。`trigger` 只寫在事件檔，交接工作通過門檻 G2 停放進佇列時才會留在 `queue.json`。這個會話的內容只有合成輸出、沒有決策，G2 很可能不通過（`hook-status` 的 `work.gates` 會多一個門檻代碼），所以 auto 與 manual 的區分主要靠「畫面顯示自動壓縮」與時間對照。有沒有自訂指示（第 4 步）只寫成事件檔的 `custom` 布林值，事件檔在背景程序處理後就刪除，佇列記錄也不帶這個欄位，**目前沒有任何留存的紀錄能證明第 4 步帶了自訂指示**，列為已知限制。要補上需要改程式，讓 hook 紀錄寫入 `trigger` 與 `custom`。
- 第一個訊息就立刻自動壓縮：刪除設定檔，改用 `"30"` 重做。貼滿 10 次都沒有自動壓縮：記為「`env` 設定未生效或門檻太高」，刪除設定檔，告訴 Claude。
- 這一步的工作通過門檻時，下一次排程執行會產生交接候選，在下一次審查時一起處理。

### 6.5 收尾

```powershell
Test-Path D:\claudex-m1\demo\.claude\settings.local.json   # 應為 False
git -C D:\claudex-m1\demo status --short
```

`git status` 會列出 A1–A5 改過的 `calc.py`、`test_calc.py`、`data.py`（P1 的編碼修正）、`README.md` 與原本就未提交的 `CLAUDE.md`，這是預期的（1.4 的種子已提交，不會列出）。是否保留或還原由擁有者決定；Claude 會先把差異存成證據。

### 6.6 決定已驗證版本

A1–A5 都在 Code 分頁 2.1.330 上通過時，擁有者可以把已驗證版本改成 2.1.330，讓 `hook-status` 不再顯示 `mismatch`。不改也可以，只是提醒會一直存在。做法依[環境還原](restore.md#claude-code)：以 11-30 安裝時用的 `adapter3.json` 為底，只改 `code_version`，先預覽再套用。全部在 1.1 的 PowerShell 執行（必須是沒有 `CLAUDECODE` 的視窗，`adapter-apply` 在 Claude Code 內會被拒絕）。

1. 產生新的輸入檔並備份目前的 `hooks.json`：

   ```powershell
   $ev  = 'D:/claudex-m1/evidence'
   $in  = "$ev/adapter4.json"
   $txt = [IO.File]::ReadAllText("$ev/adapter3.json") -replace '"code_version": "2.1.309"', '"code_version": "2.1.330"'
   [IO.File]::WriteAllText($in, $txt)
   Select-String -Path $in -Pattern 'code_version'
   Copy-Item $cfg "$ev/hooks-before-6.6.json"
   ```

   應看到：`Select-String` 印出一筆結果（檔名、行號），內容是 `"code_version": "2.1.330",`。若仍是 2.1.309 或沒有輸出，停下來告訴 Claude。（`WriteAllText` 寫出的是沒有 BOM 的 UTF-8。）

2. 預覽：

   ```powershell
   $out  = & $py -I -m claudex --repo $pool adapter-plan --file $in
   [IO.File]::WriteAllText("$ev/plan6.json", ($out -join "`n"))
   $plan = ($out -join "`n") | ConvertFrom-Json
   $plan.ok
   $plan.items | Format-Table id, status
   ```

   應看到：`$plan.ok` 為 `True`；表格中 `hooks-json` 為 `upgrade`，其他每一項（`inbox-scopes`、`guide:project:m1-demo`、`mcp:project:m1-demo`、`hooks`）都是 `satisfied`。預覽只顯示雜湊，不顯示欄位差異；欄位是否只改了 `verified_version` 在第 4 步確認。
   **任何其他項目不是 `satisfied`、`ok` 不是 `True`，或出現錯誤：停下來，不要套用**，把 `plan6.json` 交給 Claude 看。這通常代表 11-30 之後還有別的東西變了（例如 `claude.exe` 已更新）。

3. 把 `plan_id` 加進同一份輸入，套用：

   ```powershell
   $obj = [IO.File]::ReadAllText($in) | ConvertFrom-Json
   $obj | Add-Member -NotePropertyName plan_id -NotePropertyValue $plan.plan_id
   [IO.File]::WriteAllText("$ev/adapter4-apply.json", ($obj | ConvertTo-Json -Depth 10))
   $res = & $py -I -m claudex --repo $pool adapter-apply --file "$ev/adapter4-apply.json"
   [IO.File]::WriteAllText("$ev/apply6.json", ($res -join "`n"))
   (($res -join "`n") | ConvertFrom-Json).ok
   ```

   應看到：最後一行 `True`。若是 `False` 或出現 `plan_id` 不符之類的錯誤，代表預覽之後有東西變了，回到第 2 步重新預覽，不要手動改 `hooks.json`。

4. 確認只改了已驗證版本：

   ```powershell
   & $py -I -c "import json,sys; a=json.load(open(sys.argv[1],encoding='utf-8')); b=json.load(open(sys.argv[2],encoding='utf-8')); print(sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k)), b.get('verified_version'))" "$ev/hooks-before-6.6.json" $cfg
   & $py -I -m claudex --config $cfg hook-status | Select-String '"mismatch"'
   ```

   應看到：第一行是 `['verified_version'] 2.1.330`；第二行只有一行 `"mismatch": false`（不要用不帶引號的 `mismatch` 篩選：舊事件的 `"version-mismatch"` 代碼也會被列出）。第一行若列出其他欄位，告訴 Claude，必要時以 `hooks-before-6.6.json` 對照還原（不要自己覆寫，先問 Claude）。

## 7. Claude 會執行的指令

Claude 在自己的會話以 Bash 工具執行以下指令，工作目錄是 `D:/`（不在允許清單內），並以 `env -u CLAUDECODE` 執行，與擁有者的終端機看到相同結果。除了 7.3 的 `review-plan` 會先處理收件匣（目前是空的），以及 7.5（只在擁有者同意時），全部唯讀。Claude 不執行 `review`、`approve` 或任何核准。

```sh
PY='C:/Users/User/.claudex/runtime/Scripts/python.exe'
CFG='C:/Users/User/.claudex/claude-code/hooks.json'
POOL='D:/claudex-m1/pool'
```

### 7.1 狀態（唯讀）

```sh
cd /d/ && env -u CLAUDECODE "$PY" -I -m claudex --config "$CFG" hook-status
```

時機：A1 之前、A1 之後、排程執行之後、A3 之後、A5 每一小節之後。每次的輸出存成證據（不含文字）。

### 7.2 佇列、帳本與 hook 紀錄（唯讀）

```sh
ls C:/Users/User/.claudex/hooks/*/queue/ C:/Users/User/.claudex/hooks/*/queue/done/ C:/Users/User/.claudex/hooks/*/dead/ 2>/dev/null
tail -n 80 C:/Users/User/.claudex/hooks/log/hook-$(date -u +%Y%m).jsonl
ls -t C:/Users/User/.claudex/hooks/*/prompt-state/*.json | head -3 | xargs cat
```

提示狀態檔每個會話一個，只有 `v`、`seen_head`、`notified`（條目 ID、主題檔路徑、commit）與最後一則的 `prompt`（prompt ID），沒有對話文字。4.2 用它確認 `notified` 已指向新的 HEAD；依修改時間取會話一剛寫的那一個。

佇列記錄與收據只有指標、ID 與代碼。Claude 只抄 `job`、`kind`、`trigger`、`reason`、`scope`、門檻代碼與時間進證據，不抄紀錄檔路徑。排程任務的執行紀錄以 Claude app 的排程工具列出（只取時間、狀態與最後一行的數字和 ID）。

### 7.3 待審候選與搜尋

```sh
cd /d/ && env -u CLAUDECODE "$PY" -I -m claudex --repo "$POOL" --scope global --scope project:m1-demo review-plan
cd /d/ && env -u CLAUDECODE "$PY" -I -m claudex --repo "$POOL" --scope global --scope project:m1-demo --read-only search --json '{"query": "unittest discover"}'
```

`review-plan` 不核准任何東西；它會先執行收件匣收件（`inbox/` 目前是空的）。搜尋在核准前不應出現新候選的 ID，核准後應出現。

### 7.4 commit、差異與新會話讀回

```sh
git -C "$POOL" log --oneline -8
git -C "$POOL" show --stat HEAD
git -C "$POOL" rev-parse HEAD
cd /d/ && env -u CLAUDECODE "$PY" -I -m claudex --repo "$POOL" --scope global --scope project:m1-demo --read-only get --json '{"id": "<A3 核准的 ID>"}'
git -C D:/claudex-m1/demo diff
```

`get` 的 `version` 應等於 `rev-parse HEAD`，與 A4 會話二回報的值相同。

### 7.5 手動代跑提煉（僅在擁有者同意時）

只有排程任務失敗且擁有者明說「請 Claude 手動代跑」時才執行。工作目錄必須是排程資料夾（在 demo 內執行會被拒絕）：

```sh
cd C:/Users/User/.claudex/scheduled && "$PY" -I -m claudex --config "$CFG" distill-next --json '{"limit": 5}'
cd C:/Users/User/.claudex/scheduled && "$PY" -I -m claudex --config "$CFG" distill-submit --file - <<'CLAUDEX_EOF'
{"job": "<q- 工作 ID>", "output": <依 schema 產生的 JSON>}
CLAUDEX_EOF
```

這會讓節錄進入 Claude 自己的會話紀錄（與排程會話的取捨相同）。產生的候選在證據中標為「手動代跑」，不算探測 13 或排程任務的證據。

## 8. 對照：每一步對應的驗收項目

| 步驟 | S1／探測 | 矩陣列 |
|---|---|---|
| A1 P1、等待、A2 | S1.2；探測 2（2.1.330 上重確認） | CC-02、CC-07 |
| A1 P2、P3、P5 | S1.4 | CC-04 |
| A1 `/compact`、6.2 `/compact` 後立刻結束、6.4 | S1.3；探測 7 | CC-03、CC-07 |
| 3.2 | 探測 13 | CC-10 |
| A3 | S1.5；CASE-05 | CASE-05、CC-09 |
| A4 | S1.6；探測 10（部分） | CC-05 |
| 6.1 | 探測 6 | CC-06 |
| 6.2 | 探測 8 | CC-03 |
| 6.3 | 探測 15 | — |

不在本腳本內、仍待後續的項目：S1.5 的「會話中途停用條目後只收到已不再適用」、5.3 底線的測試字串隱私掃描（A6 由 Claude 對證據資料夾執行）、探測 10 的其他載入方式、5.4 價值測試。

已知的紀錄缺口（要補需改程式）：hook 紀錄不含 SessionEnd 的 `reason`，也不含 PreCompact 的 `trigger` 與 `custom`；這三個值只寫在處理後即刪除的事件檔，`reason` 與 `trigger` 只在工作通過門檻時留在佇列記錄，`custom` 完全沒有留存。所以 6.2 未通過門檻的輪次看不到結束原因，6.4 無法證明有自訂指示的手動壓縮。
