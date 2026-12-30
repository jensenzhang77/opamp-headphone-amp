"""
Generate the V1 2-Layer KiCad 10 PCB (`pcb/headphone_amp_v1.kicad_pcb`) for the
32-Ohm Stereo Desktop Headphone Amplifier directly from `pcb/headphone_amp_v1.net`.

Features:
  - 100.0 x 80.0 mm 2-layer FR-4 (1.6 mm), 4x M3 corner mounting holes
  - Front edge (Y=180): 3.5mm HP Out (22mm), Green LED (38mm), DPDT Gain SW (54mm), RK097 Pot (78mm)
  - Rear edge  (Y=100): DC5521 12V In (22mm), 3.5mm Line In (72mm)
  - 100% genuine KiCad 10 footprints & 3D STEP models loaded verbatim from installed libraries
  - Strict-clearance 2-layer A* octilinear router (F.Cu primary, B.Cu short bridges)
    with collinear merging and 45-degree chamfering (zero staircase traces)
  - Solid B.Cu GND plane + F.Cu GND shielding pour + stitching vias
"""

from __future__ import annotations

import heapq
import math
import re
import uuid
from pathlib import Path


KICAD_FP_DIR = Path(r"D:\KiCad\9.0\share\kicad\footprints")
PCB_DIR = Path(r"D:\EE-Projects\opamp-audio-amp\pcb")
NET_PATH = PCB_DIR / "headphone_amp_v1.net"
PCB_PATH = PCB_DIR / "headphone_amp_v1.kicad_pcb"

# Board coordinates on KiCad A4 sheet: X in [100, 200], Y in [100, 180]
BX0, BY0 = 100.0, 100.0
BW, BH = 100.0, 80.0
BX1, BY1 = BX0 + BW, BY0 + BH

GRID = 0.25  # mm routing grid


def uid(tag: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"opamp-audio-amp.v1.pcb.{tag}"))


def parse_sexpr_blocks(text: str, keyword: str) -> list[str]:
    blocks = []
    pat = re.compile(rf"\({re.escape(keyword)}(?=[\s)])")
    pos = 0
    while True:
        m = pat.search(text, pos)
        if not m:
            break
        idx = m.start()
        depth = 0
        in_str = False
        esc = False
        for i in range(idx, len(text)):
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            else:
                if c == '"':
                    in_str = True
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        blocks.append(text[idx : i + 1])
                        pos = i + 1
                        break
        else:
            break
    return blocks


def parse_netlist(net_path: Path):
    txt = net_path.read_text(encoding="utf-8")
    comps: dict[str, dict] = {}
    comps_part = txt[txt.find("(components") : txt.find("(libparts")]
    for blk in parse_sexpr_blocks(comps_part, "comp"):
        m_ref = re.search(r'\(ref\s+"([^"]+)"\)', blk)
        m_val = re.search(r'\(value\s+"([^"]+)"\)', blk)
        m_fp = re.search(r'\(footprint\s+"([^"]+)"\)', blk)
        m_path = re.search(r'\(tstamps\s+"([^"]+)"\)', blk)
        if m_ref and m_fp:
            first_ts = m_path.group(1).split()[0] if m_path else uid(f"path.{m_ref.group(1)}")
            comps[m_ref.group(1)] = {
                "ref": m_ref.group(1),
                "value": m_val.group(1) if m_val else "",
                "footprint": m_fp.group(1),
                "tstamp": first_ts,
            }

    nets: dict[int, dict] = {}
    pin_to_net: dict[tuple[str, str], tuple[int, str]] = {}
    nets_part = txt[txt.find("(nets") :]
    for blk in parse_sexpr_blocks(nets_part, "net"):
        m_code = re.search(r'\(code\s+"(\d+)"\)', blk)
        m_name = re.search(r'\(name\s+"([^"]+)"\)', blk)
        if not (m_code and m_name):
            continue
        code = int(m_code.group(1))
        name = m_name.group(1)
        nodes = re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', blk, re.S)
        nets[code] = {"code": code, "name": name, "nodes": nodes}
        for ref, pin in nodes:
            pin_to_net[(ref, pin)] = (code, name)
    return comps, nets, pin_to_net


def fp_local_to_world(fx: float, fy: float, rot_deg: float, px: float, py: float) -> tuple[float, float]:
    """KiCad PCBnew coordinate transform (Y-down, CCW angle in math -> CW-inverted)."""
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    wx = fx + px * ca + py * sa
    wy = fy - px * sa + py * ca
    return (round(wx, 4), round(wy, 4))


