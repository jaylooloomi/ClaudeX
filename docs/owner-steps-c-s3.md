# 階段 C 擁有者步驟：換機與同步（S3）

> **2026-12-08 註**：第 3–8 節的 ClaudeX 寫入指令（`init`、`connect`、`remote-set`、`restore-apply`、`adapter-apply`、`runtime-apply`）現在可以在 Claude Code 裡由 Claude 用 `owner-plan` 說明、你打「同意 代碼」後以 `owner-run` 執行（[在對話中同意擁有者指令](pool.md#owner-approvals)），不用貼到 PowerShell；`approve` 改成在對話裡打「第 N 筆核准」由 Claude `decide`，`sync` 由 Claude 直接執行。建 VM、Hyper-V 等系統管理員步驟與 GitHub token 的設定仍由擁有者自己做（token 用 Windows 的「編輯您帳戶的環境變數」視窗）。下文的 PowerShell 區塊是 12-01 的原始程序，尚未改寫。

2026-12-01（台北）。對應 [07 首版目標](../07-final-goal.md) 的 S3.1–S3.5 與[路線圖](roadmap-to-100-2026-12-01.md)的 C1–C4。本文件分成兩部分：

- 第 1–8 節：擁有者要準備的東西（乾淨 VM、兩個私人 repo），以及 VM 備妥後 Claude 會執行的每一條指令、預期結果、怎麼分辨成功與失敗。
- 第 9 節：這些指令已在現有這台 Windows 上預演過一次。**預演是模擬**（07 底線 7）：沒有乾淨 VM、沒有 GitHub、沒有 Forgejo，「裝置」是資料夾、「私人遠端」是本機 bare repo、「離線」是把 bare repo 暫時改名。預演不算 S3 通過。

## 分工與規則

| 誰 | 做什麼 |
|---|---|
| 擁有者 | 建 VM、裝 Windows 與 1.3 列的軟體；建 GitHub、Forgejo 帳號與私人 repo；在主機與 VM 上用 Git 自己的登入視窗登入一次；登入四個宿主；S3.5 時拔掉、接回 VM 網路；把第 3–8 節的寫入指令貼到**一般 PowerShell** 執行 |
| Claude | 在 VM 的 Code 分頁跑預覽與核對（`hosts`、`restore-plan`、`adapter-plan`、`get`、`health`、`status`），讀輸出判定成功或失敗，整理證據 |

- **權杖、密碼、私鑰一律不貼給 Claude**，也不寫進任何 JSON、指令或遠端網址。網址只寫 `https://github.com/<帳號>/<repo>.git` 這種目的地。登入由 Git for Windows 內建的 Git Credential Manager（瀏覽器視窗）或 SSH agent 處理。
- 只放合成資料：本文件用的條目全部來自產品 repo 的 `examples/`。不要把真的記憶庫、`~/.claude`、`~/.codex` 或任何對話紀錄複製進 VM 或 repo。
- 寫入指令（`init`、`connect`、`approve`、`sync`、`remote-set`、`restore-apply`、`adapter-apply`、`runtime-apply`）在 Claude Code 啟動的程序裡會以結束碼 2 拒絕（設計 4.5），所以要在一般 PowerShell 視窗執行。這是設計，不是故障。
- 主機上這些步驟只碰新資料夾 `D:\claudex-s3`。不動正在運作的 `C:\Users\User\.claudex`、`~/.claude`、`D:\claudex-m1\pool`、`D:\claudex-m1\demo`。

## 0. 一覽

| 步驟 | 誰 | 在哪 | 07 項目 | 預估 |
|---|---|---|---|---|
| 1 乾淨 VM | 擁有者 | 主機 | S3.2 前提 | 1–1.5 小時（大多在等安裝） |
| 2 私人 repo | 擁有者 | 瀏覽器、主機、VM | S3.1、S3.4 前提 | 20 分鐘 |
| 3 PowerShell 準備 | 擁有者貼上 | 主機、VM | — | 每個視窗 1 分鐘 |
| 4 推送核准的 commit | 擁有者貼上，Claude 核對 | 主機 | S3.1 | 10 分鐘 |
| 5 預覽後還原 | 擁有者貼上，Claude 核對 | VM | S3.2 | 30 分鐘 |
| 6 同版本重跑 | 擁有者貼上，Claude 核對 | VM | S3.3 | 10 分鐘 |
| 7 三種後端 | 擁有者貼上，Claude 核對 | 主機、VM | S3.4 | 40 分鐘 |
| 8 一台離線 | 擁有者拔網路與貼上，Claude 核對 | 主機、VM | S3.5 | 30 分鐘 |

## 1. 乾淨 Windows VM（C1）

07 S3.2 的條件：全新安裝的 Windows，只預裝 Python 3.11 以上、Git 與四個宿主（Claude Desktop 含 Code 分頁、Codex、Antigravity；Claude Desktop 聊天與 Code 分頁是同一個 app）。Codex 是 npm 套件，要先有 Node.js；Node.js 算 Codex 這個宿主的前置需求，不是 ClaudeX 的（見 1.3 與第 10 節）。

### 1.1 在主機開啟 Hyper-V（Windows 10 Pro 內建）

主機是 Windows 10 Pro 19045，可以用內建的 Hyper-V。這一步會改系統設定並需要重開機，由擁有者自己做。也可以用另一台實體電腦或其他虛擬機軟體，只要符合上面的條件。

1. 以系統管理員開 PowerShell，先看硬體是否支援：

   ```powershell
   systeminfo | Select-String "Hyper-V"
   ```

   - 成功：四行「Hyper-V 需求」（英文介面是 `Hyper-V Requirements`）後面都是「是」（`Yes`），或只有一行「偵測到 Hypervisor。將不會顯示 Hyper-V 所需的功能。」（英文介面：`Hyper-V Requirements:      A hypervisor has been detected. Features required for Hyper-V will not be displayed.`）。
   - 失敗：「在韌體中啟用虛擬化：否」→ 進 BIOS/UEFI 打開 Intel VT-x 或 AMD-V 後再試。
   - **「偵測到 Hypervisor」不代表 Hyper-V 已開啟**：WSL2 或「虛擬機器平台」也會讓這行出現（這台主機就是如此：只有 `vEthernet (WSL)` 虛擬網卡，找不到 `New-VM` 指令）。接著在同一個系統管理員視窗執行：

     ```powershell
     Get-Command New-VM -ErrorAction SilentlyContinue
     (Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V-All).State
     ```

     只有第一行列出 `New-VM`，或第二行是 `Enabled`，才表示 Hyper-V 已開啟，可以略過第 2 步；否則一定要做第 2 步，不然 1.2 的 `New-VM` 會出現「無法辨識」（not recognized）。

2. 開啟 Hyper-V，完成後重開機：

   ```powershell
   Enable-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -All
   ```

   - 成功：最後一行 `RestartNeeded : True`，重開機後開始功能表找得到「Hyper-V 管理員」，而且在系統管理員 PowerShell 執行 `Get-VMSwitch "Default Switch"` 會列出一筆。
   - 失敗：`Feature name Microsoft-Hyper-V is unknown` 表示版本不是 Pro／Enterprise；改用另一台電腦。

### 1.2 建立 VM

1. 從 Microsoft 官方網站下載 Windows 10 22H2 或 Windows 11 的 ISO（「建立 Windows 安裝媒體」工具可選 ISO），存成例如 `D:\ISO\Win.iso`。
2. 以系統管理員開 PowerShell，貼上（名稱、路徑可改）：

   ```powershell
   $vm = "ClaudeX-S3"
   New-Item -ItemType Directory -Force D:\VMs | Out-Null
   New-VM -Name $vm -Generation 2 -MemoryStartupBytes 8GB -NewVHDPath "D:\VMs\$vm.vhdx" -NewVHDSizeBytes 80GB -SwitchName "Default Switch"
   Set-VMProcessor -VMName $vm -Count 4
   Add-VMDvdDrive -VMName $vm -Path D:\ISO\Win.iso
   Set-VMFirmware -VMName $vm -FirstBootDevice (Get-VMDvdDrive -VMName $vm)
   # 只有 Windows 11 需要下面兩行（虛擬 TPM）
   Set-VMKeyProtector -VMName $vm -NewLocalKeyProtector
   Enable-VMTPM -VMName $vm
   Start-VM -Name $vm
   vmconnect.exe localhost $vm
   ```

   - 成功：跳出 VM 視窗，按任意鍵後進入 Windows 安裝畫面。
   - 失敗：`New-VM : ... Default Switch` 找不到 → 在 Hyper-V 管理員的「虛擬交換器管理員」看實際名稱後換掉；開機停在 `No operating system was loaded` → VM 視窗出現 `Press any key to boot from CD or DVD` 時要在幾秒內按鍵，來不及就「動作 → 重設」。

3. 照畫面裝完 Windows。版本請選 **專業版（Pro）**：在輸入產品金鑰的畫面按「我沒有產品金鑰」（I don't have a product key），再從清單選 Windows 10／11 專業版。家用版（Home）的 VM 不支援 Hyper-V「增強工作階段」，1.6 的複製貼上檔案不能用。帳號可以用本機帳號或 Microsoft 帳號，之後步驟都假設使用者資料夾是 `C:\Users\<VM 使用者>`。用 Microsoft 帳號時，OneDrive 可能把桌面搬到 `C:\Users\<VM 使用者>\OneDrive\Desktop`；5.1 的指令會自動找到實際的桌面。

### 1.3 VM 內只裝這些東西

在 VM 裡依序安裝，安裝器選項用預設值，下面特別註明的除外：

| 軟體 | 來源 | 注意 |
|---|---|---|
| Python 3.11 以上 | python.org 的 Windows installer | 勾選「Add python.exe to PATH」 |
| Git for Windows | git-scm.com | 換行設定保留預設（Checkout Windows-style, commit Unix-style）；Credential Manager 保留預設開啟 |
| Claude Desktop | claude.ai/download | 登入自己的帳號；Code 分頁要能開 |
| Node.js（只為了 Codex） | nodejs.org 的 Windows installer（LTS 版） | 主機的 Codex 是 npm 套件，跑在 Volta 管理的 Node.js 24.13.0 上；VM 不必裝 Volta，直接裝 Node.js 即可。記下 `node --version` |
| Codex | 在 VM 的一般 PowerShell 執行 `npm install -g @openai/codex` | 記下 `codex --version` 的版本號，第 4 節要用。這個指令印出 `codex-cli 0.164.0` 這種形式，只記 `codex-cli ` 後面的數字（例如 `0.164.0`）；第 4、5 節的 `$V` 只能有數字與點 |
| Antigravity | antigravity.google | 完成首次登入 |

不要安裝 ClaudeX、不要複製主機的任何設定資料夾。宿主登入是擁有者的事，Claude 不經手。

### 1.4 核對清單

在 VM 開一般 PowerShell 逐條貼上。這份輸出也是 S3.2「乾淨」的證據，請整段存成 `C:\claudex-evidence\vm-baseline.txt`（第一行先 `New-Item -ItemType Directory -Force C:\claudex-evidence`，最後一行用 `Start-Transcript`/`Stop-Transcript` 包起來也可以）。

| 指令 | 預期 | 失敗的樣子 |
|---|---|---|
| `python --version` | `Python 3.11.x` 或更新 | 找不到指令，或開出 Microsoft Store → 重裝 Python 並勾選 PATH |
| `git --version` | `git version 2.x.windows.y` | 找不到指令 |
| `git config --show-origin --get core.autocrlf` | `file:C:/Program Files/Git/etc/gitconfig  true` | 其他值也能用，但請記下；之後不要再改 |
| `node --version` | `v` 開頭的版本號，例如 `v24.x.y` | 找不到指令 → 重裝 Node.js 後重開 PowerShell |
| `npm ls -g @openai/codex` | 第一行是 npm 的資料夾，下一行含 `@openai/codex@<版本>`（主機是 `0.164.0`） | 出現 `(empty)` → 重跑 `npm install -g @openai/codex` |
| `codex --version` | `codex-cli <版本號>`，例如 `codex-cli 0.164.0`；只記後面的數字 | 找不到指令 → 確認 `npm config get prefix` 的資料夾在 PATH 裡，重開 PowerShell |
| `Get-AppxPackage *Claude* \| Select-Object Name, Version` | 一筆 Claude，版本號 | 沒有輸出 |
| `Test-Path $env:USERPROFILE\.claudex` | `False` | `True` 表示不是乾淨環境 |
| `Get-ChildItem $env:USERPROFILE\.claude -ErrorAction SilentlyContinue \| Select-Object Name` | 只有 Code 分頁首次啟動產生的檔案，沒有 `projects` 底下的舊對話 | 出現從別處複製來的資料夾 |

### 1.5 建立「乾淨」檢查點

上面都裝好、宿主都登入後，在主機的系統管理員 PowerShell：

```powershell
Checkpoint-VM -Name ClaudeX-S3 -SnapshotName "s3-clean"
```

成功：`Get-VMSnapshot -VMName ClaudeX-S3` 列出 `s3-clean`。之後若要從頭重跑 S3.2，`Restore-VMSnapshot -VMName ClaudeX-S3 -Name s3-clean -Confirm:$false` 即可回到這一刻。

### 1.6 把產品帶進 VM（不需要在 VM 登入 GitHub 看產品）

在主機的一般 PowerShell：

```powershell
New-Item -ItemType Directory -Force D:\claudex-s3 | Out-Null
git -C D:\git\claudex status -sb
git -C D:\git\claudex bundle create D:\claudex-s3\claudex-product.bundle m1a-storage-foundation
git -C D:\git\claudex rev-parse m1a-storage-foundation
```

- `status -sb` 的第一行應是 `## m1a-storage-foundation...origin/m1a-storage-foundation`，後面沒有 `[ahead …]` 或 `[behind …]`：本機分支須與 `origin/m1a-storage-foundation` 相同。有 ahead 或 behind 時先告訴 Claude，不要打包。
- 成功：最後一行印出 40 字元的 commit，請記下（Claude 會和 VM 上的對照）。
- 把 `D:\claudex-s3\claudex-product.bundle` 複製到 VM 桌面：Hyper-V 的「增強工作階段」可以在主機檔案總管按複製、在 VM 桌面按貼上（VM 須是專業版，見 1.2 第 3 步）。不能貼上時，在主機的系統管理員 PowerShell 執行 `Enable-VMIntegrationService -VMName ClaudeX-S3 -Name "Guest Service Interface"`，再執行 `Copy-VMFile -Name ClaudeX-S3 -SourcePath D:\claudex-s3\claudex-product.bundle -DestinationPath C:\claudex-product.bundle -FileSource Host -CreateFullPath`，然後在 VM 把 `C:\claudex-product.bundle` 移到桌面。

## 2. 私人 GitHub 與 Forgejo repo（只放合成資料）

### 2.1 GitHub

1. github.com → 右上角「+」→「New repository」。
2. Repository name：`claudex-s3-synthetic`；選 **Private**。
3. **「Add a README file」不要勾，「.gitignore」和「License」都選 None。** repo 必須是空的。如果已經建了有 README 的 repo，ClaudeX 會停下並說 `the remote branch main is not a ClaudeX memory pool (no .claudex-memory); nothing was changed`，這時刪掉重建一個空的即可（這個訊息是這次預演時補上的，見 9.3）。
4. 建好後頁面顯示「Quick setup」與 `https://github.com/<帳號>/claudex-s3-synthetic.git`，複製這個網址。

### 2.2 Forgejo

任一個 Forgejo 主機都可以：自架的 Forgejo，或以 Forgejo 執行的服務（例如 Codeberg；請先看該服務對私人 repo 的規定）。

1. 右上角「+」→「New repository」。
2. 名稱 `claudex-s3-synthetic`；勾選 **Make repository private**。
3. **不要勾「Initialize repository」**（不要 README、.gitignore、License）。
4. 複製 HTTPS 網址 `https://<主機>/<帳號>/claudex-s3-synthetic.git`。

### 2.3 在主機與 VM 各登入一次

ClaudeX 呼叫 Git 時會關掉終端機的帳密提示（`GIT_TERMINAL_PROMPT=0`），所以要先讓 Git 自己記住登入。主機與 VM 各做一次，兩個網址各一次：

```powershell
git ls-remote https://github.com/<帳號>/claudex-s3-synthetic.git
git ls-remote https://<主機>/<帳號>/claudex-s3-synthetic.git
```

- 第一次會跳出 Git Credential Manager 的視窗。GitHub 選「Sign in with your browser」；Forgejo 會問帳號與密碼，密碼欄可以填 Forgejo 的存取權杖（Settings → Applications → Generate New Token，權限勾 repository 讀寫）。**權杖只填在這個視窗，不要貼到聊天。**
- 成功：沒有任何輸出，`$LASTEXITCODE` 是 `0`（空 repo 沒有分支可列）。
- 失敗：`Repository not found` → 網址錯或帳號沒有權限；`Authentication failed` → 重新登入；如果列出 `refs/heads/main`，表示 repo 不是空的，回 2.1／2.2 重建。

想用 SSH 也可以：網址改成 `ssh://git@<主機>/<帳號>/claudex-s3-synthetic.git`，先手動 `ssh -T git@<主機>` 接受主機金鑰；ClaudeX 以 `BatchMode=yes`、`StrictHostKeyChecking=yes` 呼叫 ssh，有密碼的金鑰要先加進 ssh-agent。

## 3. 每個 PowerShell 視窗先貼的準備

每開一個新的一般 PowerShell 視窗，先貼這一段。主機與 VM 只差前三行。

主機：

```powershell
$S3 = "D:\claudex-s3"
$P  = "D:\git\claudex"
$env:CLAUDEX_HOME = "$S3\home"          # 主機上的步驟不碰正在用的 C:\Users\User\.claudex
New-Item -ItemType Directory -Force $S3 | Out-Null
if (-not (Test-Path "$S3\venv")) {
    python -m venv --without-pip "$S3\venv"
    [IO.File]::WriteAllText("$S3\venv\Lib\site-packages\claudex.pth", "$P`n")
}
$PY = "$S3\venv\Scripts\python.exe"
& $PY -I -c "import claudex; print(claudex.__file__)"
```

成功：最後印出 `D:\git\claudex\claudex\__init__.py`。主機的產品 checkout 要在 `m1a-storage-foundation`（`git -C D:\git\claudex log -1 --oneline` 核對）。

VM（第 5 節裝好執行環境之後）：

```powershell
$S3 = "C:\claudex"
$P  = "C:\claudex\product"
$PY = "$env:USERPROFILE\.claudex\runtime\Scripts\python.exe"
```

兩邊都接著貼：

```powershell
function cx {
    param([string]$Repo, [string]$Action, $Data = @{}, [string]$File)
    if (-not $File) {
        $File = Join-Path $S3 "last-input.json"
        [IO.File]::WriteAllText($File, (ConvertTo-Json $Data -Depth 10 -Compress))
    }
    $argv = @("-I", "-B", "-m", "claudex")
    if ($Repo) { $argv += @("--repo", $Repo) }
    $out = & $PY @argv $Action --file $File
    $text = $out | Out-String
    if ($text.Trim()) { Write-Host $text }
    if ($LASTEXITCODE -ne 0) { Write-Host "[$Action] 失敗，結束碼 $LASTEXITCODE" -ForegroundColor Red; return }
    return ($text | ConvertFrom-Json)
}

