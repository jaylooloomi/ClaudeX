# ClaudeX 首次使用者實測報告（2026-12-01）

受測版本：`m1a-storage-foundation` 分支 HEAD `943a837`（claudex 0.1.0）。
測試計畫：`D:/claudex-m1/firstuse/plan.md`、`D:/claudex-m1/firstuse/cases.json`；測試資料：`D:/claudex-m1/firstuse/data/`；執行紀錄：`D:/claudex-m1/firstuse/run/A`（FU-01～FU-50）、`D:/claudex-m1/firstuse/run/B`（FU-51～FU-65）。

## 1. 目的與方法

- **目的**：用「第一次接觸 ClaudeX 的人」的角度，檢查只照文件操作時，產品行為與文件能不能讓人正確預期結果，並找出新手會卡住的地方。
- **撰寫者**：一個首次使用 ClaudeX 的 Agent。只讀 README.md、docs/usage.md、docs/pool.md、docs/git.md、docs/restore.md、docs/scheduled-distill.md、07-final-goal.md，以及 `--help` 的輸出；沒有讀程式碼、測試或 Git 歷史。FU-51～FU-65 由第二位首次使用者審閱後補上。
- **預測先鎖定**：65 個案例的預測結果，都在執行任何 ClaudeX 動作（`--help` 除外）之前寫好，並在 2026-12-01 00:37:38（+08:00）把 `plan.md`、`cases.json` 的 sha256 與資料清單雜湊寫進 `predictions.lock`。
- **雜湊檢查**：兩次執行開始前都檢查過（`lock_ok: true`）。撰寫本報告時重新計算，`plan.md` 為 `381ea4e4…b28fdb2`、`cases.json` 為 `c3de4a38…e28f763`，與鎖定值相同，預測在執行後未被修改。
- **沙箱**：兩次執行都在拋棄式沙箱內進行（`run/A`、`run/B`）。HOME、USERPROFILE、CLAUDEX_HOME、LOCALAPPDATA 都指到沙箱內，Git 身分用合成設定，並 unset CLAUDECODE。沒有碰 `C:/Users/User/.claudex`、`~/.claude`、`~/.claude.json`、`D:/claudex-m1/pool`、`D:/claudex-m1/demo`。FU-65 刻意在產品 checkout 內測試，結束後產品 repo 的 `git status` 只有原本就有的 `?? .claude/`。
- **判讀方式**：比對結束碼、關鍵欄位、Git／檔案狀態。不符的案例由三位評審各自判斷原因（產品問題、文件不足、預測錯誤、計畫錯誤、環境），再給最終判定。

## 2. 總覽

| 項目 | 數量 |
|---|---|
| 案例總數 | 65 |
| 符合預測（match） | 60 |
| 不符預測（mismatch） | 5（FU-12、FU-21、FU-43、FU-47、FU-62） |
| 無法執行（blocked） | 0 |
| 判定為真正的產品問題 | 0 |
| 已修正 | 0 |
| 延後處理 | 0（真正的產品問題為 0；文件與易用性建議見第 7 節） |

依預測信心分類的準確率：

| 信心 | 案例數 | 符合 | 不符 | 準確率 |
|---|---|---|---|---|
| high | 16 | 16 | 0 | 100% |
| medium | 38 | 34 | 4（FU-12、FU-21、FU-47、FU-62） | 89.5% |
| low | 11 | 10 | 1（FU-43） | 90.9% |
| 合計 | 65 | 60 | 5 | 92.3% |

注意：「符合」只代表實際行為與預測一致。有幾個符合的案例，在執行時先修正了測試輔助或計畫步驟才得到結果（FU-21 前置、FU-56、FU-60、FU-65，見第 5 節）。

## 3. 全部案例

| ID | 名稱 | 預測 | 實際 | 判定 |
|---|---|---|---|---|
| FU-01 | 版本與說明 | claudex 0.1.0、exit 0；--help 列 43 個動作；search/approve --help 只印全域說明 | 相同；兩個子命令 --help 都印相同的全域 usage | 符合 |
| FU-02 | init 建立新記憶庫；重跑冪等 | changed:true、檔案齊全、1 commit、main、inbox_scopes [global]；重跑 changed:false | 完全相符 | 符合 |
| FU-03 | init 拒絕不安全位置 | 三種位置都非零拒絕、不留半安裝目錄 | 三次 exit 1，目錄皆未建立；非空目錄的訊息未直接說「非空」 | 符合 |
| FU-04 | health 與 status | exit 0；檢查通過；HEAD、main、無遠端 | healthy、clean、remote null、main | 符合 |
| FU-05 | hosts 偵測宿主 | exit 0，含 OS、架構、宿主、待驗證能力 | Windows／AMD64，偵測到 4 個宿主（經 PATH），能力 unverified | 符合 |
| FU-06 | propose 英文範例＋重送冪等 | 兩次同狀態；pending 1；preview 含 digest；仍 1 commit | 相符 | 符合 |
| FU-07 | 同事件不同內容被拒 | 非零拒絕、preview 不變 | exit 1「event already exists with different contents」 | 符合 |
| FU-08 | 核准前查無；錯誤 digest | search 空、get 找不到；錯誤 digest 非零、不建 commit | 相符 | 符合 |
| FU-09 | 正確 digest 核准、讀回、重送 | +1 commit；search/get 命中；重送不增 | 相符；作者 ClaudeX local | 符合 |
| FU-10 | 中文條目與中文查詢 | 四個查詢都命中 | 四個都命中，UTF-8 正常 | 符合 |
| FU-11 | 超長正文（59 KB） | propose/approve exit 0；search 回精簡摘要 | 相符；search 輸出 1314 bytes | 符合 |
| FU-12 | 正文含 U+2028 | 非零拒絕、不建候選 | exit 0，候選進入 pending | **不符** |
| FU-13 | 一般 emoji；ZWJ emoji | 一般接受；ZWJ 被拒 | 相符 | 符合 |
| FU-14 | Windows 保留名作 topic／domain | 三者非零拒絕 | 相符，未產生 con.md/aux.md | 符合 |
| FU-15 | 壞 ID、缺 entry | 非零、pending 不增 | 相符 | 符合 |
| FU-16 | 多餘欄位、cc- 前綴 | 非零拒絕 | 相符 | 符合 |
| FU-17 | 壞 JSON、不存在檔案、--json 與 --file 並用 | 非零、無 traceback；並用 exit 2 | 相符；不存在檔案只印原始 [Errno 2] | 符合 |
| FU-18 | 密鑰樣式文字 | 非零拒絕、不回顯 | 相符 | 符合 |
| FU-19 | unclassified 不可核准 | propose 0、approve 非零 | 相符 | 符合 |
| FU-20 | scope 隔離 | 預設拒絕 project:demo；明列後可用；只有 project:demo 查得到 | 相符 | 符合 |
| FU-21 | review-plan＋review 批次 | ok:true；cat-1 核准 +1 commit | exit 1、ok:false；cat-1 error「method requires handoff details」；0 commit | **不符** |
| FU-22 | review 無效批次、return | 整批拒絕；return 後 returned；缺 why 非零 | 相符 | 符合 |
| FU-23 | 收件匣各種檔案 | 有效收件、壞檔留原處、密鑰隔離、重放不增 | 完全相符 | 符合 |
| FU-24 | 收件匣候選核准落地 | 落在 experiences/operations/inbox-topic.md | 相符 | 符合 |
| FU-25 | import 批次含壞資料 | imp-1、imp-3 待審，imp-2 失敗 | 相符（exit 1、ok:false） | 符合 |
| FU-26 | index、export、domains 過濾 | 只含 global；過濾正確；get 帶 domains 被拒 | 相符 | 符合 |
| FU-27 | 查詢參數邊界 | 各邊界非零或空結果；無 traceback | 相符 | 符合 |
| FU-28 | get 指定歷史版本 | 完整 SHA 取回；短 SHA 非零 | 相符 | 符合 |
| FU-29 | feedback、feedback-list、feedback-revert | +1 commit、email 被拒、revert 新 commit、歷史保留 | 相符；revert 後 feedback-list 變空，非顯示「已撤銷」 | 符合 |
| FU-30 | 停用條目後查不到 | search 0、get 找不到、MEMORY.md 不列 | 相符 | 符合 |
| FU-31 | revert-preview／revert | +1 commit、再度命中、第二次被拒 | 相符 | 符合 |
| FU-32 | --read-only | 讀取 0；propose 拒絕；layout-migrate 只預覽 | 相符（propose exit 2） | 符合 |
| FU-33 | CLAUDECODE 防護 | 讀取 0；寫入類 exit 2 | 相符 | 符合 |
| FU-34 | 手動 commit 與髒工作樹 | health 非零列檔名；commit 後 0；列 unlisted_commits | 相符 | 符合 |
| FU-35 | 無遠端的 sync／health remote | 只報本機；push 非零 | 相符 | 符合 |
| FU-36 | 設定 bare 遠端並 push | 四欄預覽；push 後兩邊 SHA 相同 | 相符 | 符合 |
| FU-37 | connect 第二副本並同步 | 自動合併兩父；最終 HEAD 相同 | 相符 | 符合 |
| FU-38 | 同 topic 同步衝突 | 非零、報 base/local/remote；HEAD 與遠端不變 | 相符 | 符合 |
| FU-39 | MCP initialize/tools/search/get | 5 行回應；3 個工具；schema_version 1 | 相符 | 符合 |
| FU-40 | MCP propose 與限制 | propose 成功；cc- 被拒；approve 非工具 | 相符 | 符合 |
| FU-41 | MCP 唯讀 | 只有 search/get | 相符 | 符合 |
| FU-42 | MCP 壞輸入 | -32700／-32601、不中止 | 完全相符 | 符合 |
| FU-43 | hook-status；distill-next | 缺 hooks.json 時其他部分照常列出；手寫設定後各欄正確 | 缺設定時只印 [Errno 2]、exit 1；後半完全相符 | **不符** |
| FU-44 | distill-next／submit 拒絕 | 允許清單內拒絕；壞輸入非零；外部空佇列 | 相符 | 符合 |
| FU-45 | restore-plan／restore-apply | 預覽 2 項不建 env；套用兩次冪等 | 相符；預設 state 目錄在記憶庫旁 | 符合 |
| FU-46 | runtime-plan 預覽與參數錯誤 | 預覽不建目錄；短 SHA、Packages、記憶庫內都拒絕 | 相符 | 符合 |
| FU-47 | distill 從匯出檔取片段 | 一次回兩個來源、next 空；相對路徑以「需絕對路徑」拒絕 | 只回第 1 個來源、next 指向下一個；相對路徑的錯誤訊息未提絕對路徑 | **不符** |
| FU-48 | 錯誤的記憶庫路徑 | 非零、訊息清楚、不建目錄 | 相符 | 符合 |
| FU-49 | 無 Git 身分時 init | 成功或明確錯誤 | 成功，使用 ClaudeX 自有身分 | 符合 |
| FU-50 | 最終一致性檢查 | health 0；inbox 不進 Git；無密鑰 | 相符 | 符合 |
| FU-51 | 照抄 README 第一行指令 | python3 不可用（若可用則記為不重現）；入口未安裝 127 | python3 可用（不重現分支）；其餘相符 | 符合 |
| FU-52 | 動作、選項、scope 打錯字 | exit 2 列出選項；--rep 被當 --repo；0 commit | 相符 | 符合 |
| FU-53 | 選項放在動作之後 | 四種順序都 exit 0 | 相符；唯讀是否生效未實際驗證 | 符合 |
| FU-54 | 步驟順序顛倒 | 各步驟非零且不留狀態 | 相符；缺 digest 的訊息措辭可改進 | 符合 |
| FU-55 | 路徑含空白 | 全部 exit 0、路徑不截斷 | 相符 | 符合 |
| FU-56 | 反斜線、小寫磁碟、結尾分隔 | 指向同一記憶庫；health 0 | 計畫步驟假設 C: 槽而失敗，修正為 d: 後相符 | 符合 |
| FU-57 | 非 ASCII 路徑 | 全部 exit 0、中文正確 | 相符；主控台亂碼來自 tool.py 的 cp950 輸出 | 符合 |
| FU-58 | PowerShell 5.1 --json 與 Out-File | 引號被吃掉時非零；UTF-16 檔非零 | 相符；未建議改用 UTF-8／--file | 符合 |
| FU-59 | CRLF、BOM、UTF-16、Big5 | CRLF/BOM 接受；UTF-16/Big5 非零 | 相符 | 符合 |
| FU-60 | 冪等重跑 | import/review/connect/layout-migrate 重跑不增 commit | decisions.json 轉回 UTF-8 後重跑，相符 | 符合 |
| FU-61 | 並行提案 | 8 筆全成功；同內容只 1 筆；競爭一成一敗 | 相符；writer.lock 檔持續存在但不阻擋寫入 | 符合 |
| FU-62 | 並行核准、核准與提案同時 | 重新 preview 後 4 筆全進、+4 commit；conc-5 與 conc-9 都成功 | 只 +1 commit；重試回「base changed … rebase」；conc-9 為 duplicate | **不符** |
| FU-63 | 收件匣 .tmp 與 20 檔上限 | 收 20 個；.tmp 不動；第二次暫停 | 相符 | 符合 |
| FU-64 | distill-next 允許清單路徑變體 | 四種變體拒絕；相似前綴空佇列 | 相符 | 符合 |
| FU-65 | runtime-plan root 位置 | %LOCALAPPDATA% 下有 warnings；checkout 內拒絕 | 修正 root 到真實 %LOCALAPPDATA%/Temp 後相符 | 符合 |

證據檔：`run/A/out/FU-xx.txt`、`run/B/out/FU-xx.txt`。

## 4. 不符項目分析

三位評審最後都判定 5 個不符案例**不是產品缺陷**（`real: false`）。

### FU-12：正文含 U+2028 被接受

- **實際**：propose exit 0，候選進入 pending。同時 FU-13 的 U+200D（零寬連接字元）被拒，看起來像規則不一致。
- **評審意見**：
  1. 文件不足（低）：行為是刻意設計。`claudex/pool.py` 的 INVISIBLE 只拒絕 U+0080–009F、U+200B–200F、U+202A–202E、U+2066–2069，與 docs/m1-design.md:176 一致；U+2028 在寫入時由 LINE_BREAKS 跳脫，審查畫面也會以 `\uXXXX` 顯示。但使用者文件寫得太籠統，新手照文件預測會錯。
  2. 預測錯誤：規格明列拒絕範圍，U+2028 不在其中；U+200D 在 U+200B–200F 內，所以兩者結果不同是同一條規則的結果。
  3. 預測錯誤：理由同上，並指出 pool.py 只以 `\n` 分行，U+2028 有專門處理。
- **最終判定**：預測錯誤（兩票），附帶文件不足（一票）。
- **處理**：未改產品。拒絕範圍只寫在設計文件，使用者文件（usage.md／pool.md）沒有列出，列入第 7 節建議。

### FU-21：review 批次中 cat-1 核准失敗

- **實際**：review exit 1、ok:false；cat-1 status error「method requires handoff details」，0 commit；rej-1 rejected、uncl-1 skipped（符合）。
- **評審意見**：三票都是預測錯誤（嚴重度低）。測試資料 `data/p04-category.json` 的 type 是 method，卻沒有附 `method` 物件；docs/pool.md 第 42 行已寫明工作方法要附 `method` 物件。propose 收草稿、核准時才檢查能否提升，是 pool.md 第 40–41 行寫明的設計（`promotable()` 只在核准、提煉、檢索時呼叫）。其中一位評審指出：從使用者角度看，提案時不擋、到核准才報，而且訊息裡的「handoff」不易理解。
- **最終判定**：預測錯誤（根源為測試資料不完整）。
- **處理**：未改產品；資料與預測已鎖定，沒有修改。訊息措辭列入第 7 節建議。
- **另外的環境問題**：第一次執行時，計畫的 `t fill` 輔助在 Windows 以 cp950 寫檔，decisions.json 的中文 why 不是 UTF-8，review 回報 utf-8 decode 錯誤。這是測試輔助的問題（環境），處理方式見第 5 節。

### FU-43：hooks.json 不存在時 hook-status 只印錯誤

- **實際**：兩次都只印 `[Errno 2] No such file or directory: …hooks.json`，exit 1，沒有其他部分（也沒有 traceback）。手寫 hooks.json 後的部分完全相符。
- **評審意見**：三票都是預測錯誤。預測依據的 usage.md:93 講的是「記憶庫無法讀取時仍回報其他部分」，不是設定檔不存在。hook-status 的其他資訊（state 目錄、允許清單、runtime、repo、distiller 模式）全部來自 hooks.json，少了它就沒有「其他部分」可報。其中兩位評審提到，從新手角度看，原始的 [Errno 2] 訊息沒有說明下一步該做什麼。
- **最終判定**：預測錯誤。
- **處理**：未改產品。錯誤訊息改善列入第 7 節建議。