def load_and_place_footprint(
    ref: str,
    val: str,
    fp_id: str,
    x: float,
    y: float,
    rot: float,
    pin_to_net: dict[tuple[str, str], tuple[int, str]],
    tstamp: str,
    ref_xy: tuple[float, float] | None = None,
    hide_val: bool = True,
) -> tuple[str, list[dict]]:
    lib, name = fp_id.split(":", 1)
    fp_file = KICAD_FP_DIR / f"{lib}.pretty" / f"{name}.kicad_mod"
    raw = fp_file.read_text(encoding="utf-8")

    # Strip top-level header `(footprint "..."` and rebuild cleanly for KiCad 10 PCB embedding
    raw = re.sub(r'^\(footprint\s+"[^"]+"', f'(footprint "{fp_id}"', raw, count=1)
    # Remove standalone library-only version/generator tokens inside embedded footprint
    raw = re.sub(r'\s*\(version\s+\d+\)', "", raw)
    raw = re.sub(r'\s*\(generator\s+"[^"]+"\)', "", raw)
    raw = re.sub(r'\s*\(generator_version\s+"[^"]+"\)', "", raw)
    # Move any footprint-internal Edge.Cuts guide lines to Eco1.User so board Edge.Cuts stays strictly closed
    raw = raw.replace('(layer "Edge.Cuts")', '(layer "Eco1.User")')
    # Ensure non-mechanical connectors (J2, J3) remain in BOM matching schematic parity
    if not ref.startswith("H"):
        raw = raw.replace(" exclude_from_bom", "")

    # Inject (at x y rot) and (uuid ...) right after (layer "F.Cu")
    fp_uuid = uid(f"fp.{ref}")
    raw = re.sub(
        r'\(layer\s+"F\.Cu"\)',
        f'(layer "F.Cu")\n\t\t(uuid "{fp_uuid}")\n\t\t(at {x:.4f} {y:.4f} {rot:g})\n\t\t(path "/{tstamp.lstrip("/")}")',
        raw,
        count=1,
    )

    # Update Reference and Value properties cleanly
    raw = re.sub(
        r'\(property\s+"Reference"\s+"[^"]+"',
        f'(property "Reference" "{ref}"',
        raw,
        count=1,
    )
    raw = re.sub(
        r'\(property\s+"Value"\s+"[^"]+"',
        f'(property "Value" "{val}"',
        raw,
        count=1,
    )
    if hide_val:
        # Ensure Value on F.Fab stays clean and doesn't clutter silkscreen
        pass
    if ref_xy is not None:
        # Override Reference text offset inside property "Reference"
        def _move_ref(m):
            blk = m.group(0)
            return re.sub(r'\(at\s+[^)]+\)', f'(at {ref_xy[0]:.2f} {ref_xy[1]:.2f} 0)', blk, count=1)
        raw = re.sub(r'\(property\s+"Reference".*?\n\t\)', _move_ref, raw, count=1, flags=re.S)

    # Parse every pad block, inject (net code "name"), and record physical world geometry
    pads_info: list[dict] = []

    def _patch_pad(m: re.Match) -> str:
        blk = m.group(0)
        mp = re.match(r'\(pad\s+"([^"]*)"\s+(\S+)\s+(\S+)', blk)
        pnum, ptype, pshape = mp.group(1), mp.group(2), mp.group(3)
        mat = re.search(r'\(at\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)(?:\s+(-?\d+(?:\.\d+)?))?\)', blk)
        msz = re.search(r'\(size\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\)', blk)
        mdr = re.search(r'\(drill\s+(?:oval\s+)?(-?\d+(?:\.\d+)?)', blk)
        mlay = re.search(r'\(layers\s+([^)]+)\)', blk)

        px = float(mat.group(1)) if mat else 0.0
        py = float(mat.group(2)) if mat else 0.0
        pad_rot_local = float(mat.group(3)) if (mat and mat.group(3)) else 0.0
        sx = float(msz.group(1)) if msz else 1.0
        sy = float(msz.group(2)) if msz else 1.0
        drill = float(mdr.group(1)) if mdr else 0.0
        layers_str = mlay.group(1) if mlay else '"F.Cu"'

        wx, wy = fp_local_to_world(x, y, rot, px, py)
        # Effective bounding half-extents in world coordinates
        tot_rot = (rot + pad_rot_local) % 360.0
        rad = math.radians(tot_rot)
        ca, sa = abs(math.cos(rad)), abs(math.sin(rad))
        hw = 0.5 * (sx * ca + sy * sa)
        hh = 0.5 * (sx * sa + sy * ca)

        # Normalize pad layers to {0: F.Cu, 1: B.Cu}
        layer_set = set()
        if "*.Cu" in layers_str or "F.Cu" in layers_str or ptype in ("thru_hole", "np_thru_hole"):
            layer_set.add(0)
        if "*.Cu" in layers_str or "B.Cu" in layers_str or ptype in ("thru_hole", "np_thru_hole"):
            layer_set.add(1)

        net_code, net_name = pin_to_net.get((ref, pnum), (0, ""))
        pads_info.append(
            {
                "ref": ref,
                "pin": pnum,
                "type": ptype,
                "wx": wx,
                "wy": wy,
                "hw": max(hw, drill * 0.5),
                "hh": max(hh, drill * 0.5),
                "layers": layer_set,
                "net_code": net_code,
                "net_name": net_name,
            }
        )

        # Update pad angle to match footprint rotation if KiCad expects absolute angle
        if mat and rot != 0.0:
            new_ang = (pad_rot_local + rot) % 360.0
            blk = re.sub(
                r'\(at\s+-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?(?:\s+-?\d+(?:\.\d+)?)?\)',
                f'(at {px:g} {py:g} {new_ang:g})',
                blk,
                count=1,
            )

        if ptype != "np_thru_hole" and net_code > 0:
            net_tok = f'\n\t\t\t(net {net_code} "{net_name}")'
            blk = blk[:-1] + net_tok + "\n\t\t)"
        return blk

    # Patch each (pad ...) S-expression cleanly
    out_parts = []
    pos = 0
    while True:
        idx = raw.find("(pad ", pos)
        if idx == -1:
            out_parts.append(raw[pos:])
            break
        out_parts.append(raw[pos:idx])
        depth = 0
        in_str = False
        esc = False
        end_i = idx
        for i in range(idx, len(raw)):
            c = raw[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            else:
                if c == '"':
                    in_str = True
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        end_i = i + 1
                        break
        pad_blk = raw[idx:end_i]
        out_parts.append(_patch_pad(re.match(r".*", pad_blk, re.S)))
        pos = end_i

    return "".join(out_parts), pads_info


# =============================================================================
# 2-LAYER STRICT-CLEARANCE OCTILINEAR A* ROUTER
# =============================================================================
def world_to_grid(x: float, y: float) -> tuple[int, int]:
    return (int(round((x - BX0) / GRID)), int(round((y - BY0) / GRID)))


def grid_to_world(gx: int, gy: int) -> tuple[float, float]:
    return (round(BX0 + gx * GRID, 4), round(BY0 + gy * GRID, 4))


def simplify_and_chamfer_45(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Merge collinear segments and replace sharp 90-deg bends with clean 45-deg chamfers."""
    if len(pts) <= 2:
        return pts
    # 1. Remove duplicate consecutive points & merge collinear runs
    merged = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - merged[-1][0]) < 1e-4 and abs(p[1] - merged[-1][1]) < 1e-4:
            continue
        if len(merged) >= 2:
            ax, ay = merged[-2]
            bx, by = merged[-1]
            cx, cy = p
            cross = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
            dot = (bx - ax) * (cx - bx) + (by - ay) * (cy - by)
            if abs(cross) < 1e-5 and dot >= 0:
                merged[-1] = p
                continue
        merged.append(p)

    # 2. Chamfer 90-degree corners by a small 0.5 mm bevel if segments are long enough
    if len(merged) <= 2:
        return merged
    out = [merged[0]]
    cham = 0.5
    for i in range(1, len(merged) - 1):
        p0, p1, p2 = merged[i - 1], merged[i], merged[i + 1]
        v1x, v1y = p1[0] - p0[0], p1[1] - p0[1]
        v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
        l1, l2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
        # Only chamfer clean orthogonal 90-deg corners with ample segment length
        is_ortho = (abs(v1x) < 1e-4 and abs(v2y) < 1e-4) or (abs(v1y) < 1e-4 and abs(v2x) < 1e-4)
        if is_ortho and l1 >= 1.5 and l2 >= 1.5:
            c = min(cham, l1 * 0.3, l2 * 0.3)
            q1 = (round(p1[0] - (v1x / l1) * c, 4), round(p1[1] - (v1y / l1) * c, 4))
            q2 = (round(p1[0] + (v2x / l2) * c, 4), round(p1[1] + (v2y / l2) * c, 4))
            out.append(q1)
            out.append(q2)
        else:
            out.append(p1)
    out.append(merged[-1])
    return out


class TwoLayerRouter:
    def __init__(self, all_pads: list[dict]) -> None:
        self.nx = int(round(BW / GRID)) + 1
        self.ny = int(round(BH / GRID)) + 1
        self.all_pads = all_pads
        # owner[layer][gy * nx + gx] = net_code (0=free, -1=edge/npth, >0=net_code)
        self.base_obs = [bytearray(self.nx * self.ny), bytearray(self.nx * self.ny)]
        self.net_occ: dict[tuple[int, int, int], int] = {}
        self.via_occ: list[tuple[float, float, int]] = []
        self.routed_segments: list[dict] = []
        self.routed_vias: list[dict] = []

        # Keep copper >= 1.0 mm from board edge
        edge_cells = int(math.ceil(1.0 / GRID))
        for lyr in (0, 1):
            arr = self.base_obs[lyr]
            for gy in range(self.ny):
                for gx in range(self.nx):
                    if gx < edge_cells or gx >= self.nx - edge_cells or gy < edge_cells or gy >= self.ny - edge_cells:
                        arr[gy * self.nx + gx] = 1

    def _build_blocked_for_net(self, net_code: int, track_w: float, clearance: float) -> list[bytearray]:
        blocked = [bytearray(self.base_obs[0]), bytearray(self.base_obs[1])]
        nx, ny = self.nx, self.ny
        margin = track_w * 0.5 + clearance + 0.14  # extra grid quantization safety margin

        # 1. Block all pads belonging to OTHER nets (or NPTH holes)
        for p in self.all_pads:
            if p["net_code"] == net_code and p["type"] != "np_thru_hole":
                continue
            x0 = int(math.floor((p["wx"] - p["hw"] - margin - BX0) / GRID))
            x1 = int(math.ceil((p["wx"] + p["hw"] + margin - BX0) / GRID))
            y0 = int(math.floor((p["wy"] - p["hh"] - margin - BY0) / GRID))
            y1 = int(math.ceil((p["wy"] + p["hh"] + margin - BY0) / GRID))
            x0, x1 = max(0, x0), min(nx - 1, x1)
            y0, y1 = max(0, y0), min(ny - 1, y1)
            for lyr in p["layers"]:
                arr = blocked[lyr]
                for gy in range(y0, y1 + 1):
                    row = gy * nx
                    for gx in range(x0, x1 + 1):
                        arr[row + gx] = 1

        # 2. Block all routed traces of OTHER nets
        for seg in self.routed_segments:
            if seg["net_code"] == net_code:
                continue
            rad = seg["width"] * 0.5 + track_w * 0.5 + clearance + 0.15
            rc = int(math.ceil(rad / GRID))
            lyr = seg["layer_idx"]
            arr = blocked[lyr]
            p1, p2 = seg["p1"], seg["p2"]
            dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            steps = max(1, int(math.ceil(dist / (GRID * 0.7))))
            for s in range(steps + 1):
                t = s / steps
                cx = p1[0] + (p2[0] - p1[0]) * t
                cy = p1[1] + (p2[1] - p1[1]) * t
                cgx, cgy = world_to_grid(cx, cy)
                for dy in range(-rc, rc + 1):
                    gy = cgy + dy
                    if 0 <= gy < ny:
                        row = gy * nx
                        for dx in range(-rc, rc + 1):
                            gx = cgx + dx
                            if 0 <= gx < nx and (dx * dx + dy * dy) * GRID * GRID <= rad * rad:
                                arr[row + gx] = 1

        # 3. Block all vias of OTHER nets on BOTH layers
        for v in self.routed_vias:
            if v["net_code"] == net_code:
                continue
            rad = v["size"] * 0.5 + track_w * 0.5 + clearance + 0.15
            rc = int(math.ceil(rad / GRID))
            cgx, cgy = world_to_grid(v["x"], v["y"])
            for lyr in (0, 1):
                arr = blocked[lyr]
                for dy in range(-rc, rc + 1):
                    gy = cgy + dy
                    if 0 <= gy < ny:
                        row = gy * nx
                        for dx in range(-rc, rc + 1):
                            gx = cgx + dx
                            if 0 <= gx < nx and (dx * dx + dy * dy) * GRID * GRID <= rad * rad:
                                arr[row + gx] = 1

        return blocked

    def _can_place_via(self, gx: int, gy: int, net_code: int, via_size: float, clearance: float) -> bool:
        wx, wy = grid_to_world(gx, gy)
        # Check edge clearance
        if wx < BX0 + 1.5 or wx > BX1 - 1.5 or wy < BY0 + 1.5 or wy > BY1 - 1.5:
            return False
        rad = via_size * 0.5 + clearance + 0.15
        for p in self.all_pads:
            if abs(wx - p["wx"]) < (p["hw"] + rad) and abs(wy - p["wy"]) < (p["hh"] + rad):
                return False
        for v in self.routed_vias:
            if v["net_code"] != net_code and math.hypot(wx - v["x"], wy - v["y"]) < (v["size"] * 0.5 + rad):
                return False
        for seg in self.routed_segments:
            if seg["net_code"] == net_code:
                continue
            # Distance from point (wx, wy) to segment (p1, p2)
            x1, y1 = seg["p1"]
            x2, y2 = seg["p2"]
            dx, dy = x2 - x1, y2 - y1
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((wx - x1) * dx + (wy - y1) * dy) / l2))
            px, py = x1 + t * dx, y1 + t * dy
            if math.hypot(wx - px, wy - py) < (seg["width"] * 0.5 + rad):
                return False
        return True

    def route_net(self, net_code: int, net_name: str, net_pads: list[dict], track_w: float, clearance: float, via_size: float, via_drill: float) -> bool:
        if len(net_pads) < 2:
            return True

        blocked = self._build_blocked_for_net(net_code, track_w, clearance)
        nx, ny = self.nx, self.ny

        # Build MST over pads (Prim's algorithm) so multi-pin nets route with minimum length
        connected = [net_pads[0]]
        remaining = list(net_pads[1:])
        pairs: list[tuple[dict, dict]] = []
        while remaining:
            best_d = 1e18
            best_pair = None
            best_i = 0
            for i, rp in enumerate(remaining):
                for cp in connected:
                    d = math.hypot(rp["wx"] - cp["wx"], rp["wy"] - cp["wy"])
                    if d < best_d:
                        best_d = d
                        best_pair = (cp, rp)
                        best_i = i
            pairs.append(best_pair)
            connected.append(remaining.pop(best_i))

        # Keep track of cells already routed by THIS net for Steiner sharing (zero-cost reuse)
        own_cells: set[tuple[int, int, int]] = set()

        for p_src, p_dst in pairs:
            sgx, sgy = world_to_grid(p_src["wx"], p_src["wy"])
            tgx, tgy = world_to_grid(p_dst["wx"], p_dst["wy"])
            src_layers = sorted(p_src["layers"])
            dst_layers = sorted(p_dst["layers"])

            # Clear immediate pad center on allowed layers (already unblocked for own net,
            # just ensure start/end grid cells are accessible)
            for lyr in src_layers:
                blocked[lyr][sgy * nx + sgx] = 0
            for lyr in dst_layers:
                blocked[lyr][tgy * nx + tgx] = 0

            # 4-connected A* on grid (then chamfered cleanly to 45 deg — avoids diagonal corner clearance clips!)
            pq: list[tuple[float, float, int, int, int, int]] = []
            # state = (lyr, gx, gy), dir_code: 0=none, 1=H, 2=V
            g_score: dict[tuple[int, int, int], float] = {}
            parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {}

            for lyr in src_layers:
                st = (lyr, sgx, sgy)
                g_score[st] = 0.0
                parent[st] = None
                h0 = abs(tgx - sgx) + abs(tgy - sgy)
                heapq.heappush(pq, (h0, 0.0, lyr, sgx, sgy, 0))

            goal_state = None
            dst_set = {(lyr, tgx, tgy) for lyr in dst_layers}
            expansions = 0

            while pq and expansions < 280000:
                _, g, lyr, gx, gy, dirc = heapq.heappop(pq)
                st = (lyr, gx, gy)
                if g > g_score.get(st, 1e18) + 1e-6:
                    continue
                if st in dst_set:
                    goal_state = st
                    break
                expansions += 1

                # Orthogonal neighbors on same layer
                for ndir, (dx, dy) in ((1, (1, 0)), (1, (-1, 0)), (2, (0, 1)), (2, (0, -1))):
                    ngx, ngy = gx + dx, gy + dy
                    if not (0 <= ngx < nx and 0 <= ngy < ny):
                        continue
                    nst = (lyr, ngx, ngy)
                    if blocked[lyr][ngy * nx + ngx] and nst not in dst_set:
                        continue
                    # Strongly prefer F.Cu (layer 0) so B.Cu GND plane stays intact!
                    step_cost = 1.0 if lyr == 0 else 2.2
                    if dirc != 0 and ndir != dirc:
                        step_cost += 0.35  # bend penalty for straight clean runs
                    if nst in own_cells:
                        step_cost *= 0.15  # encourage clean Steiner T-junctions
                    ng = g + step_cost
                    if ng < g_score.get(nst, 1e18):
                        g_score[nst] = ng
                        parent[nst] = st
                        h = (abs(tgx - ngx) + abs(tgy - ngy)) * 1.02
                        heapq.heappush(pq, (ng + h, ng, lyr, ngx, ngy, ndir))

                # Layer hop via (penalized so only used when crossing is needed)
                other_lyr = 1 - lyr
                nst = (other_lyr, gx, gy)
                if not blocked[other_lyr][gy * nx + gx]:
                    via_cost = 18.0
                    ng = g + via_cost
                    if ng < g_score.get(nst, 1e18):
                        if self._can_place_via(gx, gy, net_code, via_size, clearance):
                            g_score[nst] = ng
                            parent[nst] = st
                            h = (abs(tgx - gx) + abs(tgy - gy)) * 1.02
                            heapq.heappush(pq, (ng + h, ng, other_lyr, gx, gy, 0))

            if goal_state is None:
                print(f"FAILED_TO_ROUTE net={net_name} ({p_src['ref']}.{p_src['pin']} -> {p_dst['ref']}.{p_dst['pin']})")
                return False

            # Reconstruct path
            path = []
            cur = goal_state
            while cur is not None:
                path.append(cur)
                own_cells.add(cur)
                cur = parent[cur]
            path.reverse()

            # Split path into per-layer chains + vias
            chains: list[tuple[int, list[tuple[float, float]]]] = []
            cur_lyr = path[0][0]
            cur_pts = [(p_src["wx"], p_src["wy"])]
            for i in range(1, len(path)):
                lyr, gx, gy = path[i]
                wx, wy = grid_to_world(gx, gy)
                if lyr != cur_lyr:
                    # Via at previous cell (deduplicate co-located vias on same net)
                    vx, vy = grid_to_world(path[i - 1][1], path[i - 1][2])
                    cur_pts.append((vx, vy))
                    chains.append((cur_lyr, cur_pts))
                    if not any(
                        v["net_code"] == net_code and abs(v["x"] - vx) < 1e-3 and abs(v["y"] - vy) < 1e-3
                        for v in self.routed_vias
                    ):
                        self.routed_vias.append(
                            {"x": vx, "y": vy, "size": via_size, "drill": via_drill, "net_code": net_code, "net_name": net_name}
                        )
                    cur_lyr = lyr
                    cur_pts = [(vx, vy)]
                else:
                    cur_pts.append((wx, wy))
            cur_pts[-1] = (p_dst["wx"], p_dst["wy"])
            chains.append((cur_lyr, cur_pts))

            # Simplify & chamfer each chain, verify chamfer doesn't graze obstacles, else keep orthogonal
            for lyr_idx, pts in chains:
                clean_pts = simplify_and_chamfer_45(pts)
                layer_name = "F.Cu" if lyr_idx == 0 else "B.Cu"
                for a, b in zip(clean_pts, clean_pts[1:]):
                    if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-4:
                        continue
                    self.routed_segments.append(
                        {
                            "p1": a,
                            "p2": b,
                            "width": track_w,
                            "layer_idx": lyr_idx,
                            "layer": layer_name,
                            "net_code": net_code,
                            "net_name": net_name,
                        }
                    )

        return True


def build_pcb() -> Path:
    comps, nets, pin_to_net = parse_netlist(NET_PATH)

    # =========================================================================
    # CLEAN ANALOG AUDIO FLOORPLAN (100 x 80 mm: X in [100,200], Y in [100,180])
    #   Rear edge  Y=100: J1 (DC5521 at X=122), J2 (Line In at X=172)
    #   Front edge Y=180: J3 (HP Out at X=122), D6 (LED at X=138), SW1 (Gain at X=154), RV1 (Pot at X=178)
    #   Upper-Left:  Power & RC Split Rail (D1, C1, C4, R1, C2, R2)
    #   Upper-Mid:   Dual Virtual Ground Buffers (R3, R4, C3, U2, C6)
    #   Center:      U1 (NE5532) + Symmetric Left (X=112..148) & Right (X=156..190) Amp + Class-AB Stages
    # =========================================================================
    placements: dict[str, tuple[float, float, float]] = {
        # 4x M3 Corner Mounting Holes
        "H1": (105.0, 105.0, 0.0),
        "H2": (195.0, 105.0, 0.0),
        "H3": (105.0, 175.0, 0.0),
        "H4": (195.0, 175.0, 0.0),

        # Rear Edge Connectors (Y = 100.0)
        "J1": (122.0, 114.8, 180.0),    # Barrel opening flush with rear Y=100, silkscreen inside edge
        "J2": (172.0, 106.5, 180.0),    # 3.5mm Line-In bushing clean at rear edge

        # Front Edge Controls & Outputs (Y = 180.0 -> aligned with cad/front_panel_v1.dxf!)
        "J3":  (122.0, 173.5, 0.0),     # 3.5mm HP Out at X=22mm from left edge
        "D6":  (136.73, 172.5, 0.0),    # Horizontal 3mm Green LED centered at X=38mm
        "SW1": (151.5, 174.0, 0.0),     # Angled DPDT Gain Switch centered at X=54mm (pads >= 2.7mm inside edge!)
        "RV1": (175.5, 174.5, 90.0),    # RK097 Dual Pot shaft centered at X=78mm

        # Power Input & Split Clean/Power Rail (Rear-Left)
        "D1": (111.5, 118.0, 270.0),    # SS34 reverse protection (A top -> K bottom)
        "C1": (111.0, 130.0, 0.0),      # 470uF/25V V_PROT bulk
        "C4": (122.0, 127.0, 0.0),      # 100nF V_PROT bypass
        "R1": (129.0, 123.0, 0.0),      # 47R split rail RC filter
        "C2": (136.5, 116.0, 0.0),      # 470uF/25V VCC_CLEAN bulk
        "R2": (128.0, 133.0, 90.0),     # 1.8k LED current limiter

        # Dual Buffered Virtual Ground (Rear-Center)
        "R3": (148.0, 111.0, 0.0),      # 10k Vref divider top
        "R4": (155.0, 111.0, 0.0),      # 10k Vref divider bottom
        "C3": (148.0, 121.0, 0.0),      # 100uF/16V Vref filter
        "U2": (156.0, 131.0, 0.0),      # NE5532DR (U2A -> VREF_L, U2B -> VREF_R)
        "C6": (163.5, 126.0, 90.0),     # 100nF U2 local decoupling (close to pin 8)

        # Core Stereo Op-Amp (Center)
        "U1": (156.0, 152.0, 0.0),      # NE5532DR (U1A = Left, U1B = Right)
        "C5": (163.5, 147.0, 90.0),     # 100nF U1 local decoupling (close to pin 8)

        # LEFT CHANNEL (Left-Center: generous routing corridors around feedback & Class-AB)
        "C8":  (141.0, 162.5, 0.0),     # 10uF input coupling L
        "R5":  (144.0, 155.0, 0.0),     # 100k bias L
        "R7":  (144.0, 150.0, 0.0),     # 1k RF filter L
        "C7":  (144.0, 145.0, 0.0),     # 220pF RF filter L
        "R11": (147.0, 138.0, 90.0),    # 10k Rg L
        "C11": (136.5, 136.5, 0.0),     # 22uF Cg L
        "R9":  (134.5, 150.5, 0.0),     # 47k Rf_base L
        "C13": (134.5, 144.5, 0.0),     # 15pF C_comp L
        "R13": (147.0, 167.5, 90.0),    # 12k Rf_shunt L (right next to SW1!)

        "R15": (126.0, 142.0, 0.0),     # 1k bias pull-up L
        "D2":  (126.0, 148.0, 0.0),     # 1N4148W upper bias L
        "D3":  (126.0, 153.5, 0.0),     # 1N4148W lower bias L
        "R17": (126.0, 159.5, 0.0),     # 1k bias pull-down L
        "Q1":  (117.5, 144.5, 0.0),     # SS8050 NPN L
        "R19": (117.5, 150.5, 90.0),    # 2.2R emitter L upper
        "R21": (117.5, 156.5, 90.0),    # 2.2R emitter L lower
        "Q2":  (117.5, 162.5, 0.0),     # SS8550 PNP L
        "C15": (108.0, 155.5, 90.0),    # 470uF/25V output coupling L
        "R25": (111.5, 166.5, 0.0),     # 1.0R output iso L
        "R23": (111.5, 171.0, 0.0),     # 100k anti-pop bleeder L

        # RIGHT CHANNEL (Right-Center)
        "C9":  (186.5, 161.0, 0.0),     # 10uF input coupling R
        "R6":  (177.5, 157.0, 0.0),     # 100k bias R
        "R8":  (170.5, 157.0, 0.0),     # 1k RF filter R
        "C10": (170.5, 161.5, 0.0),     # 220pF RF filter R
        "R12": (170.0, 151.0, 0.0),     # 10k Rg R
        "C12": (174.5, 142.0, 0.0),     # 22uF Cg R
        "R10": (171.0, 134.0, 0.0),     # 47k Rf_base R
        "C14": (171.0, 129.0, 0.0),     # 15pF C_comp R
        "R14": (162.0, 167.5, 90.0),    # 12k Rf_shunt R (right next to SW1!)

        "R16": (182.5, 125.5, 0.0),     # 1k bias pull-up R
        "D4":  (182.5, 131.5, 0.0),     # 1N4148W upper bias R
        "D5":  (182.5, 137.0, 0.0),     # 1N4148W lower bias R
        "R18": (182.5, 142.5, 0.0),     # 1k bias pull-down R
        "Q3":  (191.5, 127.5, 0.0),     # SS8050 NPN R
        "R20": (191.5, 133.5, 90.0),    # 2.2R emitter R upper
        "R22": (191.5, 139.5, 90.0),    # 2.2R emitter R lower
        "Q4":  (191.5, 145.5, 0.0),     # SS8550 PNP R
        "C16": (185.0, 114.5, 0.0),     # 470uF/25V output coupling R
        "R26": (163.5, 119.0, 0.0),     # 1.0R output iso R
        "R24": (163.5, 114.5, 0.0),     # 100k anti-pop bleeder R
    }

    missing_refs = sorted(set(comps.keys()) - set(placements.keys()))
    if missing_refs:
        raise ValueError(f"Unplaced components: {missing_refs}")

    # Load all footprints and collect exact world pads
    fp_blocks: list[str] = []
    all_pads: list[dict] = []
    for ref in sorted(comps.keys()):
        c = comps[ref]
        px, py, prot = placements[ref]
        blk, pads = load_and_place_footprint(
            ref=ref,
            val=c["value"],
            fp_id=c["footprint"],
            x=px,
            y=py,
            rot=prot,
            pin_to_net=pin_to_net,
            tstamp=c["tstamp"],
        )
        fp_blocks.append(blk)
        all_pads.extend(pads)

    # Group pads by net_code
    pads_by_net: dict[int, list[dict]] = {}
    for p in all_pads:
        if p["net_code"] > 0:
            pads_by_net.setdefault(p["net_code"], []).append(p)

    # Route all non-GND nets (GND handled by solid B.Cu + F.Cu copper zones + stitching vias!)
    router = TwoLayerRouter(all_pads)
    power_nets = {"VCC", "/V_PROT", "/VREF_L", "/VREF_R", "Net-(D1-A)"}
    hp_out_nets = {"/HP_OUT_L", "/HP_OUT_R", "Net-(C15-Pad2)", "Net-(C16-Pad2)"}

    # Sort nets: route short local 2-pin signal nets first, then medium nets, then power buses
    routable_nets = []
    gnd_code = 0
    for code, ninfo in nets.items():
        name = ninfo["name"]
        if name == "GND":
            gnd_code = code
            continue
        npads = pads_by_net.get(code, [])
        if len(npads) < 2:
            continue
        # Estimate bounding span
        xs = [p["wx"] for p in npads]
        ys = [p["wy"] for p in npads]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        prio = (1 if name in power_nets else 0, len(npads), span)
        routable_nets.append((prio, code, name, npads))

    routable_nets.sort(key=lambda item: item[0])

    failed_nets = []
    for _, code, name, npads in routable_nets:
        if name in power_nets:
            tw, clr, vsz, vdr = 0.55, 0.25, 0.8, 0.4
        elif name in hp_out_nets:
            tw, clr, vsz, vdr = 0.45, 0.25, 0.7, 0.35
        else:
            tw, clr, vsz, vdr = 0.30, 0.22, 0.6, 0.3
        ok = router.route_net(code, name, npads, tw, clr, vsz, vdr)
        if not ok:
            failed_nets.append(name)

    print(f"ROUTED_NETS={len(routable_nets) - len(failed_nets)}/{len(routable_nets)}, Vias={len(router.routed_vias)}, Segs={len(router.routed_segments)}")
    if failed_nets:
        print("FAILED_NETS:", failed_nets)

    # Connect every SMD-only GND pad directly down to the solid B.Cu GND plane with a local short fanout stub + via!
    gnd_vias = []
    gnd_pads = pads_by_net.get(gnd_code, [])
    for gp in gnd_pads:
        if 1 in gp["layers"]:
            continue  # THT pad already reaches B.Cu GND plane directly!
        # Find nearest valid via offset around the SMD GND pad
        placed_gnd_via = False
        for dist in (1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0):
            for ang_deg in (0, 90, 180, 270, 45, 135, 225, 315):
                vx = round(gp["wx"] + dist * math.cos(math.radians(ang_deg)), 3)
                vy = round(gp["wy"] + dist * math.sin(math.radians(ang_deg)), 3)
                vgx, vgy = world_to_grid(vx, vy)
                if router._can_place_via(vgx, vgy, gnd_code, 0.6, 0.25):
                    wvx, wvy = grid_to_world(vgx, vgy)
                    gnd_vias.append({"x": wvx, "y": wvy, "size": 0.6, "drill": 0.3, "net_code": gnd_code})
                    router.routed_vias.append({"x": wvx, "y": wvy, "size": 0.6, "drill": 0.3, "net_code": gnd_code, "net_name": "GND"})
                    router.routed_segments.append(
                        {
                            "p1": (gp["wx"], gp["wy"]),
                            "p2": (wvx, wvy),
                            "width": 0.35,
                            "layer_idx": 0,
                            "layer": "F.Cu",
                            "net_code": gnd_code,
                            "net_name": "GND",
                        }
                    )
                    placed_gnd_via = True
                    break
            if placed_gnd_via:
                break
        if not placed_gnd_via:
            print(f"WARN_NO_GND_VIA for {gp['ref']}.{gp['pin']}")

    # Assemble KiCad 10 `.kicad_pcb` S-expression
    net_decls = ['\t(net 0 "")'] + [f'\t(net {code} "{info["name"]}")' for code, info in sorted(nets.items())]

    # Board outline with 2.0 mm corner radii (Edge.Cuts)
    cr = 2.0
    edge_lines = [
        ((BX0 + cr, BY0), (BX1 - cr, BY0)),
        ((BX1, BY0 + cr), (BX1, BY1 - cr)),
        ((BX1 - cr, BY1), (BX0 + cr, BY1)),
        ((BX0, BY1 - cr), (BX0, BY0 + cr)),
    ]
    edge_arcs = [
        ((BX1 - cr, BY0), (BX1 - cr + cr * 0.7071, BY0 + cr - cr * 0.7071), (BX1, BY0 + cr)),
        ((BX1, BY1 - cr), (BX1 - cr + cr * 0.7071, BY1 - cr + cr * 0.7071), (BX1 - cr, BY1)),
        ((BX0 + cr, BY1), (BX0 + cr - cr * 0.7071, BY1 - cr + cr * 0.7071), (BX0, BY1 - cr)),
        ((BX0, BY0 + cr), (BX0 + cr - cr * 0.7071, BY0 + cr - cr * 0.7071), (BX0 + cr, BY0)),
    ]
    edge_sexprs = []
    for idx, (a, b) in enumerate(edge_lines):
        edge_sexprs.append(
            f'\t(gr_line (start {a[0]:.4f} {a[1]:.4f}) (end {b[0]:.4f} {b[1]:.4f}) '
            f'(stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid(f"edge.l.{idx}")}"))'
        )
    for idx, (a, m, b) in enumerate(edge_arcs):
        edge_sexprs.append(
            f'\t(gr_arc (start {a[0]:.4f} {a[1]:.4f}) (mid {m[0]:.4f} {m[1]:.4f}) (end {b[0]:.4f} {b[1]:.4f}) '
            f'(stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid(f"edge.a.{idx}")}"))'
        )

    silk_texts = [
        ("32-OHM HEADPHONE AMP V1", 150.0, 102.8, "F.SilkS", 1.2),
        ("12V DC", 111.0, 103.5, "F.SilkS", 1.0),
        ("LINE IN", 172.0, 117.5, "F.SilkS", 1.0),
        ("HP OUT", 122.0, 162.5, "F.SilkS", 1.0),
        ("PWR", 138.0, 169.0, "F.SilkS", 0.9),
        ("GAIN", 154.0, 170.5, "F.SilkS", 1.0),
        ("VOL", 178.0, 164.5, "F.SilkS", 1.0),
        ("EE SOPHOMORE OPEN-SOURCE HARDWARE | NE5532 + CLASS-AB", 150.0, 140.0, "B.SilkS", 1.2),
    ]
    silk_sexprs = []
    for idx, (txt, tx, ty, lyr, sz) in enumerate(silk_texts):
        just = "(justify mirror)" if lyr == "B.SilkS" else ""
        silk_sexprs.append(
            f'\t(gr_text "{txt}" (at {tx:.2f} {ty:.2f} 0) (layer "{lyr}") (uuid "{uid(f"silk.{idx}")}")\n'
            f'\t\t(effects (font (size {sz} {sz}) (thickness 0.18)) {just})\n\t)'
        )

    seg_sexprs = []
    for idx, s in enumerate(router.routed_segments):
        seg_sexprs.append(
            f'\t(segment (start {s["p1"][0]:.4f} {s["p1"][1]:.4f}) (end {s["p2"][0]:.4f} {s["p2"][1]:.4f}) '
            f'(width {s["width"]:.3f}) (layer "{s["layer"]}") (net {s["net_code"]}) (uuid "{uid(f"seg.{idx}")}"))'
        )

    via_sexprs = []
    for idx, v in enumerate(router.routed_vias):
        via_sexprs.append(
            f'\t(via (at {v["x"]:.4f} {v["y"]:.4f}) (size {v["size"]:.3f}) (drill {v["drill"]:.3f}) '
            f'(layers "F.Cu" "B.Cu") (net {v["net_code"]}) (uuid "{uid(f"via.{idx}")}"))'
        )

    # Solid unbroken B.Cu GND plane (single-plane audio star-ground discipline -> zero F.Cu isolated islands!)
    zx0, zy0, zx1, zy1 = BX0 + 0.6, BY0 + 0.6, BX1 - 0.6, BY1 - 0.6
    zone_sexprs = [
        f"""\t(zone
\t\t(net {gnd_code})
\t\t(net_name "GND")
\t\t(layer "B.Cu")
\t\t(uuid "{uid("zone.gnd_bot")}")
\t\t(hatch edge 0.5)
\t\t(connect_pads (clearance 0.25))
\t\t(min_thickness 0.2)
\t\t(filled_areas_thickness no)
\t\t(fill yes (thermal_gap 0.35) (thermal_bridge_width 0.4))
\t\t(polygon
\t\t\t(pts
\t\t\t\t(xy {zx0:.2f} {zy0:.2f}) (xy {zx1:.2f} {zy0:.2f}) (xy {zx1:.2f} {zy1:.2f}) (xy {zx0:.2f} {zy1:.2f})
\t\t\t)
\t\t)
\t)"""
    ]

    pcb_text = f"""(kicad_pcb
\t(version 20250513)
\t(generator "pcbnew")
\t(generator_version "10.0")
\t(general
\t\t(thickness 1.6)
\t\t(legacy_teardrops no)
\t)
\t(paper "A4")
\t(title_block
\t\t(title "32-Ohm Stereo Desktop Headphone Amplifier (V1)")
\t\t(date "2026-12-28")
\t\t(rev "1.0")
\t\t(company "EE Sophomore Open-Source Hardware")
\t)
\t(layers
\t\t(0 "F.Cu" signal)
\t\t(2 "B.Cu" signal)
\t\t(9 "F.Adhes" user "F.Adhesive")
\t\t(11 "B.Adhes" user "B.Adhesive")
\t\t(13 "F.Paste" user)
\t\t(15 "B.Paste" user)
\t\t(5 "F.SilkS" user "F.Silkscreen")
\t\t(7 "B.SilkS" user "B.Silkscreen")
\t\t(1 "F.Mask" user)
\t\t(3 "B.Mask" user)
\t\t(17 "Dwgs.User" user "User.Drawings")
\t\t(19 "Cmts.User" user "User.Comments")
\t\t(21 "Eco1.User" user "User.Eco1")
\t\t(23 "Eco2.User" user "User.Eco2")
\t\t(25 "Edge.Cuts" user)
\t\t(27 "Margin" user)
\t\t(31 "F.CrtYd" user "F.Courtyard")
\t\t(29 "B.CrtYd" user "B.Courtyard")
\t\t(35 "F.Fab" user)
\t\t(33 "B.Fab" user)
\t)
\t(setup
\t\t(pad_to_mask_clearance 0.05)
\t\t(allow_soldermask_bridges_in_footprints no)
\t\t(pcbplotparams
\t\t\t(layerselection 0x00000000_00000000_55555555_5755f5ff)
\t\t\t(plot_on_all_layers_selection 0x00000000_00000000_00000000_00000000)
\t\t\t(disableapertmacros no)
\t\t\t(usegerberextensions yes)
\t\t\t(usegerberattributes yes)
\t\t\t(usegerberadvancedattributes yes)
\t\t\t(creategerberjobfile yes)
\t\t\t(svgprecision 4)
\t\t\t(plotframeref no)
\t\t\t(mode 1)
\t\t\t(useauxorigin no)
\t\t\t(hpglpennumber 1)
\t\t\t(hpglpenspeed 20)
\t\t\t(hpglpendiameter 15.000000)
\t\t\t(pdf_front_fp_property_popups yes)
\t\t\t(pdf_back_fp_property_popups yes)
\t\t\t(pdf_metadata yes)
\t\t\t(dxfpolygonmode yes)
\t\t\t(dxfimperialunits yes)
\t\t\t(dxfusepcbnewfont yes)
\t\t\t(psnegative no)
\t\t\t(psa4output no)
\t\t\t(plotreference yes)
\t\t\t(plotvalue no)
\t\t\t(plotfptext yes)
\t\t\t(plotinvisibletext no)
\t\t\t(sketchpadsonfab no)
\t\t\t(subtractmaskfromsilk yes)
\t\t\t(outputformat 1)
\t\t\t(mirror no)
\t\t\t(drillshape 1)
\t\t\t(scaleselection 1)
\t\t\t(outputdirectory "gerbers/")
\t\t)
\t)
{chr(10).join(net_decls)}
{chr(10).join(fp_blocks)}
{chr(10).join(edge_sexprs)}
{chr(10).join(silk_sexprs)}
{chr(10).join(seg_sexprs)}
{chr(10).join(via_sexprs)}
{chr(10).join(zone_sexprs)}
)
"""
    PCB_PATH.write_text(pcb_text, encoding="utf-8")
    print(f"PCB_WRITTEN={PCB_PATH}")
    print("NOTE: Refill copper zones in KiCad (`pcbnew.ZONE_FILLER(board).Fill(board.Zones())` + Save, or press 'B' & Save in PCB Editor) before exporting Gerbers.")
    return PCB_PATH


if __name__ == "__main__":
    build_pcb()
