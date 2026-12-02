"""Generate and route a small two-layer through-hole KiCad board."""
from dataclasses import dataclass
from pathlib import Path
import heapq
import json
import math
import os
import re
import uuid

import pcbnew as pcb

LIB = Path(os.getenv("PROAD_KICAD_LIBRARY", "/usr/share/kicad"))
GRID = 0.254
WIDTH = 0.30
CLEARANCE = 0.30
LAYERS = (pcb.F_Cu, pcb.B_Cu)
RAIL = "+3V3"
NC = "unconnected-(U1-T_{OUT}-Pad3)"


def uid():
    return str(uuid.uuid4())


@dataclass(frozen=True)
class Part:
    ref: str
    value: str
    symbol: str
    footprint: str
    nets: tuple


PARTS = (
    Part("U1", "DS1621", "Sensor_Temperature:DS1621", "Package_DIP:DIP-8_W7.62mm",
         ("SDA", "SCL", None, "GND", "GND", "GND", "GND", RAIL)),
    Part("J1", "I2C", "Connector_Generic:Conn_01x04",
         "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", (RAIL, "GND", "SDA", "SCL")),
    Part("R1", "4.7k", "Device:R", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
         (RAIL, "SDA")),
    Part("R2", "4.7k", "Device:R", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
         (RAIL, "SCL")),
    Part("C1", "100nF", "Device:C", "Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm", (RAIL, "GND")),
    Part("H1", "MountingHole", "Mechanical:MountingHole", "MountingHole:MountingHole_2.7mm_M2.5", ()),
    Part("H2", "MountingHole", "Mechanical:MountingHole", "MountingHole:MountingHole_2.7mm_M2.5", ()),
    Part("#FLG01", "PWR_FLAG", "power:PWR_FLAG", "", (RAIL,)),
    Part("#FLG02", "PWR_FLAG", "power:PWR_FLAG", "", ("GND",)),
)

SCH_POS = ((76.2,63.5), (129.54,63.5), (63.5,106.68), (88.9,106.68),
           (114.3,106.68), (144.78,106.68), (170.18,106.68), (144.78,40.64), (167.64,40.64))


def stock_symbol(lib_id):
    lib, name = lib_id.split(":")
    source = (LIB / "symbols" / f"{lib}.kicad_sym").read_text()
    block = re.search(r'^\t\(symbol "' + re.escape(name) + r'"\n.*?^\t\)', source, re.M | re.S)
    if not block:
        raise ValueError(f"KiCad symbol {lib_id} is missing")
    body = block.group()
    pins = {}
    for pin in re.finditer(r'^\t{3}\(pin .+?^\t{3}\)', body, re.M | re.S):
        number = re.search(r'\(number "([^"]+)"', pin[0])[1]
        at = re.search(r'\(at ([\d.-]+) ([\d.-]+) ([\d.-]+)\)', pin[0])
        pins[int(number)] = tuple(map(float, at.groups()))
    return body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1), pins