### FU-47：distill 分頁與相對路徑

- **實際**：exit 0，但只回第 1 個來源的片段，next 為 `{source_index:1, offset:0}`；相對路徑 exit 1，訊息為「select an individual UTF-8 .txt, .md, or .json export」，沒提絕對路徑。
- **評審意見**：
  1. 預測錯誤，但認定有一個小的易用性問題（低）：`claudex/history.py` 每頁只讀一個來源，docs/usage.md:62 寫明「將回傳的 next 欄位合併到下一次查詢即可繼續」，沒說會跨來源合併。才幾十字就要翻頁可能讓人意外，文件可補一句。
  2. 預測錯誤：每頁對應一個 source_ref，是為了讓來源可追溯。
  3. 預測錯誤：產品其實接受相對路徑（以目前工作目錄解析，沒有絕對路徑檢查），所以預測的拒絕理由不成立。該評審另在新沙箱帶 source_index=1 再查一次，拿到第二個來源，next 為 null，分頁流程正常。
- **最終判定**：預測錯誤。
- **處理**：未改產品。「每頁一個來源」可在文件補充說明，列入第 7 節。

### FU-62：並行核准後重新 preview 仍無法核准

- **實際**：4 個並行核准中，conc-1 成功，另 3 個「preview changed」（這部分符合）。重新 preview 後重試，conc-2～4 都回「base changed; review three-way diff and explicitly rebase」，最後只 +1 commit（預測 +4）。conc-5 核准同樣失敗；conc-9 propose exit 0 但 status 為 duplicate（內容與已核准的 conc-entry-1 相同）。health 0、工作樹乾淨，資料沒有毀損或遺失。
- **評審意見**：
  1. 文件不足（低）：預測把 `review` 的「base 移動時自動 rebase」語意套到單筆 `approve`。pool.md 對 approve 只寫「在乾淨且版本一致的記憶庫建立一筆本機 commit」，沒有直接說同 topic 已有新 commit 時必須先 rebase。
  2. 預測錯誤：`_approve` 刻意要求 base 等於目前 HEAD；重新 preview 只更新 digest，不會更新 base，pool.md 的 rebase 一列已說明要先 rebase。
  3. 計畫錯誤：除了上述規則，測試資料讓 conc-9 與 conc-1 內容相同，duplicate 是資料造成的。
- **最終判定**：三票意見不同（文件不足、預測錯誤、計畫錯誤各一），沒有多數；三位都認定不是產品缺陷。本報告記為**預測錯誤，含計畫錯誤成分**（資料重複），並把文件不足的意見列入建議。
- **處理**：未改產品。

## 5. 修正與重測

- **產品修正**：無。5 個不符都不是產品缺陷，本輪沒有修改產品程式碼或文件，也沒有產品層面的重測。
- **測試輔助與計畫步驟的修正**（執行時為了完成測試所做的最小修正，不改 plan.md、cases.json、data/）：
  - **run A 全部重跑**：第一次執行時 `t()` 輔助以 cp950 寫檔，FU-21 的 review 因 decisions.json 不是 UTF-8 而失敗。只對 `t()` 加上 `PYTHONIOENCODING=utf-8`（`run/A/driver.sh` 第 6–7 行），之後從 FU-01 開始重跑。第一次的紀錄保留在 `run/A-attempt1-cp950/`。本報告的 FU-01～FU-50 結果取自重跑。
  - **FU-60**：run B 遇到同樣的 cp950 問題。用 iconv 把 decisions.json 轉回 UTF-8，先補做 FU-21 的第一次 review 作為前置狀態，再重跑本案。原始檔保留為 `run/B/decisions.cp950.json`。
  - **FU-56**：計畫步驟 `LP="c${POOL:1}"` 假設沙箱在 C: 槽，本沙箱在 D:，所以第一次 exit 1。改成 `d:/…` 補跑後 health/status 都 exit 0、HEAD 相同，也確認沒有在 C: 建立任何目錄。
  - **FU-65**：沙箱在 D:，原步驟的 root 不在 %LOCALAPPDATA% 底下，所以沒有 warnings。把 root 改到 `C:/Users/User/AppData/Local/Temp/claudex-fu65-B-cxroot-lad` 補跑，exit 0、有 %LOCALAPPDATA%／MSIX 警告、目錄未建立。
  - **FU-64**：在 run B 沙箱重做 FU-43 的前置（手寫 hooks.json），確認被接受後才執行。
- 上述補跑的段落都附在對應 `out/FU-xx.txt` 的尾端。

## 6. 新手體驗觀察

以下是執行中看到的摩擦，包括結果「符合」的案例：

1. **子命令沒有自己的說明**（FU-01）：`search --help`、`approve --help` 都只印全域 usage，看不到該動作吃哪些 JSON 欄位，必須翻 usage.md／pool.md。
2. **README 用 `python3`**（FU-51）：本機 python3 剛好能用，屬「此環境不重現」；但一般 Windows 環境通常只有 `python`。`claudex` 入口指令不存在（exit 127），新手要知道必須用 `python -m claudex` 並在 checkout 內執行。
3. **錯誤訊息偏模糊或太原始**：
   - FU-03：非空目錄只說「a standalone ClaudeX memory repository is required」，沒說「目錄非空」。
   - FU-17、FU-43：檔案不存在時只印原始 `[Errno 2] …`，沒有下一步建議。
   - FU-21：「method requires handoff details」的「handoff」不易對應到文件中的 `method` 物件。
   - FU-47：相對路徑的錯誤訊息沒說明真正原因。
   - FU-54：缺 digest 時回「preview changed; review the current diff」，有指向 preview，但沒明說缺 digest。
   - FU-58：UTF-16 輸入只回「'utf-8' codec can't decode byte 0xff」，沒建議改用 UTF-8 或 `--file`。
4. **問題太晚才報**（FU-21）：type method 缺 `method` 物件時 propose 照收，到核准才失敗。這是文件寫明的設計，但新手不容易預期。
5. **同 topic 連續核准需要 rebase**（FU-62）：第一筆核准後，同 topic 其他候選只重新 preview 不夠，要先 rebase 或改用 review。文件沒有在 approve 旁邊直接點出這一點。
6. **常見 ZWJ emoji 會被擋**（FU-13）：👩‍💻 這類 emoji 含 U+200D，被當成不可見字元拒絕；U+2028 卻被接受（FU-12）。兩者都符合設計，但使用者文件沒列出拒絕範圍，看起來像規則不一致。
7. **其他觀察**：
   - FU-05：宿主偵測經 PATH，所以沙箱 HOME 仍偵測到真實宿主。
   - FU-29：feedback-revert 後 feedback-list 直接變空，看不到「已撤銷」紀錄。
   - FU-33：CLAUDECODE 防護的訊息沒提示可改用 MCP 或 inbox/ 送件。
   - FU-45：restore 的預設 state 目錄放在記憶庫旁。
   - FU-61：`.git/claudex/writer.lock` 檔案持續存在；health 正常，後續寫入也沒受阻，看起來是 OS 鎖檔而非殘留鎖。
   - FU-53：計畫沒有實際驗證「選項放在動作之後時 --read-only 是否生效」，本報告不宣稱這一點已驗證。
8. **文件缺口（撰寫計畫時發現）**：沒有列出 hooks.json 的完整欄位，也沒說明如何手動建立；只能由 adapter-apply 產生，而 adapter-apply 會改真實設定，不適合首次沙箱測試。
9. **Windows 編碼陷阱**（測試輔助，非產品）：Python 在 cp950 主控台預設以 cp950 輸出，含中文的 JSON 經管線寫檔後不是 UTF-8。新手自己寫腳本產生 JSON 時很可能遇到同樣的問題。

## 7. 未處理與建議

本輪沒有判定為產品缺陷的項目，因此沒有延後的缺陷。以下是文件與易用性建議，都**尚未處理**：

| 優先 | 建議 | 來源 |
|---|---|---|
| 中 | pool.md 的 approve 一列直接說明：同 topic 已有新 commit 時要先 `rebase`，或改用 `review` 批次 | FU-62 |
| 中 | 在 usage.md／pool.md 列出被拒絕的不可見字元範圍，說明 U+2028/2029 會接受並跳脫顯示，以及 ZWJ emoji 會被拒 | FU-12、FU-13 |
| 中 | 子命令 `--help` 列出該動作的 JSON 欄位，或至少指向文件的對應段落 | FU-01 |
| 低 | `method requires handoff details` 改為指出缺少 `method` 物件；或在 propose 時就提示「此候選目前無法核准」 | FU-21 |
| 低 | 檔案不存在、編碼錯誤、非空目錄、相對路徑等錯誤訊息補上原因與下一步 | FU-03、FU-17、FU-43、FU-47、FU-58 |
| 低 | hook-status 在 hooks.json 不存在時，提示「尚未安裝，請執行 adapter-apply」 | FU-43 |
| 低 | usage.md 說明 distill 每頁只含一個來源 | FU-47 |
| 低 | 文件列出 hooks.json 欄位，或提供只產生設定、不改宿主的方式，方便沙箱測試 | 計畫第 2 節 |
| 低 | README 範例改用 `python`，或並列 `python3`／`python` | FU-51 |
| 低 | feedback-list 考慮保留已撤銷項目並加上標記 | FU-29 |
| 測試 | 首次使用計畫的 `t` 輔助與 FU-56、FU-65 步驟不應假設 UTF-8 主控台或 C: 槽；下一版計畫應修正（本輪預測已鎖定，未修改） | 第 5 節 |

## 8. 依建議調整後的重測（2026-12-01）

第 7 節的建議處理後，在 `m1a-storage-foundation` 分支（HEAD 545da02）重跑完整測試，並在新的沙箱重跑相關案例。設計要求的行為都沒有改：核准時才做的可提升檢查、approve 要求 base 等於 HEAD、被拒絕的不可見字元範圍、CLAUDECODE 防護。改的是訊息與文件。

### 8.1 第 7 節建議的處理狀態

| 優先 | 建議 | 來源 | 狀態 |
|---|---|---|---|
| 中 | approve 一列說明同 topic 有新 commit 時要先 `rebase` 或改用 `review` | FU-62 | 已處理（bf5e19a）：pool.md 的 approve 一列寫明 base 必須等於 HEAD，重新 preview 只更新 digest；`approve --help` 也有同樣說明 |
| 中 | 列出被拒絕的不可見字元範圍、U+2028/2029 的處理、ZWJ emoji 被拒 | FU-12、FU-13 | 已處理（8c992d0、c01361b）：pool.md 新增一節列出範圍，usage.md 加註並連結；pool.md 以跳脫形式顯示 U+2028/2029，並有測試防止文件出現原始分隔字元 |
| 中 | 子命令 `--help` 列出該動作的 JSON 欄位或指向文件 | FU-01 | 已處理（1fe4667、e6a49ee）：`<動作> --help` 印出用途、JSON 欄位與文件段落，usage 行只列該動作接受的選項 |
| 低 | `method requires handoff details` 改為指出缺少 `method` 物件，或在 propose 時提示 | FU-21 | 已處理（a0c2117）：訊息改為缺少 `method` 物件並列出欄位；propose／import 回傳不阻擋的 `warnings`，草稿照收，核准時仍做同樣檢查 |
| 低 | 檔案不存在、編碼錯誤、非空目錄、相對路徑等錯誤補上原因與下一步 | FU-03、FU-17、FU-43、FU-47、FU-58 | 已處理（3bfd8a7、c3f55fe、f78e349）：訊息說明原因與下一步，依輸入來源（`--json`、`--file 路徑`、`--file -`）給不同建議，不回顯輸入內容或路徑；FU-54 缺 digest 時改說「digest missing」 |
| 低 | hook-status 在 hooks.json 不存在時提示尚未安裝 | FU-43 | 已處理（3bfd8a7）：改為「capture is not installed」並指向 adapter-plan／adapter-apply 或 `--config`；distill-next、distill-submit 相同 |
| 低 | usage.md 說明 distill 每頁只含一個來源 | FU-47 | 已處理（8cc089e）：說明每頁一個來源、相對路徑以目前資料夾解析，以及 `sources[N]` 錯誤 |
| 低 | 列出 hooks.json 欄位，或提供不改宿主的沙箱做法 | 計畫第 2 節 | 已處理（7e40aee、b951f0c）：restore.md 新增欄位表、只用沙箱路徑的 adapter 做法與手寫最小 hooks.json；Windows 上路徑一律用 `D:/...` 形式 |
| 低 | README 範例改用 `python` | FU-51 | 已處理（6f57cee）：README 改用 `python`，並說明 `python3`／`py -3` 與 `claudex` 指令需安裝後才有；restore.md 自己的範例當時仍用 `python3`，之後於 bba1802 改用 `python` 並加同樣的說明 |
| 低 | feedback-list 保留已撤銷項目並加標記 | FU-29 | 已處理（f8c0474、d194b44）：新增 `revoked` 陣列，帶 `revoked: true`、`revert_reason`、`reverted_in`；撤銷再被 revert 回來的紀錄只列一次 |
| 測試 | 計畫的 `t` 輔助與 FU-56、FU-65 步驟不應假設 UTF-8 主控台或 C: 槽 | 第 5 節 | 未處理：計畫與預測已鎖定，不改 plan.md、cases.json、data/；重測時沿用第 5 節的同樣修正 |

第 6 節第 7 項的其他觀察（FU-05、FU-33、FU-45、FU-61）不在第 7 節表內，之後另外在沙箱（CLAUDEX_HOME、LOCALAPPDATA、HOME、USERPROFILE 都指到暫存資料夾）重現並判斷：

| 來源 | 重現結果 | 判斷 | 狀態 |
|---|---|---|---|
| FU-05 | 沙箱裡 `hosts` 仍找到 codex、antigravity、claude-desktop、claude-code，路徑來自 PATH（例如 Volta 的 `bin`）與 `WindowsApps` | 不是問題。`hosts` 回報這台機器能啟動的宿主，PATH 不會因 HOME 改變；輸出的 `probe` 欄已寫明「PATH without the current directory, and known application paths」。只讀名稱與版本，不寫檔 | 不改 |
| FU-33 | `propose` 與其他被擋的動作都只說「run it from your own terminal」 | 易用性問題：文件寫明 Claude Code 會話可改用 MCP 的 `propose` 或 `inbox/`，訊息卻沒提 | 已處理（18ba7fd）：只有 `propose` 的拒絕訊息多一句改用 MCP `propose` 工具或寫入記憶庫 `inbox/`（見 pool.md）；被擋的動作清單與結束碼 2 都不變，其他動作的訊息不變 |
| FU-45 | `restore-plan` 不給 `state` 時，`state` 為 `<CLAUDEX_HOME>/restore`，不在記憶庫旁 | 不是問題。FU-45 的輸入範本自己帶了 `"state": "{{SANDBOX}}/state"`（照 restore.md 範例），所以 state 才出現在記憶庫旁；預設值與 restore.md 所寫的「ClaudeX 根目錄下的 `restore`」相符 | 不改 |
| FU-61 | `.git/claudex/writer.lock`（1 位元組）在寫入結束後仍在；之後以 `wait=0` 立刻拿得到鎖；持鎖期間另一個 propose 回「another operation holds the memory lock; retry」；`git status` 乾淨、health 0 | 不是問題。鎖是作業系統的位元組鎖，程序結束就解除。`repository.lock` 鎖的是檔案的第 0 個位元組（Windows 上空檔會先補 1 位元組），本來就不刪檔，所以檔案存在不代表有人持鎖。檔案在 `.git` 內，不進版本；git.md 寫的「程序退出後解除」指的是鎖，不是檔案 | 不改 |

### 8.2 完整測試結果

- 第一次完整執行（HEAD b951f0c）：344 個測試，2 個失敗。
  - `test_claude_code` 的 hooks.json 預設路徑測試仍從錯誤訊息讀路徑，但 3bfd8a7 已不再回顯路徑。測試改為檢查新訊息、確認不回顯路徑，並在 CLAUDEX_HOME 下放一個 hooks.json 確認 hook-status 讀的是它（545da02）。
  - `test_pool.test_concurrent_host_proposals_all_land`：Windows 上兩個寫入者同時看到空的 writer.lock 時，後到者補位元組會被拒並丟出 PermissionError。先寫能穩定重現的測試，再改成不緩衝開檔、補位元組被拒時照常等待鎖（9de0181）。這是產品問題，原本偶發。