function Approve-Example {
    param([string]$Repo, [string]$Name, [string]$Event, [string]$Body, [string]$Title)
    $d = Get-Content "$P\examples\$Name.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $d.event_id = $Event
    if ($Body) { $d.entry.body = $Body }
    if ($Title) { $d.entry.title = $Title }
    cx $Repo propose $d | Out-Null
    $pv = cx $Repo preview @{event_id = $Event}
    return (cx $Repo approve @{event_id = $Event; digest = $pv.digest})
}
```

- `cx` 把參數寫成 UTF-8 檔再以 `--file` 交給 ClaudeX，避免 Windows PowerShell 5.1 管線的編碼問題；每次都先印出 ClaudeX 輸出的完整 JSON（失敗時也印，例如有項目不是 `ready` 的計畫，含各項 `status` 與 `reason`），失敗時再印紅字「失敗，結束碼 N」；ClaudeX 自己的錯誤訊息（`claudex: ...`，這種情況沒有 JSON）會在紅字上方。
- `Approve-Example` 從 `examples/` 讀一筆合成候選，送出、預覽、核准，回傳核准結果（`status`、`version`）。
- PowerShell 變數**不分大小寫**：`$c` 和 `$C` 是同一個變數。下面的指令已避開，自己加指令時請注意。

## 4. S3.1：核准的 commit 推到私人 repo（主機）

先貼第 3 節的主機準備。`$V` 換成 1.3 記下的 VM Codex 版本，`$R` 換成 2.1 的 GitHub 網址。

```powershell
$V = "0.164.0"
$R = "https://github.com/<帳號>/claudex-s3-synthetic.git"
$A = "$S3\pool-github"
cx $A init | Out-Null
Copy-Item -Recurse -Force "$P\examples\restore\memory\*" $A
$m = Get-Content "$A\manifests\dependencies.yaml" -Raw
$m = $m -replace '"min": "1.0"', "`"min`": `"$V`"" -replace '"max": "1.9"', "`"max`": `"$V`""
[IO.File]::WriteAllText("$A\manifests\dependencies.yaml", $m)
git -C $A add -- skills manifests
git -C $A commit -qm "Synthetic approved restore manifest"
$ok = Approve-Example $A delivery "delivery-v1"
cx $A propose -File "$P\examples\prototype.json" | Out-Null     # 這筆留在待審，不該出現在遠端
$rp = cx $A remote-preview @{remote = $R; branch = "main"}
cx $A remote-set @{expected_head = $rp.expected_head; expected_old = $rp.expected_old; remote = $rp.remote; branch = $rp.branch; private_confirmed = $true} | Out-Null
$s = cx $A sync @{push = $true; expected_remote = $R}
$h = cx $A health @{remote = $true}
"S3.1: approved=$($ok.status) pushed=$($s.status) same=$($s.version -eq $ok.version -and $s.remote_version -eq $ok.version) remote=$($h.remote_check)"
```