def write_schematic(path):
    root = uid()
    identifiers = {part.ref: uid() for part in PARTS}
    symbols = {part.symbol: stock_symbol(part.symbol) for part in PARTS}
    lines = [f'(kicad_sch (version 20250114) (generator "proad") (uuid "{root}") (paper "A4")',
             '(lib_symbols', *(item[0] for item in symbols.values()), ')']
    for part, (x, y) in zip(PARTS, SCH_POS):
        sid = identifiers[part.ref]
        pts = symbols[part.symbol][1]
        physical = "yes" if part.footprint else "no"
        in_bom = "no" if part.ref.startswith("H") else physical
        lines.append(f'(symbol (lib_id "{part.symbol}") (at {x} {y} 0) (unit 1)'
                     f' (in_bom {in_bom}) (on_board {physical}) (dnp no) (uuid "{sid}")')
        for name, value, offset, hide in (
            ("Reference", part.ref, -15.24 if part.ref == "U1" else -7.62, not part.footprint),
            ("Value", part.value, -12.7 if part.ref == "U1" else -5.08, False),
            ("Footprint", part.footprint, 0, True),
        ):
            lines.append(f'(property "{name}" "{value}" (at {x} {y+offset:.3f} 0)'
                         f' (effects (font (size 1.27 1.27)) {"(hide yes)" if hide else ""}))')
        lines.extend(f'(pin "{n}" (uuid "{uid()}"))' for n in pts)
        lines.append(f'(instances (project "proad" (path "/{root}" (reference "{part.ref}") (unit 1)))))')
        for number, (rx, ry, bearing) in pts.items():
            px, py = x + rx, y - ry
            net = part.nets[number - 1]
            if net is None:
                lines.append(f'(no_connect (at {px:.3f} {py:.3f}) (uuid "{uid()}"))')
                continue
            dx, dy = {0: (-5.08, 0), 90: (0, 5.08), 180: (5.08, 0), 270: (0, -5.08)}[int(bearing)]
            ex, ey = px + dx, py + dy
            lines.append(f'(wire (pts (xy {px:.3f} {py:.3f}) (xy {ex:.3f} {ey:.3f}))'
                         f' (stroke (width 0) (type default)) (uuid "{uid()}"))')
            lines.append(f'(label "{net}" (at {ex:.3f} {ey:.3f} 0)'
                         f' (effects (font (size 1.00 1.00)) (justify left bottom)) (uuid "{uid()}"))')
    lines.extend((f'(sheet_instances (path "/" (page "1")))', ')'))
    path.write_text("\n".join(lines), encoding="utf-8")
    return root, identifiers


def vector(x, y):
    return pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y))


def mm(point):
    return pcb.ToMM(point.x), pcb.ToMM(point.y)


def placement(spec, attempt):
    w, h = spec["width"], spec["height"]
    anchor_x = 10.16 if spec["edge"] == "right" else w - 17.78
    left = spec["edge"] == "left"
    hole_on_top = left == (spec["holes"] == "diagonal")
    vertical_offset = (25-h)*0.63 * (1 if hole_on_top else -1)
    connector = (2.54 if left else w - 2.54, h / 2 - 3.81 + vertical_offset)
    profiles = (
        ((6.096, 4.572), (4.064, h - 5.08), (anchor_x + 7.62, h / 2 - 8.128)),
        ((7.62, 4.064), (7.62, h - 4.064), (anchor_x + 7.62, h / 2 - 8.128)),
        ((w - 13.208, 4.064), (w - 13.208, h - 4.064), (anchor_x + 7.62, h / 2 - 8.128)),
    )
    holes = ((3,3), (w-3,h-3)) if spec["holes"] == "diagonal" else ((3,h-3),(w-3,3))
    return dict(zip(("U1","J1","R1","R2","C1","H1","H2"),
                    ((anchor_x, h / 2 - 3.81), connector, *profiles[attempt], *holes)))


def make_board(spec, root, identifiers, attempt, moves, progress):
    board = pcb.BOARD()
    board.SetCopperLayerCount(2)
    nets = {}
    for name in (RAIL, "GND", "SDA", "SCL", NC):
        net = pcb.NETINFO_ITEM(board, name if name == NC else "/" + name)
        board.Add(net)
        nets[name] = net
    sites = placement(spec, attempt)
    for ref, (x,y) in moves.items():
        if ref not in {"R1","R2"} or not (2 <= x <= spec["width"]-9.62 and 2 <= y <= spec["height"]-2):
            raise ValueError("Placement repair violates the allowed resistor movement area")
        sites[ref] = (x,y)
    w, h = spec["width"], spec["height"]
    corners = ((0,0), (w,0), (w,h), (0,h))
    for a, b in zip(corners, corners[1:] + corners[:1]):
        edge = pcb.PCB_SHAPE()
        edge.SetShape(pcb.SHAPE_T_SEGMENT)
        edge.SetStart(vector(*a))
        edge.SetEnd(vector(*b))
        edge.SetWidth(pcb.FromMM(0.05))
        edge.SetLayer(pcb.Edge_Cuts)
        board.Add(edge)
    progress("outline", width=w, height=h)
    for part in PARTS:
        if not part.footprint:
            continue
        lib, name = part.footprint.split(":")
        footprint = pcb.FootprintLoad(str(LIB / "footprints" / f"{lib}.pretty"), name)
        if footprint is None:
            raise ValueError(f"Missing footprint {part.footprint}")
        footprint.SetFPID(pcb.LIB_ID(lib, name))
        footprint.SetReference(part.ref)
        footprint.SetValue(part.value)
        footprint.SetPosition(vector(*sites[part.ref]))
        footprint.Reference().SetVisible(False)
        footprint.Value().SetVisible(False)
        kiid_path = pcb.KIID_PATH()
        kiid_path.push_back(pcb.KIID(root))
        kiid_path.push_back(pcb.KIID(identifiers[part.ref]))
        footprint.SetPath(kiid_path)
        board.Add(footprint)
        for pad in footprint.Pads():
            if pad.GetNumber():
                pad.SetNet(nets[part.nets[int(pad.GetNumber())-1] or NC])
        progress("part", ref=part.ref, at=mm(footprint.GetPosition()),
                 pads=[{"at":mm(pad.GetPosition()), "size":mm(pad.GetSize())} for pad in footprint.Pads()])
    return board