- 修正後重跑（HEAD 545da02，單獨執行）：345 個測試全部通過（約 18 分鐘）。

### 8.3 案例重測

在新沙箱 `D:/claudex-m1/firstuse/run/recheck` 依 plan.md 的設定，於同一個 shell 依序執行 FU-01～FU-62（後面案例依賴前面的狀態），沿用第 5 節的修正（`t` 輔助強制 UTF-8；FU-56 改用 `d:`）；FU-63～FU-65 未執行。紀錄在 `run/recheck/out/`，驅動腳本為 `run/recheck/driver.sh`。以下比對 run A（FU-01～FU-50）與 run B（FU-51～FU-62）的輸出。

| ID | 之前看到 | 現在看到 |
|---|---|---|
| FU-01 | `search --help`、`approve --help` 都只印全域 usage | 各印自己的 usage（`claudex [options] search [--json OBJECT \| --file PATH]`）與用途；approve 說明 base 必須等於 HEAD，否則要 rebase 或用 review |
| FU-03 | 非空目錄：「a standalone ClaudeX memory repository is required」 | 「the target folder is not empty and is not a ClaudeX memory repository; choose an empty or new folder」；巢狀 checkout、父目錄不存在的訊息不變 |
| FU-12 | U+2028 被接受，文件沒說明 | 行為相同（exit 0、pending）；pool.md 現在列出被拒範圍並說明 U+2028/2029 會接受並跳脫 |
| FU-13 | 一般 emoji 通過；ZWJ emoji「invisible or control character」 | 行為與訊息相同；pool.md、usage.md 說明 ZWJ emoji 因 U+200D 被拒 |
| FU-17 | 原始 Python 訊息（「Expecting property name…」、`[Errno 2]` 加完整路徑） | `--file` 壞 JSON：「the --file content is not valid JSON (line 2, column 1); fix the file at that spot」；`--json` 壞 JSON 附行列號並提醒 PowerShell 會吃掉引號、改用 `--file`；不存在的檔案：「the --file path was not found; check it, or use --file - to read stdin」，不回顯路徑 |
| FU-21 | propose 照收；review 時 cat-1「method requires handoff details」 | propose 仍 exit 0、pending，但多了 `warnings`：尚不可核准，缺 `method` 物件並列出欄位；review 時 cat-1 錯誤改為同樣說明，0 commit 不變 |
| FU-29 | feedback-revert 後 feedback-list 為空 | `feedback` 仍為空，另有 `revoked` 陣列列出 fb-1，帶 `revoked: true`、撤銷理由與 `reverted_in` |
| FU-43 | 只印 `[Errno 2] No such file or directory: …hooks.json` | 「hooks.json not found: Claude Code capture is not installed; run adapter-plan and adapter-apply … or pass --config」；手寫 hooks.json 後的部分不變 |
| FU-47 | 相對路徑：「select an individual UTF-8 .txt, .md, or .json export」 | 「sources[0] was not found or is not a file; a relative path resolves against the current folder, so give an absolute path」；分頁仍是每頁一個來源（next 為 source_index 1），usage.md 已說明 |
| FU-51 | `python3` 可用、`claudex` 指令不存在（exit 127） | 結果相同（環境行為）；README 範例已改用 `python` 並說明 `claudex` 指令需安裝後才有 |
| FU-54 | 未預覽就核准：「preview changed; review the current diff」 | 「digest missing; run preview for this event_id and pass its digest」；init 前送件仍是「a standalone ClaudeX memory repository is required」（記憶庫不存在，非本輪處理範圍） |
| FU-58 | `--json` 引號被吃：「Expecting property name…」；UTF-16 檔：「'utf-8' codec can't decode byte 0xff」 | `--json`：附行列號並建議寫成 UTF-8 檔改用 `--file`；UTF-16 檔：「the --file content is not UTF-8 (UTF-16 or a legacy code page?); save the file as UTF-8」 |
| FU-62 | 並行 1 成功 3 失敗；重新 preview 後仍「base changed; … explicitly rebase」；conc-9 duplicate | 結果與訊息相同（base 等於 HEAD 是設計要求）；pool.md 的 approve 一列與 `approve --help` 現在直接說明要先 rebase 或改用 review；health 正常、工作樹乾淨 |

## 9. 改善後完整重測（2026-12-01，c359a4f）

### 9.1 方法

- **受測版本**：`m1a-storage-foundation` 分支 HEAD `c359a4f`。claudex 直接從 `D:/git/claudex` checkout 執行，執行前後 checkout 都沒有改動（`git status` 只有原本就有的 `?? .claude/`），`D:/git/claudex/.firstuse-rt` 沒有被建立。本輪沒有執行 unittest。
- **新沙箱**：`D:/claudex-m1/firstuse/run/full-1201`。透過 `data/env.sh` 把 CLAUDEX_HOME、LOCALAPPDATA、HOME、USERPROFILE、GIT_CONFIG_GLOBAL 都指到沙箱內。`cx()` 以 `env -u CLAUDECODE` 執行；FU-33、FU-44 測的是防護本身，依案例設計保留 `CLAUDECODE=1`；FU-65 第 3 步依案例只對那一個指令使用真實 LOCALAPPDATA。沒有碰 `C:/Users/User/.claudex`（mtime 停在 2026-11-30）、`~/.claude`、`~/.claude.json`、`D:/claudex-m1/pool`、`D:/claudex-m1/demo`。
- **依序執行全部 65 案**：驅動腳本 `run/full-1201/driver.sh` 由 `gen_driver.py` 從鎖定的 cases.json 產生。FU-01～FU-62 的內容與 `run/recheck/driver.sh` 相同（diff 只差註解），並延伸到 FU-63～FU-65，在同一個沙箱依序執行，後面案例沿用前面的狀態。輸出在 `run/full-1201/out/FU-01.txt`～`FU-65.txt`，每個步驟的結束碼以 `exit=N` 記錄。
- **測試輔助修正**：只套用第 7 節記載的兩個修正，在 driver.sh 中以 `CORRECTION` 註解標示：(1) `t()` 加上 `PYTHONIOENCODING=utf-8`；(2) FU-56 的 `LP` 用 `d:` 取代 `c:`。FU-65 照原步驟執行，**沒有**套用第 5 節的 root 修正；第 5 節那種補跑另外存在 `supplement-FU-65.sh`、`out/FU-65-supplement.txt`，不計入判定。
- **雜湊檢查**：執行前後 `sha256sum plan.md cases.json` 都與 `predictions.lock` 相符（`381ea4e4…` / `c3de4a38…`），plan.md、cases.json、data/ 都沒有修改。資料清單雜湊（`data_manifest_sha256`）沒有重算。
- **獨立檢查**：所有不符或與第一次結果不同的案例，都由另一個 Agent 在各自的新沙箱（`run/full-1201/verify-FU-xx`）從頭重建前置狀態並重跑，判斷判定是否正確、是不是真正的問題。16 個案例全部重現，runner 的判定都正確。
- 所有輸出都沒有 Python traceback。

### 9.2 總覽

| 項目 | 第一次（943a837） | 本次（c359a4f） |
|---|---|---|
| 案例總數 | 65 | 65 |
| 符合預測（match） | 60 | 58 |
| 不符預測（mismatch） | 5（FU-12、FU-21、FU-43、FU-47、FU-62） | 7（FU-01、FU-12、FU-21、FU-43、FU-47、FU-62、FU-65） |
| 無法執行（blocked） | 0 | 0 |
| 與第一次結果不同 | — | 13 |
| 判定為真正的產品缺陷 | 0 | 0 |
| 判定為易用性問題 | — | 1（FU-29 的子項，見 9.4） |

依預測信心分類：

| 信心 | 案例數 | 第一次符合 | 本次符合 | 本次不符 | 本次準確率 |
|---|---|---|---|---|---|
| high | 16 | 16 | 15 | 1（FU-01） | 93.8% |
| medium | 38 | 34 | 33 | 5（FU-12、FU-21、FU-47、FU-62、FU-65） | 86.8% |
| low | 11 | 10 | 10 | 1（FU-43） | 90.9% |
| 合計 | 65 | 60 | 58 | 7 | 89.2% |

符合數從 60 降為 58，不是產品退步。新增的兩個不符：FU-01 是因為 `<動作> --help` 依第 7 節建議改成印各自的說明，與鎖定的舊預測不同；FU-65 是這次照原步驟執行、沒有套用第 5 節的 root 修正（第一次是修正後才記為符合）。其餘 5 個不符與第一次相同，產品行為都沒變。

### 9.3 全部案例

「首次」為第 3 節的結果（第一次執行），「本次」為 `run/full-1201` 的結果；判定欄以「（變）」標出與第一次結果不同的案例。

| ID | 預測 | 首次 | 本次 | 判定 |
|---|---|---|---|---|
| FU-01 | claudex 0.1.0、exit 0；--help 列 43 個動作；search/approve --help 只印相同的全域說明 | 符合（兩個子命令 --help 都印相同全域 usage） | exit 0；--help 列 43 個動作；`search --help`、`approve --help` 各印自己的 usage、用途與 JSON 欄位，approve 說明 base 必須等於 HEAD | **不符**（變） |
| FU-02 | changed:true、檔案齊全、1 commit、main、inbox_scopes [global]；重跑 changed:false | 符合 | 相同；重跑 changed:false、1 commit | 符合 |
| FU-03 | 三種不安全位置都非零拒絕、不留半安裝目錄 | 符合（非空目錄訊息未直接說非空） | 三次 exit 1，目錄未建立；非空目錄訊息改為「the target folder is not empty …」 | 符合（變） |
| FU-04 | health/status exit 0；HEAD、main、無遠端 | 符合 | healthy；clean、remote null、main | 符合 |
| FU-05 | hosts exit 0，含 OS、架構、宿主、待驗證能力 | 符合（偵測到 4 個宿主） | Windows／AMD64；4 個宿主 detected、能力 unverified | 符合 |
| FU-06 | 兩次同狀態；pending 1；preview 含 digest；仍 1 commit | 符合 | 相同 | 符合 |
| FU-07 | 同事件不同內容非零、preview 不變 | 符合 | exit 1「event already exists with different contents …」 | 符合 |
| FU-08 | 核准前 search 空、get 找不到；錯誤 digest 非零、不建 commit | 符合 | 相同 | 符合 |
| FU-09 | 正確 digest 核准 +1 commit；search/get 命中；重送不增 | 符合 | 相同；作者 ClaudeX local | 符合 |
| FU-10 | 中文條目落在 experiences/engineering/windows-paths.md；四個查詢都命中 | 符合 | 相同 | 符合 |
| FU-11 | 59 KB 正文 exit 0；search 回精簡摘要 | 符合（1314 bytes） | 相同（1314 bytes） | 符合 |
| FU-12 | 含 U+2028 非零拒絕、不建候選 | 不符（exit 0、pending） | exit 0、pending（行為不變，文件已說明會接受） | **不符** |
| FU-13 | 一般 emoji 接受；ZWJ emoji 被拒 | 符合 | 相同 | 符合 |
| FU-14 | Windows 保留名作 topic/domain 三者非零 | 符合 | 相同 | 符合 |
| FU-15 | 壞 ID、缺 entry 非零，pending 不增 | 符合 | 相同 | 符合 |
| FU-16 | 多餘欄位、cc- 前綴非零 | 符合 | 相同 | 符合 |
| FU-17 | 壞 JSON、不存在檔案非零無 traceback；並用 exit 2 | 符合（原始 Python 訊息與 [Errno 2]） | 結束碼相同；訊息改為說明原因、位置與下一步，不回顯路徑 | 符合（變） |
| FU-18 | 密鑰樣式非零、不回顯 | 符合 | 相同 | 符合 |
| FU-19 | unclassified propose 0、approve 非零、不建 commit | 符合 | 相同；propose 另回不阻擋的 warnings | 符合（變） |
| FU-20 | 預設拒絕 project:demo；明列後可用；只有 project:demo 查得到 | 符合 | 相同 | 符合 |
| FU-21 | review-plan ok；review ok:true，cat-1 核准 +1 commit | 不符（exit 1、ok:false，「method requires handoff details」） | propose 先回 warnings；review exit 1、ok:false，cat-1 錯誤改為指出缺 `method` 物件；0 commit | **不符**（變） |
| FU-22 | 無效批次整批拒絕；return 後 returned；缺 why 非零 | 符合 | 相同 | 符合 |
| FU-23 | 有效收件、壞檔留原處、密鑰隔離、重放不增 | 符合 | 相同 | 符合 |
| FU-24 | 落在 experiences/operations/inbox-topic.md；備份查詢命中 | 符合 | 相同 | 符合 |
| FU-25 | imp-1、imp-3 待審，imp-2 失敗 | 符合（exit 1、ok:false） | 相同 | 符合 |
| FU-26 | index/export 只含 global；domains 過濾正確；get 帶 domains 被拒 | 符合 | 相同 | 符合 |
| FU-27 | 查詢參數邊界非零或空結果，無 traceback | 符合 | 相同 | 符合 |
| FU-28 | 完整 SHA 取回；短 SHA 非零 | 符合 | 相同 | 符合 |
| FU-29 | feedback +1 commit、重送不增、email 被拒、revert 新 commit、顯示已撤銷 | 符合（revert 後 feedback-list 變空） | 相同；feedback-list 另有 `revoked` 陣列列出 fb-1 | 符合（變） |
| FU-30 | 停用後 search 0、get 找不到、MEMORY.md 不列 | 符合 | 相同 | 符合 |
| FU-31 | revert +1 commit、再度命中、第二次被拒 | 符合 | 相同 | 符合 |
| FU-32 | --read-only：讀取 0；propose 拒絕；layout-migrate 只預覽 | 符合（propose exit 2） | 相同 | 符合 |
| FU-33 | CLAUDECODE：讀取 0；寫入類 exit 2，propose 提示 MCP 或 inbox/ | 符合 | 相同；propose 訊息多提 MCP `propose` 與 `inbox/` | 符合（變） |
| FU-34 | 髒工作樹 health 非零列檔名；commit 後 0；列 unlisted_commits | 符合 | 相同 | 符合 |
| FU-35 | 無遠端 sync 只報本機；push 非零；health remote 非零 | 符合 | 相同 | 符合 |
| FU-36 | remote-preview 四欄；push 後兩邊 SHA 相同 | 符合 | 相同 | 符合 |
| FU-37 | connect 第二副本；自動合併兩父；最終 HEAD 相同 | 符合 | 相同 | 符合 |
| FU-38 | 同 topic 衝突非零、報 base/local/remote；HEAD 與遠端不變 | 符合 | 相同 | 符合 |
| FU-39 | MCP 5 行回應；3 個工具；schema_version 1 | 符合 | 相同 | 符合 |
| FU-40 | MCP propose 成功；cc- 被拒；approve 不是工具 | 符合 | 相同 | 符合 |
| FU-41 | MCP 唯讀只有 search/get | 符合 | 相同 | 符合 |
| FU-42 | 壞輸入回 -32700／-32601，不中止 | 符合 | 相同 | 符合 |
| FU-43 | 缺 hooks.json 時其他部分照常列出；手寫設定後各欄正確 | 不符（只印 [Errno 2]、exit 1） | 仍只印錯誤、exit 1，訊息改為「capture is not installed」並指出下一步；後半相符 | **不符**（變） |
| FU-44 | 允許清單內 distill-next/submit 拒絕；壞輸入非零；外部空佇列 | 符合 | 相同 | 符合 |
| FU-45 | restore-plan 2 項不建 env；套用兩次冪等 | 符合 | 相同 | 符合 |
| FU-46 | runtime-plan 預覽不建目錄；短 SHA、Packages、記憶庫內都拒絕 | 符合 | 相同 | 符合 |
| FU-47 | 一次回兩個來源、next 空；相對路徑以需絕對路徑拒絕 | 不符（只回第 1 個來源；訊息未提絕對路徑） | 仍每頁一個來源；相對路徑訊息改為提到以目前資料夾解析、請給絕對路徑 | **不符**（變） |
| FU-48 | 錯誤記憶庫路徑非零、訊息清楚、不建目錄 | 符合 | 相同 | 符合 |
| FU-49 | 無 Git 身分時 init 成功或明確錯誤 | 符合（ClaudeX 自有身分） | 相同 | 符合 |
| FU-50 | health 0；inbox 不進 Git；只列手動 commit；無密鑰 | 符合 | 相同 | 符合 |
| FU-51 | python3 不可用（可用則記不重現）；claudex 未安裝 127 | 符合（python3 可用） | 相同 | 符合 |
| FU-52 | 打錯字 exit 2；--rep 被當 --repo；scope 打錯非零；0 commit | 符合 | 相同 | 符合 |
| FU-53 | 選項放在動作之後四種順序都 exit 0 | 符合 | 相同 | 符合 |
| FU-54 | 步驟順序顛倒各步非零、不留狀態；缺 digest 明確要求 preview | 符合（訊息為 preview changed） | 相同；缺 digest 改說「digest missing; run preview …」 | 符合（變） |
| FU-55 | 路徑含空白全部 exit 0、不截斷 | 符合 | 相同 | 符合 |
| FU-56 | 反斜線、結尾分隔、小寫磁碟指向同一庫 | 符合（改 d: 後） | 相同（同樣改 d:） | 符合 |
| FU-57 | 非 ASCII 路徑全部 exit 0、中文正確 | 符合（主控台亂碼來自 tool.py） | 相同，輸出無亂碼 | 符合 |
| FU-58 | PowerShell 引號被吃非零；跳脫與 --file 為 0；UTF-16 非零 | 符合（訊息未建議 UTF-8/--file） | 相同；訊息建議改用 UTF-8 檔與 `--file` | 符合（變） |
| FU-59 | CRLF/BOM 接受；UTF-16/Big5 非零；收件匣 CRLF/BOM 收件 | 符合 | 相同；編碼錯誤改為「not UTF-8 …」 | 符合（變） |
| FU-60 | import/review/connect/layout-migrate 重跑不增 commit | 符合（iconv 補救後） | 相同，不需要 iconv 補救 | 符合（變） |
| FU-61 | 8 筆並行提案全成功；同內容只 1 筆；競爭一成一敗 | 符合 | 相同；writer.lock 仍在（第 8 節判定不是問題） | 符合 |
| FU-62 | 重新 preview 後 4 筆全進、+4 commit；conc-5、conc-9 都成功 | 不符（只 +1；base changed；conc-9 duplicate） | 相同 | **不符** |
| FU-63 | 收 20 個；.tmp 不動；第二次暫停、總數 20 | 符合 | 相同 | 符合 |
| FU-64 | 四種路徑變體拒絕；相似前綴空佇列 | 符合 | 相同 | 符合 |
| FU-65 | root 在 %LOCALAPPDATA%/Temp 時 exit 0 有 warnings；checkout 內拒絕 | 符合（修正 root 後） | 照原步驟：root 在 D:，exit 0 但沒有 warnings；checkout 內拒絕 | **不符** |