- manifest 改版本那兩行：範例 manifest 的 Codex 相容範圍是合成的 `1.0`–`1.9`，改成 VM 實際的版本，S3.2 才是用真實宿主版本比對。
- `private_confirmed = $true` 表示擁有者確認這個網址是自己的私人 repo；這是擁有者的判斷，Claude 不代為確認。
- 成功：最後一行 `S3.1: approved=approved pushed=synchronized same=True remote=matching commit`。GitHub 網頁上看得到 `rules/delivery.md`、`skills/`、`manifests/`、`MEMORY.md` 等檔案，**沒有** `inbox/`、沒有 `design` 主題（那筆待審候選）。
- 失敗：
  - `[sync] 失敗` 且上一行是 `git ls-remote failed (128)` → 主機還沒登入或網址錯，回 2.3。
  - `not a ClaudeX memory pool` → repo 不是空的，回 2.1 重建。
  - `a push requires the exact approved remote` → `$R` 與 `remote-set` 時不同。

Claude 核對：`$h` 的 `remote_version` 等於 `$ok.version`；遠端檔案清單（`git ls-remote` 與網頁）不含待審內容。

## 5. S3.2：乾淨 VM 先預覽再還原（VM）

### 5.1 產品與執行環境

在 VM 的一般 PowerShell（`<VM 使用者>` 換成實際名稱）：

