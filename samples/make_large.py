"""Writes drone.pdf, drone_v2.pdf and drone.json: a made-up survey drone with about 600 requirements.

Everything here is invented for tests and demos. Run from the repo root: python samples/make_large.py
"""
import json
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

# code, subsystem, [(part, grams, watts, milliseconds)]
SUBSYSTEMS = [
    ("AIR", "airframe", [("front arm", 118, 0, 0), ("rear arm", 121, 0, 0), ("centre frame", 260, 0, 0),
                         ("top shell", 96, 0, 0), ("landing gear", 142, 0, 0), ("arm hinge", 38, 0, 0)]),
    ("PRP", "propulsion system", [("front motor", 164, 82, 12), ("rear motor", 164, 82, 12), ("motor driver", 58, 6, 4),
                           ("propeller", 44, 0, 0), ("motor mount", 31, 0, 0), ("speed sensor", 9, 0.4, 3)]),
    ("PWR", "power system", [("main battery", 890, 0, 0), ("reserve battery", 120, 0, 0), ("power board", 74, 3.5, 5),
                             ("battery monitor", 12, 0.6, 20), ("voltage regulator", 26, 2.1, 1),
                             ("power switch", 14, 0.1, 8)]),
    ("FLT", "flight control", [("flight computer", 62, 7.5, 6), ("motion sensor", 11, 0.3, 2),
                               ("air pressure sensor", 6, 0.1, 9), ("compass", 7, 0.1, 10),
                               ("control loop", 0, 0, 8), ("backup controller", 41, 2.2, 11)]),
    ("NAV", "navigation", [("satellite receiver", 28, 1.1, 40), ("position filter", 0, 0, 12), ("route planner", 0, 0, 60),
                           ("obstacle sensor", 52, 4.2, 25), ("height sensor", 19, 0.9, 18), ("map store", 8, 0.4, 30)]),
    ("COM", "radio link", [("control radio", 33, 2.4, 14), ("video radio", 47, 6.8, 22), ("main antenna", 22, 0, 0),
                           ("backup antenna", 18, 0, 0), ("link encoder", 9, 1.3, 9), ("ground modem", 0, 0, 16)]),
    ("CAM", "camera payload", [("survey camera", 310, 9.5, 35), ("camera gimbal", 185, 6, 15), ("lens cover", 12, 0, 0),
                               ("image processor", 48, 8.2, 45), ("thermal camera", 96, 3.1, 30),
                               ("payload latch", 27, 0.5, 50)]),
    ("CMP", "onboard computer", [("main processor", 55, 11, 20), ("memory module", 8, 1.2, 1), ("event logger", 0, 0, 15),
                                 ("clock module", 5, 0.1, 1), ("interface board", 36, 1.9, 4), ("cooling fan", 29, 1.6, 0)]),
    ("STO", "data storage", [("image store", 16, 1.4, 25), ("flight recorder", 88, 1.1, 10), ("card reader", 11, 0.4, 12),
                             ("backup store", 14, 0.9, 25), ("file indexer", 0, 0, 30), ("encryption module", 6, 0.7, 5)]),
    ("LND", "landing system", [("landing light", 23, 3.2, 40), ("ground sensor", 17, 0.6, 12), ("touchdown switch", 6, 0.1, 5),
                               ("precision beacon", 21, 0.9, 20), ("descent planner", 0, 0, 35), ("damper", 64, 0, 0)]),
    ("SAF", "safety system", [("parachute", 240, 0, 0), ("parachute trigger", 32, 0.5, 6), ("fault monitor", 0, 0, 10),
                              ("warning horn", 38, 2.8, 30), ("status light", 9, 0.8, 15), ("geofence checker", 0, 0, 25)]),
    ("CHG", "charging system", [("charge port", 19, 0, 0), ("charge controller", 43, 1.7, 30), ("contact plate", 25, 0, 0),
                                ("temperature probe", 4, 0.1, 50), ("cell balancer", 22, 1.3, 40), ("dock latch", 36, 0.4, 60)]),
    ("GND", "ground station", [("operator display", 0, 0, 90), ("map view", 0, 0, 70), ("alert panel", 0, 0, 40),
                               ("mission editor", 0, 0, 80), ("log viewer", 0, 0, 100), ("control stick", 0, 0, 10)]),
    ("SVC", "maintenance tools", [("service port", 7, 0, 0), ("test rig", 0, 0, 0), ("update tool", 0, 0, 120),
                                  ("part catalogue", 0, 0, 95), ("wear tracker", 0, 0, 75), ("calibration tool", 0, 0, 85)]),
]
CLEAR = [
    "The {p} shall report its status to the flight recorder after every power-up.",
    "The {p} shall be marked with its part number and revision.",
    "The {p} shall reject any command that fails its integrity check.",
    "The {p} shall keep its settings when power is removed.",
    "The {p} shall pass the vibration test in annex B before release.",
    "The {p} shall have a unique serial number stored in the part catalogue.",
    "The {p} shall enter a safe state when it loses contact with the flight computer.",
]
UNCLEAR = [  # (text, the flag it must raise)
    ("The {p} shall be easy to replace in the field.", "vague"),
    ("The {p} shall start quickly after a restart.", "vague"),
    ("The {p} shall be robust against dust and rain.", "vague"),
    ("The {p} shall provide sufficient margin for later upgrades.", "vague"),
    ("The {p} shall use recycled material where possible.", "escape"),
    ("The storage life of the {p} shall be TBD.", "open"),
    ("The {p} shall log faults and shall alert the operator.", "several"),
    ("The {p} shall resist water, dust, oil, etc.", "open"),
]
# Requirements that only work if others are met: id -> (text, [ids it needs], the words that show it).
LINKED = {
    "COM-005": ("The control radio shall tell the flight computer when the radio link is lost.", [], ""),
    "PWR-022": ("The battery monitor shall send a reserve warning when the main battery reaches its reserve level.", [], ""),
    "SAF-014": ("The fault monitor shall report a fault when the flight computer does not respond in time.", ["FLT-003"], "flight computer does not respond in time"),
    "FLT-006": ("The flight computer shall start the automatic landing when the battery monitor sends a reserve warning.", ["PWR-022"], "sends a reserve warning"),
    "FLT-038": ("The backup controller shall take over when the fault monitor reports a fault.", ["SAF-014"], "fault monitor reports a fault"),
    "SAF-004": ("The parachute shall open when the backup controller fails to take over.", ["FLT-038"], "backup controller fails to take over"),
    "SAF-021": ("The warning horn shall sound when the parachute opens.", ["SAF-004"], "when the parachute opens"),
    "STO-012": ("The flight recorder shall store every fault that the fault monitor reports.", ["SAF-014"], "every fault that the fault monitor reports"),
    "GND-023": ("The log viewer shall show the faults stored in the flight recorder.", ["STO-012"], "faults stored in the flight recorder"),
    "GND-013": ("The alert panel shall show the reserve warning from the battery monitor.", ["PWR-022"], "reserve warning from the battery monitor"),
    "LND-004": ("The landing light shall switch on when the automatic landing starts.", ["FLT-006"], "when the automatic landing starts"),
    "CAM-012": ("The camera gimbal shall fold up when the automatic landing starts.", ["FLT-006"], "when the automatic landing starts"),
    "LND-011": ("The ground sensor shall tell the flight computer when the drone touches the ground.", [], ""),
    "PRP-013": ("The rear motor shall stop when the ground sensor reports that the drone touches the ground.", ["LND-011"], "ground sensor reports that the drone touches the ground"),
    "GND-018": ("The mission editor shall let the operator mark forbidden areas.", [], ""),
    "SAF-034": ("The geofence checker shall close every forbidden area that the operator marks in the mission editor.", ["GND-018"], "forbidden area that the operator marks in the mission editor"),
    "NAV-015": ("The route planner shall avoid every area that the geofence checker has closed.", ["SAF-034"], "area that the geofence checker has closed"),
    "SYS-005": (None, ["COM-005"], "when the radio link is lost"),
}
NOT_FOUND = {"SAF-014", "CAM-012"}  # the model misses these two, so they were added by hand
TO_CHECK = {"NAV-015", "SAF-034"}  # left for the visitor to accept
TIGHT = {("mass", "airframe"): 0, ("power", "camera payload"): 1.7, ("response time", "flight control"): 2,
         ("mass", "camera payload"): -8, ("power", "navigation"): 0.3, ("response time", "radio link"): 4}


