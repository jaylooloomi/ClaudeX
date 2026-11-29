# 2026-11-29 Windows 續驗

本機為 Windows 10 22H2 x64（19045），Git 2.52.0.windows.1，系統 Git 的 `core.autocrlf=true`。還原及隔離測試使用合成記憶庫及臨時目錄。Windows Sandbox 功能未啟用，換機驗收在現有 Windows 上的新虛擬環境執行。

## Windows 還原

還原會以 `.claudex-memory` 的庫識別碼比對工作檔及指定 Git 版本，接受 LF 或 CRLF 行尾。不同識別碼仍會被拒絕。還原清單固定的 SHA-256 仍比對原始檔案位元組。Git 可透過 `.gitattributes` 讓範例在 Windows checkout 保持清單所固定的 LF 位元組。

```powershell
python -B -m unittest discover -s tests -v
python -B acceptance/windows_restore.py --host-version 0.144.6
python -B acceptance/windows_restore.py --host-version 0.164.0 --codex 'C:\path\to\codex.exe'
```

完整回歸在 Windows Python 3.14.2、預設 CP950、MCP Python SDK 1.27.2 下通過 43／43，包含 9 項還原與宿主設定測試。Windows 驗收腳本使用 Python 3.12.14 離線建置 wheel 並裝到新虛擬環境，在 checkout 之外執行 CLI。兩個合成 Git 副本和 bare 庫都在臨時目錄。

| 步驟 | 結果 |
| --- | --- |
| 候選與核准 | `check-delivery` 核准前查不到。核准後，來源 `synthetic-delivery-check` 和版本 `34450e8d1fded90fb4599458c07034621836eb0e` 可由第二份副本查回。 |
| Git 傳輸 | 本機 bare `main` 和第二份副本指向同一版本。待審估算條目未傳輸。第二份副本只含五個預期的追蹤檔。 |
| 固定版本還原 | 預覽未建立目的地。套用後 `check-delivery` Skill 和 `checklist` 合成套件均為 1.0.0，兩檔的 SHA-256 與清單一致。 |
| 重跑 | 安裝數為 0，Git HEAD 與乾淨工作樹維持一致。 |

RESTORE-10 已補 Windows 應用程式層的安裝與還原證據。完整換機驗收仍需全新 Windows 機器或 VM。

串接 `--codex` 的第二次實測，從候選核准、本機 bare、第二份副本、固定版本還原到 Codex 原生唯讀 MCP 查詢，均為 SHA `0533a772f28810d93e65cec75b43b9c18dbfa3de`，Codex 取得的條目與 CLI 完全一致。此段由測試程式呼叫工具，可補 CASE-01 的本機鏈路。

加入 Codex 版本比對後重跑，整條本機鏈路同為 `ca398b8a7071edd844ed0687ca1d2a68203c1c8a`，兩檔雜湊與零重裝再次通過。

在已安裝的 ClaudeX 上，以臨時設定驗證 `adapter-plan` 的 `read_only: true`。分別從生成的 Codex TOML、Claude Desktop JSON、Antigravity JSON 啟動 MCP。三組都只列出 `search`、`get` 並拒絕 `propose`。Codex 的受管設定與引導檔重跑零安裝。

## Codex 原生 MCP 通道

```powershell
python -B acceptance/codex_client.py --codex 'C:\path\to\codex.exe'
```

Windows 的 Codex 0.144.6 和 0.164.0 均以隔離 app-server 通過。在原生對話中搜尋合成條目 `check-delivery`，送出修正後驗證原文及 SHA 在核准前仍有效。核准後，同一對話與第二個對話查到一致的新版本、來源與範圍。測試程式驗證合成交付檔為 18 bytes。此流程的工具選擇由測試程式控制。

Codex 0.144.6 的第一次隔離模型回合兩次選到 ClaudeX `search`，但工具呼叫在抵達 MCP 前被取消。在 Codex 0.164.0 上，以臨時設定明示核准三個指定測試工具後，HOST-07 通過。新模型會話依序實際呼叫 `search`、`get` 與合成檔檢查工具，輸出與獨立核對一致。