```powershell
New-Item -ItemType Directory -Force C:\claudex, C:\claudex-evidence | Out-Null
$bundle = Join-Path ([Environment]::GetFolderPath('Desktop')) 'claudex-product.bundle'
git clone -q -b m1a-storage-foundation $bundle C:\claudex\product
$SHA = git -C C:\claudex\product rev-parse HEAD
$SHA
Set-Location C:\claudex\product
$rt = python -m claudex runtime-plan --commit $SHA | Out-String | ConvertFrom-Json
$rt | ConvertTo-Json -Depth 5
```

Claude 核對預覽：`checkout` 是 `C:\claudex\product`、`root` 是 `C:\Users\<VM 使用者>\.claudex`、各項目 `status` 是 `ready`、沒有 `warnings`。`$SHA` 必須等於 1.6 主機印出的 commit。擁有者同意後：

```powershell
python -m claudex runtime-apply --commit $SHA --plan-id $rt.plan_id
Set-Location C:\claudex
```

- 成功：輸出的 `module` 在 `C:\Users\<VM 使用者>\.claudex\product\<SHA>\claudex\__init__.py`，三個項目 `installed`。
- 失敗：`claudex: review a fresh plan; inputs or destination changed` → 重跑 `runtime-plan` 再用新的 `plan_id`。

接著貼第 3 節的 VM 準備與兩個函式。

### 5.2 連上 repo 並讀回條目

```powershell
$R = "https://github.com/<帳號>/claudex-s3-synthetic.git"
$V = "0.164.0"                          # 與第 4 節相同
$B = "$S3\pool"
$conn = cx $B connect @{remote = $R; branch = "main"; private_confirmed = $true}
$e = cx $B get @{id = "check-delivery"}
git -C $B ls-files
```

- 成功：`$conn.version` 等於第 4 節的 `$ok.version`；`get` 回傳 `"id": "check-delivery"`、`"source_ref": "synthetic-delivery-check"`、`version` 同一個 commit；`ls-files` 只有 `.claudex-memory`、`.gitignore`、`AGENTS.md`、`CLAUDE.md`、`MEMORY.md`、`RULES.md`、`manifests/dependencies.yaml`、`rules/delivery.md`、`skills/check-delivery/SKILL.md`。
- 失敗：`git ls-remote failed (128)` → VM 還沒登入（2.3）。

### 5.3 自寫 Skill 與固定版本套件：先預覽，再還原

```powershell
$rest = @{revision = $conn.version; destination = "$S3\env"; artifacts = "$P\examples\restore\artifacts"; host = "codex"; host_version = $V}
$plan = cx $B restore-plan $rest
$plan.items | Format-Table id, kind, version, status, destination
```

Claude 核對預覽：兩項 `check-delivery`（skill，1.0.0）與 `checklist`（package，1.0.0）都是 `ready`，`sha256` 與 manifest 相同，`os` 為 `Windows`、`arch` 為 `AMD64`，`C:\claudex\env` 這時還不存在。擁有者同意後：

```powershell
$rest.plan_id = $plan.plan_id
$done = cx $B restore-apply $rest
"installed: $($done.installed -join ', ')"
```

- 成功：`installed: check-delivery, checklist`；`C:\claudex\env\skills\check-delivery\SKILL.md` 與 `C:\claudex\env\packages\checklist\checks.json` 存在。
- 失敗：`ok` 為 false，某項 `incompatible`（`$V` 與 manifest 的 min／max 不一致，回第 4 節核對）或 `unavailable` 並附 `reason`（例如 `a numeric host version is required`：`$V` 不是純數字，例如誤抄成 `codex-cli 0.164.0`）。

