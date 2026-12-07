# Agents Neuron Hands

> 2026-12-08 起產品改名：舊名 ClaudeX 現在叫 Agents Neuron Hands（程式 `neuron_hands`、指令 `python -m neuron_hands`）。裝過舊版的電腦說「更新 ClaudeX」即可，一次同意就換成新名稱，見[從舊名 ClaudeX 更新](docs/install.md#from-claudex)。

## 核心願景：解放人的注意力（Superman）

人的注意力與精力有限，AI 不應再增加搜尋、整理與操作知識庫的負擔。Agents Neuron Hands 的願景是讓 AI 在使用者授權的日常生活和工作中背景陪伴，主動沉澱、記憶、檢索與驗證改進，讓人不必反覆投入心力就能持續放大能力。核心是解放人的注意力，讓人保留判斷與選擇權，實現 Superman 的概念。

這是產品的長期方向，不代表目前版本已實現全自動背景陪伴；應以使用者實際節省的注意力、操作次數及驗收證據衡量價值。

## 快速開始

- **新電腦安裝**：在 Claude app 的 Code 分頁對 Claude 說這一句：

  > 幫我安裝 Agents Neuron Hands：clone https://github.com/jaylooloomi/agents-neuron-hands 到 D:\agents-neuron-hands，照裡面的 INSTALL-AGENT.md 做。

  它會先問你要擷取哪個專案資料夾、是不是第一台電腦，然後列出會改什麼並給你一個代碼；你在對話框打一次「同意 代碼」，它就裝完全部（執行環境、兩個 skill、記憶庫、接上 Claude Code、擷取模式、排程資料夾），再幫你建好排程提煉任務。細節與手動步驟見[安裝指南](docs/install.md)。說「更新 Agents Neuron Hands」就用同樣方式更新。
- **已經安裝好**：照下面三步快速上手，細節見[試用教學](#trial)。想用說的操作，裝上 [skill](#skill)。

### 三步上手

Agents Neuron Hands 是全域的：任何資料夾、任何對話（包括以前開的對話視窗）都能查詢與沉澱。一個人只用一個記憶庫，工作與生活用範圍區分。沉澱出來的經驗預設是 `global`，每個專案都查得到。

1. **正常工作**：像平常一樣親自打字請 Claude 做事。在允許清單的專案裡，改了檔案又跑測試通過、交代「以後都要…」的長期規則、糾正 Claude 或交接進度時，Agents Neuron Hands 會自動記下來；在任何對話裡說「記下來」也行。
2. **自動生效**：排程任務每小時把值得記的工作整理成經驗，**直接生效**並自動推上你的私有 GitHub。每次生效都是一個 commit，可以查看、撤銷或修改，對 Claude 說「停用這條」「剛剛那條不要」就好。
3. **只審少數幾筆**：只有三種情況會停下來等你決定：內容像密鑰、個資或像是要 Agent 執行的指令；和既有的經驗衝突；來源是外部網站或別人的內容。對 Claude 說「有什麼待審」，它會編號說明，你直接打「第 1 筆核准」即可。

你不需要開 PowerShell，也不用記任何指令。安裝、升級和第一次設定 GitHub 遠端這類只有你能做的事，Claude 會用一句話說明要改什麼並附一個四個字母的代碼，你在對話框打「同意 代碼」（例如「同意 K7QM」）它才執行；只說「好」不算（[在對話中同意擁有者指令](docs/pool.md#owner-approvals)）。

卡住時對 Claude 說「Agents Neuron Hands 有在跑嗎」，它會跑 `hook-status` 給你一行結論和下一步；各欄位的意思見[試用教學第 7 步](#trial)。

<a id="skill"></a>

### 讓 Claude 幫你操作（neuron-hands-memory 與 neuron-hands-install skill）

本專案的 skill 都放在 [agent-skills/](agent-skills/README.md)，會裝上兩個：**neuron-hands-memory**（日常使用，下表）和 **neuron-hands-install**（說「更新 Agents Neuron Hands」「重裝 Agents Neuron Hands」時接手安裝與更新）；`agent-skills/_drafts/` 是草稿，不會安裝。用上面那一句安裝時兩個 skill 已經一起裝好，之後每次更新也會重裝。只想單獨裝 skill 時，對 Claude 說「把 D:\agents-neuron-hands\agent-skills 裡的 skill 裝成我的 Claude Code skill」（`D:\agents-neuron-hands` 換成你 clone 的資料夾）。Claude 會在它的 Bash 執行下面這段（名稱以 `_` 開頭的資料夾略過），Claude Code 可能先問你要不要允許：

```bash
for S in D:/agents-neuron-hands/agent-skills/*/; do N=$(basename "$S"); case "$N" in _*) continue;; esac
  mkdir -p "$USERPROFILE/.claude/skills/$N" && cp -R "$S." "$USERPROFILE/.claude/skills/$N/"; done
```

裝完開新會話就能用：

| 你說 | Claude 會 |
| --- | --- |
| 「記下來」「把這段對話記進記憶」 | 整理成 1–3 筆經驗送出，大多直接生效，不用你做任何事 |
| 「把以前的對話沉澱成經驗」 | 列出你以前的對話讓你挑，讀完整理成 2–5 筆經驗送出 |
| 「有什麼待審」「審查」 | 只列出命中審查關卡的幾筆，編號說明並給建議；你打「第 1 筆核准，第 2 筆退回」，它再套用。暫定條目接在後面編號，你打「確認 3」就轉成你的規則 |
| 「同步記憶」 | 生效後本來就會自動推送；它會檢查推送狀態，必要時替你推一次。第一次會先帶你設好私有遠端（它說明要改什麼並給代碼，你打「同意 代碼」） |
| 「上次怎麼做的」「記憶裡有沒有…」 | 直接回答，附條目 ID 和版本；查不到就說沒有 |
| 「Agents Neuron Hands 有在跑嗎」「停用這條」「剛剛那條不要」「回到上週那版」 | 檢查狀態給一行結論；停用、撤銷照你的話做，整個記憶庫回到舊版前會先讓你確認 |

一步步的操作教學（在另一個對話視窗把以前的對話沉澱成經驗，推上 GitHub）見 [docs/tutorial-skill.md](docs/tutorial-skill.md)。

Goal 驗收真實宿主部分（G-01～G-08，在獨立的 Goal 驗收庫做、正式庫不動）的一步步教學見 [docs/tutorial-goal-acceptance.md](docs/tutorial-goal-acceptance.md)。

**依據與信任層級（2026-12-07）**：每條經驗記明依據（實際觀察、你的決定、AI 推論、待驗證假設、外部方法）。直接生效的一律是暫定（`MEMORY.md` 標（暫定）），Claude 不把暫定的推論當事實直接執行；你核准或說「確認 N」的是已確認（你的規則，不代表已實證）；實際用過、兩個不同情境都成功才升已實證（由你自己回報或驗證者收據；Claude 自報的結果只能標有爭議，不會升級）。純知識摘要不收，外部方法只當待實踐候選。見 [docs/pool.md](docs/pool.md#trust) 與[擁有者決定 2026-12-07](docs/owner-decisions-2026-12-07.md)。Goal 驗收在獨立的 Goal 驗收庫進行、正式記憶庫不動，目前只有合成證據，見 [docs/goal-acceptance.md](docs/goal-acceptance.md)。

匯入、推送、停用、撤銷、還原都由 Claude 替你執行，每一筆都經過同一套審查關卡。待審的候選只有你能決定：系統只接受你在對話裡親手打的決定，Claude 不能替你核准。設定遠端、安裝與升級要你同意：Claude 用一兩句白話說明並給代碼，你打「同意 代碼」它才執行。skill 的設計見 [docs/agent-skills-plan.md](docs/agent-skills-plan.md)。Agents Neuron Hands 更新時說「更新 Agents Neuron Hands」，skill 會一起更新。

<a id="trial"></a>

## 試用教學（Claude Code）

已依[安裝指南](docs/install.md)裝好之後，照下面七步試用。你只要說話和打字；指令由 Claude 在它的 Bash 執行，寫在這裡是給 Claude 和想核對的人看。以下 `<python>` 是 `%USERPROFILE%\.neuron-hands\runtime\Scripts\python.exe`，`<pool>` 是你的記憶庫資料夾，`<project>` 是允許清單裡的專案資料夾。只有允許清單裡的專案會被自動擷取。Agents Neuron Hands 是全域的：其他資料夾、以前的對話也能查詢與沉澱 `global` 經驗（見[在任何資料夾使用 Agents Neuron Hands](docs/usage.md#any-folder)）。一個人只用一個記憶庫，工作與生活用範圍區分。

**1. 確認狀態**：對 Claude 說「Agents Neuron Hands 有在跑嗎」，它會執行：

```bash
"$USERPROFILE/.neuron-hands/runtime/Scripts/python.exe" -I -m neuron_hands hook-status
```

要看到：`config.mode` 為 `capture`、`pool.available` 為 `true`、`distiller` 為 `{"mode": "scheduled", "login": "not-needed"}`。`config.mode` 還是 `probe` 時什麼都不會保存：說「把 Agents Neuron Hands 改成擷取模式」，Claude 說明並給代碼，你打「同意 代碼」（見安裝指南的[第 6 步](docs/install.md#capture)）。

**2. 開會話**：在 Claude app 的 Code 分頁開新會話，資料夾選 `<project>`。

**3. 親自打字做事**。Agents Neuron Hands 在三種情況下會記下候選：

| 情況 | 例子 | 不會記的情況 |
| --- | --- | --- |
| 做出驗證過的結果：改了檔案，接著跑測試或檢查通過 | 「加一個 parse_date 函式並寫測試，跑測試確認全部通過」 | 只讀檔、只聊天、改了檔案卻沒跑檢查 |
| 長期指示 | 「以後在這個專案跑測試一律用 `py -3 -m unittest discover -v`」 | 一次性的「這次先不要跑測試」 |
| 交接：輸入 `/compact` 或結束會話時，有值得接手的進度 | 做到一半的功能、做過的設計決定與取捨 | 沒有實質進度的短會話 |

長期指示和交接只認你親自輸入的訊息，另一個 Agent 代送的訊息或 `claude -p` 送的提示都不算，以免別的程式冒用你的名義。「驗證過的結果」看的是工具紀錄，所以允許清單專案裡任何會話（包括 `claude -p`）改檔並通過檢查都可能產生候選，一樣經過審查關卡。

**4. 等提煉**：你在安裝第 7 步建立的排程任務（建議命名「Agents Neuron Hands 排程提煉」）每小時跑一次。想立刻看結果，可以在 Claude app 的排程任務頁面對它按「立即執行」。提煉模型判斷沒有值得保存的內容時會回答 none，這是正常結果，不是錯誤。提煉出的經驗沒命中審查關卡就直接生效，設了遠端時也會自動推上去。

**5. 審查待審的幾筆**：在 Claude 對話裡說「有什麼待審」。Claude 只列出命中審查關卡的候選（像密鑰、個資或指令；和既有衝突；外部來源），每筆編號並給建議。你直接打字決定，例如「第 1 筆核准，第 2 筆退回」或「全部核准」，Claude 再執行 `decide` 套用。系統只接受你在這個會話親手打的決定，打字後 10 分鐘內有效。沒有待審就不用做任何事。

在對話裡審查就夠了，不需要終端機。真的想在終端機逐筆審查（按 `a` 核准、`r` 退回、`j` 拒絕、`s` 略過、`q` 結束）時，跟 Claude 說「我想自己在終端機審查」，它會給你一行在「命令提示字元」（不是 PowerShell，也不是 Git Bash）執行的指令，見 neuron-hands-memory skill 的 review.md 第 4 節。


**6. 讀回**：在同一個專案開新會話，問「Agents Neuron Hands 記憶裡有這個專案的哪些經驗？」。Claude 會照 neuron-hands-memory skill 用 Agents Neuron Hands 的 `search`／`get` 指令查詢（安裝時已預先允許，不會跳出權限詢問）。你平常打字時，掛鉤也會自動把最相關的幾筆記憶帶給 Claude 參考（[自動帶入記憶](docs/install.md#auto-recall)）。會話進行中才生效或核准的條目，會在你下一次輸入時提醒 Claude。

**7. 查問題**：沒有出現候選時，再跑一次第 1 步：

| 欄位 | 看到什麼 | 意思 |
| --- | --- | --- |
| `work.gates` | `few-tools`、`no-outcome` 的次數 | 那段工作太短，或沒有「改檔＋檢查通過」，也沒有明確的失敗，所以不提煉；明確的失敗會提煉成教訓 |
| `work.gates` | `no-handoff-value` | 交接時沒有值得接手的進度 |
| `work.queue.count` | 大於 0 | 有工作在等排程任務提煉 |
| `events.UserPromptSubmit.codes` | `skip-machine`、`skip-headless` | 訊息不是你親自輸入的（Agent 代送或 `claude -p`） |
| `events.*.codes` | `version-mismatch` | Code 分頁的 Claude Code 版本和安裝時核對的不同；仍會擷取，只是提醒 |
| `pending.gated` | 大於 0 | 有候選命中審查關卡，等你決定（第 5 步） |
| `auto_applied` | `total`、`last_24h`、`latest` | 直接生效的條目；哪條不對就對 Claude 說「停用這條」 |
| `push` | `due` 是 `true` | 還有 commit 沒推上 GitHub；`error` 是 `offline` 時會自動重試 |

## 可執行版本 0.1.0

Agents Neuron Hands 把使用者擁有的經驗存在獨立的 Markdown/Git 庫。CLI 供人操作；Agent 照 neuron-hands-memory skill 用同一個 CLI 查少量相關經驗及送候選，掛鉤在每則訊息自動帶入相關記憶。2026-12-08 起不再有 MCP 伺服器（[擁有者決定 F](docs/owner-decisions-2026-12-08.md)；完整程式保留在分支 `archive/mcp-server-before-skill-only-2026-12-08`）。安裝需要 Python 3.11 以上與 Git；在產品 checkout 中可直接執行：

```sh
python -m neuron_hands --version
python acceptance/demo.py
python scripts/run_tests.py
```

測試分兩組，都會同時開多個程序跑：平常改程式跑快速組（`python scripts/run_tests.py`，約 2 分鐘，略過安裝與整條流程的端對端測試）；合併回 main 前跑完整組（`python scripts/run_tests.py --full`，約 4 分鐘）。在多程序負載下偶爾失敗的測試會自動單獨重跑一次，重跑通過的會標成 `FLAKY` 列出，不算失敗。逐一執行的舊方式 `python -m unittest discover -s tests -v` 仍可用，約 30 分鐘。

Windows 通常只有 `python`（或 `py -3`）；macOS 與部分 Linux 只有 `python3`，請把上面的 `python` 換成 `python3`。`neuron-hands` 指令只有在虛擬環境安裝這份 checkout 後才存在（見[安裝與 CLI](docs/usage.md)）；未安裝時請在 checkout 根目錄以 `python -m neuron_hands` 執行。

示範會在臨時目錄建立合成記憶庫，提交並審查三條經驗，依估算或原型任務取回不同結果，再進行健康檢查。換成自己的記憶庫前，請先選擇獨立、僅限本人或授權團隊存取的目錄。[安裝與 CLI](docs/usage.md) · [Git 與同步](docs/git.md) · [還原與宿主設定](docs/restore.md) · [審查與證據](docs/pool.md)

首版實機驗收仍有缺項。請以[驗收報告](docs/acceptance.md)、[需求矩陣](docs/requirements.csv)及[開發進度](PROGRESS.md)核對目前可用範圍。下方保留原始產品規格與當時的規劃狀態。

最近一次續驗（2026-12-01）：Claude Code 的 M1 預驗收已完成沙盒模擬與 Windows 實機的無人值守檢查，實機已改由 Claude app 的排程任務提煉；S2.6 的完全相符查詢門檻在 Windows 通過，寬鬆查詢這次未量，S2.6 要等擁有者重跑（BENCH-1）後才能整體判定；首次使用者實測 65 個案例沒有找到產品缺陷。S1.2–S1.4 仍待擁有者在 Code 分頁親自操作。[M1 預驗收報告](docs/acceptance-m1-preflight-2026-11-30.md) · [首次使用者實測](docs/first-use-test-2026-12-01.md) · [缺口處理狀態](docs/gaps-status-2026-11-30.md)。較早的續驗：[2026-11-28](docs/recheck-2026-11-28.md)（唯讀掛載、[注意力實驗](acceptance/attention/README.md)）、[2026-11-29 Windows](docs/recheck-2026-11-29-windows.md)。

## 原始規格

> 以下是 2026-11-25 的規劃原文，保留作為紀錄。實際產品以 Python 標準函式庫實作，已可執行，見上方「快速開始」與「可執行版本」。

獨立的跨 Agent 記憶與工作環境還原工具。換電腦或換 Agent，已確認的工作規則、專案決策、踩雷教訓和核准工具仍能用，不必重講或重新找套件。

**首發目標：Claude（先以 Claude Desktop 驗證）、Codex、Antigravity。** Claude Code 的 hooks 是獨立相容性項，不用 Desktop 的測試代替。所有內容為規劃，未開始開發，未承諾任何宿主功能已實測。

首版：TypeScript / Node.js 共用核心、CLI、MCP 本機 stdio；Markdown 為可攜內容，標準 Git 記版本（純本機、GitHub 私有庫或自架 Git；不綁 GitHub）。先跑通「提案 → 依證據審查 → 版控 → 乾淨 Windows 還原 → 新 Agent 查到並使用」。桌面介面和遠端服務等核心通過再做。

## 文件索引
- [01｜產品需求](01-requirements.md)
- [02｜架構與技術選擇](02-architecture.md)
- [03｜記憶、Markdown 與 Git](03-memory-and-git.md)
- [04｜Agent 接入與 hooks](04-integrations.md)
- [05｜Skills 與換機還原](05-skills-and-restore.md)
- [06｜v1 驗收與未決項](06-v1-acceptance.md)
- [07｜最終目標與首版完成定義](07-final-goal.md)
- [Codex 桌面接入、沉澱觸發與驗收](docs/codex-desktop-distillation.md)

規劃日期：2026-11-25（台北）。

## 2026-11-28 更新
產品程式與規格從第一天獨立於私人記憶庫，公開產品庫只放程式、通用規格與合成範例。安裝採新建、連接既有、匯入歷史三入口；完成健康檢查才能稱可用。需求與驗收明確，內部實作建議不具強制性，尚未開始開發。以下 01–06 包含詳細需求、架構建议、使用流程與驗收。

## 核心概念：Experience Pool × Dynamic Skill（經驗池 × 動態技能）

Agents Neuron Hands 的核心不是把所有工作方法固化為固定的 Skill，而是沉澱可重組、可追溯的經驗，讓不同 Agent 遇到新任務時自行組合適合的做法。

- **Experience Pool**：保存兩類經驗：AI 的自主研究、需求發現、方案比較、迭代、自測、獨立審查與失敗教訓；人的品味、布局、視覺風格、原型體驗、決策及驗收標準。每筆包含適用情境與不適用情境、理由（why）、來源、實際驗證證據、版本與狀態；低信心或未驗證內容不視為正式規則。
- **Dynamic Skill**：新任務開始時，Agent 透過 MCP 按需求及權限取回少量相關經驗，自主選擇、組合並調整工作計畫，而非照抄過去流程或每次讀完整 Markdown。固定 Skill／範本可作選配，不必為每項經驗產生 SKILL.md，也不必永久固定組合。
- **持續改善**：執行 → 自測／獨立驗證 → 根據證據修正 → 沉澱新經驗、選擇與原因 → 下一次按情境重新組合。獨立驗證需有可查證成果；模型評分不等於實測，候選改進保留比較證據與可回復版本。
- **人機分工**：把能自行做的研究、實作及 QA 交給 Agent；重大主觀品味、真人體驗、必要授權與重大歧義仍由人決定。既有有效決策可沿用，不反覆詢問；跨專案須重新判斷適用性。

例如，新產品開發可選取布局、風格、原型、自主測試等經驗；新成本估算則選取技術調研、證據驗證、需求拆解與估工經驗。兩者共享經驗池，但工作路線不必相同。記憶不等於執行器：實際能力取決於各宿主提供及核准的工具與權限。此為已確認的產品設計方向，尚未實作或跨宿主實機驗收。

## Experience Pool 的進化：External Experience × Live Correction

**核心理念：吸收經驗、動態組合、工作中修正、持續驗證。** 不是讓使用者重複寫完整提示詞，也不是以不可變的 Skill 限制 Agent。

1. 經驗來源分為個人、人機共同工作、Agent 執行與反思，以及合法取得的外部一般知識（如開源專案的方法、公開研究、技術文章）。可從外部材料提取候選做法，但不把它當成個人親身驗證的經驗，不盲目安裝、執行或擴大權限；保留原來源、版本與授權，遵守轉載條件。
2. **Live Correction**：在 pair programming / pair work 中，使用者指出某項做法或記憶不適合時，Agent 能定位相關 Markdown 條目、提出差異並依已授權範圍修正；不是只修改當次結果。記錄 why、適用範圍、原始決策、變更及驗證證據；區分單次例外與長期偏好。衝突、模糊範圍與高影響變更需審查，保留還原能力。
3. **Dynamic Skill**：以可組合經驗為材料，新任務依意圖與情境取得少量相關條目；Agent 選擇、排序、組合，形成當次路線。固定 Skill 只是可選工具，非必要輸出。MCP／CLI 優化搜尋、過濾、索引、讀寫、版本與候選管理，Markdown 始終人可讀、可編輯；Agent 負責語意判斷與執行。
4. **Self-improving Memory**：工作後沉澱成功、失敗、使用者糾正與可驗證改進；候選方法先比較、再驗證及按既有規則提升，未證實的自評不可替代測試。以舊版與新版對照、保留反證及回復路徑；下一次以新情境選擇經驗，不照搬歷史結論。不自動改模型權重或擴張權限。

這是一個可演進的外部記憶與工作方法系統：外部學習 → 情境重組 → 實際工作 → 即時修正 → 獨立驗證 → 經驗回饋 → 下一次重組。現階段為產品規劃，尚未以實作或跨宿主實測證明成效。
