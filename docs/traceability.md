# ClaudeX 需求追蹤與判讀

需求及行號固定於 [規格基準 b84a5b008aed](https://github.com/jaylooloomi/ClaudeX/tree/b84a5b008aed45d01fd7a78094158144243ffca1)。原始分支為 `main`，驗收工作目錄為 `/workspace/scratch/89142117df97/ClaudeX`。開工依據為 2026-11-28 當次指示。公開產品庫與所有測試用記憶庫分離。

[逐項矩陣](requirements.csv) 使用 UTF-8 CSV。以 ID 查需求，以來源欄查規格段落，以對應位置及實際證據查實作和驗證。相同責任在多份規格重述時，共列來源以免重複計數。每列的驗收條件均須成立才列通過。對應位置在第一階段表示實作歸屬。宿主、網路傳輸、私人服務與 Windows 的測試各自計算，Linux 或協定測試只能提供其已實測部分的證據。


## 驗收統計

102 個追蹤項中有 92 個首版項。77 項驗收通過，1 項部分已測，14 項受阻，完全未測 0 項、已執行後仍失敗 0 項；另有 10 項後續／待定／取捨／參考。受阻列包含已有本機證據但欠缺指定環境或用量資料者；「完全未測」不重複計算受阻列。唯一部分已測列為 CASE-07，實際 Qt 互動已通過，真人版面及風格試用仍待進行。計數單位為需求追蹤列；回歸套件是另一個統計單位，39 個測試通過（9.530 秒）。[驗收報告](acceptance.md) · [回歸輸出](../acceptance/runs/regression.txt)

## 完整閱讀與來源反查

| 原文 | 已讀起訖行 | 涵蓋內容 |
|---|---|---|
| README.md | 1–41 | 產品、索引、經驗池及即時修正 |
| 01-requirements.md | 1–43 | 首版、分類、沉澱、後續及使用情境 |
| 02-architecture.md | 1–27 | 介面、選項、彈性、檢索及程式引用 |
| 03-memory-and-git.md | 1–177 | 目錄、生命週期、類型、方法、Git、決策 1–16、回饋與反思 |
| 04-integrations.md | 1–23 | 權限、設定、相容表、後備與同會話行為 |
| 05-skills-and-restore.md | 1–23 | manifest、換機流程、健康檢查 |
| 06-v1-acceptance.md | 1–58 | 端到端、後端、失敗、成效、真實宿主及未決 |
| TODO.md | 1–52 | 開工、追蹤、測試、回歸及交付 |

已以原始 Git blob 反查各來源行號。空白、Markdown 標題、程式框線、表頭及分隔符是排版結構，其意義歸入相鄰的資料列。README 的文件索引、日期、歷史規劃狀態，03 的目錄／平台舉例及 TODO 的示範列均作說明。03 的平台表有明確測試義務者另列驗收。未選 A/C 方案僅保留決策背景。具體實作位置及實際證據欄在階段驗證後更新。

## 影響實作的規格決策

- 02 第 23 行與 03 第 152 行允許實作技術取捨。首版用 Python 標準函式庫共用核心與系統 Git，以利免服務、本機可重跑驗證。
- 03 第 129–135 行採每主題一檔、檔內獨立條目 ID。02 第 26 行與 06 第 43 行要求分層查詢、索引增量與量測，更新了 03 第 21 行的直接掃描建議。
- 03 第 95–99、173–175 行以證據與範圍決定提升。06 第 4–5 行的人工流程用於一件待審候選；明確低風險修正另驗。04 第 23 行規定宿主只能提名，信任決策在核心。
- 01 第 43 行收斂工作進度的用途。03 第 41 行保留類型，但進度原件由各專案維護。03 第 162 行的系統性瓶頸發現留待後續，03 第 166–177 行及 06 指定的日間回饋和對照是首版。
- 03 第 118、123 行的非衝突合併與第 23 行的原子寫入鎖分別處理跨版本同步及單機多程序。第 133、138 行的批次同步需既有授權。
- 五評審用於難題，06 第 52 行要求驗證證據與投票的界線。規格共七份，TODO 為交付指令。05 與 06 對實際宿主和乾淨 Windows 的驗收要求持續有效。

初版矩陣共有 102 列，其中 92 列適用首版，10 列列明後續、取捨、參考或待定。狀態分為未開始、實作中、已實作未測、驗收通過、失敗、受阻、後續／不適用；部分證據不能將整列改為通過。

## 獨立回歸與補充測試

2026-11-28 重新讀取基準版本七份原始規格並核對所有列。獨立執行 `python -B -m unittest discover -s tests -v`，Linux x86_64、Python 3.12.14、Git 2.56.1，38 項全數通過（9.088 秒）。其中 MCP Python SDK 透過真正的 stdio 服務讀取同一會話修正，未使用指定圖形宿主。Git 上最初發現 URL 判斷以及工具路由變更使正常本機同步失敗，修正後重跑 Git 套件 12/12、再跑整套回歸。跨不同檔案出現相同穩定 ID 的同步衝突已加入回歸。最新版完整套件數見專案驗收報告。

另外從產品 checkout 執行下列 Python 實驗。輸入為產品公開的合成方法，命令逐項經過 CLI 外部程序。在單一臨時庫讀回 12 種類型、4 種來源、3 種 scope、版本及關聯，並驗證取代與回復。實際輸出 `PASS: 12 types, 4 sources, 3 scopes; retire, replace, read and restore.`。

```python
from copy import deepcopy
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

fixture = json.loads(Path("examples/estimate.json").read_text())["entry"]
types = ("background preference collaboration-rule judgment-principle lesson method "
         "template acceptance project-context decision progress resource").split()
sources = ["personal", "joint", "agent", "external"]
scopes = ["global", "category:work", "project:demo"]

with TemporaryDirectory() as tmp:
    root = Path(tmp, "pool")
    def cli(action, args, grant):
        p = run([sys.executable, "-B", "-m", "claudex", "--repo", str(root),
                 "--scope", grant, action, "--file", "-"], text=True,
                input=json.dumps(args), capture_output=True, check=True)
        return json.loads(p.stdout)
    cli("init", {}, "global")
    for i, kind in enumerate(types):
        entry = deepcopy(fixture)
        ident = "case-" + kind
        scope = scopes[i % len(scopes)]
        source = sources[i % len(sources)]
        entry.update(id=ident, type=kind, source_kind=source, scope=scope,
                     topic="audit", title=kind, links=["case-method"])
        if kind != "method":
            entry.pop("method")
        if source == "external":
            entry.update(source_url="https://example.org/method",
                         source_version="1", license="CC0-1.0")
        cli("propose", {"event_id": ident, "entry": entry}, scope)
        review = cli("preview", {"event_id": ident}, scope)
        approved = cli("approve", {"event_id": ident, "digest": review["digest"]}, scope)
        result = cli("get", {"id": ident}, scope)
        assert result["version"] == approved["version"]
        read = result["entry"]
        assert (read["type"], read["scope"], read["source_kind"]) == (kind, scope, source)
        assert read["links"] == ["case-method"] and read["approved_at"] and read["proposed_at"]
        if source == "external":
            assert read["license"] == "CC0-1.0" and read["source_version"] == "1"
    current_id = "case-resource"
    original = cli("get", {"id": current_id}, "project:demo")["version"]
    def review(event, value):
        cli("propose", {"event_id": event, "entry": value}, "project:demo")
        p = cli("preview", {"event_id": event}, "project:demo")
        cli("approve", {"event_id": event, "digest": p["digest"]}, "project:demo")
    review("retire-resource", dict(entry, status="superseded", why="updated fixture"))
    result = cli("search", {"query":"resource"}, "project:demo")
    assert current_id not in {r["id"] for r in result["results"]}
    replacement = dict(entry, id="replacement", body="Replacement procedure",
                       supersedes=current_id, title="Replacement resource")
    review("replace-resource", replacement)
    assert cli("get", {"id":"replacement"}, "project:demo")["entry"]["supersedes"] == current_id
    p = cli("revert-preview", {"version": original}, "project:demo")
    cli("revert", p, "project:demo")
    assert cli("get", {"id": current_id}, "project:demo")["entry"]["status"] == "active"
    print("PASS: 12 types, 4 sources, 3 scopes; retire, replace, read and restore.")
```

矩陣以「部分已測」標示有可重現子集、尚不足以通過整列的情形。已驗收線上服務或指定宿主的主張須有各自環境的證據。

## 合成舊對話的實際沉澱

於 Dot VM 的暫存新庫執行 `distill`，選定合成匯出，其三則訊息依序說明「書架編號 007 與 7 是兩筆」「預覽兩列通過，轉為整數會合併；用原字串比對並驗證」「出版年仍未決定」。讀回範圍為選定文字、漏讀附件不在輸入內，輸出來源為 `export-7b1ee8fd6f975a5edfbbeb54`。

負責接手的 Dot Agent 據此辨識成果（預覽保留兩列）、決策與理由（整數鍵會碰撞）、方法（原文字串比對並核數）、經驗（保留有前導零的書架代碼）。獨立用 Python 驗出兩個字串鍵與一個整數鍵；將方法精煉為專案限定的 `lesson` 候選，排除尚未決定的出版年。預覽查到正確來源及類型，同一範圍搜尋正式規則仍為空。這是一次人工設計、Agent 實際執行的有標準答案合成案例；各指定宿主自動捕捉與自然語言泛化能力另行驗收。

以下程式從產品 checkout 重現同一份輸入與 Agent 已經選定的候選，驗證資料流與結果。語意取捨由前述 Agent 完成。

```python
import json, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory
lines = [
    ("user", "For the synthetic book inventory, keep shelf codes as text; 007 and 7 are different shelves."),
    ("assistant", "The imported preview matched both source rows. I selected memoized string keys because integer conversion had merged those shelves. First read the field as text, then join on its exact value and verify both keys survive."),
    ("user", "Do not infer that every digit field is text. I haven't decided how to handle publication years.")
]
with TemporaryDirectory() as td:
    root = Path(td, "pool")
    export = Path(td, "fixture.json")
    export.write_text(json.dumps([{"role": a, "content": b} for a,b in lines]))
    def cli(action,args):
        p = subprocess.run([sys.executable,"-B","-m","claudex","--repo",str(root),
                            "--scope","project:reading-room",action,"--file","-"],
                           text=True,input=json.dumps(args),capture_output=True,check=True)
        return json.loads(p.stdout)
    cli("init", {})
    excerpt = cli("distill", {"sources":[str(export)]})
    print(json.dumps(excerpt, ensure_ascii=False))
    codes = ("007","7")
    assert len(set(codes)) == 2 and len({int(x) for x in codes}) == 1
    item = dict(id="preserve-shelf-codes",topic="inventory",type="lesson",
                scope="project:reading-room",source_ref=excerpt["source_ref"],
                title="Keep distinct shelf codes during inventory joins",
                body="For shelf joins, compare the source text unchanged. Check both 007 and 7 survive the import.",
                applies="shelf identifiers",excludes="publication years",
                why="Integer conversion collapses two shelf identifiers.",
                evidence="Two unique text keys, one after integer conversion; Python set check.",
                source_kind="joint")
    proposal = dict(event_id="shelf-audit",entry=item)
    assert cli("propose",proposal)["status"] == "pending"
    preview = cli("preview",{"event_id":"shelf-audit"})
    assert preview["proposal"]["source_ref"] == "export-7b1ee8fd6f975a5edfbbeb54"
    assert preview["proposal"]["type"] == "lesson"
    assert not cli("search",{"query":"shelf"})["results"]
    assert "publication years" in preview["proposal"]["excludes"]
    print("PASS: scoped lesson pending, 2 text keys vs 1 integer, unknown excluded.")
```

## 單次例外與任務交付

獨立 Dot Agent 在新的暫存合成庫建立及核准 `listing-order`，規則要求書架編號依數值排序。輸入為 `["4","20","3"]`，合成糾正為「這次目錄改按代碼文字排序；以後的書架清單照原本方式」。該 Agent 從正常 CLI 執行 `get`、用剛讀取的 base 提交 `intent=once`、按字串排序完成本次任務，再 `get` 原規則並按數值完成下一次。觀察到 `['3','4','20'] → ['20','3','4'] → ['3','4','20']`、收件狀態 `task-only`、修正前後完整條目與 commit 相等。此為知道案例目的的合成測試，未測指定宿主自動辨識率。可重跑的核心回歸在 `tests/test_pool.py`。

## Scope 專用的 MEMORY.md

使用者在記憶庫根目錄讀到的是固定入口。正式條目可能分屬不同專案；要產生含摘要、穩定 ID 與檔案定位的 `MEMORY.md`，請挑選有權存取的 scope 與新的本機目錄。以下 POSIX 範例用 `mktemp` 避免覆寫既有文件。這份清單是指定 commit 的快照。正式規則更新後可建立新的目錄重新產生；即時讀取以 `search`、`get` 為準。

```sh
view_dir=$(mktemp -d)
python -m claudex --repo "$pool" --scope global index --json '{"limit":5}' > "$view_dir/MEMORY.md"
```

已用兩個合成條目、兩種 scope 實際寫出新檔，以字串逐項比對來源正文前 120 字、可見 ID、Markdown 路徑與另一專案 ID 的排除結果。原有庫內 `MEMORY.md` 保留安裝入口；跨 scope 共用一份含私人摘要的目錄會暴露條目資料。此取捨將含摘要的檔案放在獲授權的本機目錄。

## 同日注意力續驗

公開願景提交 [cbc6114](https://github.com/jaylooloomi/ClaudeX/commit/cbc61142b87428483e8b166d25df2ec1ee74af94) 強調以實際投入及操作衡量注意力。沿 CASE-12 增加一組配對盲評，不變更原 102 列分母。15 個待完成項均已重新檢查。實際 Dot 同會話的下一次交付及新會話接手有了行為證據；跨指定宿主與真人測量仍按原門檻判定。[逐項前置條件](recheck-2026-11-28.md) · [盲評結果](../acceptance/attention/README.md)
