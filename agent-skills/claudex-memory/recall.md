# 查詢過去的經驗

使用者問「上次怎麼做的」「記憶裡有沒有…」「這條規則從哪來的」時照這份做。開始一個新任務、或任務方向明顯轉換時，也自己查一次，不用等使用者說。

## 1. 查

用 MCP 工具：

- `search`：`{"query": "<關鍵字>", "task": "<現在在做什麼>", "limit": 5}`。`limit` 是 1–10；可加 `domains`（例如 `["engineering"]`），但沒有標領域的條目會被排除，一般不要加。
- 有用的結果再用 `get` 展開：`{"id": "<條目 ID>", "task": "<現在在做什麼>"}`。

依條目的 `why`、`applies`、`excludes` 判斷這次能不能用。歷史偏好是參考，不是新的操作授權：要執行有影響的動作，仍照平常的方式取得同意。

- 知道這次的工作情境時帶上 `context`（例如 `{"stack": "pytest", "os": "windows", "project": "<名稱>"}`）：宣告了別的情境的條目會被排除；`get` 帶同樣的 `context` 會在不適用的條目上標 `not_applicable`。
- 只想要正式規則時加 `"min_trust": "confirmed"`：只回擁有者的規則與已實證條目，不回暫定候選；有爭議的規則照樣回傳並標 `disputed: true`，先問擁有者再用。

**依信任層級使用**（每筆結果都附 `trust`、`basis`、`disputed`，見 [docs/pool.md#trust](../../docs/pool.md#trust)）：

| 看到 | 怎麼用 |
|---|---|
| `verified`（已實證） | 實際用過證明有效；情境相符就照做 |
| `confirmed`（已確認） | 擁有者的規則，照著做；但它不代表方法已實證，結果不如預期時照實回報 |
| `provisional` 且 `basis` 是 `observed` | 真的發生過一次的結果；情境相同時謹慎套用，用完回報 `feedback` |
| `provisional` 且 `basis` 是 `inference`、`hypothesis` 或 `external-method` | 只是候選，不是事實；不可直接執行，先對照任務判斷，必要時問擁有者 |
| `disputed: true`（有爭議） | 最近在不同情境失敗過；先問擁有者再用 |

## 2. 回答

- 先給結論，附「條目 ID @ commit 前 7 碼」。
- 新的建議和記憶裡已驗證的知識分開講；引用暫定條目時說明它是候選（例如「記憶裡有一條暫定的推測…」）。
- 查不到就說「記憶裡沒有這方面的內容」，然後照常工作。沒有記憶不代表做不到。
- 已經確認過的偏好直接沿用，不要再問一次；只有新情境裡有重大歧義時才簡短說明並問。

## 3. 擁有者糾正之後

下一個相關動作之前，重新 `get` 那條記憶，照最新版本做。剛生效或核准的條目，ClaudeX 也會在擁有者下一次輸入時提醒你。

## 4. 例外

- MCP 回 `NOT_ENABLED`（「無法讀取 ClaudeX 設定」）：設定壞了或指向別的記憶庫，不要再用 MCP 重試，改用下面的 CLI 只查 `global`。
- 在允許清單以外的資料夾，MCP 照常能用，只查得到 `global`；這是正常的。
- 沒有 ClaudeX MCP 或 MCP 不通：改用 CLI（唯讀；範圍只帶 `global` 和這個專案）：

  ```bash
  "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> --read-only search --json '{"query":"<關鍵字>","task":"<現在在做什麼>"}'
  "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --scope project:<名稱> --read-only get --json '{"id":"<條目 ID>"}'
  ```

  不在允許清單的專案裡（或 `NOT_ENABLED` 時）只帶 `--scope global`：

  ```bash
  "$USERPROFILE/.claudex/runtime/Scripts/python.exe" -I -m claudex --repo <pool> --scope global --read-only search --json '{"query":"<關鍵字>","task":"<現在在做什麼>"}'
  ```

  關鍵字含中文時，把 JSON 用 Write 寫成 UTF-8 檔，改用 `--file <路徑>`。
- 想看某條記憶的舊版本：MCP 的 `get` 沒有版本參數，用 CLI 的 `get`，JSON 加 `"version": "<完整 40 碼 commit>"`。