def grid(point):
    return tuple(round(axis / GRID) for axis in point)


def circle(target, center, radius):
    x, y = (v / GRID for v in center)
    r = radius / GRID
    for i in range(math.floor(x-r), math.ceil(x+r)+1):
        for j in range(math.floor(y-r), math.ceil(y+r)+1):
            if (i-x)**2+(j-y)**2 <= r*r:
                target.add((i,j))


def find_path(start, end, blocked, limits):
    def distance(a, b):
        return abs(a[0]-b[0]) + abs(a[1]-b[1])
    if start in blocked or end in blocked:
        return None
    queue = [(distance(start,end), 0, start)]
    costs, parent = {start: 0}, {}
    while queue:
        _, steps, p = heapq.heappop(queue)
        if steps != costs[p]:
            continue
        if p == end:
            path = [p]
            while p in parent:
                p = parent[p]
                path.append(p)
            return path[::-1]
        x, y = p
        for q in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if not (3 <= q[0] <= limits[0] and 3 <= q[1] <= limits[1]):
                continue
            if q in blocked or steps+1 >= costs.get(q, math.inf):
                continue
            costs[q] = steps+1
            parent[q] = p
            heapq.heappush(queue, (steps+1+distance(q,end), steps+1, q))
    return None


def simplify(points):
    corners = points[:1]
    for a,b,c in zip(points, points[1:], points[2:]):
        if (a[0] == b[0]) != (b[0] == c[0]):
            corners.append(b)
    return corners + points[-1:]


def route(board, spec, attempt, progress):
    pads = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            x,y = mm(pad.GetSize())
            radius = math.hypot(x,y)/2 if pad.GetShape() in (pcb.PAD_SHAPE_RECT, pcb.PAD_SHAPE_ROUNDRECT) else max(x,y)/2
            pads.append((pad.GetNetname(), mm(pad.GetPosition()), radius))
    limits = tuple(math.floor((spec[k]-0.65)/GRID) for k in ("width", "height"))
    copper = []
    orders = (("SDA","SCL",RAIL,"GND"), (RAIL,"GND","SCL","SDA"), ("SCL","SDA","GND",RAIL))
    for name in orders[attempt]:
        net = "/" + name
        terminals = sorted(p for n,p,_ in pads if n == net)
        if not terminals:
            raise ValueError(f"No pads for {name}")
        blocked_pads = set()
        for other, point, radius in pads:
            if other != net:
                circle(blocked_pads, point, radius + WIDTH/2 + CLEARANCE + GRID/2)
        joined = [terminals.pop(0)]
        while terminals:
            candidates = []
            pairs = sorted((math.dist(a,b),a,b) for a in joined for b in terminals)
            for layer in LAYERS:
                blocked = blocked_pads.copy()
                for other, other_layer, used in copper:
                    if other == net or other_layer != layer:
                        continue
                    for i,j in used:
                        circle(blocked, (i*GRID,j*GRID), WIDTH+CLEARANCE+GRID/2)
                for _, a, b in pairs:
                    result = find_path(grid(a),grid(b),blocked,limits)
                    if result:
                        candidates.append((len(result), layer, a, b, result))
                        break
            if not candidates:
                raise ValueError(f"No route found for {name}")
            _, layer, a, b, path = min(candidates)
            coordinates = [a] + [(x*GRID,y*GRID) for x,y in simplify(path)] + [b]
            for start, end in zip(coordinates,coordinates[1:]):
                if math.dist(start,end) < 0.00001:
                    continue
                track = pcb.PCB_TRACK(board)
                track.SetStart(vector(*start))
                track.SetEnd(vector(*end))
                track.SetLayer(layer)
                track.SetWidth(pcb.FromMM(WIDTH))
                track.SetNet(board.FindNet(net))
                board.Add(track)
            progress("trace", net=name, front=layer == pcb.F_Cu, points=coordinates)
            copper.append((net,layer,path))
            terminals.remove(b)
            joined.append(b)
    return len(board.GetTracks())