### 5.4 四個宿主的設定

先讓 Claude 在 Code 分頁執行 `& $PY -I -m claudex hosts`（唯讀），找出 `claude.exe` 的完整路徑與各宿主版本。三個設定檔的位置由擁有者從宿主介面確認（路徑不是秘密，可以貼給 Claude）：

- Codex：`$env:USERPROFILE\.codex\config.toml`。
- Claude Desktop：設定 → 開發者 → 編輯設定，打開的 `claude_desktop_config.json` 的完整路徑。
- Antigravity：MCP 管理畫面的「View raw config」打開的 `mcp_config.json` 完整路徑。
- Claude Code：`$env:USERPROFILE\.claude\settings.json`；示範專案資料夾 `C:\claudex\demo`。

```powershell
New-Item -ItemType Directory -Force C:\claudex\demo | Out-Null
$hosts = @(
    @{host = "codex";          config = "$env:USERPROFILE\.codex\config.toml"; scopes = @("global")},
    @{host = "claude-desktop"; config = "<Claude Desktop 設定檔完整路徑>";       scopes = @("global")},
    @{host = "antigravity";    config = "<Antigravity mcp_config.json 完整路徑>"; scopes = @("global")},
    @{host = "claude-code";    config = "$env:USERPROFILE\.claude\settings.json"; distill_mode = "scheduled";
      claude = "<hosts 回報的 claude.exe 完整路徑>"; allowlist = @(@{root = "C:\claudex\demo"; scope = "project:s3-demo"})}
)
foreach ($x in $hosts) { $hp = cx $B adapter-plan $x; $hp.items | Format-Table id, status, destination }
```

Claude 核對每個預覽：目的地是上面的檔案、啟動指令是 `$PY -I -m claudex --repo C:\claudex\pool ...`、`module` 在執行環境快照內、沒有 `local-changes`。擁有者同意後：

```powershell
foreach ($x in $hosts) {
    $hp = cx $B adapter-plan $x
    $x.plan_id = $hp.plan_id
    $ha = cx $B adapter-apply $x
    "$($x.host) installed: $($ha.installed -join ', ')"
    $x.Remove("plan_id")
}
```

- 成功：codex、claude-desktop、antigravity 各 `installed: config`；claude-code 為 `hooks-json, inbox-scopes, guide:project:s3-demo, mcp:project:s3-demo, hooks`（有給 `claude` 才有 `mcp:...`）。
- 失敗：`local-changes` → 該檔已有手改的 ClaudeX 區塊，Claude 會列出差異給擁有者決定；`an absolute path ... is required` → 路徑沒換成完整路徑。

重開四個宿主後，在各宿主內查 `check-delivery`（實際查詢屬 S2 的宿主驗收，這裡只確認設定已生效）。

### 5.5 核對：裝了什麼、從哪來、什麼沒跟來

```powershell
& $PY -I -m claudex hook-status
Get-ChildItem -Recurse C:\claudex\env | Select-Object FullName, Length
git -C $B ls-files
Test-Path "$B\.git\claudex\pool"
Get-ChildItem $env:USERPROFILE\.claude\projects -ErrorAction SilentlyContinue
```

- 成功：`hook-status` 回報 `hooks.json` 位置、`repo` 為 `C:\claudex\pool`、提煉為排程模式；還原出的只有兩個檔案；`ls-files` 與 5.2 相同（第 4 節那筆待審候選沒有跟來）；`.git\claudex\pool` 不存在或沒有候選（核准紀錄與待審只在主機）；`.claude\projects` 沒有來自主機的對話。
- Claude 把 5.1–5.5 的輸出存到 `C:\claudex-evidence\s3-2.txt`。

## 6. S3.3：同一版本重跑（VM）

```powershell
$before = git -C $B rev-list --count HEAD
$rest.Remove("plan_id")
$plan2 = cx $B restore-plan $rest
$rest.plan_id = $plan2.plan_id
$again = cx $B restore-apply $rest
foreach ($x in $hosts) { $hp = cx $B adapter-plan $x; "$($x.host): $(($hp.items | ForEach-Object status) -join ', ')" }
$after = git -C $B rev-list --count HEAD
"S3.3: installed=[$($again.installed -join ',')] commits $before -> $after status=[$(git -C $B status --porcelain)]"
```

- 成功：`restore-plan` 兩項都是 `satisfied`；四個宿主的每一項都是 `satisfied`；最後一行 `installed=[] commits N -> N status=[]`。
- 失敗：任一項 `ready`（會重裝）或 commit 數增加 → 不算通過，Claude 會比對收據找原因。

## 7. S3.4：Bare Git、GitHub、Forgejo 各跑一輪（主機與 VM）

每種後端都跑同樣五步：一邊核准並推送 → 另一邊 clone（`connect`）→ 另一邊再核准一筆並推送 → 第一邊 fetch（`sync`）→ 還原，最後兩邊的 ID、內容、commit 一致。三種後端各用自己的記憶庫，所以三者彼此的 commit 不同；比對是同一後端的兩邊之間。

### 7.1 GitHub（接續第 4–5 節）

VM：

```powershell
$x1 = Approve-Example $B prototype "prototype-vm"
cx $B sync @{push = $true; expected_remote = $R} | Out-Null
$gb = cx $B get @{id = "test-prototype"}
```

主機（第 3 節準備，`$A`、`$R` 同第 4 節）：

```powershell
cx $A sync | Out-Null
$ga = cx $A get @{id = "test-prototype"}
"GitHub: A=$($ga.version) $(git -C $A rev-parse HEAD)"
```

VM：

```powershell
$rest2 = @{revision = $gb.version; destination = "$S3\env-github"; artifacts = "$P\examples\restore\artifacts"; host = "codex"; host_version = $V}
$pl = cx $B restore-plan $rest2; $rest2.plan_id = $pl.plan_id
cx $B restore-apply $rest2 | Out-Null
"GitHub: VM=$($gb.version) $(git -C $B rev-parse HEAD)"
Get-ChildItem -Recurse -File "$S3\env-github" | Get-FileHash | Format-Table Hash, Path
```

成功：兩邊印出的 `version` 與 `HEAD` 完全相同；兩邊 `get` 的 `body` 相同；還原的兩個檔案雜湊與 5.3 的相同。

### 7.2 Forgejo

主機（`$RF` 換成 2.2 的網址）：

