"""Build editable GLB teaching rooms from approximate, shared floor-plan coordinates.

Dimensions follow the existing tour, not a surveyed or photogrammetric reconstruction.
Teacher side uses the viewpoint of the teacher facing the students. Doors stay on
the corridor wall and are animated by the tour instead of baked into the GLB.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = json.loads((ROOT / "tour/lab-layout.json").read_text(encoding="utf-8"))
OUT = ROOT / "tour/models"
OUT.mkdir(parents=True, exist_ok=True)
HEIGHT = 3.45
COLORS = {
    "floor": ("#AEB7BD", .85, 0), "joint": ("#9AA5AE", .95, 0),
    "wall": ("#F3F2EE", .94, 0), "ceiling": ("#F1F1ED", .95, 0),
    "baseboard": ("#A9A39B", .88, 0), "oak": ("#C9A67F", .6, 0),
    "oakedge": ("#A77E59", .72, 0), "metal": ("#788A98", .42, .5),
    "darkmetal": ("#394954", .42, .48), "chair": ("#4B6477", .88, 0),
    "chairseam": ("#8098A7", .82, 0), "electronics": ("#202C39", .44, .1),
    "display": ("#27465C", .33, .06), "key": ("#616D78", .67, 0),
    "whiteboard": ("#FEFEFB", .24, 0), "screen": ("#F6F7F5", .7, 0),
    "glass": ("#C6DFEF", .15, .04), "blind": ("#D9E2E6", .81, 0),
    "lamp": ("#EDF8FF", .2, 0), "book1": ("#406584", .86, 0),
    "book2": ("#C99B65", .86, 0), "book3": ("#71978F", .86, 0),
    "white": ("#E7E9EC", .72, 0), "rubber": ("#28323B", .85, 0),
}


def build(room, cfg):
    xmin, xmax, zmin, zmax = cfg["bounds"]
    cx, cz = (xmin + xmax) / 2, (zmin + zmax) / 2
    front, rear = cfg["front"], -cfg["front"]
    front_z = zmin if front == -1 else zmax
    rear_z = zmax if front == -1 else zmin
    side = cfg["doorSide"]
    door_x, outer_x = (xmax, xmin) if side == 1 else (xmin, xmax)
    width, length = xmax - xmin, zmax - zmin
    parts = defaultdict(list)
    furniture = []
    materials = {}
    for name, (color, rough, metal) in COLORS.items():
        rgba = [int(color[i:i+2], 16) for i in (1, 3, 5)] + [115 if name == "glass" else 255]
        kwargs = dict(name=name, baseColorFactor=rgba, roughnessFactor=rough,
                      metallicFactor=metal, doubleSided=True)
        if name == "glass":
            kwargs["alphaMode"] = "BLEND"
        if name == "lamp":
            kwargs["emissiveFactor"] = [0.17, 0.18, 0.19]
        materials[name] = PBRMaterial(**kwargs)

    def box(label, x, y, z, sx, sy, sz, mat, group=None):
        assert min(sx, sy, sz) > 0, (room, label)
        mesh = trimesh.creation.box(extents=[sx, sy, sz])
        mesh.apply_translation([x-cx, y, z-cz])
        mesh.visual = TextureVisuals(material=materials[mat])
        parts[(group or mat, mat)].append(mesh)

    def cyl(label, x, y, z, radius, height, mat, group=None, axis="y"):
        mesh = trimesh.creation.cylinder(radius=radius, height=height, sections=12)
        if axis == "y":
            mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2, [1, 0, 0]))
        mesh.apply_translation([x-cx, y, z-cz])
        mesh.visual = TextureVisuals(material=materials[mat])
        parts[(group or mat, mat)].append(mesh)

    def wall_x(x, a, b):
        if b-a > .01:
            box("wall", x, HEIGHT/2, (a+b)/2, .13, HEIGHT, b-a, "wall", "walls")
            box("skirting", x-side*.08, .065, (a+b)/2, .035, .13, b-a, "baseboard", "wall_trim")

    def wall_z(z, a, b):
        box("wall", (a+b)/2, HEIGHT/2, z, b-a, HEIGHT, .13, "wall", "walls")
        box("skirting", (a+b)/2, .065, z + (.08 if z == zmin else -.08), b-a, .13, .035, "baseboard", "wall_trim")

    box("floor", cx, -.08, cz, width, .16, length, "floor")
    box("ceiling", cx, HEIGHT+.07, cz, width, .14, length, "ceiling", "ceiling")
    for x in np.arange(xmin+1.1, xmax, 1.1):
        box("tile joint", x, .004, cz, .009, .007, length-.15, "joint", "floor_joints")
    for z in np.arange(zmin+1.1, zmax, 1.1):
        box("tile joint", cx, .004, z, width-.15, .007, .009, "joint", "floor_joints")
    wall_z(zmin, xmin, xmax)
    wall_z(zmax, xmin, xmax)

    # Corridor wall with TWO full door openings and jambs; runtime owns the door leaves.
    cursor = zmin
    half = cfg["doorWidth"]/2
    for door in sorted(cfg["doors"], key=lambda d: d["z"]):
        dz = door["z"]
        wall_x(door_x, cursor, dz-half)
        box("door head wall", door_x, 3.26, dz, .13, .38, 2*half, "wall", "walls")
        for z in (dz-half, dz+half):
            box("jamb", door_x, 1.53, z, .20, 3.06, .075, "oakedge", "wall_trim")
        box("header", door_x, 3.05, dz, .20, .10, 2*half+.15, "oakedge", "wall_trim")
        cursor = dz+half
    wall_x(door_x, cursor, zmax)

    # Outer wall windows are modelled as openings, not glass in front of opaque walls.
    cursor = zmin
    win_width = 2.45
    for wz in cfg["windows"]:
        a, b = wz-win_width/2, wz+win_width/2
        wall_x(outer_x, cursor, a)
        box("lower window wall", outer_x, .56, wz, .13, 1.12, win_width, "wall", "walls")
        box("upper window wall", outer_x, 3.18, wz, .13, .54, win_width, "wall", "walls")
        box("window glazing", outer_x, 2.02, wz, .035, 1.80, win_width, "glass", "windows")
        for y in (1.13, 2.92):
            box("window horizontal frame", outer_x, y, wz, .17, .055, win_width+.07, "metal", "window_frames")
        for z in (a, wz, b):
            box("window mullion", outer_x, 2.02, z, .17, 1.82, .045, "metal", "window_frames")
        cursor = b
    wall_x(outer_x, cursor, zmax)

    def monitor(x, z, direction, identity):
        # Monitor front faces the seated user, on the rear side of the desk.
        r = -direction
        box("monitor body", x, 1.19, z + direction*.16, .68, .43, .065, "electronics")
        box("monitor display", x, 1.19, z + direction*.16+r*.039, .625, .365, .012, "display")
        box("monitor stand", x, .96, z+direction*.16, .045, .20, .045, "darkmetal")
        box("monitor base", x, .822, z+direction*.16, .29, .021, .20, "electronics")
        box("keyboard", x, .817, z+r*.20, .41, .028, .15, "electronics")
        for k in range(11):
            box("keyboard key", x-.17+k*.034, .834, z+r*.20, .027, .008, .095, "key")
        box("mouse", x+.29, .819, z+r*.20, .065, .033, .105, "electronics")
        box("desktop chassis", x+(.31 if identity.endswith("a") else -.31), .31, z+direction*.13,
            .16, .49, .30, "electronics")
        box("power light", x+(.31 if identity.endswith("a") else -.31), .47, z+direction*.13+r*.155,
            .018, .018, .009, "lamp")

    def chair(x, z, direction):
        r = -direction
        box("seat", x, .47, z, .45, .11, .43, "chair")
        box("backrest", x, .80, z+r*.19, .45, .55, .075, "chair")
        box("backrest inset", x, .81, z+r*.147, .39, .43, .025, "chairseam")
        cyl("chair shaft", x, .25, z, .03, .33, "darkmetal")
        for dx, dz in ((-.17,-.17),(.17,-.17),(-.17,.17),(.17,.17)):
            box("chair leg", x+dx, .235, z+dz, .042, .39, .042, "metal")
            box("chair rubber", x+dx, .035, z+dz, .056, .065, .056, "rubber")

    def station(x,z,direction,desktop_width,prefix,teacher=False):
        r=-direction
        box("desktop", x, .765, z, desktop_width, .075, .78, "oak")
        box("desk edge", x, .765, z+r*.39, desktop_width, .065, .025, "oakedge")
        box("modesty panel", x, .43, z+direction*.30, desktop_width-.18, .36, .035, "white")
        for xx in (x-desktop_width/2+.12, x+desktop_width/2-.12):
            for zz in (z-.28,z+.28):
                box("desk leg",xx,.365,zz,.06,.73,.06,"metal")
        offsets=[0] if teacher else [-desktop_width/4,desktop_width/4]
        for j,offset in enumerate(offsets):
            monitor(x+offset,z,direction,prefix+("a" if j==0 else "b"))
            chair(x+offset,z+r*.70,direction)
        furniture.append({"id":prefix,"type":"teacher" if teacher else "student-desk",
                           "x":x,"z":z,"width":desktop_width,"direction":direction})

    for row,z in enumerate(cfg["rows"],1):
        for col,x in enumerate(cfg["columns"],1):
            station(x,z,front,cfg["deskWidth"],f"desk-{row}-{col}")
    station(*cfg["teacher"],-front,1.70,"teacher",True)
    # Front: fixed writing board, ONE projection screen with independently toggled fabric/bar.
    board_z = front_z + rear*.10
    bw=min(width-1.1,6.55)
    box("recessed porcelain board rim",cx,1.93,board_z,bw+.11,1.73,.07,"metal","front_board")
    box("porcelain writing board",cx,1.93,board_z+rear*.048,bw,1.62,.035,"whiteboard","front_board")
    box("pen rest",cx,1.09,board_z+rear*.115,bw,.035,.16,"metal","front_board")
    box("motorised screen cassette",cx,3.23,front_z+rear*.22,bw+.12,.15,.16,"metal","screen_housing")
    box("lowered screen",cx,2.12,front_z+rear*.26,bw-.10,1.89,.032,"screen","projection_screen")
    box("screen weight bar",cx,1.16,front_z+rear*.28,bw,.055,.055,"metal","projection_bar")
    pjz=front_z+rear*3.0
    box("projector mount",cx,3.29,pjz,.10,.28,.10,"darkmetal")
    box("ceiling projector",cx,3.11,pjz,.40,.16,.33,"white","projector")
    box("projector lens",cx,3.11,pjz+front*.179,.105,.10,.026,"electronics","projector_lens")

    # Rear meeting table and long textbook shelving (furniture positions are approximate).
    tx,tz=cfg["meeting"]
    box("conference table",tx,.755,tz,2.15,.075,.80,"oak")
    for dx in (-.91,.91):
        for dz in (-.30,.30):box("meeting table leg",tx+dx,.365,tz+dz,.06,.73,.06,"metal")
    for dx in (-.66,0,.66):chair(tx+dx,tz+front*.66,-front)
    sx,sz=cfg["shelf"]
    box("shelf back",sx,1.04,sz+rear*.19,1.18,2.0,.045,"oak")
    for dx in (-.58,.58):box("shelf side",sx+dx,1.04,sz,.045,2.0,.43,"oak")
    for y in (.13,.53,.94,1.36,1.77,2.06):
        box("shelf board",sx,y,sz,1.20,.055,.43,"oak")
    for level,y in enumerate((.30,.71,1.12,1.54,1.92)):
        for i in range(9):
            box("textbook",sx-.48+i*.108,y,sz,.081,.26,.29,("book1","book2","book3")[(level+i)%3])
    # Ceiling-mounted lighting and acoustic panels.
    for z in np.linspace(zmin+1.6,zmax-1.6,6):
        for x in (cx-width*.22,cx+width*.22):
            box("luminaire trim",x,3.40,float(z),1.55,.07,.35,"metal","ceiling_fittings")
            box("luminaire",x,3.35,float(z),1.47,.035,.29,"lamp","ceiling_fittings")

    scene=trimesh.Scene()
    for (group,mat), meshes in parts.items():
        merged=trimesh.util.concatenate(meshes)
        # PBR material must survive geometry merging.
        merged.visual=TextureVisuals(material=materials[mat])
        name=f"{room}_{group}_{mat}" if group!=mat else f"{room}_{group}"
        scene.add_geometry(merged, geom_name=name, node_name=name)
    path=OUT/f"room-{room}.glb"
    path.write_bytes(scene.export(file_type="glb"))
    loaded=trimesh.load(path,force="scene")
    names=set(loaded.graph.nodes_geometry)
    assert f"{room}_projection_screen_screen" in names
    assert f"{room}_projection_bar_metal" in names
    assert len(furniture)==16
    assert len(cfg["columns"])==3 and len(cfg["rows"])==5 and len(cfg["doors"])==2
    stats={"room":room,"studentDesks":15,"studentSeats":30,"studentPCs":30,
           "teacherPCs":1,"teacherSide":cfg["teacherSide"],"frontDirection":front,
           "doorCount":2,"doorZ":[d["z"] for d in cfg["doors"]],
           "projectionScreenCount":1,"projectorCount":1,"writingWhiteboardCount":1,
           "dimensionsApproximate":True,"bounds":cfg["bounds"],
           "meshes":len(loaded.geometry),"triangles":sum(len(m.faces) for m in loaded.geometry.values()),
           "glb_bytes":path.stat().st_size,"workstations":furniture}
    (OUT/f"room-{room}-quality.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{room}: {stats['studentSeats']} seats / {stats['meshes']} meshes / "
          f"{stats['triangles']} triangles / {stats['glb_bytes']:,} bytes")


if __name__=="__main__":
    for number, config in LAYOUT.items():
        build(number,config)