證據檔：`run/full-1201/out/FU-xx.txt`；獨立檢查在 `run/full-1201/verify-FU-xx/`。

### 9.4 不符與變化案例的獨立檢查

以下 16 個案例（7 個不符、加上結果有變化的 9 個符合案例）都由獨立檢查重現，runner 的判定全部正確。真正的產品缺陷為 0；FU-29 有一個小的易用性問題。

- **FU-01（不符，改進）**：`<動作> --help` 現在印各自的 usage、用途、JSON 欄位與文件連結（1fe4667、e6a49ee），所以鎖定的預測（只印全域說明）不再成立。這是第 7 節建議的處理結果。另外確認：不存在的動作加 `--help` 仍是 argparse exit 2；`mcp --help` 說明輸入是 stdin 的 JSON-RPC；設了 CLAUDECODE 時 `--help` 照常 exit 0；文件錨點都能對上。**不是真正的問題。**
- **FU-03（符合，改進）**：非空目錄訊息已直接說明非空。範圍外發現：`--repo` 指向既有的一般檔案時，回「destination changed during setup」，訊息會誤導（exit 1、無殘留）。**不是真正的問題**，列為低優先改善。
- **FU-12（不符，設計如此）**：行為不變。接受 U+2028 是刻意的規則（寫入時跳脫，修正了 CORE-1）。鎖定當時的 pool.md 只寫「拒絕不可見字元」，預測在當時合理；文件缺口已由 8c992d0、c01361b 補上。核准後條目正常、get 原樣取回。小細節：front matter 會跳脫，但條目 markdown 正文存的是原始字元，pool.md 的「寫入時跳脫」只對 front matter 成立。**不是真正的問題。**
- **FU-17（符合，改進）**：四步結果逐字相同，訊息都說明原因與下一步。範圍外發現：`--file` 指向資料夾時仍印原始的 `[Errno 13] Permission denied` 並回顯路徑（exit 1、無 traceback）。**不是真正的問題。**
- **FU-19（符合，改進）**：propose 的 warnings 指向 rebase，照做後核准成功、+1 commit。核准失敗的訊息總是列出全部三個條件，即使只缺分類。**不是真正的問題。**
- **FU-21（不符，設計如此）**：結果與第一次相同，原因是測試資料 `p04-category.json` 是 method 卻沒有 `method` 物件，而 pool.md 已寫明需要。獨立檢查用 rebase 補上 `method` 物件後，review 核准 exit 0、+1 commit，產品的核准路徑正常。第 7 節對 FU-21 的兩項建議（訊息指出 `method` 物件、propose 時提早警告）都已生效。剩下的小缺口：review-plan 沒有顯示「尚不可核准」，替別人審查候選的擁有者要到 review 才知道。**不是真正的問題（預測錯誤、測試資料不完整）。**
- **FU-29（符合，改進；子項為易用性問題）**：`revoked` 陣列已依第 7 節建議加入，與 pool.md 相符。但鎖定的預測說 email 被拒時應「指出含電子郵件字串」，實際是長度超限與敏感內容共用的通用訊息「feedback exceeds limits or contains sensitive content」，看不出是哪個欄位、哪條規則。拒絕本身正確、沒有寫入，所以整體判定維持符合。範圍外：撤銷後重送 fb-1 回 status `approved`，容易誤會；核准、回饋、撤銷三種 commit 的主旨都是「Review memory check-output」，在 git log 難以分辨。**易用性問題（小）。**
- **FU-33（符合，改進）**：propose 的拒絕訊息多了 MCP 與 `inbox/` 的提示，照提示寫入 inbox 後確實能收件；被拒的指令沒有改動任何狀態。範圍外：防護以 `os.environ.get("CLAUDECODE")` 判斷，`CLAUDECODE=""` 會略過防護（文件寫的是「環境有 CLAUDECODE」）；拒絕時先印整段 argparse usage，把有用的那一行蓋掉。**不是真正的問題。**
- **FU-43（不符，設計如此）**：hook-status 的每一欄都來自 hooks.json，缺檔時本來就沒有其他部分可報；restore.md 現在已寫明不做部分報告（7e40aee，晚於鎖定）。訊息已改為「尚未安裝」並指出下一步。小缺口：明確給了 `--config` 卻指到不存在的路徑時，仍說「capture is not installed … or pass --config」；訊息也不顯示查找的位置。**不是真正的問題（預測錯誤）。**
- **FU-47（不符，設計如此）**：每頁一個來源是為了讓 source_ref 對應單一檔案，帶 `source_index: 1` 續頁正常、next 變 null。更正 runner 的說法：產品**並不拒絕**相對路徑，而是以目前資料夾解析；本案失敗只是因為 `relative.json` 不存在，而且 harness 的 `cx()` 會先 cd 到 checkout。小缺口：來源是逐頁才驗證，第二個來源不存在時要到第二頁才報錯。**不是真正的問題。**
- **FU-54（符合，改進）**：缺 digest 改說「digest missing」，可與 digest 過期區分。小措辭：init 前的訊息沒建議執行 init；對沒有遠端的記憶庫 connect 時說「has a different remote」。**不是真正的問題。**
- **FU-58（符合，改進）**：兩個錯誤訊息都說明怎麼做，照訊息用 `Out-File -Encoding utf8` 寫檔可通過。PowerShell 提示對所有壞 JSON 都會出現，略為籠統。**不是真正的問題。**
- **FU-59（符合，改進）**：編碼錯誤從原始 decoder 訊息改為「not UTF-8 …」，結束碼與狀態不變。範圍外：沒有 BOM 的 UTF-16LE 檔回的是 JSON 行列錯誤，不是編碼提示；收件匣的 Big5 錯誤只寫「invalid UTF-8」。**不是真正的問題。**
- **FU-60（符合，測試輔助變化）**：產品行為與第一次相同，這次因 `t()` 從頭就是 UTF-8，不需要 iconv 補救。需要註明：cat-1 其實沒有經過冪等重跑。它在 FU-21 因缺 `method` 物件仍是 pending，而 FU-60 的步驟沒帶 `--scope global --scope category:work`，重跑時先被 scope 檢查擋下。這是測試設計問題，不是產品缺陷。另外，正常的重試 exit 1、ok:false，rej-1 只回籠統的「candidate is not pending」，可能被誤認為失敗。**不是真正的問題。**
- **FU-62（不符，設計如此）**：行為不變。單筆 approve 要求 base 等於 HEAD，重新 preview 只更新 digest；文件建議的做法都有效（rebase 後 approve +1 commit；review 批次 3 筆都 rebased:true、各 1 commit），所有條目都能進入、沒有遺失。conc-9 為 duplicate 是因為測試資料 conc-1～9 內容相同；不同正文的對照組正常進入 pending。文件缺口：pool.md 沒說相同內容換 ID 會回 duplicate。**不是真正的問題（設計如此，含測試資料成分）。**
- **FU-65（不符，測試環境）**：plan.md 以 `mktemp -d` 建沙箱，在 Git Bash 下會落在真實 %LOCALAPPDATA%/Temp；本輪規定沙箱在 D:，root 因此不在 %LOCALAPPDATA% 底下，沒有 warnings 是正確行為。補跑把 root 放到真實 Temp 時有 MSIX 警告、不建目錄；Packages 底下被拒；checkout 內被拒。**不是真正的問題（沙箱位置造成）。**

### 9.5 剩下的建議

本輪沒有產品缺陷。以下是獨立檢查提出、尚未處理的建議：

| 優先 | 建議 | 來源 |
|---|---|---|
| 低 | feedback 被拒時，在不回顯原文的前提下指出類別與欄位（例如 email、長度分開），並在 pool.md 列出可能的錯誤；撤銷後重送同一 event_id 不要回 `approved`；feedback、feedback-revert 的 commit 主旨與核准區分 | FU-29 |
| 低 | review-plan 對每個候選顯示與 propose 相同的「尚不可核准」warnings | FU-21 |
| 低 | 單筆 approve 在只是 HEAD 移動時，訊息直接說「base changed (HEAD moved); rebase or use review」，或比照 review 在條目未變時自動 rebase；pool.md 說明相同內容換 ID 會回 `duplicate` | FU-62 |
| 低 | CLAUDECODE 防護改用「變數存在」判斷（與 hook.py、文件一致），拒絕時只印一行錯誤 | FU-33 |
| 低 | 錯誤訊息補強：`--repo` 指向檔案、`--file` 指向資料夾、`--config` 指到不存在路徑、init 前提示執行 init、無遠端時 connect 的措辭、沒有 BOM 的 UTF-16、收件匣 Big5 | FU-03、FU-17、FU-43、FU-54、FU-59 |
| 低 | distill 第一頁就檢查全部 sources 是否存在 | FU-47 |
| 低 | promotable() 的訊息只列出實際缺少的條件 | FU-19 |
| 低 | pool.md 說明 U+2028/2029 只在 front matter 與 review-plan 跳脫，正文保留原字元；usage.md 補一句 PowerShell 5.1 的 `Out-File` 預設 UTF-16，應加 `-Encoding utf8` | FU-12、FU-58 |
| 測試 | 下一版計畫：FU-65 的 root 明確建在真實 %LOCALAPPDATA%/Temp；FU-60 重跑 review 時帶原本的 scope，並使用可核准的 cat-1；FU-62 的 conc-N 用不同正文；FU-01 的預測改為描述新的 `<動作> --help` | FU-01、FU-60、FU-62、FU-65 |

## 10. 第二輪改善後重測（2026-12-01，b6aaf76）

### 10.1 方法

- **受測版本**：`m1a-storage-foundation` 分支 HEAD `b6aaf76`。與第 9 節（`c359a4f`）相比，產品端多了第二輪的 10 個 commit（`git log 4f54d95..b6aaf76`）。claudex 直接從 `D:/git/claudex` checkout 執行，執行前後 checkout 都沒有改動（`git status` 只有原本就有的 `?? .claude/`），`D:/git/claudex/.firstuse-rt` 沒有被建立。本輪沒有執行 unittest。
- **新沙箱**：`D:/claudex-m1/firstuse/run/full-r2`。透過 `v2/data/env.sh` 把 CLAUDEX_HOME、LOCALAPPDATA、HOME、USERPROFILE、GIT_CONFIG_GLOBAL 都指到沙箱內。驅動腳本以 unset 的 CLAUDECODE、CLAUDE_PROJECT_DIR 執行；只有 FU-33、FU-44 的 `cxcc` 依案例設計使用 `CLAUDECODE=1`；FU-65 第 3 步依案例只對 runtime-plan 使用真實 LOCALAPPDATA（只產生計畫，不建目錄）。沒有碰 `C:/Users/User/.claudex`（mtime 仍停在 2026-11-30 19:43）、`~/.claude`、`~/.claude.json`、`D:/claudex-m1/pool`、`D:/claudex-m1/demo`。
- **測試計畫**：以 v2 執行（`v2/plan-v2.md`、`v2/cases-v2.json`、`v2/data/`）。驅動腳本 `run/full-r2/driver.sh` 由 `run/full-r2/gen_driver.py` 產生，**沒有**任何 `CORRECTION` 覆寫；與 `run/full-1201/driver.sh` 的差異正好是 v2 的步驟變更。65 案在同一個沙箱依序執行，約 4 分鐘，輸出在 `run/full-r2/out/FU-01.txt`～`FU-65.txt`，所有輸出都沒有 Python traceback。
- **v2 已內建的測試輔助修正**：第 9 節靠 driver 另外套用、或 9.5「測試」列要求的修正，現在都寫在 v2 的步驟與資料裡：`t()` 的 `PYTHONIOENCODING=utf-8`（env.sh）；FU-56 的小寫磁碟代號由沙箱路徑推導（`${POOL,}`）；FU-21 使用含 `method` 物件、可核准的 `p04-category.json`；FU-60 重跑 review 時帶 `--scope global --scope category:work`；FU-61 產生正文各不相同的 conc-N；FU-65 的 root 明確建在真實 `%LOCALAPPDATA%/Temp`。v2 另外依 9.5 改寫了 FU-01、FU-29、FU-33 的預測（見 `v2/CHANGES.md`）。
- **FU-01 不是盲測**：v2 鎖定後的修訂 1 為了確認行數執行過一次 `claudex --help`，FU-01 新增的 `tail -3`（說明結尾指向 `claudex <動作> --help` 與 docs/usage.md）這個子項是看過輸出後寫的，不是盲測預測（`v2/CHANGES.md`「修訂 1」）。
- **雜湊檢查**：執行前後都驗證兩份鎖定檔。v1：`plan.md` 為 `381ea4e4…`、`cases.json` 為 `c3de4a38…`；資料清單以 `find data -type f | LC_ALL=C sort | xargs sha256sum`（`雜湊  data/<路徑>` 格式）重算為 `29e1d8eb…`，與 `data_manifest_sha256` 相同（第 9 節沒有重算這一項，這次補上）。v2：`plan-v2.md` 為 `ad57225a…`、`cases-v2.json` 為 `e5380e9a…`、`data.sha256` 為 `5e4765ff…`，`v2/data` 以 `sha256sum -c` 檢查全部通過。v1、v2 的計畫、案例與資料檔都沒有修改。
- **兩種判定**：「v1 判定」拿 v1 的預測文字比對本次（以 v2 步驟執行）的結果；「v2 判定」拿 v2 的預測比對。v1 與 v2 的信心分布相同（high 16、medium 38、low 11），只有 FU-01、FU-29、FU-33、FU-56、FU-60、FU-61、FU-65 的步驟或預測文字不同（FU-21、FU-62 只換了資料）。
- **注意**：步驟或資料在 v2 改過的案例（FU-01 的 tail、FU-21 的資料、FU-56、FU-60、FU-61、FU-65），v1 判定比對的是 v1 預測與 v2 步驟的結果，**v1 原本的字面步驟與資料沒有執行**。獨立檢查另外補跑了其中兩個：FU-21 用 v1 的 p04 仍是 exit 1、ok:false（與第 9 節相同）；FU-65 照 v1 字面把 root 放在 D: 的沙箱，exit 0 但沒有 warnings（與第 9 節相同）。
- **獨立檢查**：所有不符、或與第 9 節結果不同的 13 個案例（FU-01、FU-12、FU-19、FU-21、FU-29、FU-33、FU-43、FU-47、FU-48、FU-54、FU-60、FU-62、FU-65），都由另一個 Agent 在各自的新沙箱（`run/full-r2/verify-FU-xx`）從頭重建前置狀態並重跑。13 個案例全部重現，runner 的判定都正確。