def text_of(number):
    return f"{number:.1f}".rstrip("0").rstrip(".")


def specification(version=1):
    """[(chapter title, [requirement])]. A requirement has id, text, flag, name and budget role."""
    chapters, totals = [], {"mass": [], "power": []}
    clear = unclear = 0
    for code, name, parts in SUBSYSTEMS:
        rows, used = [], [0]

        def add(text, flag=None, label=None, role=None):
            used[0] += 1
            rows.append({"id": f"{code}-{used[0]:03d}", "text": text, "flag": flag, "name": label, "role": role})
        sums = {"mass": 0, "power": 0, "response time": 0}
        for part, mass, power, delay in parts:
            if mass:
                add(f"The {part} shall weigh no more than {mass} g.", None, f"{part} mass", ("mass", name))
                sums["mass"] += mass
            if power:
                shown = 9.5 if version == 2 and part == "camera gimbal" else power
                add(f"The {part} shall draw at most {text_of(shown)} W in flight.", None, f"{part} power", ("power", name))
                sums["power"] += power
            if delay:
                shown = 14 if version == 2 and part == "flight computer" else delay
                add(f"The {part} shall respond to a command within {shown} ms.", None, f"{part} response time",
                    ("response time", name))
                sums["response time"] += delay
            for _ in range(3):
                if not (version == 2 and clear in (20, 21, 90)):  # three requirements were removed
                    add(CLEAR[clear % len(CLEAR)].format(p=part))
                else:
                    used[0] += 1  # numbers of removed requirements are not used again
                clear += 1
            wording, flag = UNCLEAR[unclear % len(UNCLEAR)]
            unclear += 1
            if version == 2 and wording.startswith("The {p} shall start quickly"):
                add(f"The {part} shall start within 4 s of a restart.", None, f"{part} start time")
            else:
                add(wording.format(p=part), flag)
        for kind, unit, verb in (("mass", "g", "not exceed"), ("power", "W", "not exceed"), ("response time", "ms", "not exceed")):
            if sum(1 for r in rows if r["role"] == (kind, name)) > 1:
                spare = TIGHT.get((kind, name), round(sums[kind] * (0.06 + 0.03 * (len(name) % 5)), 1 if kind == "power" else 0))
                limit = text_of(sums[kind] + spare)
                add(f"The total {kind} of the {name} shall {verb} {limit} {unit}.", None, f"total {name} {kind}",
                    ("limit", kind, name))
                if kind in totals:
                    totals[kind].append(float(limit))
        if version == 2:
            add(f"The {name} shall be recorded in the maintenance plan.")
        chapters.append((name.capitalize(), rows))
    whole = [{"id": "SYS-001", "text": f"The complete drone shall have a take-off mass of at most {text_of((sum(totals['mass']) + 90) / 1000 + 0.05)} kg.",
              "flag": None, "name": "complete drone mass", "role": ("limit", "mass", "drone")},
             {"id": "SYS-002", "text": f"The complete drone shall draw at most {text_of(sum(totals['power']) + 14)} W in flight.",
              "flag": None, "name": "complete drone power", "role": ("limit", "power", "drone")},
             {"id": "SYS-003", "text": "The complete drone shall stay in the air for at least 38 minutes with a full battery.",
              "flag": None, "name": "flight time", "role": None},
             {"id": "SYS-004", "text": "The complete drone shall stay in the air for at least 45 minutes with a full battery.",
              "flag": None, "name": "flight time", "role": None},
             {"id": "SYS-005", "text": "The drone shall land by itself when the radio link is lost for 10 seconds.",
              "flag": None, "name": "radio loss before landing", "role": None}]
    chapters = [("Complete drone", whole), *chapters]
    for row in (r for _, rows in chapters for r in rows):
        if row["id"] in LINKED and LINKED[row["id"]][0]:
            row["text"] = LINKED[row["id"]][0]
    return chapters


