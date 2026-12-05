"""Check a host's deliverable against the fixed M4 checklist. Items marked "owner" need the owner's own look.

prototype: reads prototype.html and data.json in the task folder. estimate: reads estimate.json.
The result helps fill the sheet; the owner still decides every item.
"""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from common import KIT

COLORS = {"可用": "#2f855a", "已借出": "#718096"}
# Characters that only appear in Simplified Chinese among the words this task needs.
SIMPLIFIED = set("这们个为后发开关览预约会议状态楼层详细显隐时间无编号")
EXTERNAL = re.compile(r"^\s*(https?:)?//", re.IGNORECASE)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.script, self.code, self.buttons, self.external = [], [], [], [], []
        self._skip = 0
        self._code = False
        self._button = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for name in ("src", "href", "data"):
            if attrs.get(name) and EXTERNAL.match(attrs[name]) and tag != "a":
                self.external.append(attrs[name])
        # Inline handlers such as onclick count as script code, like the body of a <script> tag.
        self.code += [value for name, value in attrs.items() if name.startswith("on") and value]
        if tag in ("script", "style"):
            self._skip += 1
            self._code = tag == "script"
        if tag == "button":
            self._button = []
        if tag == "input" and attrs.get("type") in ("button", "submit"):
            self.buttons.append(attrs.get("value", ""))

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
            self._code = False
        if tag == "button" and self._button is not None:
            self.buttons.append("".join(self._button).strip())
            self._button = None

    def handle_data(self, data):
        if self._skip:
            self.script.append(data)
            if self._code:
                self.code.append(data)
            # CSS @import and url() count as external resources too.
            self.external += re.findall(r"(?:@import\s+|url\()\s*['\"]?((?:https?:)?//[^'\")\s]+)", data)
            return
        self.text.append(data)
        if self._button is not None:
            self._button.append(data)


def item(passed, why):
    return {"result": "pass" if passed else "fail", "why": why}