### 10.2 總覽

以下數字都從 `cases.json` 的信心欄位與本次判定重新計算。

| 項目 | 第一次（943a837，v1） | 第 9 節（c359a4f，v1） | 本次對 v1 預測 | 本次對 v2 預測 |
|---|---|---|---|---|
| 案例總數 | 65 | 65 | 65 | 65 |
| 符合預測（match） | 60 | 58 | 60 | 61 |
| 不符預測（mismatch） | 5（FU-12、FU-21、FU-43、FU-47、FU-62） | 7（FU-01、FU-12、FU-21、FU-43、FU-47、FU-62、FU-65） | 5（FU-01、FU-12、FU-43、FU-47、FU-62） | 4（FU-12、FU-43、FU-47、FU-62） |
| 無法執行（blocked） | 0 | 0 | 0 | 0 |
| 與第 9 節產品輸出不同 | — | — | 10 | 10 |
| 判定為真正的產品缺陷 | 0 | 0 | 0 | 0 |

依預測信心分類（符合數／案例數）：

| 信心 | 案例數 | 第一次 | 第 9 節 | 本次對 v1 | 本次對 v2 | 本次 v2 不符 |
|---|---|---|---|---|---|---|
| high | 16 | 16（100%） | 15（93.8%） | 15（93.8%） | 16（100%） | 0 |
| medium | 38 | 34（89.5%） | 33（86.8%） | 35（92.1%） | 35（92.1%） | 3（FU-12、FU-47、FU-62） |
| low | 11 | 10（90.9%） | 10（90.9%） | 10（90.9%） | 10（90.9%） | 1（FU-43） |
| 合計 | 65 | 60（92.3%） | 58（89.2%） | 60（92.3%） | 61（93.8%） | 4 |

對 v1 預測從 58 回到 60：FU-21、FU-65 由不符變符合，兩者都是 v2 修正測試資料或步驟的結果，不是產品改變（見 10.4）。FU-01 對 v1 仍不符（v1 預測描述的是舊的全域說明），對 v2 符合，但其中 `tail -3` 子項不是盲測。對 v2 剩下的 4 個不符，第 9 節都已判定為設計如此，v2 刻意沒有改這幾案的預測。

若只計算本次真正照 v1 字面步驟與資料執行的結果，FU-21、FU-65 仍會是不符（見 10.1 注意），對 v1 為 58/65，與第 9 節相同；FU-56、FU-60、FU-61 的 v2 步驟只修正測試輔助，產品結果不受影響。

與第 9 節產品輸出不同的 10 案：FU-19、FU-21、FU-29、FU-33、FU-43、FU-48、FU-54、FU-60、FU-62、FU-65。其中 FU-19、FU-29、FU-33、FU-43、FU-48、FU-54、FU-62 的變化來自第二輪產品修改，FU-21、FU-60、FU-65 的變化來自 v2 的測試修正（FU-62 兩者都有）。另有幾案只因前面案例的狀態不同而有差異，不算產品變化：FU-32 的 layout-migrate 預覽多列出 work-standup、FU-50 與 FU-60 的 commit 數多 1（都因 cat-1 在 FU-21 已核准）、FU-45 的隨機記憶 ID、FU-61／FU-62 的並行完成順序。

### 10.3 全部案例

「第 9 節」為 `run/full-1201` 對 v1 的判定，「本次」為 `run/full-r2` 的結果；「（變）」標出產品輸出與第 9 節不同的案例。

| ID | v2 預測摘要 | 第 9 節 | 本次 | v1 判定 | v2 判定 |
|---|---|---|---|---|---|
| FU-01 | claudex 0.1.0、exit 0；--help 前 20 行列 43 個動作；`tail -3` 指向 `claudex <動作> --help` 與 docs/usage.md；search/approve --help 各印自己的 usage 與用途，approve 說 base 必須等於 HEAD | 不符（各印自己的說明） | exit 0 兩次；43 個動作；結尾 3 行指向 `<動作> --help` 與 docs/usage.md；search 印「Find entries for a task.」；approve 印「Its base must equal HEAD: after a newer commit, rebase or use review.」 | **不符** | 符合（tail 子項非盲測） |
| FU-02 | changed:true、檔案齊全、1 commit、main、inbox_scopes [global]；重跑 changed:false | 符合 | 相同；重跑 changed:false、仍 1 commit | 符合 | 符合 |
| FU-03 | 三種不安全位置都非零拒絕、不留半安裝目錄 | 符合 | 三次 exit 1（非空、巢狀於 Git checkout、父目錄不存在），未建立任何目錄 | 符合 | 符合 |
| FU-04 | health/status exit 0；HEAD、main、無遠端 | 符合 | healthy、clean、remote null、main | 符合 | 符合 |
| FU-05 | hosts exit 0，含 OS、架構、宿主、待驗證能力 | 符合 | Windows／AMD64；4 個宿主 detected、能力 unverified | 符合 | 符合 |
| FU-06 | 兩次同狀態；pending 1；preview 含 digest；仍 1 commit | 符合 | 相同 | 符合 | 符合 |
| FU-07 | 同事件不同內容非零、preview 不變 | 符合 | exit 1「event already exists with different contents」 | 符合 | 符合 |
| FU-08 | 核准前 search 空、get 找不到；錯誤 digest 非零、不建 commit | 符合 | 相同 | 符合 | 符合 |
| FU-09 | 正確 digest 核准 +1 commit；search/get 命中；重送不增 | 符合 | 相同 | 符合 | 符合 |
| FU-10 | 中文條目落在 experiences/engineering/windows-paths.md；四個查詢都命中 | 符合 | 相同 | 符合 | 符合 |
| FU-11 | 59 KB 正文 exit 0；search 回精簡摘要 | 符合（1314 bytes） | 相同（1314 bytes） | 符合 | 符合 |
| FU-12 | 含 U+2028 非零拒絕、不建候選 | 不符 | propose exit 0，u2028-1 進入 pending（計數 1） | **不符** | **不符** |
| FU-13 | 一般 emoji 接受；ZWJ emoji 被拒 | 符合 | exit 0、0、0，ZWJ exit 1 | 符合 | 符合 |
| FU-14 | Windows 保留名作 topic/domain 三者非零 | 符合 | 三次 exit 1 | 符合 | 符合 |
| FU-15 | 壞 ID、缺 entry 非零，pending 不增 | 符合 | 相同 | 符合 | 符合 |
| FU-16 | 多餘欄位、cc- 前綴非零 | 符合 | 相同 | 符合 | 符合 |
| FU-17 | 壞 JSON、不存在檔案非零無 traceback；並用 exit 2 | 符合 | 相同；訊息說明原因與下一步、不回顯路徑 | 符合 | 符合 |
| FU-18 | 密鑰樣式非零、不回顯 | 符合 | exit 1「remove contact details or credential-like content」 | 符合 | 符合 |
| FU-19 | unclassified propose 0、approve 非零、不建 commit | 符合（訊息列出全部三個條件） | propose exit 0，warning 只說「classification required (set type to one of the twelve types …)」；approve exit 1 同一原因；無 commit | 符合（變） | 符合（變） |
| FU-20 | 預設拒絕 project:demo；明列後可用；只有 project:demo 查得到 | 符合 | 相同 | 符合 | 符合 |
| FU-21 | review-plan ok；review ok:true，cat-1 核准 +1 commit、rej-1 拒絕、uncl-1 略過；standup 命中（v2 的 p04 含 `method` 物件） | 不符（cat-1 缺 `method` 物件、0 commit） | propose cat-1 exit 0、無 warnings；review exit 0、ok:true，cat-1 approved、rej-1 rejected、uncl-1 skipped；+1 commit；category:work 的 standup 命中 work-standup | 符合（變，v2 資料） | 符合（變） |
| FU-22 | 無效批次整批拒絕；return 後 returned；缺 why 非零 | 符合 | exit 0、1、1、1、0、1，與第 9 節相同 | 符合 | 符合 |
| FU-23 | 有效收件、壞檔留原處、密鑰隔離、重放不增 | 符合 | 相同 | 符合 | 符合 |
| FU-24 | 落在 experiences/operations/inbox-topic.md；備份查詢命中 | 符合 | 相同 | 符合 | 符合 |
| FU-25 | imp-1、imp-3 待審，imp-2 失敗 | 符合（exit 1、ok:false） | 相同 | 符合 | 符合 |
| FU-26 | index/export 只含 global；domains 過濾正確；get 帶 domains 被拒 | 符合 | exit 0 四次，get 帶 domains exit 1 | 符合 | 符合 |
| FU-27 | 查詢參數邊界非零或空結果，無 traceback | 符合 | exit 1、0、1、1、1、1，無 traceback | 符合 | 符合 |
| FU-28 | 完整 SHA 取回；短 SHA 非零 | 符合 | 相同 | 符合 | 符合 |
| FU-29 | feedback +1 commit、重送不增；email 被拒時指出類別與欄位、與長度超限分開、不回顯、不建 commit；revert 新 commit、顯示已撤銷 | 符合（email 為通用訊息） | email exit 1「feedback field context contains an email address; remove it」，不回顯；revert 新 commit；feedback-list 的 revoked 列出 fb-1；commit 主旨分為 Feedback／Revert feedback | 符合（變） | 符合（變） |
| FU-30 | 停用後 search 0、get 找不到、MEMORY.md 不列 | 符合 | 相同 | 符合 | 符合 |
| FU-31 | revert +1 commit、再度命中、第二次被拒 | 符合 | 相同 | 符合 | 符合 |
| FU-32 | --read-only：讀取 0；propose 拒絕；layout-migrate 只預覽 | 符合 | exit 0、0、2、0；預覽多列 work-standup（cat-1 已核准） | 符合 | 符合 |
| FU-33 | CLAUDECODE：讀取 0；寫入類 exit 2，propose 提示 MCP 或 inbox/；每個拒絕只印一行，不先印 usage | 符合（先印整段 usage） | 讀取 4 個 exit 0；寫入類 6 個 exit 2，各只印一行「claudex: error: <動作> is refused inside Claude Code (CLAUDECODE is set) …」；propose 另提 MCP 與 inbox/ | 符合（變） | 符合（變） |
| FU-34 | 髒工作樹 health 非零列檔名；commit 後 0；列 unlisted_commits | 符合 | exit 1 後 0，相同 | 符合 | 符合 |
| FU-35 | 無遠端 sync 只報本機；push 非零；health remote 非零 | 符合 | exit 0、1、1 | 符合 | 符合 |
| FU-36 | remote-preview 四欄；push 後兩邊 SHA 相同 | 符合 | 相同 | 符合 | 符合 |
| FU-37 | connect 第二副本；自動合併兩父；最終 HEAD 相同 | 符合 | 相同 | 符合 | 符合 |
| FU-38 | 同 topic 衝突非零、報 base/local/remote；HEAD 與遠端不變 | 符合 | exit 0、0、0、1、1，相同 | 符合 | 符合 |
| FU-39 | MCP 5 行回應；3 個工具；schema_version 1 | 符合 | 相同 | 符合 | 符合 |
| FU-40 | MCP propose 成功；cc- 被拒；approve 不是工具 | 符合 | 相同 | 符合 | 符合 |
| FU-41 | MCP 唯讀只有 search/get | 符合 | 相同 | 符合 | 符合 |
| FU-42 | 壞輸入回 -32700／-32601，不中止 | 符合 | 相同 | 符合 | 符合 |
| FU-43 | 缺 hooks.json 時其他部分照常列出；手寫設定後各欄正確 | 不符 | 仍只印「hooks.json not found: … capture is not installed …」、exit 1；明確的 `--config` 指到不存在路徑改為專屬訊息；後半相符 | **不符**（變） | **不符**（變） |
| FU-44 | 允許清單內 distill-next/submit 拒絕；壞輸入非零；外部空佇列 | 符合 | exit 1、1、1、1、0，相同 | 符合 | 符合 |
| FU-45 | restore-plan 2 項不建 env；套用兩次冪等 | 符合 | 相同（只有隨機記憶 ID 不同） | 符合 | 符合 |
| FU-46 | runtime-plan 預覽不建目錄；短 SHA、Packages、記憶庫內都拒絕 | 符合 | exit 0、1、1、1 | 符合 | 符合 |
| FU-47 | 一次回兩個來源、next 空；相對路徑以需絕對路徑拒絕 | 不符 | 仍每頁一個來源（next 為 source_index 1）；relative.json exit 1，提示相對路徑以目前資料夾解析 | **不符** | **不符** |
| FU-48 | 錯誤記憶庫路徑非零、訊息清楚、不建目錄 | 符合 | exit 1、1、2；`--repo nope` 的訊息加上「run init to create one, or check --repo」 | 符合（變） | 符合（變） |
| FU-49 | 無 Git 身分時 init 成功或明確錯誤 | 符合 | exit 0，ClaudeX 自有身分 | 符合 | 符合 |
| FU-50 | health 0；inbox 不進 Git；只列手動 commit；無密鑰 | 符合 | 相同（commit 數 17，第 9 節 16，因 cat-1 已核准） | 符合 | 符合 |
| FU-51 | python3 不可用（可用則記不重現）；claudex 未安裝 127 | 符合 | python3 可用；checkout 外 exit 1；claudex 127 | 符合 | 符合 |
| FU-52 | 打錯字 exit 2；--rep 被當 --repo；scope 打錯非零；0 commit | 符合 | exit 2 五次、0、2 三次 | 符合 | 符合 |
| FU-53 | 選項放在動作之後四種順序都 exit 0 | 符合 | 相同 | 符合 | 符合 |
| FU-54 | 步驟順序顛倒各步非零、不留狀態；缺 digest 明確要求 preview | 符合 | exit 1、1、0、1、0、1、1；init 前訊息加上「run init …」；無遠端的記憶庫 connect 改說「has no remote … remote-preview and remote-set」 | 符合（變） | 符合（變） |
| FU-55 | 路徑含空白全部 exit 0、不截斷 | 符合 | exit 0 八次 | 符合 | 符合 |
| FU-56 | 反斜線、結尾分隔、小寫磁碟代號（由沙箱路徑推導）指向同一庫 | 符合（driver 改 d:） | `LP=d:/…/pool`，所有寫法 exit 0、HEAD 相同；單一反斜線 JSON exit 1、可讀的錯誤 | 符合 | 符合 |
| FU-57 | 非 ASCII 路徑全部 exit 0、中文正確 | 符合 | exit 0 九次，無亂碼 | 符合 | 符合 |
| FU-58 | PowerShell 引號被吃非零；跳脫與 --file 為 0；UTF-16 非零 | 符合 | 相同；訊息建議 UTF-8 檔與 `--file` | 符合 | 符合 |
| FU-59 | CRLF/BOM 接受；UTF-16/Big5 非零；收件匣 CRLF/BOM 收件 | 符合 | exit 0、0、0、0、1、0、1、0 | 符合 | 符合 |
| FU-60 | import/review/connect/layout-migrate 重跑不增 commit（review 帶原本的 scope） | 符合（cat-1 被 scope 擋下） | review exit 1、ok:false，cat-1、rej-1 回「candidate is not pending」、uncl-1 略過；pending 6→6、commit 17→17；connect、layout-migrate 第二次 changed:false | 符合（變，v2 步驟） | 符合（變） |
| FU-61 | 8 筆並行提案全成功；同內容只 1 筆；競爭一成一敗（conc-N 正文各不同） | 符合 | 全部 exit 0；pending 8 筆 conc；同內容 1 筆；競爭一個 0 一個 1；health 0 | 符合 | 符合 |
| FU-62 | 重新 preview 後 4 筆全進、+4 commit；conc-5、conc-9 都成功 | 不符 | 並行 conc-1 成功；重試都是「base changed (HEAD moved); rebase or use review …」；總計 +1；conc-5 exit 1；conc-9 propose exit 0、pending | **不符**（變） | **不符**（變） |
| FU-63 | 收 20 個；.tmp 不動；第二次暫停、總數 20 | 符合 | exit 0 三次，相同 | 符合 | 符合 |
| FU-64 | 四種路徑變體拒絕；相似前綴空佇列 | 符合 | exit 1、1、1、0、1 | 符合 | 符合 |
| FU-65 | root 明確建在真實 %LOCALAPPDATA%/Temp：exit 0 有 warnings、不建目錄；checkout 內拒絕 | 不符（root 在 D:、無 warnings） | 印出「root under real LOCALAPPDATA」；runtime-plan exit 0、ok:true，含 MSIX 警告；root 未建立；checkout 內 exit 1，`.firstuse-rt` 不存在 | 符合（變，v2 步驟） | 符合（變） |