```powershell
$RF = "https://<主機>/<帳號>/claudex-s3-synthetic.git"
$AF = "$S3\pool-forgejo"
cx $AF init | Out-Null
Copy-Item -Recurse -Force "$S3\pool-github\skills", "$S3\pool-github\manifests" $AF
git -C $AF add -- skills manifests
git -C $AF commit -qm "Synthetic approved restore manifest"
$okf = Approve-Example $AF delivery "delivery-v1"
$rp = cx $AF remote-preview @{remote = $RF; branch = "main"}
cx $AF remote-set @{expected_head = $rp.expected_head; expected_old = $rp.expected_old; remote = $rp.remote; branch = $rp.branch; private_confirmed = $true} | Out-Null
cx $AF sync @{push = $true; expected_remote = $RF} | Out-Null
```

VM：

```powershell
$RF = "https://<主機>/<帳號>/claudex-s3-synthetic.git"
$BF = "$S3\pool-forgejo"
cx $BF connect @{remote = $RF; branch = "main"; private_confirmed = $true} | Out-Null
$x2 = Approve-Example $BF prototype "prototype-vm"
cx $BF sync @{push = $true; expected_remote = $RF} | Out-Null
$gbf = cx $BF get @{id = "test-prototype"}
$rest3 = @{revision = $gbf.version; destination = "$S3\env-forgejo"; artifacts = "$P\examples\restore\artifacts"; host = "codex"; host_version = $V}
$pl = cx $BF restore-plan $rest3; $rest3.plan_id = $pl.plan_id
cx $BF restore-apply $rest3 | Out-Null
"Forgejo: VM=$($gbf.version) $(git -C $BF rev-parse HEAD)"
```

主機：

```powershell
cx $AF sync | Out-Null
$gaf = cx $AF get @{id = "test-prototype"}
"Forgejo: A=$($gaf.version) $(git -C $AF rev-parse HEAD)"
```

成功與失敗的判定同 7.1。

### 7.3 Bare Git（都在 VM 內，兩個資料夾當兩台裝置）

主機與 VM 之間沒有共用的檔案路徑，所以 bare 後端在 VM 內以兩個資料夾跑同樣五步：

```powershell
$RB = "$S3\remotes\bare.git"
New-Item -ItemType Directory -Force "$S3\remotes" | Out-Null
git init --bare -q -b main $RB
$D1 = "$S3\bare-one"; $D2 = "$S3\bare-two"
cx $D1 init | Out-Null
Copy-Item -Recurse -Force "$B\skills", "$B\manifests" $D1
git -C $D1 add -- skills manifests
git -C $D1 -c user.name="ClaudeX owner" -c user.email=owner@claudex.invalid commit -qm "Synthetic approved restore manifest"
Approve-Example $D1 delivery "delivery-v1" | Out-Null
$rp = cx $D1 remote-preview @{remote = $RB; branch = "main"}
cx $D1 remote-set @{expected_head = $rp.expected_head; expected_old = $rp.expected_old; remote = $rp.remote; branch = $rp.branch; private_confirmed = $true} | Out-Null
cx $D1 sync @{push = $true; expected_remote = $RB} | Out-Null
cx $D2 connect @{remote = $RB; branch = "main"; private_confirmed = $true} | Out-Null
Approve-Example $D2 prototype "prototype-two" | Out-Null
cx $D2 sync @{push = $true; expected_remote = $RB} | Out-Null
cx $D1 sync | Out-Null
$g1 = cx $D1 get @{id = "test-prototype"}; $g2 = cx $D2 get @{id = "test-prototype"}
$rest4 = @{revision = $g2.version; destination = "$S3\env-bare"; artifacts = "$P\examples\restore\artifacts"; host = "codex"; host_version = $V}
$pl = cx $D2 restore-plan $rest4; $rest4.plan_id = $pl.plan_id
cx $D2 restore-apply $rest4 | Out-Null
"Bare: one=$($g1.version) two=$($g2.version) heads-equal=$((git -C $D1 rev-parse HEAD) -eq (git -C $D2 rev-parse HEAD)) body-equal=$($g1.entry.body -eq $g2.entry.body)"
```

成功：`one` 與 `two` 相同、`heads-equal=True body-equal=True`，`env-bare` 的兩個檔案雜湊與 5.3 相同。

## 8. S3.5：兩台裝置，一台離線（主機與 VM，GitHub 後端）

主機是裝置 A（`$A`），VM 是裝置 B（`$B`）。先兩邊各 `cx <庫> sync` 一次，確認起點相同。

1. 擁有者在主機的系統管理員 PowerShell 拔掉 VM 網路：

   ```powershell
   Disconnect-VMNetworkAdapter -VMName ClaudeX-S3
   ```

   在 VM 內 `Test-NetConnection github.com -Port 443` 應為 `TcpTestSucceeded : False`。

2. VM 離線時核准一筆並嘗試推送：

   ```powershell
   $off = Approve-Example $B estimate "estimate-offline"
   cx $B sync @{push = $true; expected_remote = $R}
   "offline HEAD kept: $((git -C $B rev-parse HEAD) -eq $off.version)"
   ```

   預期：`approve` 成功（核准只寫本機）；`sync` 印 `claudex: git ls-remote failed (128); inspect local status and retry` 與紅字「失敗，結束碼 1」；最後一行 `offline HEAD kept: True`。ClaudeX 沒有說已同步，本機 commit 保留。

3. 同時，主機修改另一個已有條目並推送：

   ```powershell
   $chg = Approve-Example $A delivery "delivery-v2-host" -Body "Verify that the expected file exists and is not empty before delivery."
   cx $A sync @{push = $true; expected_remote = $R} | Out-Null
   ```

4. 擁有者接回 VM 網路：

   ```powershell
   Connect-VMNetworkAdapter -VMName ClaudeX-S3 -SwitchName "Default Switch"
   ```

5. VM 恢復連線後同步：

   ```powershell
   $merged = cx $B sync @{push = $true; expected_remote = $R}
   "S3.5: status=$($merged.status) parents=[$(git -C $B show -s --format=%P HEAD)] offline=$($off.version)"
   cx $B get @{id = "check-delivery"} | Out-Null
   cx $B get @{id = "estimate-risk-first"} | Out-Null
   ```

   主機：`cx $A sync`，再 `git -C $A rev-parse HEAD`。

- 成功：`status=synchronized`；`parents` 是兩個 commit，一個是 `$off.version`，另一個是主機的 `$chg.version`；兩邊 `HEAD` 相同；兩邊都查得到 `estimate-risk-first`（離線核准的）與新版 `check-delivery`（內容含 `not empty`）；GitHub 網頁上 `main` 的歷史同時包含兩邊的 commit，沒有被覆蓋。ClaudeX 從不使用 `--force`；遠端原本的 commit 一定是新 commit 的祖先。
- 失敗：任何一邊少了一筆條目，或遠端歷史少了任一邊的 commit。

### 8.1 如果兩邊動到同一個主題檔

ClaudeX 只自動合併動到不同主題檔的變更。兩邊改同一條目、或在同一個主題檔各加不同條目時，`sync` 會停下並印出：