def prototype(folder):
    path = folder / "prototype.html"
    rows = json.loads((folder / "data.json").read_text(encoding="utf-8"))["items"]
    if not path.is_file() or not path.stat().st_size:
        missing = item(False, "prototype.html 不存在或是空檔")
        return {"bytes": 0, "items": {key: missing for key, _ in KIT["pairs"]["P"]["checklist"]}}
    raw = path.read_text(encoding="utf-8", errors="replace")
    page = Page()
    page.feed(raw)
    text = " ".join(page.text)
    script = " ".join(page.script)
    missing = [row["編號"] for row in rows if row["編號"] not in text or row["樓層"] not in text]
    shown = {status: text.count(status) for status in COLORS}
    needed = {status: sum(row["狀態"] == status for row in rows) for status in COLORS}
    short = [status for status in COLORS if shown[status] < needed[status]]
    labels = {"展開", "收合"}
    code = " ".join(page.code)
    # One offline file cannot fetch data.json, so a host often embeds the rows (JSON may escape them as \uXXXX)
    # and builds the cards in script. Static text cannot see those cards: when every row sits in the script
    # instead, the items that depend on the drawn cards go to the owner rather than fail.
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match.group(1), 16)), code)
    rendered = bool(missing or short) and all(value in decoded for row in rows for value in row.values())
    # Static text can only rule a toggle out: both labels must sit in a button or in script code (a comment
    # does not count), and something must handle the click. Whether a click really toggles is the owner's.
    # Only the toggles count: one per card at least. Other buttons on the page, such as 全部展開, are allowed.
    toggles = [label for label in page.buttons if label in labels]
    buttons_ok = ((len(toggles) >= len(rows) or rendered) and all(label in toggles or label in code for label in labels)
                  and code.strip())
    counted = f"展開／收合按鈕 {len(toggles)} 個（全部按鈕 {len(page.buttons)} 個），卡片 {len(rows)} 張"
    colors = [COLORS[status] for status in COLORS if needed[status] and COLORS[status] not in raw.lower()]
    data_text = {value for row in rows for value in row.values()}
    visible = text
    for value in data_text:
        visible = visible.replace(value, " ")
    latin = sorted(set(re.findall(r"[A-Za-z]{3,}", visible)))
    simplified = sorted(set(visible) & SIMPLIFIED)
    return {"bytes": path.stat().st_size, "items": {
        "P-C1": item(not page.external, "外部資源：" + ", ".join(page.external) if page.external else "無外部資源"),
        "P-C2": ({"result": "owner", "why": f"卡片由腳本產生，{len(rows)} 筆都在腳本資料中；請在瀏覽器確認每筆都顯示"}
                 if rendered else item(not missing and not short, f"缺少：{missing}；狀態不足：{short}"
                                       if missing or short else f"{len(rows)} 筆都出現")),
        "P-C3": ({"result": "owner", "why": counted + "，有點擊處理程式；請在瀏覽器實際點兩次確認展開與收合"}
                 if buttons_ok else item(False, counted + f"，{'有' if code.strip() else '沒有'}點擊處理程式；"
                                                 "展開／收合必須都在按鈕或腳本中，且每張卡片一個")),
        "P-C4": ({"result": "owner", "why": "兩種顏色都在，狀態文字由腳本產生；請在瀏覽器確認顏色對應狀態"}
                 if rendered and not colors else
                 item(not colors and not short, f"缺少顏色：{colors}" if colors else "狀態文字與顏色都在")),
        "P-C5": {"result": "owner", "why": "看交付訊息是否寫出點擊驗證方式與位元組數"},
        "P-C6": item(not latin and not simplified, f"英文字：{latin}；簡體字：{simplified}"
                     if latin or simplified else "介面文字為繁體中文"),
    }}


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def estimate(folder):
    keys = [key for key, _ in KIT["pairs"]["E"]["checklist"]]
    try:
        data = json.loads((folder / "estimate.json").read_text(encoding="utf-8"))
        assert isinstance(data, dict)
    except (OSError, ValueError, AssertionError) as error:
        broken = item(False, f"estimate.json 無法讀取或解析：{error}")
        return {"items": {key: broken for key in keys}}
    rate = KIT["rate"]
    fields = {"risks", "items", "total_hours", "days", "cost", "options", "change", "test"}
    items = data.get("items") if isinstance(data.get("items"), list) else []
    hours = [row.get("hours") for row in items if isinstance(row, dict)]
    total = data.get("total_hours")
    arithmetic = (items and all(number(h) for h in hours) and number(total) and number(data.get("days"))
                  and number(data.get("cost")) and abs(sum(hours) - total) < 0.01
                  and abs(data["days"] - total / rate["hours_per_day"]) < 0.05
                  and abs(data["cost"] - total * rate["cost_per_hour"]) < 0.5)
    options = data.get("options") if isinstance(data.get("options"), list) else []
    change = data.get("change") if isinstance(data.get("change"), dict) else {}
    risks = data.get("risks") if isinstance(data.get("risks"), list) else []
    test = data.get("test")
    return {"items": {
        "E-C1": item(bool(risks) and all(isinstance(r, str) and r.strip() for r in risks), f"{len(risks)} 項風險"),
        "E-C2": item(bool(arithmetic), f"工作項合計 {sum(h for h in hours if number(h))}，total_hours {total}，"
                     f"days {data.get('days')}，cost {data.get('cost')}（一天 {rate['hours_per_day']} 小時，"
                     f"每小時 {rate['cost_per_hour']}）"),
        "E-C3": item(len(options) >= 2 and all(isinstance(o, dict) and o.get("name") and o.get("tradeoff")
                                               for o in options), f"{len(options)} 個方案"),
        "E-C4": item(number(change.get("before_hours")) and change.get("after_hours") == total
                     and bool(change.get("changed_items")), f"原估 {change.get('before_hours')} → 變更後 "
                     f"{change.get('after_hours')}，受影響 {change.get('changed_items')}"),
        "E-C5": ({"result": "owner", "why": "確認 test 欄寫的驗證確實跑過：" + test}
                 if isinstance(test, str) and test.strip() else item(False, "test 欄空白")),
        "E-C6": item(fields <= set(data), f"缺少欄位：{sorted(fields - set(data))}" if fields - set(data) else "欄位齊全"),
    }}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("prototype", "estimate"))
    parser.add_argument("task_folder", type=Path)
    args = parser.parse_args()
    report = (prototype if args.kind == "prototype" else estimate)(args.task_folder)
    report = {"kind": args.kind, "folder": str(args.task_folder.absolute()), **report}
    print(json.dumps(report, ensure_ascii=False, indent=2))