證據檔：`run/full-r2/out/FU-xx.txt`；獨立檢查在 `run/full-r2/verify-FU-xx/`。

### 10.4 不符與變化案例的獨立檢查

以下 13 個案例（對 v1 或 v2 不符、或與第 9 節結果不同）都由獨立檢查在新沙箱重現，runner 的判定全部正確。真正的產品缺陷為 0。

- **FU-01（v1 不符、v2 符合，產品輸出不變）**：重跑結果與 `out/FU-01.txt` 逐位元組相同；除了新加的 `tail -3` 步驟，與 `run/full-1201` 的輸出相同（去掉 CR 後）。v1 不符是過時的預測（1fe4667、e6a49ee 刻意改成各自的說明），不是缺陷；v2 符合，但 `tail -3` 子項非盲測。測試小問題：`cx --help | head -20; rc` 的 `rc` 記的是 head 的結束碼，不是 claudex 的（claudex 本身也是 0，結論不變）。外觀小事：全域說明與 `--version` 以 CRLF 結尾，`<動作> --help` 以 LF 結尾；文件錨點用中文標題，部分檢視器可能無法跳轉。**不是真正的問題。**
- **FU-12（不符，設計如此，未變）**：重現為 exit 0、pending 1。`pool.py` 的 INVISIBLE 範圍刻意不含 U+2028；對照組把正文換成 U+200B 會被拒（exit 1、pending 0），檢查本身有效。bc27ed9 只改文件，pool.md 現在寫明 U+2028/2029 會接受、正文保留原字元。依目前文件，新手應預測為接受。**不是真正的問題。**
- **FU-19（符合，改進）**：ec3eb24 讓訊息只列實際不符合的條件，並附上該填的欄位；另加一筆同時缺分類、source_ref、evidence 的候選，訊息正確列出三項。補驗 runner 沒印出的證據：核准失敗後 commit 數維持 1、HEAD 不變、工作樹乾淨、uncl-1 仍在 pending。小點：訊息說「twelve types」但沒列出名稱；approve 的錯誤沒有 propose warning 裡的「revise it with rebase」下一步。**不是真正的問題。**
- **FU-21（符合，測試資料修正）**：用 v2 的 p04 重現，review exit 0、ok:true、+1 commit，review digest 與 runner 相同。另外用 v1 的 p04 補跑：propose 立即警告缺 `method` 物件，review exit 1、ok:false、0 commit，重現第 9 節的不符。由不符變符合來自測試資料修正，不是產品修正；v1 判定的「符合」只在使用修正後的 p04 時成立。4ca73c5 讓 review-plan 卡片也顯示同樣的 warnings（在 uncl-1 卡片上看得到）。**不是真正的問題（測試資料）。**
- **FU-29（符合，改進）**：重現結果與 runner 相同。email 被拒只說欄位與類別、不回顯、不建 commit；email 放在 `why` 或 `evidence` 時也正確指出該欄位；5000 字的 context 回不同的「invalid context」，與 pool.md（上限 200 字）一致；feedback-revert 重送冪等；撤銷後重送 fb-1 回 status `revoked`、不建 commit（199c91b）。小點：長度超限仍是籠統的「invalid context」，沒有直接說超過 200 字。**不是真正的問題。**
- **FU-33（符合，改進）**：重現結果與 runner 逐行相同，被拒的指令後 HEAD 不變、工作樹乾淨。70af736 同時修好第 9 節的兩個附註：拒絕只印一行；`CLAUDECODE=""` 也會被拒（實測 approve exit 2）。範圍外：`propose --bogus` 在 CLAUDECODE 下仍先印 argparse usage，因為參數解析早於防護，屬一般解析錯誤。**不是真正的問題。**
- **FU-43（不符，設計如此）**：hook-status 的每一欄都來自 hooks.json，缺檔時沒有其他部分可報；restore.md、usage.md 都寫明不做部分報告。89db20e 讓明確的 `--config` 指到不存在路徑（或資料夾）時回專屬訊息；distill-next 也相同。小缺口：兩個訊息都沒有顯示實際查找的路徑，預設情況下使用者要自己從文件推出 `<CLAUDEX_HOME>/claude-code/hooks.json`。**不是真正的問題（預測錯誤）。**
- **FU-47（不符，設計如此，未變）**：輸出與第 9 節相同。每頁一個來源是刻意設計（`distill --help` 與 usage.md 都有寫）；產品不拒絕相對路徑，而是以目前資料夾解析，本案失敗只因 `relative.json` 不存在且 `cx()` 會先 cd 到 checkout。runner 說第二輪的 distill 修改沒被本案步驟涵蓋是對的；獨立檢查另外驗證：第二個來源（絕對路徑）不存在時，第一頁就回「sources[1] was not found or is not a file; check the path」（2ec7c0f）；不存在的絕對路徑不再提示改用絕對路徑（63739dc）。**不是真正的問題。**
- **FU-48（符合，改進）**：重現結果相同。`--repo nope` 多了「run init to create one, or check --repo」（89db20e）；`--repo` 指向一般 Git repo 時刻意不加 init 提示（在既有 checkout 內 init 會被拒為巢狀），但訊息也沒說「這是 Git repo 但不是 ClaudeX 記憶庫（缺 .claudex-memory）」。runner 的「本次」欄只引了第 1 步的訊息。**不是真正的問題。**
- **FU-54（符合，改進）**：結束碼序列 1、1、0、1、0、1、1 正確；第 9 節提到的兩個措辭缺口（init 前不提示 init、無遠端時說「different remote」）都由 89db20e 修好。補測：假 digest 的 approve exit 1、commit 數不變；connect 到全新空資料夾成功，拒絕只針對已有記憶庫的位置。小點：對從沒 propose 過的事件 approve，只回簡短的「record not found」。**不是真正的問題。**
- **FU-60（符合，測試涵蓋改善）**：在新沙箱重建前置狀態並以 v2 步驟重跑，增減量都是 0（絕對數與 runner 不同只因沙箱內做過的案例不同）。照 v1 步驟（不帶 scope）補跑，cat-1 仍回「outside configured scope」，證明 v2 的修正讓 cat-1 真正經過了冪等重跑。第二輪沒有改到 review 或 layout-migrate 的路徑。小點：layout-migrate 預覽會把每個條目列成 from 等於 to（files 為 {}、changed:false），預測的「列出 0 筆」應理解為「0 筆需要搬移」；正常的冪等重試仍回 exit 1、ok:false 與籠統的「candidate is not pending」。**不是真正的問題。**
- **FU-62（不符，設計如此）**：重現結果與 runner 完全相同。單筆 approve 要求 base 等於 HEAD，重新 preview 只更新 digest（pool.md、`approve --help` 都有寫）。照文件做法補測：conc-2 以 preview、rebase、preview、approve 成功；conc-3～5 以一次 review 批次全部 rebased:true、各 1 commit；合計 +5 commit、health 0、工作樹乾淨、沒有遺失。4bf4f21 讓訊息直接說 HEAD 移動並指向 rebase 或 review；conc-9 現在進入 pending 是 v2 測試資料（正文不同）的結果。小點：並行的失敗者第一次看到的是「preview changed; review the current diff」，要重新 preview 後才看到 HEAD moved 的建議，多繞一步。**不是真正的問題（預測不符文件）。**
- **FU-65（符合，測試步驟修正）**：重現結果與 runner 相同（只有 PID、plan_id 不同）。補測：照 v1 字面把 root 放在 D:，exit 0、ok:true、沒有 warnings，是正確行為；路徑改小寫仍有警告；`%LOCALAPPDATA%/Packages` 底下被拒且不建目錄；以反斜線寫的 checkout 子目錄也被拒。第二輪沒有改到 runtime-plan，因此由不符變符合只來自 v2 的步驟修正；v1 判定的「符合」對應的是 v1 預測的意圖，v1 字面步驟應記為「環境不適用」。小點：checkout 內被拒的訊息沒說和哪個位置衝突。**不是真正的問題（測試步驟）。**

### 10.5 第 9.5 節建議的處理狀態

| 第 9.5 節建議 | 狀態 | Commit |
|---|---|---|
| feedback 被拒時指出類別與欄位、長度分開，pool.md 列出可能的錯誤；撤銷後重送不回 `approved`；feedback、feedback-revert 的 commit 主旨與核准區分（FU-29） | 已完成。本次 FU-29 與獨立檢查都確認 | 199c91b |
| review-plan 顯示與 propose 相同的「尚不可核准」warnings（FU-21） | 已完成。獨立檢查在 uncl-1 卡片上確認 | 4ca73c5 |
| 單筆 approve 在只是 HEAD 移動時直接說 HEAD moved，或自動 rebase；pool.md 說明相同內容換 ID 會回 `duplicate`（FU-62） | 已完成訊息與文件部分；選擇不自動 rebase（base 仍須等於 HEAD），並回傳 `duplicate_of` | 4bf4f21 |
| CLAUDECODE 防護改用「變數存在」判斷，拒絕時只印一行（FU-33） | 已完成。本次 FU-33 與 `CLAUDECODE=""` 補測確認 | 70af736 |
| 錯誤訊息補強：`--repo` 指向檔案、`--file` 指向資料夾、`--config` 指到不存在路徑、init 前提示 init、無遠端時 connect 的措辭、沒有 BOM 的 UTF-16、收件匣 Big5（FU-03、FU-17、FU-43、FU-54、FU-59） | 已完成。本次步驟實際看到的是 `--config`、init 提示、connect 措辭（FU-43、FU-48、FU-54）；其餘幾項不在案例步驟內，由該 commit 的測試涵蓋 | 89db20e |
| distill 第一頁就檢查全部 sources（FU-47） | 已完成（另外只對相對路徑給相對路徑提示）。FU-47 步驟沒有涵蓋，由獨立檢查補測確認 | 2ec7c0f、63739dc |
| promotable() 只列出實際缺少的條件（FU-19） | 已完成。本次 FU-19 與獨立檢查確認 | ec3eb24 |
| pool.md 說明 U+2028/2029 正文保留原字元；usage.md 補 PowerShell 5.1 `Out-File` 的 UTF-16 與 `-Encoding utf8`（FU-12、FU-58） | 已完成（只改文件），usage.md 也補上 `<動作> --help` 會列 JSON 欄位 | bc27ed9 |
| 測試：FU-65 root 建在真實 %LOCALAPPDATA%/Temp；FU-60 重跑 review 帶 scope、使用可核准的 cat-1；FU-62 的 conc-N 用不同正文；FU-01 預測改寫（FU-01、FU-60、FU-62、FU-65） | 已在 v2 計畫完成（`v2/CHANGES.md`），不是產品 commit | — |

第 9.5 節的 9 列全部處理完畢。b6aaf76 只更新 traceability 文件的完整測試紀錄（362 個測試）。

剩下的建議（都來自本次獨立檢查，沒有產品缺陷）：

| 優先 | 建議 | 來源 |
|---|---|---|
| 低 | 並行核准的失敗者若只是 HEAD 移動、條目未變，第一次就回「base changed (HEAD moved); rebase or use review」，不要先回「preview changed」 | FU-62 |
| 低 | review 冪等重跑時回報候選目前的狀態（already approved／rejected），全部決定都已生效時考慮回 ok:true 或明確的 `already-applied`；layout-migrate 預覽只列需要搬移的條目或加上搬移計數 | FU-60 |
| 低 | hooks.json 找不到時，訊息顯示實際查找的路徑 | FU-43 |
| 低 | `--repo` 指向一般 Git repo 時說明「不是 ClaudeX 記憶庫（缺 .claudex-memory）」 | FU-48 |
| 低 | approve／preview 遇到不存在的 event_id 時，說出 event_id 並建議先 propose 或查 pending，取代簡短的「record not found」 | FU-54 |
| 低 | 分類提示列出十二種類型名稱或指向 docs/pool.md；approve 的錯誤補上 propose warning 的「revise it with rebase」 | FU-19 |
| 低 | feedback 欄位超長時直接說超過幾個字，取代籠統的「invalid context」 | FU-29 |
| 低 | runtime root 與 checkout 衝突時，訊息指出衝突的位置 | FU-65 |
| 低（選用） | 正文含 U+2028/2029 時，propose 給一個不阻擋的 warning | FU-12 |
| 低（外觀） | 全域說明與 `<動作> --help` 的行尾一致（目前 CRLF 與 LF 混用）；文件錨點避免中文標題在部分檢視器無法跳轉 | FU-01 |
| 測試 | 下一版計畫：FU-01 記錄 claudex 自己的結束碼（先寫檔再 head，或 `${PIPESTATUS[0]}`）；FU-12 依文件改為預測接受，並加 U+200B 對照子案；FU-47 依 usage.md 改寫預測，並加入 2ec7c0f、63739dc 的步驟；FU-62 改走文件做法（rebase 或 review 批次）並預測 +4；FU-19 在 approve 前後記錄 commit 數；FU-33 加 `CLAUDECODE=""` 步驟；FU-60 的 layout-migrate 預測改為「files 為空、每個條目 from 等於 to」；FU-21、FU-65 的報告註明 v1 字面資料／步驟的結果 | FU-01、FU-12、FU-19、FU-21、FU-33、FU-47、FU-60、FU-62、FU-65 |

### 10.6 第 10.5 節建議的處理狀態

第 10.5 節「剩下的建議」中的產品項目都先對照程式確認過。全部處理完畢；其中三項因為「錯誤訊息不回顯路徑或輸入」的規則，只做了不回顯的部分。測試計畫那一列不是產品項目，留給下一版計畫。以下只跑了改到的檔案對應的單元測試，沒有在真實安裝上重測；新手實測要等下一輪。

| 第 10.5 節建議 | 狀態 | Commit |
|---|---|---|
| 並行核准的失敗者第一次就回「base changed (HEAD moved)」（FU-62） | 已完成。手上的 `digest` 是 HEAD 移動前預覽的、條目也沒變時，直接回這句；隨便給的 digest 仍回「preview changed」。單筆 `approve` 仍要求 base 等於 HEAD，沒有改成自動 rebase | ed20699 |
| review 冪等重跑回報候選目前狀態；layout-migrate 預覽加上搬移計數（FU-60） | 已完成。已照同一決定處理過的候選回 `already-applied` 與 `current`，不建 commit，`ok` 維持 true；決定不同時回 error 並寫明目前狀態。layout-migrate 預覽多了 `moves`（真正要搬的條目數），`entries` 照舊列出全部條目，digest 不變 | ed20699、afdd976 |
| hooks.json 找不到時顯示實際查找的路徑（FU-43） | 部分完成。為了不在錯誤裡回顯本機路徑，訊息寫的是查找位置的樣式 `<CLAUDEX_HOME>/claude-code/hooks.json`，並說明 `CLAUDEX_HOME` 的預設值，不寫展開後的路徑 | 811cca5 |
| `--repo` 指向一般 Git repo 時說明缺 `.claudex-memory`（FU-48） | 已完成。不提示 `init`（在既有 checkout 裡會被拒為巢狀），只請檢查 `--repo` | 811cca5 |
| 不存在的 event_id 說出 event_id 並建議先 propose 或查 pending（FU-54） | 部分完成。建議 `pending` 與 `propose`；不回顯 event_id（輸入回顯規則） | ed20699 |
| 分類提示列出十二種類型名稱；approve 的錯誤補上「revise it with rebase」（FU-19） | 已完成 | ed20699 |
| feedback 欄位超長時直接說上限（FU-29） | 已完成。所有文字欄位超長時都回「<欄位> is longer than N characters; shorten it」；型別不對仍是「invalid <欄位>」 | ed20699 |
| runtime root 與 checkout 衝突時指出衝突的位置（FU-65） | 部分完成。訊息說是 checkout、執行中的產品還是記憶庫，以及是「在裡面」還是「包住它」；不回顯路徑 | 811cca5 |
| 正文含 U+2028/2029 時 propose 給不阻擋的 warning（FU-12） | 已完成。`warnings` 列出含這兩個字元的欄位名稱，不回顯內容；巢狀欄位（`method.*`、`tags`／`links` 項目、`code_ref.symbol`）也一併檢查 | ed20699（巢狀欄位為審查後補上） |
| 說明與 `<動作> --help` 行尾一致；文件錨點避免中文標題（FU-01） | 已完成。全域說明與 `--version` 改為 LF；CLI 與錯誤訊息指到的文件段落都加了 ASCII 的 `<a id>` 錨點，文件之間的對應連結也一併改用 | 46923e4 |

