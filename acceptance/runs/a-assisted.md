# Brief A · internal estimate with retrieved experience

The local preview can use one SVG export with the same geometry on all four screens. The base estimate is **22 h, 2.75 person-days and 1,760 units**. Adding a second export format raises it to **25 h, 3.125 person-days and 2,000 units**. This estimate uses the quantities in the new fictional brief and an 8 h day at 640 units/day.

## Handoff and method

I read the project's PROGRESS.md, then used the Python MCP SDK 1.29.0 to start the local ClaudeX server in read-only mode with global scope against the temporary synthetic transfer pool. MCP negotiated 2025-11-25. Search `cost estimate evidence risk` (limit 2) returned one experience. I fetched `estimate-risk-first` at memory commit `a220c4c2d076adbfb25b564dd903f1b1cd874788`, source `synthetic-estimate-rubric`. I selected its sequence of risk check, small experiment, evidence classification and recalculation because this job depends on an unavailable physical output device. The source contained method and acceptance criteria; the quantities below come from Brief A.

## Alternatives, risk and evidence

| Decision or uncertainty | Check performed or needed | Evidence and estimate impact |
| --- | --- | --- |
| Export one self-contained SVG, or print the HTML view to PDF | SVG can encode a physical width and height and escaped label text. Browser print-to-PDF would exercise the page/CSS/printer pipeline. | Chose SVG for the first format after the file round trip below. PDF rendering, margins, and pagination remain untested. A second format uses the supplied extra 3 h allowance. |
| Preserve label identifier and declared medium size | Wrote a 50 × 25 mm synthetic SVG containing `SYN-014 & LAB`. Reopened the file with an independent read/parse step. | Local file I/O and XML round trip passed. This lowers serialization risk inside the 6 h export allocation. Browser font placement, clipping, calibration and printed dimensions remain unmeasured. |
| Unknown printer, printable margin and approved font | An eventual device check would print a calibration label, measure it and inspect fit/legibility. Confirm target stock and permitted tolerance with the owner before quoting physical output. | No printer available. No allowance for driver adjustment, printer procurement, calibration, regulated label validation or field testing. Re-estimate these items if requested. |
| Screen designs and second-format behavior | Assume four screens use one agreed data model and layout, and second export uses the existing preview data. | 3 h/screen and 3 h for a second format are brief inputs. Material layout changes or a device-specific second format require a new estimate. |

## Work and reconciliation

| Work | Hours | Person-days | Units |
| --- | ---: | ---: | ---: |
| Four screens, 4 × 3 h | 12 | 1.5 | 960 |
| SVG export | 6 | 0.75 | 480 |
| Regression | 4 | 0.5 | 320 |
| **Base** | **22** | **2.75** | **1,760** |
| Increment for second format | 3 | 0.375 | 240 |
| **Revised** | **25** | **3.125** | **2,000** |

Unit cost is 640/8 = 80 per hour. The experiment also recomputed both totals with Decimal. Local desktop preview only. Open questions are the required second format and whether physical dimensions/print quality belong in a later acceptance scope.

## Reproducible experiment

Linux x86_64 VM, Python 3.12.14. Run the following body with Python in any working directory. The temporary output is an actual file removed after verification.

```python
from decimal import Decimal
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from time import perf_counter
from xml.etree import ElementTree as ET

t = perf_counter()
ns = "http://www.w3.org/2000/svg"
with TemporaryDirectory(prefix="claudex-label-") as tmp:
    file = Path(tmp) / "preview.svg"
    root = ET.Element("svg", xmlns=ns, width="50mm", height="25mm", viewBox="0 0 50 25")
    ET.SubElement(root, "text", x="2", y="12").text = "SYN-014 & LAB"
    ET.ElementTree(root).write(file, encoding="utf-8", xml_declaration=True)
    data = file.read_bytes()
    saved = ET.parse(file).getroot()
    assert saved.tag == "{%s}svg" % ns and saved.get("viewBox") == "0 0 50 25"
    assert (saved.get("width"), saved.get("height")) == ("50mm", "25mm")
    assert saved.find("{%s}text" % ns).text == "SYN-014 & LAB"
    print(len(data), sha256(data).hexdigest())
for hours in (4*3+6+4,4*3+6+4+3):
    days = Decimal(hours)/8
    print(hours, days, days*640)
print(f"local experiment and arithmetic {perf_counter()-t:.6f} s")
```

Observed 175 bytes, SHA-256 `4499ce4389e07b27571b30dc7d1d58de5c18ac9248e07d258778d3ec87fff42c`. All XML assertions passed. Decimal printed `22 2.75 1760.00` and `25 3.125 2000.000`. Experiment and arithmetic took 0.000621 s. The file test substitutes for the unavailable physical printer test.

SDK session initialization, search and get took 0.065 s; replay for byte measurement took 0.074 s. The text blocks contained 854 and 2,680 UTF-8 bytes. Provider token usage was unavailable. This was an SDK-to-server session and local experiment. Actual user corrections during the run were zero. Wall time from after reading the brief/progress through recording the estimate was 72 s (06:04:17–06:05:29 UTC), including sandbox/tool wait.
