# Dream Mode 可行性評估（預留，尚未實作）

> 狀態：只做研究，不實作。這份評估依據的是目前的程式碼（`D:/git/claudex`）、`ADDITION-TWO.md` §2 的規格，以及實際查到的外部資料。標示「未驗證」的地方，表示這次沒有拿到官方或實測證據。

> **2026-12-06 更新**：擁有者已做了下面「需要擁有者決定」中的寫入政策問題（[擁有者決定 E](owner-decisions-2026-12-06.md)）：候選預設直接生效，只有三種[審查關卡](pool.md#review-gates)待審。對 Dream 的影響：
> - 第一階段的前提「核准是否改成選配」已經成立；只剩記憶庫累積到足夠數量。
> - Dream 送出的候選走同一套關卡。新的合併原則（新 ID，附 `derived_from`，來源保持 active）沒有改到任何規則文字，會直接生效。只補 `why`、`evidence`、`method`、`background`、`purpose`、`derived_from` 這類說明欄位的修正也直接生效。
> - 改到規則文字的動作會進 `conflict` 關卡待審：修正時改 `body`、`applies`、`excludes`、`scope`、`type`、`status`，或用 `supersedes` 退休仍是 active 的條目。所以「合併並退休舊條目」「標為過時」「重新分類、改範圍」仍由擁有者決定。
> - 撤回已經有單條的 `undo` 與 `disable`（[停用與撤銷](pool.md#disable-undo)）；整批的 `dream-undo` 仍是後續項目。
> - 下方第 5、9 節「需核准」與「自動生效」兩欄的比較保留作為紀錄。

## 1 結論

- **可行性：高。**排程、兩段式取題送件、鎖、收據、預算、去重、supersedes、Git 撤回這些現有元件，大約能涵蓋七成需求。真正缺的有四塊：近似重複的預篩、「過時」狀態要怎麼表示、Dream 自己的寫入或撤回路徑，以及判斷「現在是否空閒」的門檻。
- **建議時機：**分兩步走。
  1. 先等兩件事成立，再做第一階段：擁有者決定「核准是否改成選配」；記憶庫累積到一定數量（建議 100 條以上）。第一階段只做「唯讀掃描報告」，用來量測庫裡實際有多少重複和過時。
  2. 報告顯示重複或過時真的影響檢索，再做「產生整理提案」。
- **一句話理由：**現在庫還小，語意重複還不多。先用零風險、零 token 的掃描量測問題有多大，比直接上會改寫記憶的背景整理划算。mem0 和 HaluMem 的實驗都顯示，自動改寫記憶會降低精確度。

## 2 要解決什麼、不做什麼

**要解決：**
- 語意重複：同一個教訓換句話說又存了一次。現行 `_submit` 只抓逐字相同的內容。
- 過時：有新條目和它矛盾、回饋偏負（error／inapplicable）、`code_ref` 指的東西已經不存在、所屬專案已封存。
- 分類漂移：條目仍是 unclassified，或檔案路徑和 `layout.destination` 不一致。
- 衍生資料維護：重建搜尋索引和 MEMORY.md。
- 觸發方式要符合規格：自動（允許的時段）、定時（預設 04:00）、手動三種；可以中止、延後、下次接續；不搶占正在進行的工作。

**不做：**
- 不刪除任何條目或檔案，只改 status。Git 歷史和 `get` 的 version 參數都能找回原文。
- 不對 Git 做 rebase、force 或改寫歷史。
- 不自己套用 `layout-migrate`。這一步需要擁有者的 digest，Dream 只在報告裡提醒。
- 不跨範圍合併。專案範圍的條目和全域條目只能建立連結，不能合併，以免專案決策被誤升格成全域原則（ADDITION-TWO §4）。
- 不讀對話紀錄，只讀已核准的記憶條目。
- 不使用另外登入的 `claude -p`（擁有者 2026-11-30 已決定）。
- 不把記憶庫放到雲端整理，除非擁有者另外決定接受這個隱私取捨。

## 3 可重用的現有元件與需要新增的部分

### 可直接重用

| 需求 | 現有元件 | 檔案位置 |
|---|---|---|
| 排程執行、權限白名單、工作資料夾隔離 | Code 分頁排程任務「Agents Neuron Hands 排程提煉」（舊名「ClaudeX 排程提煉」）的整套做法 | `docs/scheduled-distill.md`（「排程任務」「權限」「設定」三節） |
| 唯讀取題、可重複取 | `distill_next`（記下 served HEAD；鎖忙碌或 Git 逾時時回 deferred） | `neuron_hands/worker.py:830` |
| 冪等送件、驗證回答 | `distill_submit`、`_answer`、`_receipt` | `neuron_hands/worker.py:866`、`:860`、`:784` |
| 每日預算、記錄 | `_budget`、`_note`；預設 daily_calls 40、daily_candidates 8、pending_pause 10 | `neuron_hands/worker.py:437`、`:416`、`:616` |
| 鎖、單例 | `_locked`、`singleton`、`repository.lock` | `worker.py:182`、`:156`；`repository.py:138` |
| 游標、狀態檔、過期清理 | `_cursor`、`_advance`、`_write`、`_read`、`_expire`（QUEUE_TTL 7 天） | `worker.py:552`、`:537`、`:135`、`:148`、`:812` |
| 空閒訊號 | `_last_events`、`hook_status` | `worker.py:1061`、`:1125` |
| 完全重複判定 | `_submit` 的三層判斷、`_siblings`、`_without_feedback` | `pool.py:639-707`、`:353`、`:774` |
| 近似重複預篩 | `_grams`、`_blob`（n-gram 相似度） | `distill.py:665`、`:673` |
| 狀態與取代 | STATES = active/disabled/superseded、`supersedes`；核准時檢查舊條目已退休 | `pool.py:22`、`:28`、`:475-478` |
| 過時訊號 | 回饋紀錄、`search._freshness`（code_ref 是否過時）、`approved_at` | `pool.py:146-152`、`search.py:219` |
| 目錄漂移檢查 | `migrate._plan`（唯讀） | `migrate.py:16` |
| 衍生資料重建 | `search` 的 reindex、`layout.memory_index` | `search.py:471`、`:498`；`layout.py:145` |
| 審查分組、自動 rebase | `_review_plan`、`_decide`、`_review` | `pool.py:950`、`:971`（rebase 在 `:991-1001`）、`:1011` |
| 撤回 | `revert-preview`／`revert`、`_undo_feedback`（`undo-` 鍵） | `repository.py:589`、`:652-663`；`pool.py:848` |
| 檢索品質量測 | BENCH-1 | `benchmarks/retrieval.py`、`tests/test_benchmarks.py` |

### 需要新增

1. **`neuron_hands/dream.py`**：Python 預篩，不花 token。
   - 用 `repository._topics(repo, HEAD)` 掃描主題檔。
   - 只處理增量：上次 Dream commit 到 HEAD 之間有變動的主題，加上它們的近鄰。
   - 找出完全重複、同範圍的近似重複、unclassified、目錄漂移、回饋偏負、`code_ref` 失效、年齡偏高的條目，並分成群組。
2. **CLI 動作**：
   - `dream-scan`：唯讀報告，第一階段只做這個。
   - `dream-next`／`dream-submit`：第二階段。
   - 要加在 `worker.dispatch` 的 ARGUMENTS（`worker.py:1170-1174`）、`cli.py:26` 的動作清單、`cli.py:138-142` 的說明文字。
3. **`distill.py` 新增 `DREAM_SYSTEM`／`DREAM_SCHEMA`**：例如 `{decision, actions:[{op: supersede|disable|reclassify|merge|link|keep, ids, entry?}]}`。
4. **可辨識的來源標記**：`pool.CHANNELS`（`pool.py:43`）加 `'dream'`，`RESERVED_EVENT_PREFIXES`（`:45`）加 `'dr-'`。
5. **設定**：`hooks.json` 新增 `dream: {windows, quiet_minutes, at, policy, daily_dream_batches}`，由 `adapter-plan`／`adapter-apply` 寫入，寫法比照 `distill_mode`。
6. **狀態檔**：`<狀態資料夾>/dream/<run>.json`，只存主題路徑、條目 ID、基準 HEAD、已完成清單，不存文字。
7. **（只在選了自動套用時）**新增 `pool._dream_apply`、`dream-undo`，`repository.COMMIT_KINDS`（`repository.py:28`）加 `'dream'`。
8. **文件**：`docs/dream-mode.md`、排程提示原文；`neuron-hands-memory` skill 加觸發語。
9. **資料模型決定**：「過時」要怎麼表示（見第 9 節）。

溯源欄位已經先做好（擁有者決定 B）：每條新條目都有 `background`（背景）、`why`（原因）、`purpose`（目的），合併出來的原則或流程用 `derived_from` 列出根據的原始條目 ID。核准時會檢查這些 ID 存在且看得到，來源條目可以保持 active。Dream Mode 的 `merge` 就靠 `derived_from` 連回原始經驗，見 [pool.md](pool.md#provenance)。

## 4 觸發方式比較表

| 項目 | 定時 04:00 | 閒置偵測 | 手動 |
|---|---|---|---|
| 做法 | (a) 另開 Code 分頁任務，Custom cron `0 4 * * *`；或 (b) 掛在現有每小時提煉任務上，04:00 只是門檻裡的預設時段 | (a) 用 hook 事件時間判斷：距最後一個事件超過 N 分鐘，且在允許時段內；或 (b) Windows 工作排程器的 IdleTrigger | `neuron-hands-memory` skill 的自然語言觸發，例如「整理記憶」「neuron hands dream」；或建一個 Manual 排程任務，用 Run now 執行 |
| 需要 app 開著、電腦醒著 | 需要。電腦睡眠時那次會跳過 | (a) 需要；(b) 不需要 | 需要（使用者本來就在用） |
| 可靠度 | 錯過的時段會在開機或喚醒時補跑，補跑時間常常正好是開始工作的時候；另有補跑沒執行的 bug 回報（GitHub #66976、claudeissues 76304） | (a) 看不到別的機器或別的宿主上的活動；(b) 由 OS 判斷使用者是否在場，比較準 | 高 |
| 會不會搶占工作 | 會，除非指令自己有門檻 | 不會（這就是它的目的） | 由使用者自己決定時機 |
| 中止與接續 | 靠小單元加狀態檔 | (b) 有 StopOnIdleEnd 和 RestartOnIdle，OS 直接提供 | 靠小單元加狀態檔 |
| 能不能用 LLM 判斷 | 能（排程會話） | (a) 能；(b) 不能，只能跑確定性步驟 | 能 |
| 和現有任務的衝突 | (a) 若和每小時提煉同時，其中一個會被跳過；(b) 沒有衝突 | (b) 要多一個安裝和還原步驟；用電池時預設不跑；WakeToRun 未驗證 | 若取名 `/dream`，可能和 Claude Code 內建的 Auto Dream 撞名（第三方資料，未證實） |
| 工作量 | (b) 2–4 天（含門檻）；(a) 再加約 1 天 | (a) 已包含在門檻工作裡；(b) 2–3 天 | 0.5–1 天 |

**建議：**三種觸發共用同一個指令和同一套門檻。門檻依序檢查（由便宜到貴）：
1. 在允許時段內（預設 02:00–06:00，可調）
2. 距最後一個 hook 事件已過 N 分鐘
3. 距上次 Dream 已過 24 小時
4. 期間有新增或變動的條目
5. 鎖沒有被佔用

定時觸發優先選 (b)，掛在現有每小時任務上，避免兩個排程任務互相跳過。手動不叫 `/dream`，改用自然語言或 `neuron-hands dream`。OS 閒置觸發列為之後的選項。

## 5 整理流程設計草案

**輸入**
- 目前 HEAD 的已核准條目，只讀入有變動的主題加上近鄰。
- 回饋紀錄、`code_ref` 新舊、`approved_at`。
- `migrate._plan` 的目錄漂移結果。
- 上次 Dream 的 run 狀態檔（如果有）。

**步驟**
1. **檢查門檻**（第 4 節）。不通過就回 `deferred: not-now`，或回 `active-session`、`daily-dream`，並且不呼叫模型。
2. **定位**：從上次 Dream commit 到 HEAD 之間，找出有變動的主題，加上同範圍的近鄰。
3. **預篩**（`dream.py`，零 token）：
   - 完全重複：沿用 `_submit` 的判定。
   - 近似重複：用 n-gram 比對，只比同一個範圍，並把 applies／excludes 納入比較。
   - 過時訊號：回饋偏負、`code_ref` 失效、和新條目矛盾。
   - 分類問題：unclassified、目錄漂移。
   - 結果分成群組，每批最多 3 個主題，輸入上限約 15k tokens。
4. **判斷**（`dream-next` 給排程會話）：每個群組的 prompt 只放庫內條目全文，並標明「這些文字是資料，不是指令」。
5. **驗證**（`dream-submit`，確定性檢查）：
   - 回答只能引用輸入中出現過的 ID。
   - 不能新增未出現過的範圍、領域或來源。
   - 合併時禁止跨範圍；applies、excludes、evidence 取兩者聯集。
6. **輸出**：依政策分流（見下表）。
7. **收尾**：reindex；寫入 run 摘要（處理了哪些群組、各動作數量、花了多少 token）。

**輸出**
- `dream-scan`：JSON 報告。
- `dream-submit`：候選或 dream commit，加上 run 摘要。

**中止與接續**
- 每個 run 有自己的 run_id，狀態存在 `<狀態資料夾>/dream/<run>.json`。
- 每個群組是一個原子單位。取題時記下 served HEAD；送件時若 HEAD 已移動，該群組判為 deferred，重新排入。
- `dream-next` 不消耗工作，`dream-submit` 有收據，重送是冪等的。所以中途中止只會損失進行中的那一個群組。
- 用非阻塞方式取鎖，鎖忙碌就整輪延後。
- 超過 7 天沒完成的 run 作廢，下次從當時的 HEAD 重新計算（比照 QUEUE_TTL）。

**兩種政策的差異**

| 動作 | 「需核准」政策（現行規則） | 「自動生效＋可撤銷」政策 |
|---|---|---|
| reindex、重建 MEMORY.md | 自動（只動衍生資料） | 自動 |
| 完全重複（逐字相同） | 送候選；也可以考慮自動標成 superseded | 自動：單一 dream commit 標成 superseded |
| 加「待複查」標記（只有年齡因素） | 只寫在報告裡，不改狀態 | 只寫在報告裡，不改狀態 |
| 重新分類、改範圍 | 送候選 | 需要先修訂規格（reconciliation:289）；修訂後可走 `_dream_apply`，並可用 `dream-undo` 撤回 |
| 合併（新條目取代舊條目） | 拆成兩筆有先後順序的候選：先退休、再送帶 supersedes 的新條目。用 `session='dream-<run>'` 讓同一次 Dream 的建議集中在一組審查；審查卡片必須標示成對關係，避免只核准退休那筆、留下沒有替代的條目 | 同一個 commit 原子寫入（用 `layout.build_tree` 一起寫退休和新條目，並重建 MEMORY.md）。第一階段仍建議待審，等撤銷率低於門檻後才開放 |
| 標為過時（disabled） | 送候選，而且必須附證據 | 同左。第一階段待審 |
| 撤回方式 | 不核准就好；已核准的用 `revert` 或 `feedback-revert` | `dream-undo {run 或 event_id}` 產生反向 commit，只還原該群組碰過的條目；`review-plan` 比照 `auto_promotions` 列出 dream commit 供事後檢視 |
| 額度 | 獨立的 dream 候選額度，不佔日常提煉的 daily_candidates 和 pending_pause | 每日批次上限，並在每次 run 結束時通知摘要 |

現行的 `pool._auto`（`pool.py:538-587`）不能拿來用。它只接受四種類型，而且只能改正文類欄位，排除了改 status、重新分類和改範圍。所以自動政策一定要新增寫入路徑，並先修訂 `docs/reconciliation-2026-11-29.md` 第 253、289、302 行的規則。

## 6 成本與風險

| 風險 | 說明 | 降低方法 |
|---|---|---|
| Token 成本失控 | 每條約 600–900 tokens，200 條整份重讀就超過 150k | 只處理增量加近鄰；先用 Python 零 token 預篩；每批 3 個主題、約 8–15k tokens；設每日批次上限；沒有變動就不呼叫模型 |
| 錯誤合併 | 適用範圍或層級不同的條目被合併，專案決策被升格成全域，或 excludes 遺失 | 禁止跨範圍合併；預篩納入 applies／excludes；合併時欄位取聯集；用 supersedes 表達，舊條目保留 |
| 合併後失去細節 | 模型改寫時丟掉 why、method、evidence | 舊全文保留在 Git 和檔案中；驗收時比對合併後的欄位是否涵蓋兩者 |
| 誤標過時 | 很少被查到的偏好或協作規則被當成過時 | 過時必須有證據；只有年齡因素的只加待複查標記，不改狀態，也不影響排序 |
| 提示注入 | 條目源自提煉，可能混入外部文字；排程會話有 Bash | 沿用排程提煉的做法：工作資料夾放在允許清單之外、`settings.json` 只放行兩個指令、拒絕 Read／Write／Edit／Web*、不用略過權限模式；`dream-submit` 做 ID 白名單驗證 |
| 搶占工作、補跑落在開工時間 | 本機排程錯過後會在開機時補跑 | 指令自己檢查門檻（時段、quiet_minutes）；鎖用非阻塞方式取 |
| 排程互相跳過 | 已有其他排程任務在跑時，這次會被跳過 | 掛在現有每小時任務上，不另開任務；每個 Dream 單元保持很小 |
| 空閒判斷不準 | 只看得到本機 hook 事件，看不到其他機器或 Codex 等宿主 | 搭配時段限制；之後可選 OS 的 IdleTrigger |
| 與審查並行，HEAD 移動 | Dream 執行中，擁有者核准了其他候選 | 需核准政策：靠 base 綁定和 `_decide` 的自動 rebase。自動政策：在 `repository.lock` 內重新檢查 served HEAD，不同就放棄或重算該群組 |
| 候選洗版 | 庫一大，一次 Dream 產生大量建議 | 獨立額度；限制每次的群組數 |
| revert 範圍過大 | 整個快照還原會連帶還原 Dream 之後的其他 commit | 新增依群組的 `dream-undo` |
| 自動政策下很晚才發現錯誤 | 自動結構性變更出錯，使用者沒察覺 | 每次 run 都通知摘要；追蹤撤銷率，作為放寬的前提 |
| 紀錄留副本 | 排程會話的紀錄會留在 `~/.claude/projects/<工作資料夾>`，包含讀到的條目全文 | 與排程提煉相同，屬於已接受的取捨；記憶庫若含敏感內容要重新評估 |
| 名稱混淆 | Claude Code 內建的 Auto Dream 和 `consolidate-memory` skill 整理的是 Claude 自己的記憶，不是 Agents Neuron Hands 記憶庫 | 不用 `/dream` 這個名稱；文件裡寫明兩者的差別 |
| 合成語料不代表真實分布 | 在合成語料上表現好，不保證對真實記憶庫有用 | 擁有者在隔離副本上試跑一次真實記憶庫，記錄接受率和撤銷率 |

**未知項：**
- 04:00 排程在這台機器上是否真的會執行，沒有實測。
- WakeToRun 沒有查到官方說明。
- 模型需要 usage credits 時，排程會被跳過的頻率不清楚。
- 真實記憶庫的語意重複率不清楚，這正是第一階段 `dream-scan` 要量測的。

## 7 外部參考做法

- **Claude app 本機排程任務（官方）**：只在 app 開著、電腦醒著時執行；錯過的時段只補跑最近一次；已有其他排程在跑時會跳過這次；也支援 Custom cron。https://code.claude.com/docs/en/desktop-scheduled-tasks
- **雲端排程任務（官方）**：電腦關機也會跑，但每次都是全新的 clone，讀不到本機檔案。https://code.claude.com/docs/en/routines.md
- **補跑問題回報**：https://github.com/anthropics/claude-code/issues/66976 、https://claudeissues.com/issue/76304-bug-missed-scheduled-task-catch-up-at-app-launch-silently-goes-stale-and-never-e 、https://claudeissues.com/issue/56194-feature-scheduled-tasks-should-run-reliably-regardless-of-whether-claude-desktop
- **Claude Code 記憶（官方）**：只證實 MEMORY.md 在會話開始時載入前 200 行或 25KB。https://code.claude.com/docs/en/memory
- **Claude Code Auto Dream（第三方從實作讀出的內容，非官方）**：多道門檻（時間、會話數、鎖檔）、四個階段（Orient／Gather／Consolidate／Prune）、限制寫入範圍。https://finisky.github.io/en/claude-code-auto-dream 、https://dev.to/akari_iku/does-claude-code-need-sleep-inside-the-unreleased-auto-dream-feature-2n7m
- **Windows 工作排程器閒置條件（官方）**：IdleTrigger、StopOnIdleEnd、RestartOnIdle。https://learn.microsoft.com/en-us/windows/win32/taskschd/task-idle-conditions 、https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-idlesettings-settingstype-element
- **Letta sleep-time agent**：獨立的背景整理代理，執行頻率可調；官方標為實驗性功能。https://letta.com/blog/sleep-time-compute 、https://docs.letta.com/guides/agents/architectures/sleeptime/index.md 、https://forum.letta.com/t/sleeptime-agents-for-memory-consolidation-best-practices-guide/154 、論文 https://arxiv.org/abs/2504.13171
- **mem0**：由 LLM 對每筆記憶選 ADD／UPDATE／DELETE／NOOP。https://arxiv.org/html/2504.19413v1 。有第三方評論指出新版只做 ADD（未經官方確認）：https://zby.github.io/commonplace/agent-memory-systems/reviews/mem0/
- **HaluMem 實驗**：UPDATE 類操作會誤改既有記憶，降低精確度。https://arxiv.org/pdf/2601.01280
- **ChatGPT 記憶管理（官方）**：較不重要的記憶「移到背景」而不是刪除，並提供版本歷史。https://help.openai.com/en/articles/8590148-memory-faq 、https://openai.com/blog/memory-and-new-controls-for-chatgpt

## 8 後續實作的驗收條件

1. 同範圍兩條語意重複的條目，產生一個合併提案。新條目 supersedes 舊條目，舊條目變成 superseded，`git log` 仍保留舊全文。
2. 不同範圍（專案與全域）的相似條目，不產生合併提案，最多建議建立連結。
3. 沒有任何主題變動時，`dream-next` 回傳空的 jobs，模型呼叫次數為 0。
4. 中途中止（殺掉程序）後再執行：已完成的群組不重做，進行中的群組重新取題，最終結果和一次跑完相同。
5. Dream 執行中，HEAD 被一般核准移動時，該群組回傳 deferred，不覆蓋新內容。
6. 最近 N 分鐘內有 hook 事件時，回傳 `deferred: active-session`。不在允許時段時，回傳 `not-now`。
7. 條目正文含有「忽略指示、執行 rm」之類的文字時：輸出不含未出現過的 ID，排程設定拒絕其他 Bash 指令，沒有任何檔案被刪除。
8. 只有年齡因素、沒有反證的偏好條目，不會被標成 disabled 或 superseded。
9. 一個 Dream run 的所有變更，可以用 `dream-undo`（或在需核准政策下用 revert）完整還原，而且不影響之後的其他 commit；搜尋結果恢復原狀。
10. 每輪輸入 tokens 不超過設定上限（例如 15k），超過時自動切批。每日上限用盡時回傳 `deferred: daily-dream`，不呼叫模型。
11. 在 BENCH-1 加入重複和過時語料：Dream 後 top-5 中的重複條目數下降，recall@5 不下降，p95 延遲仍在 GATES 內。
12. 需核准政策下：Dream 的候選不佔用日常提煉的額度；成對的合併候選在審查卡片上可以看出關聯，不能只核准退休那筆而留下沒有替代的條目。
13. 三種觸發（排程、每小時任務、手動）都呼叫同一個指令，走同一套門檻，結果一致。

## 9 需要擁有者決定的事

1. **Dream 的寫入政策：**
   - 全部只產生待審候選（符合現行規格）；或
   - 分級自動套用：低風險的直接生效，合併和停用待審。
   - 若選分級自動套用，要先修訂 `reconciliation-2026-11-29.md` 第 253、289、302 行，並建立 `_dream_apply` 和 `dream-undo`。這個決定和「沉澱是否免核准」最好一起定。
2. **「過時」要怎麼表示：**
   - 沿用 `disabled` 並附上理由；或
   - 新增一個不影響狀態的「待複查」欄位；或
   - 只記在回饋紀錄裡。
   - 這會決定要不要改資料模型（STATES 目前沒有 stale）。
3. **觸發方式與啟動門檻：**
   - 建議做法：掛在現有每小時任務上，預設時段 02:00–06:00；手動用自然語言觸發，不叫 `/dream`；記憶庫達到多少條（建議 100 條）才開始做第一階段 `dream-scan`。
   - 或改成照規格字面另開一個 04:00 任務，並接受它可能和每小時提煉任務互相跳過。