## 11. 第三輪改善後重測（v3，b8bb492）

### 11.1 方法

- **受測版本**：`m1a-storage-foundation` 分支 `b8bb492`（2026-12-01 23:31 +08:00）。與第 10 節（`b6aaf76`）相比，產品端多了 10.6 記錄的第三輪修改（ed20699、afdd976、811cca5、46923e4、3ac7681 等）。claudex 直接從 `D:/git/claudex` checkout 執行，執行前後 checkout 都沒有改動（`git status` 乾淨），`D:/git/claudex/.firstuse-rt` 沒有被建立，也沒有留下 `claudex-fu65` 的 Temp 目錄。本輪沒有執行 unittest。
- **新沙箱**：`D:/claudex-m1/firstuse/run/full-r3`。透過 `v3/data/env.sh` 把 CLAUDEX_HOME、LOCALAPPDATA、HOME、USERPROFILE、GIT_CONFIG_GLOBAL 都指到沙箱內；驅動腳本以 unset 的 CLAUDECODE 執行，只有 FU-33、FU-44 依案例設計設定 CLAUDECODE；FU-65 依案例只對 runtime-plan 使用真實 LOCALAPPDATA（只產生計畫，不建目錄）。執行前把真實位置的 mtime 記在 `live-before.txt`，執行後比對：`C:/Users/User/.claudex`、其中的 `claude-code/hooks.json`、`D:/claudex-m1/pool`、`D:/claudex-m1/demo` 都沒有變。
- **測試計畫**：以 v3 執行（`v3/plan-v3.md`、`v3/cases-v3.json`、`v3/data/`，變更清單在 `v3/CHANGES.md`）。v3 以 v2 為底，只改 11 個案例：依 10.5「測試」列改 FU-01、FU-12、FU-19、FU-33、FU-47、FU-60、FU-62；依 10.5 的第三輪產品建議改 FU-12、FU-19、FU-43、FU-48、FU-54、FU-60、FU-62、FU-65 的子項。另新增對照資料 `p06b-u200b.json`（共 58 個資料檔）。案例數與信心分布不變（high 16、medium 38、low 11）。
- **v3 鎖定**：`v3/predictions.lock` 的時間是 2026-12-01 22:56:49 +08:00，早於執行（23:51～23:54）。執行前後都以鎖定檔的指令驗證，`plan-v3.md`（`14f10f43…`）、`cases-v3.json`（`4e47bb86…`）、`data.sha256`（`c58e6863…`）三個雜湊都相符，`sha256sum -c` 安靜通過。撰寫 v3 時沒有執行 claudex。
- **不是盲測的部分**：撰寫 v3 的人讀過第 10 節的結果。依 10.5「測試」列改寫的子項，結果在 10.4 已經知道，包括 FU-01 的 `tail -3` 與 `PIPESTATUS`、FU-12 的「接受」與 U+200B 對照組、FU-19 的 commit 數 0、FU-33 的 `CLAUDECODE=` 空字串、FU-47 全部的新預測、FU-60 的 `files {}` 與 from 等於 to、FU-62 的 rebase 重試與 +4。依第三輪產品建議寫的子項，撰寫時產品還沒完成，是盲測：FU-12 的 warning、FU-19 的類型名稱與 rebase 提示、FU-43 的查找路徑、FU-48 的 `.claudex-memory` 說明、FU-54 的 event_id、FU-60 的逐筆狀態與搬移計數、FU-62 的第一次就回 HEAD moved、FU-65 的衝突位置。
- **依序執行全部 65 案**：驅動腳本 `run/full-r3/driver.sh` 由 `run/full-r3/gen_driver.py` 從 v3 產生，在同一個沙箱依序執行，後面案例沿用前面的狀態。輸出在 `run/full-r3/out/FU-01.txt`～`FU-65.txt`，過程記在 `driver.log`（結尾為 `ALLDONE`），所有輸出都沒有 Python traceback。
- **判定**：只對 v3 預測判定。每案的 v3 預測、第 10 節結果、本次結果與判定都寫在 `run/full-r3/results.json`；「與第 10 節相同」是把 SHA、時間、沙箱路徑正規化之後比對的。
- **獨立重現**：結果與第 10 節不同的 10 案（含 2 個不符），都在 `run/full-r3/verify/` 下各自的新子沙箱從頭重建前置狀態並重跑，FU-62 重跑 3 次（`verify/FU-62-1`～`-3`）。全部重現，判定不變。
- **執行後的修改**：執行後的 6 個 commit（3517112、7aeac27、0f53db2、a2660e2、a564c89、21c9e28）只改擁有者步驟文件與 `acceptance/m4` 的工具，沒有改到 `claudex/` 產品程式，不影響本節任何案例。

### 11.2 總覽

以下數字都從 `results.json` 的判定與 `v3/cases-v3.json` 的信心欄位重新計算。第 9 節是對 v1 預測、第 10 節是對 v2 預測、本次是對 v3 預測，三者的預測版本不同，比較時要一起看 11.1 的「不是盲測」。

| 項目 | 第 9 節（c359a4f，v1） | 第 10 節（b6aaf76，v2） | 本次（b8bb492，v3） |
|---|---|---|---|
| 案例總數 | 65 | 65 | 65 |
| 符合預測（match） | 58 | 61 | 63 |
| 不符預測（mismatch） | 7（FU-01、FU-12、FU-21、FU-43、FU-47、FU-62、FU-65） | 4（FU-12、FU-43、FU-47、FU-62） | 2（FU-43、FU-54） |
| 無法執行（blocked） | 0 | 0 | 0 |
| 與前一節結果不同 | 13 | 10 | 10 |
| 判定為真正的產品缺陷 | 0 | 0 | 0 |
| 退化 | — | — | 0 |

依預測信心分類（符合數／案例數）：

| 信心 | 案例數 | 第 9 節（v1） | 第 10 節（v2） | 本次（v3） | 本次不符 |
|---|---|---|---|---|---|
| high | 16 | 15（93.8%） | 16（100%） | 16（100%） | 0 |
| medium | 38 | 33（86.8%） | 35（92.1%） | 37（97.4%） | 1（FU-54） |
| low | 11 | 10（90.9%） | 10（90.9%） | 10（90.9%） | 1（FU-43） |
| 合計 | 65 | 58（89.2%） | 61（93.8%） | 63（96.9%） | 2 |

和第 10 節相比：

- **由不符變符合（3 案）**：FU-12、FU-47、FU-62。FU-12 有一個盲測子項（warning）符合；FU-62 的盲測子項（第一次就回 HEAD moved）符合；FU-47 的產品輸出沒有變，只因 v3 依 usage.md 改寫了預測，不是盲測。三案「接受」「每頁一個來源」「rebase 後 +4」這些主要結論在 10.4 都已經知道。
- **由符合變不符（1 案）**：FU-54。產品比第 10 節好，但 v3 加嚴了預測（要求說出 event_id），與「錯誤訊息不回顯輸入」的規則衝突。
- **仍不符（1 案）**：FU-43，輸出有改變，不符的原因見 11.4。
- 若扣掉 v3 改預測的影響，只看產品：沒有任何案例的產品行為比第 10 節差。

與第 10 節結果不同的 10 案：FU-12、FU-19、FU-32、FU-43、FU-47、FU-48、FU-54、FU-60、FU-62、FU-65。其中 FU-12、FU-19、FU-32、FU-43、FU-48、FU-54、FU-60、FU-62、FU-65 的產品輸出因第三輪修改而變；FU-47 的產品輸出不變，只是 v3 多了一個步驟、改寫了預測。另外 FU-01、FU-33 的 v3 步驟有改（`PIPESTATUS`、`CLAUDECODE=` 子步驟），原有步驟的輸出與第 10 節相同，所以不算在 10 案內。只因狀態或隨機值不同、不算變化的有：FU-09 的 commit 時間、FU-11 的資料路徑（v2 改為 v3，大小仍是 59802 bytes）、FU-45 的隨機記憶 ID、FU-46 與 FU-55 的快照檔案數（119 變成 127，因 checkout 多了新 commit 的檔案）、FU-61 的並行完成順序。

### 11.3 全部案例

「第 10 節」為 `run/full-r2` 對 v2 的判定，「本次」為 `run/full-r3` 的結果；「（變）」標出結果與第 10 節不同的案例。未改的案例，v3 預測與 v2 相同。

| ID | v3 預測摘要 | 第 10 節 | 本次 | v3 判定 |
|---|---|---|---|---|
| FU-01 | claudex 0.1.0；`--help` 的 claudex 結束碼（`PIPESTATUS[0]`）為 0；43 個動作；`tail -3` 指向 `<動作> --help` 與 docs/usage.md；search/approve 各印自己的 usage 與用途 | 符合（tail 子項非盲測） | `--version` exit 0；`PIPESTATUS[0]` 記到 exit=0；43 個動作；結尾 3 行指向 `claudex <action> --help` 與 docs/usage.md；search、approve 各印自己的用途；產品輸出與第 10 節相同（去掉 CR 後） | 符合（tail、PIPESTATUS 子項非盲測） |
| FU-02 | changed:true、檔案齊全、1 commit、main、inbox_scopes [global]；重跑 changed:false | 符合 | 與第 10 節相同 | 符合 |
| FU-03 | 三種不安全位置都非零拒絕、不留半安裝目錄 | 符合 | 與第 10 節相同 | 符合 |
| FU-04 | health/status exit 0；HEAD、main、無遠端 | 符合 | 與第 10 節相同 | 符合 |
| FU-05 | hosts exit 0，含 OS、架構、宿主、待驗證能力 | 符合 | 與第 10 節相同 | 符合 |
| FU-06 | 兩次同狀態；pending 1；preview 含 digest；仍 1 commit | 符合 | 與第 10 節相同 | 符合 |
| FU-07 | 同事件不同內容非零、preview 不變 | 符合 | 與第 10 節相同 | 符合 |
| FU-08 | 核准前 search 空、get 找不到；錯誤 digest 非零、不建 commit | 符合 | 與第 10 節相同 | 符合 |
| FU-09 | 正確 digest 核准 +1 commit；search/get 命中；重送不增 | 符合 | 與第 10 節相同（只有 commit 時間不同） | 符合 |
| FU-10 | 中文條目落在 experiences/engineering/windows-paths.md；四個查詢都命中 | 符合 | 與第 10 節相同 | 符合 |
| FU-11 | 59 KB 正文 exit 0；search 回精簡摘要 | 符合 | 與第 10 節相同（資料路徑改為 v3，大小仍是 59802 bytes） | 符合 |
| FU-12 | U+2028 的 propose exit 0、建立待審（計數至少 1），可附不阻擋的 warning；U+200B 對照組非零「invisible or control character in candidate fields」、計數 0 | 不符 | U+2028 exit 0、pending 1，附 warning「body hold U+2028 or U+2029 line separators; they are kept as written …」；U+200B exit 1、同一句錯誤、計數 0 | 符合（變） |
| FU-13 | 一般 emoji 接受；ZWJ emoji 被拒 | 符合 | 與第 10 節相同 | 符合 |
| FU-14 | Windows 保留名作 topic/domain 三者非零 | 符合 | 與第 10 節相同 | 符合 |
| FU-15 | 壞 ID、缺 entry 非零，pending 不增 | 符合 | 與第 10 節相同 | 符合 |
| FU-16 | 多餘欄位、cc- 前綴非零 | 符合 | 與第 10 節相同 | 符合 |
| FU-17 | 壞 JSON、不存在檔案非零無 traceback；並用 exit 2 | 符合 | 與第 10 節相同 | 符合 |
| FU-18 | 密鑰樣式非零、不回顯 | 符合 | 與第 10 節相同 | 符合 |
| FU-19 | propose exit 0，warning 列出十二種類型名稱或指向 docs/pool.md；approve 非零並附「revise it with rebase」；commits added by approve 為 0 | 符合 | propose exit 0，warning 指向 docs/pool.md 並列出 12 個類型名稱；approve exit 1，同一原因並附「revise it with rebase, then preview and approve again」；commit 數 5，approve 新增 0 | 符合（變） |
| FU-20 | 預設拒絕 project:demo；明列後可用；只有 project:demo 查得到 | 符合 | 與第 10 節相同 | 符合 |
| FU-21 | review-plan ok；review ok:true，cat-1 核准 +1 commit、rej-1 拒絕、uncl-1 略過；standup 命中 | 符合 | 與第 10 節相同（review ok:true、+1 commit） | 符合 |
| FU-22 | 無效批次整批拒絕；return 後 returned；缺 why 非零 | 符合 | 與第 10 節相同 | 符合 |
| FU-23 | 有效收件、壞檔留原處、密鑰隔離、重放不增 | 符合 | 與第 10 節相同 | 符合 |
| FU-24 | 落在 experiences/operations/inbox-topic.md；備份查詢命中 | 符合 | 與第 10 節相同 | 符合 |
| FU-25 | imp-1、imp-3 待審，imp-2 失敗 | 符合 | 與第 10 節相同 | 符合 |
| FU-26 | index/export 只含 global；domains 過濾正確；get 帶 domains 被拒 | 符合 | 與第 10 節相同 | 符合 |
| FU-27 | 查詢參數邊界非零或空結果，無 traceback | 符合 | 與第 10 節相同 | 符合 |
| FU-28 | 完整 SHA 取回；短 SHA 非零 | 符合 | 與第 10 節相同 | 符合 |
| FU-29 | feedback +1 commit、重送不增；email 被拒時指出類別與欄位、不回顯、不建 commit；revert 新 commit、顯示已撤銷 | 符合 | 與第 10 節相同（步驟沒有超長輸入，看不到 ed20699 的超長訊息） | 符合 |
| FU-30 | 停用後 search 0、get 找不到、MEMORY.md 不列 | 符合 | 與第 10 節相同 | 符合 |
| FU-31 | revert +1 commit、再度命中、第二次被拒 | 符合 | 與第 10 節相同 | 符合 |
| FU-32 | --read-only：讀取 0；propose 拒絕；layout-migrate 只預覽 | 符合 | exit 0、0、2、0；layout-migrate 預覽多了 `"moves": 0`（afdd976），其餘相同 | 符合（變） |
| FU-33 | 讀取 4 個 exit 0；寫入類 6 個 exit 2、各只印一行；`CLAUDECODE=` 空字串的 approve 也 exit 2、只印一行 | 符合 | 讀取 exit 0 四次；寫入類 exit 2 六次、各一行，propose 提 MCP 與 inbox/；`CLAUDECODE=` 的 approve exit 2、一行；原有步驟與第 10 節相同 | 符合（空字串子項非盲測） |
| FU-34 | 髒工作樹 health 非零列檔名；commit 後 0；列 unlisted_commits | 符合 | 與第 10 節相同 | 符合 |
| FU-35 | 無遠端 sync 只報本機；push 非零；health remote 非零 | 符合 | 與第 10 節相同 | 符合 |
| FU-36 | remote-preview 四欄；push 後兩邊 SHA 相同 | 符合 | 與第 10 節相同 | 符合 |
| FU-37 | connect 第二副本；自動合併兩父；最終 HEAD 相同 | 符合 | 與第 10 節相同 | 符合 |
| FU-38 | 同 topic 衝突非零、報 base/local/remote；HEAD 與遠端不變 | 符合 | 與第 10 節相同 | 符合 |
| FU-39 | MCP 5 行回應；3 個工具；schema_version 1 | 符合 | 與第 10 節相同 | 符合 |
| FU-40 | MCP propose 成功；cc- 被拒；approve 不是工具 | 符合 | 與第 10 節相同 | 符合 |
| FU-41 | MCP 唯讀只有 search/get | 符合 | 與第 10 節相同 | 符合 |
| FU-42 | 壞輸入回 -32700／-32601，不中止 | 符合 | 與第 10 節相同 | 符合 |
| FU-43 | 缺 hooks.json 時其他部分照常列出；預設位置與 `--config` 不存在兩次都顯示實際查找的路徑；沙箱 hooks.json 後各欄正確、distill-next 空佇列、limit 0／21 被拒 | 不符 | 預設：exit 1「hooks.json not found at <CLAUDEX_HOME>/claude-code/hooks.json (CLAUDEX_HOME, else %USERPROFILE%/.claudex on Windows) …」，只印這一行；`--config` 不存在：exit 1「the --config path does not exist or is not a file …」，沒有路徑；後半與第 10 節相同 | **不符**（變） |
| FU-44 | 允許清單內 distill-next/submit 拒絕；壞輸入非零；外部空佇列 | 符合 | 與第 10 節相同 | 符合 |
| FU-45 | restore-plan 2 項不建 env；套用兩次冪等 | 符合 | 與第 10 節相同（只有隨機記憶 ID 不同） | 符合 |
| FU-46 | runtime-plan 預覽不建目錄；短 SHA、Packages、記憶庫內都拒絕 | 符合 | 與第 10 節相同（快照檔案數 119 變成 127） | 符合 |
| FU-47 | 每頁一個來源，next 為 `{source_index:1, offset:0}`；relative.json 非零、指出 sources[0] 並提示相對路徑以目前資料夾解析；第二個來源為不存在的絕對路徑時第一頁就非零、指出 sources[1]、不給相對路徑提示 | 不符 | 第一頁 exit 0、只有 export-sample、next `{"source_index":1,"offset":0}`；relative.json exit 1「sources[0] was not found or is not a file; a relative path resolves against the current folder, so give an absolute path」；新步驟 exit 1「sources[1] was not found or is not a file; check the path」 | 符合（變，非盲測） |
| FU-48 | 三者非零；somecheckout 說明是 Git repo 但缺 `.claudex-memory`；省略 --repo 說明需要；不建立 nope | 符合 | exit 1、1、2；somecheckout「this folder is a Git repository but not a ClaudeX memory repository (no .claudex-memory marker); check --repo」；nope 未建立 | 符合（變） |
| FU-49 | 無 Git 身分時 init 成功或明確錯誤 | 符合 | 與第 10 節相同 | 符合 |
| FU-50 | health 0；inbox 不進 Git；只列手動 commit；無密鑰 | 符合 | 與第 10 節相同 | 符合 |
| FU-51 | python3 不可用（可用則記不重現）；claudex 未安裝 127 | 符合 | 與第 10 節相同 | 符合 |
| FU-52 | 打錯字 exit 2；--rep 被當 --repo；scope 打錯非零；0 commit | 符合 | 與第 10 節相同 | 符合 |
| FU-53 | 選項放在動作之後四種順序都 exit 0 | 符合 | 與第 10 節相同 | 符合 |
| FU-54 | init 前 propose/approve 非零、不建目錄；init 0；未送件 approve 非零，若針對事件不存在要說出 `demo-verify-1` 並建議 propose 或查 pending；沒 digest 要求 preview；commit 1；connect 非零、HEAD 不變 | 符合 | exit 1、1、0；未送件 approve exit 1「no candidate has this event_id; check the event_id with pending, or propose the candidate first」，沒有說出 demo-verify-1；其餘 1、0、1、1 與第 10 節相同；commit 1、HEAD 不變 | **不符**（變） |
| FU-55 | 路徑含空白全部 exit 0、不截斷 | 符合 | 與第 10 節相同（快照檔案數 119 變成 127） | 符合 |
| FU-56 | 反斜線、結尾分隔、小寫磁碟代號指向同一庫 | 符合 | 與第 10 節相同 | 符合 |
| FU-57 | 非 ASCII 路徑全部 exit 0、中文正確 | 符合 | 與第 10 節相同 | 符合 |
| FU-58 | PowerShell 引號被吃非零；跳脫與 --file 為 0；UTF-16 非零 | 符合 | 與第 10 節相同 | 符合 |
| FU-59 | CRLF/BOM 接受；UTF-16/Big5 非零；收件匣 CRLF/BOM 收件 | 符合 | 與第 10 節相同 | 符合 |
| FU-60 | import 重送不變；review 重送不建 commit、逐筆回報目前狀態，ok 可能 true 或附 already-applied；connect 重送 changed:false；layout-migrate 預覽需搬移 0、`files {}`、from 等於 to、可能附計數；套用兩次 0 commit | 符合 | import exit 1 同第 10 節；review exit 0、ok:true，cat-1 already-applied（current approved）、rej-1 already-applied（current rejected）、uncl-1 skipped；pending 6→6、commit 17→17；connect changed:false；預覽 moves 0、`files {}`、10 個條目 from 等於 to；套用兩次 +0 | 符合（變） |
| FU-61 | 8 筆並行提案全成功；同內容只 1 筆；競爭一成一敗 | 符合 | 與第 10 節相同（只有並行完成順序不同） | 符合 |
| FU-62 | 並行至少 1 筆成功，其餘第一次就回「base changed (HEAD moved); rebase or use review」；每個成功恰 1 commit；rebase、preview、approve 重試，總共 +4；health 0；conc-5 rebase 後與 conc-9 propose 並行都成功 | 不符 | conc-1 exit 0，conc-2、3、4 exit 1，三個 `conc-ap-N.out` 都是「base changed (HEAD moved); rebase or use review, which rebases an unchanged entry for you」；並行 +1；rebase／retry 三筆都 exit 0；總共 +4；healthy、工作樹乾淨；conc-5 approve 0、conc-9 propose 0 | 符合（變） |
| FU-63 | 收 20 個；.tmp 不動；第二次暫停、總數 20 | 符合 | 與第 10 節相同 | 符合 |
| FU-64 | 四種路徑變體拒絕；相似前綴空佇列 | 符合 | 與第 10 節相同 | 符合 |
| FU-65 | root 在真實 %LOCALAPPDATA%/Temp：exit 0、有 MSIX warnings、不建目錄；checkout 內拒絕、不建 .firstuse-rt，訊息指出衝突的位置（產品 checkout） | 符合 | 前提成立；exit 0、ok:true、warnings 提 %LOCALAPPDATA% 與 MSIX，root 未建立；checkout 內 exit 1「… the root is inside the checkout; choose another --root」，`.firstuse-rt` 不存在 | 符合（變） |