| HOST-07 查核 | 實際證據 |
| --- | --- |
| 記憶來源 | `host07-delivery-check`，範圍 `global`，來源 `synthetic-delivery-host07`，SHA `5ad1a75f1e543429fa4bb87c15223ace54eb2a7f`。 |
| 交付檔 | 24 bytes，SHA-256 `ae754358886e9a067daad147f7ab11763f87aefc7c4fccb530fe97b0baf0217f`，現場驗證值 `HOST07-e11cd27c6b264786`。 |
| 呼叫與寫入 | 原生工具事件及測試 MCP 追蹤均顯示三個呼叫成功。測試前後合成庫的檔案雜湊和修改時間一致。 |
| 用量 | 19.58 秒，64,164 個輸入 token，其中 55,680 個為快取，254 個輸出 token。使用 CLI 預設選取的模型，未記錄模型名稱。 |

重現時，先在臨時庫核准一筆固定範圍的合成交付規則，準備一個內含隨機驗證值的合成檔。以暫存的唯讀 ClaudeX stdio 設定公開 `search`、`get` 及一個無路徑參數、只讀該檔的測試工具。使用 `codex exec --json --ephemeral --ignore-user-config --ignore-rules`，停用 shell、委派、插件及 hooks，僅核准這三個測試工具。對照原生事件、MCP 呼叫順序、庫的指定 commit 與檔案實際雜湊。這是 Windows 原生 CLI 的模型測試，檔案驗證由指定測試工具提供。

CASE-05 補通過同一模型回合的新版讀回。Windows Codex 0.164.0 先用唯讀 MCP 取得 `case05-delivery` v1 `7963ba8169e4478a8e668fd50588c0956d2161af`，並核對固定合成檔 `amber-a.txt`。獨立測試擁有人程序確認第一份檔案的驗證值後，核准同 ID 的 v2 `94896cc5fee187cda6add2d49a05ef11cde331d9`。模型在同一回合及同一 MCP 程序重新讀取，改核對新版指定的 `violet-b.txt`。兩份檔案 SHA-256 與隨機驗證值都吻合。跨使用者回合的明確修正、另一宿主接手及整個日間閉環仍待驗。

## Codex 生命週期

在 Windows Codex 0.164.0 的暫存 profile 接上 loopback 測試模型端點。未受信任的 hook 沒有執行。確認暫存 hook 的雜湊後，原生事件紀錄及固定觀測程式都收到 `SessionStart`、`UserPromptSubmit`、`Stop`、`PreCompact`、`PostCompact`，正常結束另收到 `SessionEnd`。手動壓縮的 trigger 為 `manual`，壓縮後下回合的開始來源為 `compact`。一秒超時及退出碼 1 均回報 `failed`，其他正常 hook 與合成回合仍完成。

