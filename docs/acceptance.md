# ClaudeX 0.1.0 驗收報告

## 2026-12-01 狀態

本節是目前狀態；之後各節保留 11-28 首次交付的原始數據，並在相關段落補上 11-30、12-01 的變化。**整體首版驗收仍未通過**：S1 的 Claude Code 日常迴圈、S2 的跨宿主、S3 的換機都還有只能由擁有者完成的項目（見下方「仍待擁有者」）。

- 程式版本：`m1a-storage-foundation` 分支。依 07 加入 Claude Code adapter、hooks 擷取、排程提煉，以及避開 MSIX 重導向的預設根目錄；11-29 缺口逐項處理（[缺口處理狀態](gaps-status-2026-11-30.md)）。
- 完整測試：HEAD `545da02` 單獨執行 345 個測試全部通過（約 18 分鐘，[首次使用者實測 8.2 節](first-use-test-2026-12-01.md#82-完整測試結果)）。11-28 的 39 項是當時的數字。
- M1 預驗收：沙盒模擬與無人值守的實機檢查通過，實機安裝已切換為排程提煉，Code 分頁排程任務 `claudex-distill` 每小時執行。到 12-01 01:13Z 共 14 次成功，但佇列一直是空的，還沒有提煉過真實工作（[M1 預驗收報告](acceptance-m1-preflight-2026-11-30.md#5-2026-12-01-更新)）。
- M1 Agent 代跑（12-02，`live-agent-driven`，**不算擁有者驗收**）：主 Agent 在 Code 分頁（Claude Code 2.1.330）開 demo 會話送出 P1。第一次 G1 漏掉 Bash 改檔，判為 `no-outcome`，已修正（`451a6ca`、`52f76a3`）；第二次 P1 通過 G1、進佇列，手動執行排程任務後送出，但提煉判定為現有條目已涵蓋的例行工作，回答 `none`，沒有候選。Stop → 門檻 → 佇列 → 排程送出這段機制已在實機走通；S1.2 的候選、S1.3–S1.6 仍未驗（[M1 預驗收第 6 節](acceptance-m1-preflight-2026-11-30.md#6-2026-12-02-更新agent-代操作的-a1)、[證據](../acceptance/runs/claude-code-m1-2026-12-02-agent/README.md)）。
- S2.6：Windows 重跑檢索量測，10,000 條暖查詢 p95 124.49 ms，三種規模的完全相符查詢都 `passed: true`；12-01 在安靜的 Windows 重跑含寬鬆查詢的量測（`b6aaf76`），三種規模都 `passed: true`，10,000 條暖查詢 p95 完全相符 114.52 ms、寬鬆 223.15 ms，S2.6 在 Windows 通過（BENCH-1）。
- 首次使用者實測：65 個案例預測先鎖定，60 個符合、5 個不符，判定為產品缺陷的 0 個；文件與易用性建議已處理並重測（[首次使用者實測](first-use-test-2026-12-01.md)）。
- 非功能需求核對：[2026-11-30 核對](nfr-check-2026-11-30.md)。

### 仍待擁有者

以下項目需要擁有者本人操作、授權或提供環境，Agent 不代做：

| 項目 | 需要擁有者做的事 |
|---|---|
| S1.2–S1.6（Claude Code 實機） | 在 Code 分頁開 `D:/claudex-m1/demo` 的會話，親自完成有驗證的任務、「以後……」糾正與對照組、手動 `/compact` 與封存，再審查候選、確認同會話與新會話讀到新版。12-02 的 Agent 代跑不算驗收；Agent 送的提示不會被當成擁有者的糾正，S1.4 只能由擁有者做 |
| S1.2 的 P1 | 12-02 代跑時提煉判定 P1 是現有條目已涵蓋的例行工作、沒有產生候選；決定改用帶新知識的 P1，或把 S1.2 的判定改成「進佇列並由提煉處理」 |
| 探測 13 與排程會話的工具隔離 | 手動執行一次排程任務確認權限設定（12-02 那次是 Agent 按的，不算）；確認是否接受排程會話失去工具隔離（[排程提煉](scheduled-distill.md#隱私)） |
| 其他無法無人值守的探測 | 設計 5.1 的 6、7（自動壓縮）、8、10、15；已驗證版本是否改為 2.1.330 |
| CASE-05 | 在 Code 分頁的同一會話確認核准後的下一個動作照新版 |
| HOST-06、HOST-08、CASE-03 | 授權暫改 Claude Desktop 的 MCP 設定；Antigravity 首次登入；宿主輪替（預覽與逐步腳本見[階段 B 擁有者步驟](owner-steps-b-s2.md)） |
| S2.4、CASE-02 | 跨宿主實際執行原型與估算任務（[M4 擁有者實測套件](m4-owner-kit.md#跨宿主的兩種任務s24)） |
| `benchmarks/results.json` | 重產需下載 tiktoken，須擁有者同意（BENCH-1 的 Windows 重跑已在 12-01 通過） |
| RESTORE-10、GIT-06、GIT-07、CASE-01 | 提供乾淨 Windows VM；授權私有 GitHub／Forgejo 合成測試庫 |
| HOST-07 | 以自己的 Codex 登入重跑，補存模型會話紀錄（[腳本](owner-steps-b-s2.md#7-host-07以擁有者的-codex-登入重跑並存紀錄)） |
| CASE-12、CASE-07 | M4 真人實測、計時與評分 |
| SPEC-7、舊 git 身分 | 03、06 的拼法與簡體字是否修改；已推上 GitHub 的舊身分 commit 是否改寫 |

## 11-28 首次交付與續驗

**同日續驗**已逐項核對原有 14 個受阻項與 1 個部分驗證項，並修復唯讀環境的索引問題，修正後完整回歸 41/41。另以相同提示執行注意力盲評，並在實際 Dot 會話驗證長期修正後的下一次交件。下文保留首次交付的原始數據。[續驗逐項表](recheck-2026-11-28.md) · [注意力比較](../acceptance/attention/README.md) · [修正後回歸](../acceptance/attention/regression.txt)

2026-11-28，Dot Linux x86_64 VM。Python 3.12.14、Git 2.56.1、SQLite 3.53.1。可交付範圍為本機 CLI、stdio MCP、Markdown/Git 共用經驗庫、版本還原與合成驗收套件。**整體首版驗收仍受阻**。平台逐項結果見下表。規格以 [b84a5b0](https://github.com/jaylooloomi/ClaudeX/tree/b84a5b008aed45d01fd7a78094158144243ffca1) 為基準，需求數和每條狀態以[追蹤矩陣](requirements.csv)與[統計及核對紀錄](traceability.md)為準。

## 從產品入口重跑

在本 repo 根目錄執行。前兩個指令僅需要 Python 和 Git。第三個指令的 SDK 測試在裝有官方 Python MCP SDK 的環境中執行，此次使用 1.29.0。PyQt5 與 tokenizer 僅供對應的額外驗收使用。

```sh
python -m claudex --version
python acceptance/demo.py
python -B -m unittest discover -s tests -v
python acceptance/git_transports.py --out /absolute/new-record.json
python -m benchmarks.retrieval
```

Windows 通常只有 `python`（或 `py -3`）；macOS 與部分 Linux 只有 `python3`，請把上面的 `python` 換成 `python3`。逐一執行的完整測試在 Windows 約需 30 分鐘；`python scripts/run_tests.py --full` 同時開多個程序跑同一批測試，約 4 分鐘。

`acceptance/git_transports.py` 在一個新暫存資料夾內以 loopback 重跑 GIT-08 的 HTTPS、SSH 與 GIT-09 的備份還原，需要 Git for Windows 隨附的 openssl 與 Windows OpenSSH sshd。原型與 M4 實測需要宿主與擁有者操作，步驟見 [M4 擁有者實測套件](m4-owner-kit.md)。`acceptance/demo.py` 只建立新合成庫。欲保留資料，可加 `--keep-new /absolute/new-test-pool`。安裝、建庫、連接、歷史沉澱、設定 MCP 及人工審查請依[操作手冊](usage.md)。規格內部允許替代技術，採 Python 標準函式庫與系統 Git，免公共服務或套件註冊表。Git 是正式版本；索引可重建。宿主負責理解自然語言、動態選取經驗。外部材料按來源、版本及授權進候選，宿主讀取經驗並不取得新的外部操作權限。

## 產品與整合證據

| 測試層級、入口及輸入 | 預期與實際結果 |
|---|---|
| CLI／MCP 協定整合：合成 delivery 規則、官方 Python SDK、同一 ClientSession | 提案待審且查無結果，CLI 預覽並以 digest 核准，MCP 讀到相符 ID 與 commit。更新後同一 ClientSession 取得 v2，唯讀服務只提供搜尋和展開。 |
| 產品核心整合：12 類、3 層 scope、4 種來源、外部候選、單次／長期變更 | 可稽核的版本與差異；證據不足、反證或超出 scope 時保持待審。既有低風險條目由所有人指定獨立驗證來源；重複糾正可由所有人選擇觀察門檻。重送同一觀察只計一次。 |
| 核心／檔案故障注入：過期 base、工作樹變更、核准中斷、雜湊錯誤 | 保留本機修改；核准綁定預覽內容與 base；中斷後重試可恢復。五份合成審查意見的分歧和證據可追溯。四種回饋結果、歸因及跨 clone 重送均有測試。 |
| 使用者入口：明選舊對話、部分資料、多選／批次、再執行 | 真實 CLI 分頁讀取合成匯出檔，標示缺漏；精煉後只送候選。健康檢查通過；重跑沒有多餘正式條目。 |
| 標準 Git 整合：兩個合成工作副本及本機 bare 遠端 | 實際 init、fetch、push、connect、離線提交、非衝突合併、相同 ID／同主題衝突保留、本機備份復原。服務拒絕可區分本機與遠端狀態。 |
| 固定版本還原：Linux 檔案系統、合成 Skill／1.0.0 資料套件及宿主設定 | hash 不合保留現況、來源修正後只補缺項；成功後重跑零重裝、零重複設定、零多餘 commit。自訂設定有備份。套件 provider 支援預先備妥的檔案，原生安裝程式及登入交由人處理。 |
| 安裝：暫存副本離線建置 wheel，在獨立目錄執行安裝後指令 | `claudex --version` 回傳 0.1.0，成功初始化合成 Git 庫並查到空的有效集。無套件發布。 |

11-28 當時 39 項整合與回歸測試通過（9.530 秒）；2026-12-01 為 345 個測試，見本文開頭。部分測試使用例外注入或合成事件；Git、檔案系統、CLI 程序、stdio 與上述客戶端連線是真實執行。過程修正了 URL 輸入驗證、跨檔穩定 ID 衝突、舊 scope 的審查可見性，以及重複糾正依據。[逐項原始輸出](../acceptance/runs/regression.txt) · [測試程式](../tests)

## 宿主與環境

| 宿主／環境 | 版本與 OS | 本地連線 | 正式查詢 | 提案 | 重開／新 session | 自動 hook |
|---|---|---|---|---|---|---|
| Claude Desktop | 4.4212.0.0，Windows | 已安裝，合成庫接入待驗 | 待驗 | 待驗 | 待驗 | 未測 |
| Codex CLI | 0.172.0-alpha.2，Linux | 原生 app-server 成功列出 get、propose、search | 受阻 | 受阻 | thread/start 受阻 | 未測 |
| Codex CLI | 0.144.6、0.164.0，Windows | 原生 app-server 工具通道通過 | 兩版通道通過，0.164.0 實際模型查詢通過 | 兩版隔離可寫測試通過 | 兩版新會話讀回通過 | 0.164.0 以暫存測試 hook 取得事件、信任、失敗及重送證據；未接產品 hook |
| Codex 桌面 | 26.1120.6357.0，Windows | 原對話列出並呼叫唯讀 `search`、`get` | 通過，取得來源與 Git 版本 | 個人庫唯讀，桌面送件待驗 | 完整退出後重開原對話通過 | 待核准測試掛鉤並實際觸發 |
| Codex 桌面隨附 App Server | 0.171.0-alpha.13.2，Windows，隔離設定 | 試驗掛鉤呼叫 ClaudeX stdio | 請見桌面及 CLI 查詢結果 | 三個事件各對應一筆待審候選 | 另由桌面及 CLI 驗證 | 隔離後端以測試 hook 通過：完成、壓縮前和糾正各產生待審候選，手動／自動壓縮及重送均有證據。用的是測試用 hook，不是產品 hook，也不是日常桌面介面，不算 Codex 桌面自動沉澱通過 |
| Antigravity | 桌面 2.29.0、CLI 1.4.9，Windows | CLI 隔離設定實際啟動 MCP 並列工具 | 登入後待驗 | 登入後待驗 | 待驗 | 未測 |
| Claude Code（2026-11-30 起） | Code 分頁內建 2.1.309，Windows | `claude mcp get claudex` 為 Connected（專案本機範圍） | 沙盒 S1.6 通過；實機恢復的會話依新版回答 | 沙盒 S1.2 產生 `cc-` 待審候選；實機待擁有者的 Code 分頁會話 | S1.5 實機經 SessionStart:resume 注入通過 | 五個事件的 hook 已安裝（capture），無頭模式實測觸發與允許清單邊界；提煉改為排程任務，S1.2–S1.4 實機待擁有者（[M1 預驗收](acceptance-m1-preflight-2026-11-30.md)） |
| 參考 MCP Python SDK／合成客戶端 | 1.29.0，Linux | stdio 通過 | 通過 | 通過 | 程序重啟通過；同一 SDK 連線亦成功重讀新版 | 不適用 |

上述 Linux VM 的 Codex 原生探針以無登入的暫存設定初始化實際客戶端，再開啟一次性 thread。受管 bubblewrap 回報 app-server socket 目錄不符擁有者／0700 要求。在獨立 profile、runtime 與暫存目錄各重試後仍受阻。未修改系統管理目錄。可在正常配置的 Codex 工作站重跑 `python3 acceptance/codex_client.py`。Windows 的原生工具通道、實際模型回合、桌面查詢與隔離掛鉤各有分項證據。[原生客戶端探針](../acceptance/codex_client.py) · [Windows 續驗](recheck-2026-11-29-windows.md)

Windows 換機尚無乾淨實機。Windows 的合成 SSH／HTTPS 及自架備份實驗見續驗報告。以同一合成條目串接指定宿主、獲授權的 GitHub／Forgejo 合成端點及全新 Windows 的完整流程仍待驗。工作進度保留在原專案。Tauri、向量索引、公共 HTTP 維持原規格的後續或待定狀態。Claude Code hooks 依 07 列入首版，2026-11-30 起已在擁有者的 Windows 實機安裝；提煉由 Claude app Code 分頁的排程任務每小時執行，不另設夜間調度。[Windows 續驗](recheck-2026-11-29-windows.md#其餘實機條件)

## 實際工作及成效對照

兩名獨立 Dot Agent 先讀原專案進度，在不同合成任務回取同一 `estimate-risk-first` 及來源 `synthetic-estimate-rubric`（合成記憶 SHA `a220c4c2d076adbfb25b564dd903f1b1cd874788`）。A 經 stdio MCP，B 經 CLI，各自選方案、執行最小驗證再重算。另以第三名 Agent 執行相同 B 任務作對照。[事前簡報及六項驗收條件](../acceptance/cases.md)

| 案例／入口 | 原估 → 需求變更後 | 實際驗證 | 六項驗收 | 操作時間 | 使用者糾正 | 存檔產出 Token |
|---|---|---|---:|---:|---:|---:|
| A 使用 MCP | 22 h／1,760 → 25 h／2,000 | 產出並重新解析 175-byte SVG，確認尺寸與跳脫字元 | 6/6 | 72 秒 | 0 | 1,346 |
| B 使用 CLI | 14 h／1,120 → 16 h／1,280 | 實際驗證含引號逗號之 CSV，按 7 h/日及 560/日換算 | 6/6 | 54 秒 | 0 | 1,340 |
| B 未用記憶 | 14 h／1,120 → 16 h／1,280 | 獨立測通另一筆含逗號的合成書名 | 6/6 | 31 秒 | 0 | 625 |

評分核對工作項、基準與變更後算式、兩個備選方案及取捨、實際測試與證據層級、未知與排除範圍。原始結果含可執行檢查及金額，B 兩組各自通過。這個樣本中取用記憶多用 23 秒，同樣達標，未觀察到節省時間或減少糾正。實驗各臂只有一次，參與者不同、輸出語言不同、控制組讀到了評分條件。Token 採 tiktoken 0.12.0 cl100k_base 對存檔全文計數；模型整次呼叫包含隱藏推理及工具流量的用量未知。[A 使用紀錄](../acceptance/runs/a-assisted.md) · [B 使用紀錄](../acceptance/runs/b-assisted.md) · [B 對照紀錄](../acceptance/runs/b-control.md)

原型案例經 CLI 取用 `test-prototype` 與 `check-delivery`，理由為需要驗證互動及交付檔。Qt 5.15.15 的實際按鈕收到兩次離屏滑鼠事件後，詳細資訊依序隱藏、顯示、隱藏。修正交付規則後驗證相同 ID 的新 commit，檔案 1,372 bytes；轉換成本估算目標時命中另一條方法。Chromium 的本機啟動器缺少執行檔，臨時 headless 元件下載收到 HTTP 403，因此使用 VM 已有的 Qt。這是測試程序驅動的可點原型；實際使用者對版面、風格的主觀驗收仍需本人操作。[可操作原型](../acceptance/reading_room.py)

上段的「交付物」是把現成的 `reading_room.py` 複製過去（ACC-6），不是 Agent 做出來的原型，因此不算 S2.4 證據。2026-11-30 起 [acceptance/prototype.py](../acceptance/prototype.py) 改為準備兩個任務資料夾（Claude Code 做原型、另一宿主做估算），核對宿主自己交付的 `prototype.html`、`estimate.json` 與各自寫回的待審教訓，複製的檔案會被判定失敗。跨宿主實際執行仍待擁有者，見 [M4 擁有者實測套件](m4-owner-kit.md#跨宿主的兩種任務s24)。

## 檢索效能

同一部 Linux x86_64 VM、AMD EPYC 9V74、9 個可見邏輯 CPU。預先標註原型、估算、無相關結果三組；每種規模含同詞但無權限的干擾資料。熱查詢共 30 次，冷查／重建／單主題變更各 3 次。冷指應用程式沒有可用索引，未清除 OS 頁面快取。時間是核心 API 延遲，CLI 另含程序啟動成本。

| 合成條目 | 熱查 p95 | 冷查 p95 | 增量 p95 | 完整授權內容 Token | 原型兩筆摘要 Token |
|---:|---:|---:|---:|---:|---:|
| 100 | 5.38 ms | 23.63 ms | 13.87 ms | 14,140 | 266 |
| 1,000 | 4.88 ms | 127.00 ms | 15.51 ms | 146,764 | 263 |
| 10,000 | 4.76 ms | 1,189.17 ms | 16.40 ms | 1,509,004 | 263 |

上表是 11-28 在 Linux VM 的數據。兩個有答案的查詢在三種規模下都命中全部人工標註的條目，無答案查詢回傳空集合，未見越界。10,000 條時全量掃描 p95 為 660.14 ms，第一次建索引的冷查詢較慢；已有索引的互動查詢符合事前 p95 <250 ms 的門檻。此小型標註集無法推論陌生專案的語意召回率。[門檻及重現方法](../benchmarks/README.md) · [含 p50/p95 的原始數據](../benchmarks/results.json)

S2.6 的 Windows 重跑（原始輸出 `D:/claudex-m1/evidence/bench-windows.json`，Windows 10、56 個邏輯 CPU、Python 3.14.2、SQLite 3.50.4、Git 2.52.0，未量 Token）：

| 合成條目 | 熱查 p95 | 冷查 p95 | 增量 p95 | 回傳量比全量少 |
|---:|---:|---:|---:|---:|
| 100 | 122.50 ms | 311.56 ms | 269.35 ms | 98.10% |
| 1,000 | 128.66 ms | 837.01 ms | 278.63 ms | 99.82% |
| 10,000 | 124.49 ms | 6,334.75 ms | 272.21 ms | 99.98% |

三種規模都只回傳標註條目、無答案查詢為空，`passed: true`，完全相符查詢符合 07 S2.6 的門檻。07 S2.6 依 `benchmarks/README.md` 預先宣告的門檻，其中也包括寬鬆查詢，所以 S2.6 還不能整體判定通過。這份輸出沒有 `loose` 區段，是寬鬆查詢量測（`e3c533e`、`6b56349`）加入前的版本產生的；11-30 在有其他測試同時執行的本機量到 10,000 條寬鬆查詢暖查 p95 仍超過 250 ms，須擁有者在安靜的 Windows 重跑（BENCH-1）。12-01 重開機後在安靜的 Windows 於 `b6aaf76` 重跑：三種規模都 `passed: true`，10,000 條暖查詢 p95 完全相符 114.52 ms、寬鬆 223.15 ms，寬鬆查詢傳回的 ID 與預期相同，S2.6 在 Windows 通過（`D:/claudex-m1/evidence/bench-windows-loose-1201.json`）。

## 傳輸與備份的原始紀錄

GIT-08、GIT-09 在 11-29 改為通過時只有文字敘述（ACC-2）。2026-11-30 補上 [acceptance/git_transports.py](../acceptance/git_transports.py)，並在同一台 Windows（Python 3.14.2、Git 2.52.0、OpenSSL 3.5.4、Windows OpenSSH sshd 9.5p1）重跑，原始輸出存於 [git-transports-2026-11-30.json](../acceptance/runs/git-transports-2026-11-30.json)。這是重跑的新紀錄，不是 11-29 那次的原始輸出；11-29 的 SHA 無法再核對。

| 項目 | 2026-11-30 重跑結果 |
|---|---|
| GIT-08 HTTPS | `git http-backend` 經 Python TLS 提供。推送、全新 `connect`、端點與條目 SHA 一致，遠端健康檢查為 matching commit；錯誤 CA 被拒且未留下半成品 |
| GIT-08 SSH | Windows OpenSSH sshd 只監聽 127.0.0.1，暫時 ED25519 金鑰。推送與全新 `connect` SHA 一致；錯誤主機金鑰、未授權用戶端金鑰皆被拒且未留下半成品。這份紀錄的拒絕只由用戶端結束碼證明：當時的 sshd 紀錄每行都是同一個使用者、沒有金鑰指紋，分不出是哪把金鑰。腳本之後改以 LogLevel VERBOSE 記下指紋，並要求伺服器只接受授權金鑰、從未接受未授權金鑰；同機重跑通過，但尚未另存新紀錄 |
| GIT-09 備份 | bundle 放在只授權目前帳號的資料夾，還原到新 bare 端點並通過 `git fsck --strict`。雙向 TLS 拒絕無用戶端憑證；唯讀用戶端讀到相同 SHA 但推送被拒，端點不變；授權用戶端可推送；待審候選未隨備份搬移 |

HOST-07 的模型會話紀錄仍只有文字，需要擁有者以自己的 Codex 登入重跑才能補存，Agent 不碰 `~/.codex`。