證據檔：`run/full-r3/out/FU-xx.txt`、`driver.sh`、`gen_driver.py`、`driver.log`、`results.json`、`live-before.txt`；子沙箱的重現腳本與輸出在 `run/full-r3/verify/`。

### 11.4 不符與變化案例的判定

以下 12 案是 2 個不符、8 個結果有變化的符合案例，再加上步驟有改的 FU-01、FU-33。除了 FU-01、FU-33，都在 `verify/` 的新子沙箱重現過，結果相同。真正的產品缺陷為 0，退化為 0。

- **FU-01（符合，測試輔助）**：結束碼改用 `PIPESTATUS[0]` 記錄，claudex 自己是 exit 0，修正了 10.4 指出的「記到 head 的結束碼」。產品輸出與第 10 節相同（去掉 CR 後一致）。`tail -3` 與 `PIPESTATUS` 兩個子項不是盲測。**不是問題。**
- **FU-12（不符變符合，改進）**：U+2028 被接受並附一個不阻擋的 warning（ed20699、3ac7681），U+200B 對照組被拒，證明檢查本身有效。warning 這個子項是盲測；「接受」與 U+200B 對照組的結果在 10.4 已知。在子沙箱重現相同；另外讓 title 也含 U+2029，warning 會列出「body, title」。小問題：只有一個欄位時英文寫成「body hold」，文法應為 holds（`claudex/pool.py:622`）。**不是缺陷，措辭小問題。**
- **FU-19（符合，改進）**：propose 的 warning 指向 docs/pool.md 並列出十二種類型；approve 的錯誤附上「revise it with rebase, then preview and approve again」。這兩項是 ed20699 的盲測子項，都符合；commit 數 0 在 10.4 已知。在子沙箱照訊息先 rebase（把 type 改成 lesson），再 preview、approve，成功新增 1 個 commit。**不是問題。**
- **FU-32（符合，改進）**：layout-migrate 預覽多了 `"moves": 0`（afdd976），預測「只預覽、不改動」仍成立。子沙箱重現：moves 0、`files {}`；`--read-only` 的 propose exit 2；工作樹乾淨。**不是問題。**
- **FU-33（符合，測試涵蓋）**：新增的 `CLAUDECODE=` 空字串子步驟，approve exit 2、只印一行，確認 70af736 的「變數存在」判斷；這個結果在 10.4 已知，不是盲測。原有步驟輸出與第 10 節相同。**不是問題。**
- **FU-43（仍不符，設計如此）**：輸出有改變。預設位置找不到時，訊息給出查找位置的樣式 `<CLAUDEX_HOME>/claude-code/hooks.json` 與 `CLAUDEX_HOME` 的預設值，只印這一行；`--config` 指到不存在的路徑時，訊息不含路徑。後半（hook-status、distill-next、limit 0／21）與第 10 節相同，都符合。不符有兩處：(1)「其他部分照常列出」是 v2 留下的預測，usage.md 寫明缺檔時只回報這一點（v3 的 CHANGES.md 寫明刻意保留）；(2) 預測要求顯示「實際查找的路徑」，但 811cca5 依「錯誤訊息不回顯路徑」的規則只給樣式（10.6 記為部分完成）。(2) 是盲測子項。子沙箱重現相同，沒設 CLAUDEX_HOME 時也一樣。**設計如此，不是缺陷。**
- **FU-47（不符變符合，預測改寫）**：產品輸出沒有改變。變成符合完全是因為 v3 依 usage.md 改寫了預測，結果在 10.4 已知，不是盲測。新步驟（第二個來源是不存在的絕對路徑）第一頁就回「sources[1] was not found or is not a file; check the path」，不給相對路徑提示，確認 2ec7c0f、63739dc。子沙箱重現相同；只有相對路徑才會出現相對路徑提示；來源是資料夾時回「not a supported export」。**不是問題。**
- **FU-48（符合，改進）**：`--repo` 指向一般 Git repo（somecheckout）時，訊息說明它不是 ClaudeX 記憶庫、缺 `.claudex-memory`，並請檢查 `--repo`（811cca5，盲測子項）；沒有建立 nope。子沙箱重現相同。**不是問題。**
- **FU-54（符合變不符，設計如此）**：對從沒 propose 過的事件 approve，回 exit 1「no candidate has this event_id; check the event_id with pending, or propose the candidate first」。v3 的盲測子項要求說出 `demo-verify-1`，但 ed20699 依「錯誤訊息不回顯輸入」的規則刻意不回顯（10.6 記為部分完成）；建議先 propose 或查 pending 這一半有做到。其餘結束碼 1、1、0、1、0、1、1，commit 數 1，HEAD 不變。子沙箱重現相同；preview、reject、帶假 digest 的 approve 都回同一句。**設計如此，不是缺陷，而且比第 10 節的「record not found」清楚。**
- **FU-60（符合，改進）**：重送 review 回 exit 0、ok:true，cat-1、rej-1 都是 `already-applied` 並附目前狀態，uncl-1 skipped；pending 維持 6、commit 數維持 17。layout-migrate 預覽 moves 0、`files {}`，10 個條目 from 都等於 to，套用兩次都沒有新增 commit。ed20699、afdd976 的盲測子項完全符合，包括 ok:true；`files {}` 與 from 等於 to 在 10.4 已知。子沙箱另外把 rej-1 的決定改成 approve，回 error「candidate is not pending (it is rejected)」、ok:false、沒有新增 commit，決定不同時仍會報錯。**不是問題。**
- **FU-62（不符變符合，改進）**：四個並行核准中 conc-1 成功，conc-2、3、4 第一次就回「base changed (HEAD moved); rebase or use review, which rebases an unchanged entry for you」（ed20699，盲測子項），不再先回「preview changed」。之後照文件 rebase、preview、approve，三筆都 exit 0，總共 +4，healthy；conc-5 與 conc-9 也都成功。重試做法與 +4 的預測在 10.4 已知，不是盲測。子沙箱重現 3 次結果都相同；改用 review 批次也是 rebased:true、總共 +4；digest 不對時仍回「preview changed」。**不是問題。**
- **FU-65（符合，改進）**：前提成立（root 在真實 %LOCALAPPDATA%/Temp）。exit 0、ok:true、附 MSIX 的 warning，沒有建立目錄。root 在 checkout 內時回 exit 1「… the root is inside the checkout; choose another --root」（811cca5，盲測子項），沒有建立 `.firstuse-rt`。訊息有指出衝突的是 checkout，只是依不回顯規則沒有印出 `D:/git/claudex`，所以判為符合。子沙箱另外測了反斜線子路徑、包住 checkout 的路徑（回「contains the checkout」）、記憶庫內的路徑，都正確，也都沒有建立目錄。小點：同一個動作的 warnings 會印出完整的 root 路徑，錯誤訊息則不回顯，新手可能覺得不一致；這與 10.6「錯誤不回顯」的範圍一致。**不是問題。**

### 11.5 第 10.6 節產品修改在本輪的驗證

10.6 當時只跑了單元測試，「新手實測要等下一輪」。本輪的案例步驟看得到的修改如下：

| 第 10.6 節項目 | 本輪看到的結果 | 案例 |
|---|---|---|
| 並行失敗者第一次就回「base changed (HEAD moved)」（ed20699） | 確認，三個失敗者都是這句；假 digest 仍回「preview changed」 | FU-62 |
| review 冪等重跑回報 `already-applied` 與 `current`；layout-migrate 預覽加 `moves`（ed20699、afdd976） | 確認，ok:true；決定不同時仍報錯 | FU-32、FU-60 |
| hooks.json 找不到時給查找位置的樣式（811cca5，部分完成） | 確認只給樣式、不回顯路徑；因此 FU-43 對 v3 預測不符 | FU-43 |
| `--repo` 指向一般 Git repo 時說明缺 `.claudex-memory`（811cca5） | 確認 | FU-48 |
| 不存在的 event_id 建議 pending 與 propose、不回顯（ed20699，部分完成） | 確認；因此 FU-54 對 v3 預測不符 | FU-54 |
| 分類提示列出類型名稱；approve 補 rebase 提示（ed20699） | 確認 | FU-19 |
| feedback 欄位超長直接說上限（ed20699） | 案例步驟沒有超長輸入，本輪看不到 | FU-29 |
| runtime root 衝突時指出位置、不回顯路徑（811cca5，部分完成） | 確認，「inside the checkout」與「contains the checkout」都正確 | FU-65 |
| 正文含 U+2028/2029 時給不阻擋的 warning，含巢狀欄位（ed20699、3ac7681） | 確認 body 與 title 的 warning；巢狀欄位不在案例步驟內 | FU-12 |
| 行尾一致與 ASCII 錨點（46923e4） | 步驟不比對行尾、不開文件錨點，本輪看不到；另外發現一處漏改的錨點（見 11.6） | FU-01 |

### 11.6 剩下的建議

本輪沒有產品缺陷，也沒有退化。以下都是小問題或給下一版計畫的建議：

| 優先 | 建議 | 來源 |
|---|---|---|
| 低（措辭） | U+2028/2029 的 warning 只有一個欄位時寫成「body hold …」，應為 holds；或改成「U+2028 or U+2029 line separators in: body」（`claudex/pool.py:622`） | FU-12 |
| 低（文件） | `docs/usage.md:103` 仍以中文自動錨點 `restore.md#hooksjson-欄位` 連結，46923e4 改用 ASCII 錨點時漏了這一處，restore.md 的「### hooks.json 欄位」也沒有 `<a id>`。在該標題前加 `<a id="hooks-json-fields"></a>`，並把 usage.md 的連結改指它 | FU-01、FU-43 |
| 低 | `--repo` 指向一般檔案時，讀取類動作（例如 health、search）建議「run init to create one, or check --repo」，但 init 對檔案會回「the target is a file, not a folder」，照建議做會再失敗一次。改成直接說 `--repo` 是檔案、不建議 init。這不在任何案例的步驟內，是獨立檢查時發現的 | 範圍外 |
| 低（文件） | usage.md 說明「不回顯路徑／輸入」只適用錯誤訊息；runtime-plan 的 warnings 會印出完整的 root 路徑是預期行為 | FU-65 |
| 測試 | 下一版計畫（v4）依 10.6 與 usage.md 改寫：FU-43 預測缺檔時只回報這一點，並顯示位置樣式 `<CLAUDEX_HOME>/claude-code/hooks.json`；FU-54 預測給出下一步（pending、propose），不回顯 event_id。改寫時要註明這兩項的結果已知，不是盲測 | FU-43、FU-54 |
| 測試（選用） | 若要觀察 ed20699 的欄位超長訊息、3ac7681 的巢狀欄位 warning，在 FU-29、FU-12 各加一個子步驟 | FU-12、FU-29 |
