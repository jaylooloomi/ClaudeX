# 個人 Git 記憶庫

每個工作或個人權限邊界使用獨立的本機記憶庫，由擁有者選擇是否連接私有遠端。需要 Python、標準 Git CLI 及一個與產品分開的資料目錄。在產品根目錄執行下列指令，或安裝套件後使用 `claudex`。CLI 的 JSON 參數也可用 `--file path.json` 提供。

## 初始化與健康檢查

以下 POSIX shell 範例請先把本機路徑改成自己的新目錄。初始化只接受空目錄或尚不存在的目錄。上層目錄必須已存在且位於其他 Git 工作樹以外。

```sh
python -m claudex --repo /absolute/path/personal-pool init
python -m claudex --repo /absolute/path/personal-pool health
python -m claudex --repo /absolute/path/personal-pool status
```

初始化建立 main 分支、含庫身分識別碼的 `.claudex-memory` 及 `MEMORY.md`。新建與連接先在同一檔案系統暫存，驗證完成才移入目的地。重跑會報告 `changed: false`。候選、授權、快取及寫入鎖均位於本機 Git 管理目錄。其他 Agent 透過配置給它們的 MCP 共用此工作副本；同一 OS 帳號底下具有完整檔案權限的其他程式仍能存取檔案。各帳號及企業邊界須由 OS 權限分隔。

`health` 檢查庫身分、乾淨的工作樹、正式 Markdown 讀取及待審儲存區的實際寫入／讀回。建立下游候選的功能有獨立的收件流程測試。配置遠端後，加上 `--json '{"remote":true}'` 可核對遠端分支是否真的指向目前 commit。保留的工作樹修改、無法讀寫或遠端不一致時 CLI 傳回非零狀態。

## 配置與同步

需要遠端時，先由擁有者確認該儲存庫的可見性、權限、完整版本歷史及資料邊界。公開產品 repo 與私人記憶 repo 分開。ClaudeX 使用標準 Git 傳輸，保留 SSH host key 與 HTTPS TLS 檢查。認證由 OS 管理的 Git credential helper 或 SSH agent 提供。在 CLI、設定檔及遠端 URL 中只填目的地。

```sh
python -m claudex --repo /absolute/path/personal-pool remote-preview \
  --json '{"remote":"/absolute/path/private-backup.git","branch":"main"}'
```

將預覽回傳的 `expected_head`、`expected_old`、`remote` 及 `branch` 複製到本機 JSON 檔案，加上 `"private_confirmed": true` 後套用。變更只影響本機目的地設定。同一個網址或路徑必須在明確要求 push 時再提供一次。

```sh
python -m claudex --repo /absolute/path/personal-pool remote-set --file approved-remote.json
python -m claudex --repo /absolute/path/personal-pool sync
python -m claudex --repo /absolute/path/personal-pool sync \
  --json '{"push":true,"expected_remote":"/absolute/path/private-backup.git"}'
```

沒有遠端時，`sync` 只報告本機版本。有遠端時會 fetch，檢查識別碼及歷史，再快轉或合併可判斷為獨立的變更。推送會檢查送出的歷史版本是否含未核准的檔案位置。此限制無法辨認所有寫進合法 Markdown 或 Skill 的敏感資料，擁有者需在提交前審查內容。一般 push 完成後另讀遠端 SHA，只有與本機 SHA 相同才報告已同步。離線、遠端拒絕或新的競爭寫入都會保留本機 commit。恢復連線時可重跑同一批次。

在另一台裝置上選擇一個新路徑以連接同一個庫。另可使用獲授權的 `ssh://`、SSH 的 `git@host:path` 或 `https://` 目的地。私有性是擁有者確認的前提，Git 傳輸本身無法證明主機權限或加密狀態。

```sh
python -m claudex --repo /absolute/path/second-pool connect \
  --json '{"remote":"/absolute/path/private-backup.git","branch":"main","private_confirmed":true}'
python -m claudex --repo /absolute/path/second-pool health --json '{"remote":true}'
```

## 衝突與回復

同一 topic 檔案兩端都變動時，CLI 保留兩版，回報 base、本機與遠端三個 commit 以及檔名。不同檔名中的相同穩定 ID、相同範圍與標題、交叉連結／取代關係也會停在審查；跨檔文字語意仍由擁有者判斷。查閱差異可在記憶庫執行 `git diff BASE LOCAL -- <path>` 和 `git diff BASE REMOTE -- <path>`。若擁有者確定如何整合，可用標準 Git 合併、解決差異、檢查與提交，回到乾淨的工作樹後重跑 `sync`。本機未提交變更會列出檔名，ClaudeX 不會代為丟棄。

要將記憶內容回復為特定舊版本，先以 `revert-preview` 和完整 commit SHA 取得差異及待核准摘要，把回傳的 JSON 供 `revert` 使用。

```sh
python -m claudex --repo /absolute/path/personal-pool revert-preview --json '{"version":"FULL_COMMIT_SHA"}'
python -m claudex --repo /absolute/path/personal-pool revert --file reviewed-snapshot.json
```

回復會在目前分支產生新的 commit。先前歷史仍可查詢，撤銷無法抹除歷史中的資料。選定內容已符合目前樹時不會新增提交。回復到相同版本的新快照和取得授權的環境還原可分開執行。

## 可重現的實測

```sh
python -B -m unittest discover -s tests -p test_repository.py -v
```

2026-11-28 Dot Linux VM，Git 2.56.1。測試建立獨立暫存目錄、合成條目、兩個工作副本及本機 bare remote。12 個測試在 1.789 秒通過，含真正的 CLI 子程序。驗收條件和證據保存在 `tests/test_repository.py` 的具名案例中。

| 實測輸入／操作 | 預期與實際結果 |
|---|---|
| 新建、重跑、離線新增 | 已核准本機 commit 保留；重跑不多一個 commit |
| CLI 預覽、設定、push、另一目錄連接、比對與重跑 | 根 commit 相同，健康檢查核對遠端 SHA；第二次連接沒有改動 |
| 兩個工作副本在離線期間各改獨立 topic，恢復本機路徑後同步 | 自動整合，合併 commit 有兩個原父版本；兩端再同步得到相同 SHA |
| 本機 bare remote 的獨立 bare 備份，再從備份還原 | 新工作副本取回同一 SHA 和兩份合成內容，待審檔留在來源機器 |
| 同 topic 競爭、不同 topic 同 ID、工作樹有修改 | 保留兩版 SHA 或本機未提交文字；不自動覆蓋 |
| 遠端拒絕、離線、無效 URL、目的地被重新導向或不同庫身分 | CLI／核心回報失敗，明確禁止不安全的傳輸，原工作副本保留 |
| 送出歷史含已刪除的不受管理檔案 | 整批拒絕，遠端 commit 不變 |
| 過時的回復批准、有效的回復及重跑 | 過時摘要失敗，有效快照保留中間版本且可讀取；符合時零額外提交 |
| 第二個寫入者、持鎖程序中斷、建立途中失敗 | 鎖競爭可重試，程序退出後解除；失敗連接不留下半安裝目錄 |

此處實測的是 Linux、本機路徑、標準 Git 與本機 bare 備份。SSH／HTTPS 做了輸入驗證，未登入遠端實測。私有 GitHub、私有 Forgejo 的認證／同步、自架主機本身的備份還原、Windows 及 macOS 需在獲授權的對應環境另驗。
