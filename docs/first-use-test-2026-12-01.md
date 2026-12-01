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
