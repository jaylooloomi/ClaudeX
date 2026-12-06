# 查詢過去的經驗

使用者問「上次怎麼做的」「記憶裡有沒有…」「這條規則從哪來的」時照這份做。開始一個新任務、或任務方向明顯轉換時，也自己查一次，不用等使用者說。

## 1. 查

用 MCP 工具：

- `search`：`{"query": "<關鍵字>", "task": "<現在在做什麼>", "limit": 5}`。`limit` 是 1–10；可加 `domains`（例如 `["engineering"]`），但沒有標領域的條目會被排除，一般不要加。
- 有用的結果再用 `get` 展開：`{"id": "<條目 ID>", "task": "<現在在做什麼>"}`。

依條目的 `why`、`applies`、`excludes` 判斷這次能不能用。歷史偏好是參考，不是新的操作授權：要執行有影響的動作，仍照平常的方式取得同意。

## 2. 回答

- 先給結論，附「條目 ID @ commit 前 7 碼」。
- 新的建議和記憶裡已驗證的知識分開講。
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
