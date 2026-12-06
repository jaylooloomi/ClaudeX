"""Stdlib-only term normalization for structured retrieval (owner condition 5, C-11; docs/pool.md#context).

Light stemming and a small zh/en map of common work terms, so a Chinese query finds an English entry, a paraphrase
finds the same practice, and an exclusion phrase matches a reworded task. No embeddings, no network. This is the
minimum the Goal acceptance set needed (tests/test_goal_retrieval.py); it is not the deferred semantic search
(FUT-02). Terms outside the map rely on an entry's bilingual tags.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_CJK = r"㐀-鿿豈-﫿"
_TOKEN = re.compile(fr"[{_CJK}]+|[^\W_]+", re.UNICODE)
_HAN = re.compile(fr"[{_CJK}]+")
PREFIX = "~"
MAX_HAN_WORD = 4

# concept: words in English, Traditional and Simplified Chinese. A concept listed in ALSO is implied as well.
GROUPS = {
    "verify": "verify verifies verified verifying verification validate validates validated validation check checks "
              "checked checking 驗證 验证 檢查 检查 核對 核对 確認 确认 檢驗 检验",
    "test": "test tests tested testing 測試 测试 單元測試 单元测试 單測 单测",
    "pytest": "pytest", "unittest": "unittest",
    "run": "run runs ran running execute executes executed executing 跑 執行 执行 運行 运行",
    "edit": "edit edits edited editing change changes changed changing modify modifies modified modifying "
            "modification 修改 改動 改动 編輯 编辑 變更 变更 更改",
    "done": "done finish finished finishing complete completed completion 完成 做完 結束 结束 收尾 完工",
    "report": "report reports reported reporting say says saying said tell tells telling told claim claims "
              "claimed claiming announce 回報 回报 報告 报告 宣稱 宣称 告訴 告诉 宣告",
    "before": "before prior 之前 以前 前先 先 事前",
    "after": "after afterwards 之後 之后 以後 以后 事後 事后",
    "not": "not no never without 不要 不用 不必 不需要 不需 無需 无需 別 别 勿 不 沒有 没有 免",
    "skip": "skip skips skipped skipping 跳過 跳过 略過 略过 省略",
    "commit": "commit commits committed committing 提交",
    "push": "push pushes pushed pushing 推送",
    "merge": "merge merges merged merging 合併 合并",
    "branch": "branch branches 分支",
    "fail": "fail fails failed failing failure failures 失敗 失败",
    "error": "error errors exception exceptions 錯誤 错误 報錯 报错 異常 异常 例外",
    "fix": "fix fixes fixed fixing repair repaired 修復 修复 修正 修好",
    "deploy": "deploy deploys deployed deploying deployment release releases released 部署 發布 发布 上線 上线",
    "install": "install installs installed installing installation 安裝 安装",
    "config": "config configs configuration configure configured setting settings 設定 设定 配置 設置 设置",
    "file": "file files 檔案 档案",
    "doc": "doc docs document documents documentation 文件 文檔 文档",
    "directory": "directory directories folder folders 目錄 目录 資料夾 文件夹",
    "path": "path paths 路徑 路径",
    "code": "code 程式碼 程式 代碼 代码 源碼 源码",
    "database": "database databases db 資料庫 数据库",
    "review": "review reviews reviewed reviewing 審查 审查 審核 审核 檢視 检视",
    "build": "build builds built building compile compiled compiling 建置 構建 构建 編譯 编译",
    "package": "package packages dependency dependencies 套件 依賴 依赖 相依",
    "memory": "memory memories 記憶 记忆",
    "experience": "experience experiences 經驗 经验",
    "rule": "rule rules 規則 规则",
    "project": "project projects 專案 项目 項目",
    "task": "task tasks 任務 任务",
    "output": "output outputs 輸出 输出 產物 产物",
    "input": "input inputs 輸入 输入",
    "owner": "owner user users 擁有者 使用者 用戶 用户",
    "ask": "ask asks asked asking request requested 要求 請求 请求",
    "explicit": "explicit explicitly 明確 明确 明說 明说",
    "log": "log logs 日誌 日志",
    "delete": "delete deletes deleted deleting remove removes removed removing 刪除 删除 移除",
    "create": "create creates created creating 建立 新增 創建 创建",
    "write": "write writes wrote writing written 撰寫 撰写 寫 写",
    "read": "read reads reading 讀取 读取 閱讀 阅读 讀 读",
    "different": "different differ differs 不同", "frontend": "frontend 前端", "backend": "backend 後端 后端",
    "suite": "suite suites 套組",
    "message": "message messages 訊息 讯息 消息",
    "update": "update updates updated updating upgrade upgraded 更新 升級 升级",
    "result": "result results 結果 结果",
}
ALSO = {"test": ("verify",), "pytest": ("test", "verify"), "unittest": ("test", "verify")}
# Words that carry no retrieval meaning; dropped from both sides.
STOP = set("""a an the to of in on for and or is are was were be been being am i me my we our us you your it its this
that these those should would could can will shall may might must do does did how what when where which who whom
why with as at by from about into than then so just only also please time times here there some any all each every
if but up out over again more most very own same such too yet still once one get gets got let lets
這次 这次 這個 这个 那個 那个 怎麼 怎么 如何 應該 应该 我 你 他 她 我們 我们 的 了 在 是 要 請 请 把 再 就 也 都 和 與
与 時 时 一下 時候 时候 這 这 那 呢 嗎 吗 會 会 能 可以 該 该 次 個 个 之 嗎 吧 啊 喔 一次 這樣 这样""".split())
# In an exclusion phrase, who states the condition is not the condition ("the owner says not to run tests").
EXCLUDE_STOP = {"owner", "report", "ask", "explicit"}

_WORDS = {}
for _concept, _words in GROUPS.items():
    for _word in _words.split():
        _WORDS[_word] = (_concept, *ALSO.get(_concept, ()))
_HAN_WORDS = {w: c for w, c in _WORDS.items() if _HAN.fullmatch(w)}
_HAN_STOP = {w for w in STOP if _HAN.fullmatch(w)}


def stem(word):
    """A light English stem; leaves non-ASCII and short words alone."""
    if len(word) <= 3 or not word.isascii() or not word.isalpha():
        return word
    for suffix, keep in (("ies", "y"), ("ied", "y"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"), ("shes", "sh")):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            return word[:-len(suffix)] + keep
    for suffix, least in (("ing", 6), ("ed", 5)):
        if word.endswith(suffix) and len(word) >= least:
            word = word[:-len(suffix)]
            if len(word) > 2 and word[-1] == word[-2] and word[-1] not in "lsz":
                word = word[:-1]
            break
    else:
        if word.endswith("s") and not word.endswith(("ss", "us", "is")):
            word = word[:-1]
    if len(word) >= 4 and word.endswith("e") and not word.endswith("ee"):
        word = word[:-1]
    return word


@lru_cache(maxsize=65536)
def _latin(word):
    if word in STOP:
        return None
    found = _WORDS.get(word) or _WORDS.get(stem(word))
    return frozenset(PREFIX + c for c in found) if found else frozenset({PREFIX + stem(word)})


@lru_cache(maxsize=16384)
def _han(run):
    """Longest-match scan: mapped work terms become concepts; other characters stay as raw bigram groups."""
    out, pending, i = [], "", 0

    def flush():
        if pending:
            grams = {pending[n:n + 2] for n in range(len(pending) - 1)} or {pending}
            out.append(frozenset(grams))

    while i < len(run):
        for size in range(min(MAX_HAN_WORD, len(run) - i), 0, -1):
            piece = run[i:i + size]
            if piece in _HAN_WORDS or piece in _HAN_STOP:
                break
        else:
            pending += run[i]
            i += 1
            continue
        flush()
        pending = ""
        if piece in _HAN_WORDS:
            out.append(frozenset(PREFIX + c for c in _HAN_WORDS[piece]))
        i += size
    flush()
    return tuple(out)


def positions(text):
    """The text as an ordered list of positions; each is a set of concepts (prefixed) or raw Han bigrams."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    folded = re.sub(r"n['’]t\b", " not", folded.replace("cannot", "can not"))
    out = []
    for token in _TOKEN.findall(folded):
        if _HAN.fullmatch(token):
            out.extend(_han(token))
        else:
            found = _latin(token)
            if found:
                out.append(found)
    return out


def terms(text):
    """Distinct concept terms in first-occurrence order, for the search index and the query. They carry no prefix,
    so a concept equal to a plain word (inspect, test) shares its index row instead of adding one."""
    seen = {}
    for position in positions(text):
        seen.update(dict.fromkeys(sorted(t[1:] for t in position if t.startswith(PREFIX))))
    return list(seen)


def phrases(excludes):
    """An exclusion text as phrases of two or more positions; one-word phrases stay with the literal match."""
    found = []
    for part in re.split(r"[,;，；、\n]+", excludes):
        phrase = [p for p in positions(part) if not p <= {PREFIX + c for c in EXCLUDE_STOP}]
        if len(phrase) >= 2:
            found.append(phrase)
    return found


def encode(found):
    """phrases() as stored in the index: one phrase per line, positions by space, alternatives by |."""
    return "\n".join(" ".join("|".join(sorted(p)) for p in phrase) for phrase in found)


def decode(text):
    return [[frozenset(p.split("|")) for p in line.split(" ")] for line in text.split("\n") if line]


def follows(phrase, task):
    """Each phrase position matches a later task position, in order, within a short window, so a negation or
    qualifier elsewhere in the task does not exclude (guards against false exclusion)."""
    window = len(phrase) + 3
    for start, position in enumerate(task):
        if not position & phrase[0]:
            continue
        at, matched = start, 1
        while matched < len(phrase):
            at += 1
            if at >= len(task) or at - start >= window:
                break
            if task[at] & phrase[matched]:
                matched += 1
        if matched == len(phrase):
            return True
    return False