`UserPromptSubmit` 能傳遞合成修正文字。重送相同文字時，Codex 再次送出 prompt 與 stop 事件，去重由下游處理。[Codex 掛鉤說明](https://learn.chatgpt.com/docs/hooks)

## Codex 桌面唯讀查詢與手動沉澱

在 Windows Codex 桌面 26.1120.6357.0（隨附 App Server 0.171.0-alpha.13.2）上，桌面伺服器清單一度看得到 ClaudeX，但原對話還沒有工具。用 `Ctrl+Q` 完整退出桌面並重新開啟原對話後，模型直接呼叫唯讀 `search`、`get`，核對已知條目的 ID、來源及 Git 版本。此為同一桌面對話的原生 MCP 讀取驗證。此連線只公開搜尋及讀取。

另在獨立測試庫以 `distill` 讀取該對話明選的少量訊息並核對來源代號。宿主整理可重用教訓，ClaudeX `propose`、`preview` 驗證候選完整且維持 `pending`。核對正式版本未變、正式搜尋無該候選、無遠端。公開紀錄只保留操作和結果。

## Codex 桌面隨附後端的掛鉤整合

在同一 Windows 桌面套件隨附的 App Server 0.171.0-alpha.13.2 啟動隔離設定，以本機 loopback 合成模型及獨立測試庫驗收。從該後端列出三個原先未受信任的掛鉤，只在隔離設定核對及信任掛鉤定義。測試用掛鉤取用明選的合成任務證據，透過 ClaudeX 0.1.0 stdio MCP `propose` 寫入測試庫候選。

| 時機 | 隔離後端實測 |
| --- | --- |
| 任務完成 `Stop` | 合成任務回覆及檔案驗收一致，提交一筆教訓候選。 |
| 壓縮前 `PreCompact` | `manual` 和 `auto` 分別實測。兩次都從既有合成交接標記產生一筆候選。 |
| 明確糾正 `UserPromptSubmit` | 「以後」產生一筆候選。重送同一糾正沿用相同事件 ID。「這次」不進待審區。 |

手動和自動壓縮各跑一輪。每輪四次送件回報對應三筆唯一待審候選。事件完成通知、候選來源代號與預覽一致。兩輪正式 Git 版本均維持原值，測試庫未設定遠端。

HOST-05 維持部分已測。日常使用的桌面介面已開啟獨立測試工作區，仍待完成掛鉤信任並逐項驗證。掛鉤可從輸入框底部的「檢閱 hook」或設定左側的「掛鉤」頁進入，依語系顯示。隔離測試涵蓋合成資料的事件到送件。任意對話的語意萃取、桌面 `SessionEnd` 候選及其餘宿主的自動沉澱仍需實測。

## Windows 檢索量測

沿用原本的合成語料與門檻，在 Windows Python 3.12.14 執行 `python -B -m benchmarks.retrieval`。三個規模都符合範圍、召回及無命中預期，至少減少 98.10% 回傳位元組。本次量測位元組與延遲。[測試方法](../benchmarks/README.md)

| 條目數 | 熱查詢 p95 | 冷查詢 p95 |
| ---: | ---: | ---: |
| 100 | 182.04 ms | 302.57 ms |
| 1,000 | 198.93 ms | 946.82 ms |
| 10,000 | 139.90 ms | 8,198.46 ms |

## 其餘實機條件

GIT-08 在 Windows Python 3.12.14 的已安裝 ClaudeX 上以合成記憶實測。暫時的端點只監聽 `127.0.0.1`。每種傳輸都核對核准 commit、bare 端點、新副本的 SHA 與條目內容一致。

| 傳輸 | 結果 |
| --- | --- |
| HTTPS | Git for Windows 2.52.0 的 `git http-backend` 搭配 OpenSSL 3.5.4 憑證。正常推送與抓取為 `3569cad55011b15d3cfb8cab2b3f2dbdd42ef702`。錯誤 CA 被拒，未留下半成品 checkout。 |
| SSH | Windows OpenSSH Server 9.5 與 Git OpenSSH Client 10.2p1，使用暫時的主機與用戶端 ED25519 金鑰。正常推送與抓取為 `685f33d01be473e5c75e16834175fb8c7684c32b`。錯誤主機金鑰與未授權用戶端金鑰皆被拒，未留下半成品 checkout。 |

GIT-09 在臨時自架 Windows 端點通過。把 Git bundle 放入獨立且 ACL 僅授權當前帳號的目錄，再還原至新 bare 端點並通過 `git fsck --strict`。全新副本透過 loopback Smart HTTPS 取得 `839ea29270e7a30aa017d0865f4616a1cfb4554a`，唯讀查詢、遠端健康檢查、同步及核准條目均一致。待審內容未搬移。雙向 TLS 拒絕無用戶端憑證或不受信任的主機，已認證的唯讀用戶端也收到推送拒絕。此結果涵蓋授權測試服務，正式或異地備份仍需各自演練。

此機安裝 Claude Desktop 4.4212.0.0、Antigravity 2.29.0 和 Antigravity CLI 1.4.9。隔離環境的 `agy -i /mcp` 分別從工作區 `.agents/mcp_config.json` 和暫存使用者設定啟動 ClaudeX，實際送出 `initialize`、`notifications/initialized` 及 `tools/list`。隔離介面停在初次登入，工具查詢、提案及重開後讀回尚待驗證。Claude Desktop 有既有 MCP 設定，需要隔離的 app profile 或獲准的設定套用與重啟，才能進行實際查詢與提案。[Claude Desktop MCP](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) · [Antigravity MCP](https://antigravity.google/docs/mcp)

最終端到端驗收仍需在指定的 Claude Desktop、私有測試端點、全新 Windows、Codex 與 Antigravity 之間，以同一個合成條目及 SHA 重現。真人原型選擇與注意力測量仍須等參與者實際操作並記錄。