def write_pdf(path, version):
    lines = ["Survey drone", "System requirements specification", f"Issue {version}", "",
             "This document was invented for the ReqBreak demo. It does not describe a real product."]
    pages, page = [lines], []
    for number, (title, rows) in enumerate(specification(version), 1):
        block = [f"{number}. {title}", ""]
        for row in rows:
            wrapped = textwrap.wrap(f"{row['id']} {row['text']}", 84)
            if len(page) + len(block) + len(wrapped) > 34:
                pages.append(page + block)
                page, block = [], []
            block += wrapped
        page += [*block, ""]
    pages.append(page)
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    kids = []
    for number, rows in enumerate(pages, 1):
        rows = ["Survey drone, system requirements specification", *rows] + [f"Page {number} of {len(pages)}"]
        body = "BT /F1 11 Tf 60 790 Td 20 TL " + " ".join(
            "({}) Tj T*".format(r.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")) for r in rows) + " ET"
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


def project(pdf):
    """Read the PDF with the real reader, then add names, budgets and a few items left to review."""
    from reqbreak.extract.document import group_statements, read_document
    from reqbreak.schema import Budget, Link, Project
    statements, items, sections, titles = read_document(pdf.read_bytes(), pdf.name)
    groups = group_statements(statements, sections, titles)
    rows = {r["id"]: r for _, rows in specification() for r in rows}
    ref = {s.id: s.ref for s in statements}
    parts, limits = {}, {}
    for item in items:
        row = rows[ref[item.statement]]
        item.name = row["name"] or item.name
        item.status = "suggested" if row["id"][:3] in ("SVC", "GND") else "accepted"
        if item.status == "accepted" and row["role"]:
            if row["role"][0] == "limit":
                limits[row["role"][1:]] = item.id
                if row["role"][2] != "drone":
                    parts.setdefault((row["role"][1], "drone"), []).append(item.id)
            else:
                parts.setdefault(row["role"], []).append(item.id)
    budgets = [Budget(id=f"BUD-{n:03d}", name=f"{name.capitalize()} {kind}", terms=parts[kind, name], limit=limit,
                      confirmed=True) for n, ((kind, name), limit) in enumerate(limits.items(), 1) if (kind, name) in parts]
    at = {s.ref: s.id for s in statements}
    links = [Link(a=at[a], b=at[b], kind="depends", quote=quote, found_by="person" if a in NOT_FOUND else "model", status="suggested" if a in TO_CHECK else "accepted")
             for a, (_, needs, quote) in LINKED.items() for b in needs]
    return Project(items=items, budgets=budgets, statements=statements, groups=groups, links=links)


if __name__ == "__main__":
    write_pdf(HERE / "drone.pdf", 1)
    write_pdf(HERE / "drone_v2.pdf", 2)
    text = json.dumps(project(HERE / "drone.pdf").model_dump(), separators=(",", ":"), ensure_ascii=False)
    (HERE / "drone.json").write_text(text + "\n", encoding="utf-8", newline="\n")