```text
claudex: topic conflict; working tree unchanged. base=<commit> local=<commit> remote=<commit>; paths=['rules/delivery.md']; compare both git diffs and resolve before retry
```

此時本機 HEAD、工作樹與遠端都沒變，兩版都在。由擁有者決定保留哪一版；以下是不需要手改檔案的作法（保留遠端那份主題檔，再把本機那筆重新送審核准）。

開始前先做一件事：把本機當初核准的那筆候選 JSON（就是當初交給 `cx $B propose` 的內容，格式同 `examples\delivery.json`：有 `event_id` 與 `entry`，`entry.id` 不變）存成檔案，例如 `"$S3\local-entry.json"`。下面重新送審時要用**這一份**，不是 `examples/` 裡的範例。

```powershell
git -C $B fetch --no-tags $R main
git -C $B -c user.name="ClaudeX owner" -c user.email=owner@claudex.invalid merge --no-ff --no-commit FETCH_HEAD
$u = git -C $B diff --name-only --diff-filter=U
if (-not $u) { Write-Host '沒有 Git 衝突檔（或 merge 本身失敗）：已取消這次合併；把上面的訊息與 sync 訊息的 paths= 告訴 Claude' -ForegroundColor Yellow; git -C $B merge --abort; return }
git -C $B checkout --theirs -- $u
git -C $B add -A
git -C $B -c user.name="ClaudeX owner" -c user.email=owner@claudex.invalid commit -qm "Owner resolution: keep the remote version of $($u -join ', ')"
# 只有當本機那筆是同主題檔裡「另一條」條目（entry.id 和遠端改的那條不同）時，才重新送審核准：
# $d = Get-Content "$S3\local-entry.json" -Raw -Encoding UTF8 | ConvertFrom-Json
# $d.event_id = "local-entry-again"
# cx $B propose $d | Out-Null
# $pv = cx $B preview @{event_id = "local-entry-again"}
# cx $B approve @{event_id = "local-entry-again"; digest = $pv.digest}
cx $B sync @{push = $true; expected_remote = $R}
```

- **警告**：不要對遠端剛改過的那條條目重新核准任何內容（例如遠端改了 `check-delivery`，就不要再用 `examples\delivery.json` 核准）。那會用舊內容蓋掉遠端的新版，而且不會報錯。兩邊改的是同一條條目時，選了 `--theirs` 就到此為止，不要重新送審。
- 核准前看 `preview` 印出的 `proposal` 底下的 `"id"`：要是本機那條，不是遠端改的那條；不對就不要執行 `approve`。
- 成功：`sync` 為 `synchronized`；本機原本那個 commit 仍在歷史中（`git -C $B merge-base --is-ancestor <local> HEAD` 的 `$LASTEXITCODE` 為 0）。
- 這個手動合併 commit 不是 ClaudeX 建的，`review-plan` 會把它列在 `unlisted_commits`，屬正常。
- 想保留本機版時把 `--theirs` 換成 `--ours`。

## 9. 預演結果（模擬，不算 S3 通過）

### 9.1 怎麼跑的

- 時間：2026-12-01 22:54–23:12（台北）。主機 Windows 10 Pro 19045、Python 3.14.2、Git 2.52.0.windows.1。產品為本分支 `7d51e33`（含 9.3 的修正）。
- 腳本：[`acceptance/s3_rehearsal.py`](../acceptance/s3_rehearsal.py)。

  ```sh
  env -u CLAUDECODE python -B acceptance/s3_rehearsal.py --root D:/claudex-m1/stage-c-rehearsal
  ```

  每次在 `--root` 底下建一個新的 `run-<UTC 時間>` 資料夾，內含產品副本、匯入它的 venv、`HOME`／`USERPROFILE`／`LOCALAPPDATA`／`APPDATA`／`CLAUDEX_HOME`／`GIT_CONFIG_GLOBAL` 所指的資料夾與檔案、三個「裝置」（`device-a`、`device-vm`、`device-c`）、bare 遠端 `private.git`、宿主設定 `vm-hosts`、收據，以及 `transcript.jsonl`（每條指令的輸入、輸出、結束碼）和 `summary.json`（每項核對）。子程序看不到呼叫端的 `CLAUDE*`、`CODEX*`、`PYTHON*`、`GIT_*` 變數；腳本拒絕以實機安裝、`~/.claude`、真實記憶庫或示範專案當根目錄。
- 另在 Windows PowerShell 5.1 跑了三個腳本：`D:\claudex-m1\stage-c-rehearsal\ps-check\host-a.ps1`、`vm.ps1`、`s34-s35.ps1`，輸出在同名的 `.out.txt`。這些腳本是依本文件改寫的版本，**不是把文件區塊原樣貼上**：路徑換成沙箱、GitHub 換成本機 bare、VM 的使用者資料夾換成沙箱資料夾、Claude Code 不給 `claude.exe`（所以沒有登記 MCP）。實際跑過的範圍如下：
  - 第 3 節的準備與兩個函式（`cx`、`Approve-Example`）。
  - 第 4 節：`host-a.ps1` 沒有用 `Approve-Example`，而是逐條送出、預覽、核准，並把預覽結果存在 `$p`。PowerShell 變數不分大小寫，`$p` 蓋掉了 `$P`，所以下一步送出待審候選 `prototype.json` 失敗（`host-a.out.txt` 有 `claudex: error: unrecognized arguments` 與 `[propose] 失敗，結束碼 2`）。也就是說，這次 PowerShell 執行裡「待審候選不會上遠端」那一項沒有被真正測到，因為根本沒有待審候選；這一項只有 `s3_rehearsal.py` 測過（9.2 的 S3.1）。核准與推送那幾項有跑到（`CHECK approved=approved same=True health=matching commit`）。
  - 第 5.1–5.5 節與第 6 節：`vm.ps1` 用 `bundle create ... HEAD` 打包、`git clone` 沒有加 `-b`，所以 1.6 與 5.1 原文的 `m1a-storage-foundation` 分支寫法沒有跑過；其餘連上、預覽、還原、四個宿主的沙箱設定、重跑都有跑（`CHECK restore-installed=[] commits 3 -> 3 status=[]`）。
  - 第 7.1 節：只有 VM 核准推送、主機同步與兩邊 `get` 比對；7.1 裡在新資料夾還原那一步沒有跑。
  - 第 8 節步驟 2–5（離線改成把 bare 遠端改名，不是拔網路）：`CHECK35 status=synchronized`、兩個父 commit、兩邊 HEAD 相同、沒有 force push。
- **沒有**在 PowerShell 跑過的：第 1 節（含 1.6 的 bundle 指令與 Hyper-V 指令）、第 2 節的帳號與登入、第 7.2 節 Forgejo、第 7.3 節 bare Git、第 8.1 節的衝突處理。8.1 的作法只在 `s3_rehearsal.py` 以 Python 呼叫 Git 的方式測過。

### 9.2 結果

