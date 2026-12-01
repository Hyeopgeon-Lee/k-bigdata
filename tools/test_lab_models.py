"""Inspect exported lab assets, not just the builder's requested counts."""
import json
from pathlib import Path
import numpy as np
import trimesh

root=Path(__file__).resolve().parents[1]
layout=json.loads((root/'tour/lab-layout.json').read_text())
for n,cfg in layout.items():
    path=root/f'tour/models/room-{n}.glb'
    data=json.loads((path.parent/f'room-{n}-quality.json').read_text())
    scene=trimesh.load(path,force='scene')
    assert data['studentDesks']==15 and data['studentSeats']==30 and data['studentPCs']==30
    assert data['teacherPCs']==1 and data['doorCount']==2
    assert data['frontDirection']==(-1 if n=='8316' else 1)
    assert data['teacherSide']==('right' if n=='8316' else 'left')
    assert len(data['workstations'])==16 and len({w['id'] for w in data['workstations']})==16
    assert data['projectionScreenCount']==data['projectorCount']==data['writingWhiteboardCount']==1
    nodes=set(scene.graph.nodes_geometry)
    for part in ('projection_screen_screen','projection_bar_metal','projector_white','front_board_whiteboard','walls_wall','ceiling'):
        assert f'{n}_{part}' in nodes,(n,part)
    # Every display is a separate connected box even when exported in one material batch.
    display=scene.geometry[f'{n}_display']
    assert len(display.split(only_watertight=False))==31,(n,len(display.split(only_watertight=False)))
    seats=scene.geometry[f'{n}_chair']
    # 31 student/instructor chairs + 3 rear-meeting chairs; each has seat and back.
    assert len(seats.split(only_watertight=False))==34*2,(n,'chair meshes')
    xmin,xmax,zmin,zmax=cfg['bounds']; cx=(xmin+xmax)/2;cz=(zmin+zmax)/2
    assert abs(scene.extents[0]-(xmax-xmin))<.35
    assert abs(scene.extents[2]-(zmax-zmin))<.35
    # Wall mesh must leave both door apertures clear at walking height.
    walls=scene.geometry[f'{n}_walls_wall']
    tri=walls.triangles
    x=(xmax if cfg['doorSide']==1 else xmin)-cx
    for door in cfg['doors']:
        z=door['z']-cz
        wall_near=(np.abs(tri[:,:,0]-x).max(axis=1)<.15)
        crosses=(tri[:,:,2].min(axis=1)<z+.45)&(tri[:,:,2].max(axis=1)>z-.45)
        at_height=(tri[:,:,1].min(axis=1)<2.6)&(tri[:,:,1].max(axis=1)>.3)
        assert not np.any(wall_near&crosses&at_height),(n,door['id'],'blocked doorway')
    assert data['dimensionsApproximate'] and path.stat().st_size<1_000_000
    assert data['glb_bytes']==path.stat().st_size and data['triangles']>12_000
    print(f'PASS {n}: 31 PC displays, 34 chairs incl. teacher and rear table, 2 open doorways, GLB size {path.stat().st_size:,} B')
