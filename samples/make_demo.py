"""Writes demo.pdf and demo.json. Run from the repo root: python samples/make_demo.py"""
import json
from pathlib import Path

HERE = Path(__file__).parent
PAGES = [
    ["Smart Valve Controller", "Sample requirements specification", "",
     "This short document was written for the ReqBreak demo.", "It does not describe a real product."],
    ["1. Timing", "",
     "The sensor shall respond within 5 ms.",
     "The processing unit shall finish each cycle within 8 ms.",
     "The actuator shall move the valve within 6 ms.",
     "The complete system shall respond within 20 ms."],
    ["2. Power and temperature", "",
     "The sensor shall draw at most 0.5 W.",
     "The controller shall draw at most 2500 mW.",
     "The complete system shall draw no more than 4 W.",
     "The housing temperature shall not exceed 80 degrees Celsius."],
]
# id, name, value, unit, page, line on that page, unit as written
ITEMS = [
    ("REQ-001", "sensor latency", "5", "ms", 2, 2, "ms"),
    ("REQ-002", "processing latency", "8", "ms", 2, 3, "ms"),
    ("REQ-003", "actuator latency", "6", "ms", 2, 4, "ms"),
    ("REQ-004", "system response limit", "20", "ms", 2, 5, "ms"),
    ("REQ-005", "sensor power", "0.5", "W", 3, 2, "W"),
    ("REQ-006", "controller power", "2500", "mW", 3, 3, "mW"),
    ("REQ-007", "system power limit", "4", "W", 3, 4, "W"),
    ("REQ-008", "housing temperature limit", "80", "\u00b0C", 3, 5, "degrees Celsius"),
]


def write_pdf(path):
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for lines in PAGES:
        body = "BT /F1 12 Tf 72 760 Td 24 TL " + " ".join(f"({line}) Tj T*" for line in lines) + " ET"
        objects.append(f"<< /Length {len(body)} >>\nstream\n{body}\nendstream")
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    data, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n{body}\nendobj\n"
    table = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    data += (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}"
             f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(data)}\n%%EOF\n")
    path.write_bytes(data.encode("ascii"))


def project():
    items = [{"id": i, "name": name, "kind": "limit", "op": "<=", "value": value, "unit": unit, "source": "pdf",
              "doc": "demo.pdf", "page": page, "quote": PAGES[page - 1][line], "original_value": value,
              "original_unit": written, "status": "accepted"}
             for i, name, value, unit, page, line, written in ITEMS]
    budgets = [
        {"id": "BUD-001", "name": "end-to-end response", "terms": ["REQ-001", "REQ-002", "REQ-003"],
         "limit": "REQ-004", "confirmed": True},
        {"id": "BUD-002", "name": "total power", "terms": ["REQ-005", "REQ-006"], "limit": "REQ-007",
         "confirmed": True},
    ]
    return {"schema_version": 1, "items": items, "budgets": budgets, "what_if": []}


if __name__ == "__main__":
    write_pdf(HERE / "demo.pdf")
    (HERE / "demo.json").write_text(json.dumps(project(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