採用的一次是 `D:\claudex-m1\stage-c-rehearsal\run-20261201T150310Z`：35 項核對全部通過。

| 項目 | 模擬做法 | 觀察到的結果 |
|---|---|---|
| S3.1 | `device-a` 核准 `check-delivery`，另留一筆待審候選與一個 `inbox/` 草稿，推到 `private.git` | `sync` 為 `synchronized`，遠端 `main` 等於核准的 commit `a52be10`；`health` 為 `matching commit`；遠端檔案清單沒有待審內容、`inbox/` 與 `.git/claudex`；重推不變 |
| S3.1 補充 | 遠端先有一個 README commit（模擬勾了「Add a README」的新 repo） | `connect` 與 `sync` 都以 `not a ClaudeX memory pool` 停下，沒有建資料夾，遠端不變 |
| S3.3 | `device-vm` 連上、預覽、還原兩個檔案並設定四個宿主的沙箱設定檔，再整套重跑一次 | 第一次：預覽兩項 `ready`、預覽時目的地不存在、還原 `check-delivery, checklist`，codex／claude-desktop／antigravity 各 `config`，claude-code 為 `hooks-json, inbox-scopes, guide:project:rehearsal, hooks`。第二次：全部 `satisfied`、`installed: []`、commit 數 3→3、工作樹乾淨、遠端不變、檔案雜湊不變 |
| S3.4（只有 bare） | `device-vm` 核准 `test-prototype` 並推送，`device-a` fetch，新的 `device-c` clone 後還原 | 三者的 HEAD、`get` 的 `version` 與 `body` 相同（`bc01232`）；`device-c` 還原的檔案與 `device-vm` 的雜湊相同 |
| S3.5 不同主題 | `private.git` 改名代表 A 離線；A 核准 `estimate-risk-first`、推送失敗；VM 修改 `check-delivery` 並推送；A 恢復後同步 | 離線推送結束碼 1，訊息 `git ls-remote failed (128)`，A 的本機 commit 保留；恢復後一個合併 commit，父版本為兩邊的 commit，推送成功；舊的遠端 commit 都是新 commit 的祖先（沒有 force push）；兩邊兩筆條目內容一致；`MEMORY.md` 重新產生並含兩筆 |
| S3.5 同一條目 | 兩邊都改 `estimate-risk-first` 的標題 | `sync` 以 `topic conflict` 停下並列出 base、本機、遠端 commit 與路徑；A 的 HEAD、工作樹、遠端都不變；照 8.1 保留遠端版後推送成功，兩版都在歷史中 |
| S3.5 同主題不同條目 | A 在 `rules/delivery.md` 加 `check-delivery-size`，VM 改同檔的 `check-delivery` | 一樣以 `topic conflict` 停下；一般的 `git merge` 在 `rules/delivery.md` 也有衝突。照 8.1 保留遠端主題檔、再重新核准 A 那筆後，兩邊都有兩筆條目，推送沒有 force |

前三次執行留在同一資料夾供對照：`run-20261201T145411Z` 有 2 項失敗（見 9.3 第 2 點，以及一項核對寫錯對象）、`run-20261201T145606Z` 31 項全過但還沒有 8.1 的作法、`run-20261201T145750Z` 33 項全過但產品還沒有 9.3 第 1 點的修正。`check-nonempty-remote` 是修正前重現 README 問題的沙箱。

### 9.3 發現

1. **已修正：遠端不是空 repo 時訊息看不懂。** 新的 GitHub 或 Forgejo repo 若勾了 README，`connect` 和 `sync` 原本只印 `git show failed (128); inspect local status and retry`。資料沒有受損，但看不出原因。已先寫測試 `test_remote_that_is_not_a_memory_pool_is_named`，再讓兩者在讀到遠端分支沒有 `.claudex-memory` 時說明「不是 ClaudeX 記憶庫、沒有任何變更、請用空 repo 或另一個分支」（commit `7d51e33`，`tests/test_repository.py` 27 項全過）。
2. **沙箱設定的陷阱，不是產品問題。** 第一次預演加了 `GIT_CONFIG_NOSYSTEM=1`，結果 `git status` 顯示 VM 記憶庫每個檔案都有修改。原因：ClaudeX 自己呼叫 Git 時會去掉所有 `GIT_*` 環境變數，仍讀系統設定的 `core.autocrlf=true` 寫出 CRLF；腳本裡的一般 Git 呼叫卻因 `NOSYSTEM` 看不到這個設定。拿掉 `NOSYSTEM` 後一致。對 VM 的意義：1.4 記下 `core.autocrlf` 後不要再改；用 `GIT_CONFIG_GLOBAL` 隔離不到 ClaudeX 自己的 Git 呼叫，要隔離請改 `HOME`／`USERPROFILE`。
3. **建議，未改：離線訊息可以更直白。** 離線推送印的是 `git ls-remote failed (128); inspect local status and retry`。結束碼 1、本機 commit 保留、也沒有宣稱已同步，符合底線 4；但沒有直接說「連不到遠端，本機 commit 未同步」。是否改字由擁有者決定。
4. **需要擁有者決定，未改：同一主題檔的不同條目不會自動合併。** `sync` 以主題檔為單位判斷，同一檔案兩邊都有變動就停下（[Git 流程](git.md#衝突與回復)已寫明）。S3.5 的「另一台修改其他條目」若剛好在同一主題檔，擁有者就要走 8.1 的手動步驟。可行的改法是在合併時逐條比對條目 ID，兩邊改的是不同條目就自動合併、同一條目才停下；這會改變目前「同檔即停」的保守規則，所以先列出，不自行修改。正式 S3.5 依第 8 節讓兩邊改不同主題檔，會走自動合併。

## 10. 什麼算 S3 通過、要留什麼證據

- 全部在 VM 與兩個真的私人 repo 上完成，第 4–8 節的「成功」條件都成立，第 9 節的模擬不計。
- 證據存在 VM 的 `C:\claudex-evidence\` 與主機的 `D:\claudex-s3\evidence\`：1.4 的基準輸出、每一節貼上的指令與完整輸出（`Start-Transcript -Path <檔名>` 開始、`Stop-Transcript` 結束）、GitHub 與 Forgejo 網頁上 commit 清單的截圖（截圖只當輔助，判定以指令輸出為準）。
- 證據裡不得出現權杖或密碼。Claude 整理前會先搜尋 `ghp_`、`github_pat_`、`token`、`password` 等字樣，有就停下請擁有者處理。
- 有任何一項失敗或受阻（例如某宿主版本無法取得），逐項記下版本與限制，該項列為未通過（07 底線 7）。
- 「乾淨」的證據要寫明 VM 除了 Python、Git 與四個宿主之外，還多了 Node.js：它是 Codex 的執行環境，ClaudeX 本身不需要也不呼叫 Node.js。1.4 的 `node --version` 輸出要一起留下。
