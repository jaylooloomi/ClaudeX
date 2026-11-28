# 同一 Dot 會話的下一步，以及新會話接手

輸入來自 `python3 -B acceptance/demo.py --keep-new /absolute/new-pool` 的全新合成庫。本次只使用該庫與兩個暫存文字檔；所有 commit 都是合成記憶的版本。兩名真實 Dot 工作者各自判讀規則及執行檔案檢查。

| 步驟 | 操作及實際觀察 |
|---|---|
| 第一次交接，會話 A | CLI `--read-only search` 查「交付」回空，`index` 定位 `check-delivery`，`get` 讀到 `83dede2ae0f2fc7af898ce51ecca00cc9a7b8f8c`。寫入 `amber\n` 並以 `Path.is_file()` 驗得 True。 |
| 同會話收到糾正 | 給 A 自然語言要求，明確以後同類交付也須逐位元驗證尾端僅一個 LF 並回報。A 保留 global／file delivery 的適用及排除情境，實讀 6 bytes `61 6d 62 65 72 0a`，提出同一 ID 的 `live-delivery-lf-89142117` 候選。CLI 回 pending。 |
| 獨立核准 | 協調者用 CLI `preview` 看變更差異、相同 base/current 與 `source_ref=synthetic-delivery-live-correction`。另從磁碟讀檔核對確為上述六個 bytes，才對預覽 digest `a2eb0a753071e71ba8b0da78a1ae0ab2045b42b593ba5f7756517f0d04b9d9bf` 執行 `approve`。有效版本為 `bf945db1d2201ed97d66abe1564b37ca4e06da38`。 |
| 同會話下一次交件 | 給 A 的下一項任務只說換為 violet、照有效慣例交件。A 再次 `get`，讀到新 SHA，從磁碟讀回 7 bytes `76 69 6f 6c 65 74 0a`，終端輸出 `file_exists True … single_lf True exact_match True`。首次讀新版遇唯讀衍生索引失敗；正常審查後重試成功。 |
| 獨立的新會話 B | B 只收到 mint 任務、池及本機 MCP 入口。透過官方 MCP Python SDK 1.29.0 的 ClientSession 協商 `2025-11-25`。查 `file handoff` 命中，查「交付」回空，`get` 取得同一 ID、新 SHA 與新來源。實讀新檔為 5 bytes `6d 69 6e 74 0a`，符合新版。 |
| 最終核對 | 協調者獨立從磁碟讀取 violet 和 mint，斷言分別等於 `b"violet\n"` 及 `b"mint\n"`。SHA-256 分別為 `7f0259c09c16930b3de1fb778997bf6371bd9dcf4eaceac305d1827209cbbbdb`、`bed6ea8290431fc55b1e447ed91206e9ca95df2a553a0c8a6daf51c445500192`。 |

重現時，保持 A 的上下文連續，僅由獨立擁有人核准候選。給 B 一個空的新會話，透過產品 stdio 讓它自行找出目前規則。可更換文字來排除覆述舊交件。此處驗到實際 Dot 同會話下一步及另一個 Dot 會話，接入通道分別是 CLI 與 MCP SDK。三個指定商用宿主的原生行為及自動 hook 仍依[逐項環境核對](../../docs/recheck-2026-11-28.md)判定。