def geometry(board, spec):
    edges = [drawing for drawing in board.GetDrawings() if drawing.GetLayer() == pcb.Edge_Cuts]
    points = [mm(pt) for edge in edges for pt in (edge.GetStart(), edge.GetEnd())]
    size = tuple(max(axis)-min(axis) for axis in zip(*points))
    parts = {fp.GetReference():fp for fp in board.GetFootprints()}
    holes = sorted(mm(parts[ref].GetPosition()) for ref in ("H1","H2"))
    expected = sorted(placement(spec,0)[ref] for ref in ("H1","H2"))
    x = mm(parts["J1"].GetPosition())[0]
    expected_x = 2.54 if spec["edge"] == "left" else spec["width"] - 2.54
    checks = {
        "outline": all(abs(a-b) < 0.02 for a,b in zip(size,(spec["width"],spec["height"]))),
        "two copper layers": board.GetCopperLayerCount() == 2,
        "connector position": abs(x - expected_x) < 0.02 and len(list(parts["J1"].Pads())) == 4,
        "mounting holes": all(math.dist(a,b)<0.02 for a,b in zip(holes,expected)) and all(
            len(list(parts[ref].Pads())) == 1 and list(parts[ref].Pads())[0].GetAttribute() == pcb.PAD_ATTRIB_NPTH
            and abs(pcb.ToMM(list(parts[ref].Pads())[0].GetDrillSize().x) - 2.7) < 0.02
            for ref in ("H1","H2")),
    }
    return {"checks":checks,"width_mm":size[0],"height_mm":size[1],"connector_x_mm":x,
            "hole_centers_mm":holes,
            "component_positions_mm":{ref:mm(part.GetPosition()) for ref,part in sorted(parts.items())}}


def main():
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("stage",choices=("design","route","verify"))
    cli.add_argument("directory",type=Path)
    cli.add_argument("--attempt",type=int,default=0)
    args = cli.parse_args()
    directory = args.directory
    spec = json.loads((directory/"brief.json").read_text())
    board_file = directory/"proad.kicad_pcb"
    def progress(kind, **values):
        with (directory/"drawing.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"kind":kind, **values}) + "\n")

    if args.stage == "design":
        root, ids = write_schematic(directory/"proad.kicad_sch")
        overrides = directory/"placement-overrides.json"
        moves = json.loads(overrides.read_text()) if overrides.exists() else {}
        pcb.SaveBoard(str(board_file),make_board(spec,root,ids,args.attempt,moves,progress))
    elif args.stage == "route":
        board = pcb.LoadBoard(str(board_file))
        count = route(board,spec,args.attempt,progress)
        pcb.SaveBoard(str(board_file),board)
        print(f"Saved {count} copper segments")
    else:
        board = pcb.LoadBoard(str(board_file))
        result = geometry(board,spec)
        (directory/"geometry.json").write_text(json.dumps(result,indent=2))
        if not all(result["checks"].values()):
            raise SystemExit("Geometry does not meet the brief")


if __name__ == "__main__":
    main()
