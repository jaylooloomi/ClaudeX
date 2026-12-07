# Goal 驗收（2026-12-07）

依[擁有者決定 2026-12-07](../../docs/owner-decisions-2026-12-07.md) 條件 4，Goal 驗收（[對照文件](../../docs/goal-2026-12-07-mapping.md)第 7 節 G-01～G-08）只在**獨立的 Goal 驗收庫**進行。正式私人記憶庫（`hooks.json` 指向的庫）、`%USERPROFILE%\.neuron-hands`、`%USERPROFILE%\.claude` 與 `D:/claudex-m1` 都不會被當成驗收庫，也不會被寫入。07 S1–S4 與原驗收標準全部保留，本驗收不取代它們。

## 執行合成部分

```sh
python -B acceptance/goal/run.py
```

- 預設在系統暫存資料夾建一個新的驗收庫，跑完即刪。要保留時加 `--pool <新的空資料夾> --keep`；資料夾必須是新的或空的，與正式庫或上述資料夾重疊時拒絕（結束碼 2）。
- 紀錄存成 `runs/goal-<UTC 時間>.json`（`--record` 可改路徑），同時印在 stdout。沒有案例失敗時結束碼 0。案例狀態有 `passed`、`partial`（檢查都過，但通過條件有一部分程式沒做到，例如 G-04 直接送出的摘要程式不擋；不算通過，`summary.partial` 另計）、`failed`、`not-run`。
- 每案記錄檢查項目、結果與證據層級；另有條件 3、4 的檢查（`conditions`）。

## 證據層級

這個腳本執行的每一案都是 **synthetic（合成）**：對話紀錄是合成的，提煉模型是固定回答的假模型，擁有者步驟是模擬的，第二個 Agent 是另一個 MCP 程序。它**不是**真實宿主或真人實測，通過也**不代表** v1 完成。G-08（有／無 Agents Neuron Hands 對照）不執行任何東西，標 `not-run`。

真實宿主部分、G-08 的協定與擁有者最小步驟見 [docs/goal-acceptance.md](../../docs/goal-acceptance.md)；各列證據層級見 [docs/goal-acceptance.csv](../../docs/goal-acceptance.csv)。
