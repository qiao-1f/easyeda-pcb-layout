"""Read-only EasyEDA Pro 4.1.x .esch2 check for local wire geometry.

Only real LINE segments belonging to a WIRE count. Matching names never join
paths. This is geometric evidence, not an ERC, netlist or legibility check.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def read_sheet(path):
    """Resolve edits and tombstones inside each embedded document separately."""
    docs = {}
    current = None
    with path.open(encoding="utf-8-sig") as source:
        for num, raw in enumerate(source, 1):
            if not raw.strip():
                continue
            head, sep, body = raw.rstrip("\r\n").partition("||")
            if not sep:
                raise ValueError(f"{path}:{num}: expected .esch2 header||body")
            meta = json.loads(head)
            kind = meta["type"]
            body = body.removesuffix("|")
            if kind == "DOCHEAD":
                info = json.loads(body)
                doc = info["docType"]
                current = None
                if doc in ("SYMBOL", "SCH_PAGE"):
                    current = docs.setdefault((doc, info["uuid"]), defaultdict(dict))
            elif current is not None and kind in ("COMPONENT", "PIN", "ATTR", "WIRE", "LINE"):
                key = meta["id"]
                value = json.loads(body) if body else None
                if value is None:
                    current[kind].pop(key, None)
                else:
                    current[kind][key] = value
    pages = [(uid, rows) for (doc, uid), rows in docs.items() if doc == "SCH_PAGE"]
    if len(pages) != 1:
        raise ValueError(f"{path}: expected one SCH_PAGE, got {len(pages)}")
    symbols = {uid: rows for (doc, uid), rows in docs.items() if doc == "SYMBOL"}
    return pages[0][0], pages[0][1], symbols


def attributes(rows):
    attrs = defaultdict(dict)
    for item in rows["ATTR"].values():
        attrs[item.get("parentId")][item["key"]] = item.get("value")
    return attrs


def point(row, xkey="x", ykey="y"):
    if row.get("yAxisDirection", "up") != "up":
        raise ValueError("unsupported yAxisDirection")
    return float(row[xkey]), float(row[ykey])


def pin_positions(sheet, symbols, attrs):
    """Pin origin is the contact. Rotate locally, then negate X if mirrored."""
    catalog = {uid: attributes(s) for uid, s in symbols.items()}
    refs, unknown, pins = set(), [], {}
    for cid, comp in sheet["COMPONENT"].items():
        ref = attrs[cid].get("Designator")
        if not ref:  # Frame, power flags and other unnumbered symbols.
            continue
        refs.add(ref)
        uid = attrs[cid].get("Symbol")
        angle = comp.get("rotation", 0) % 360
        if uid not in symbols or angle not in (0, 90, 180, 270):
            unknown.append(ref)
            continue
        cx, cy = point(comp)
        found = False
        for pid, pin in symbols[uid]["PIN"].items():
            if pin.get("partId") != comp.get("partId"):
                continue
            number = catalog[uid][pid].get("Pin Number")
            if number is None or not str(number):
                unknown.append(f"{ref} (pin {pid})")
                continue
            found = True
            x, y = point(pin)
            u, v = ((x, y), (-y, x), (-x, -y), (y, -x))[int(angle // 90)]
            name = f"{ref}.{number}"
            if name in pins:
                raise ValueError(f"ambiguous pin {name}")
            pins[name] = (cx - u if comp.get("isMirror") else cx + u, cy + v)
        if not found:
            unknown.append(ref)
    return refs, pins, sorted(set(unknown))


def touches(pt, segment):
    (x, y), ((ax, ay), (bx, by)) = pt, segment
    if not (min(ax, bx) <= x <= max(ax, bx) and min(ay, by) <= y <= max(ay, by)):
        return False
    return abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) <= 1e-7


def connected_paths(segments):
    """Shared endpoint, overlap or T only. Do not infer junctions at X crossings."""
    parent = list(range(len(segments)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (a, b) in enumerate(segments):
        for j in range(i):
            c, d = segments[j]
            if (touches(a, (c, d)) or touches(b, (c, d)) or
                    touches(c, (a, b)) or touches(d, (a, b))):
                parent[root(i)] = root(j)
    return [root(i) for i in range(len(segments))]


def analyze(path, all_pins):
    uuid, sheet, symbols = read_sheet(path)
    attrs = attributes(sheet)
    refs, pins, unknown = pin_positions(sheet, symbols, attrs)
    groups, segments = [], []
    for line in sheet["LINE"].values():
        group = line.get("lineGroup")
        if group not in sheet["WIRE"]:
            continue  # Exclude drawing borders and unrelated graphics.
        a, b = point(line, "startX", "startY"), point(line, "endX", "endY")
        if a != b:
            groups.append(group)
            segments.append((a, b))
    unused = set(sheet["WIRE"]).difference(groups)
    roots = connected_paths(segments)
    net_attrs = [a for a in sheet["ATTR"].values() if a.get("key") == "NET"
                 and a.get("parentId") in sheet["WIRE"]]
    group_labels = defaultdict(set)
    for attr in net_attrs:
        if attr.get("value"):
            group_labels[attr["parentId"]].add(attr["value"])
    members, labels, wire_ids = defaultdict(list), defaultdict(set), defaultdict(set)
    for group, root in zip(groups, roots):
        wire_ids[root].add(group)
        labels[root].update(group_labels[group])
    ambiguous = []
    for name, pos in pins.items():
        if name in all_pins:
            raise ValueError(f"pin found on multiple pages: {name}")
        hits = {roots[i] for i, seg in enumerate(segments) if touches(pos, seg)}
        info = {"page": uuid, "xy": pos, "wires": [], "labels": []}
        if len(hits) == 1:
            root = hits.pop()
            members[root].append(name)
            info["wires"] = sorted(wire_ids[root])
            info["labels"] = sorted(labels[root])
            info["path"] = root
        elif hits:
            ambiguous.append(name)
        all_pins[name] = info
    between_parts = sum(len({n.rsplit(".", 1)[0] for n in names}) >= 2
                        for names in members.values())
    return {
        "file": str(path), "page": uuid, "parts": len(refs), "pins": len(pins),
        "wires": len(sheet["WIRE"]), "segments": len(segments),
        "net_attributes": len(net_attrs), "paths_between_parts": between_parts,
        "review_no_interpart_paths": len(refs) > 1 and between_parts == 0,
        "labeled_single_pin_paths": sum(len(names) == 1 and bool(labels[root])
                                        for root, names in members.items()),
        "unresolved": unknown, "ambiguous_crossings": ambiguous,
        "wires_without_segments": sorted(unused),
        "check_label_conflicts": [
            {"labels": sorted(names), "wires": sorted(wire_ids[root])}
            for root, names in labels.items() if len(names) > 1],
    }


def run(args):
    pages, pins, checks = [], {}, []
    for path in args.sheets:
        page = analyze(path, pins)
        if any(p["page"] == page["page"] for p in pages):
            raise ValueError(f"duplicate page UUID: {page['page']}")
        pages.append(page)
    incomplete = any(p["unresolved"] or p["ambiguous_crossings"] or
                     p["wires_without_segments"] or not p["parts"] for p in pages)
    ambiguous = {n for page in pages for n in page["ambiguous_crossings"]}
    for request in args.branch:
        names = [n.strip() for n in request.split(",")]
        if len({n.rsplit(".", 1)[0] for n in names}) < 2 or any("." not in n for n in names):
            raise ValueError(f"expected pins on different parts, e.g. J1.A5,R1.1: {request}")
        selected = {n: pins.get(n) for n in names}
        if any(v is None or n in ambiguous for n, v in selected.items()):
            result = "unresolved"
            incomplete = True
        else:
            paths = {(v["page"], v.get("path")) for v in selected.values()}
            traced = len(paths) == 1 and all("path" in v for v in selected.values())
            result = "traced" if traced else "separate"
        checks.append({"result": result, "pins": selected})
    report = {"scope": "geometry_only", "pages": pages, "branches": checks}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if incomplete:
        return 2
    if any(c["result"] != "traced" for c in checks) or any(p["check_label_conflicts"] for p in pages):
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheets", nargs="+", type=Path, help="current .esch2 file(s)")
    parser.add_argument("--branch", action="append", default=[], metavar="REF.PIN,REF.PIN,...",
                        help="require a local path, repeat for each branch")
    try:
        return run(parser.parse_args())
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"Cannot verify geometry: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
