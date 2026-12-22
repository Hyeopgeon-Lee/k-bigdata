import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {LAB_IDS,labObstacles,collides,doorAt,approach,labPath} from '../tour/lab-navigation.mjs';
const labs=JSON.parse(readFileSync(new URL('../tour/lab-layout.json',import.meta.url)));
let count=0;
for(const id of LAB_IDS){
 const r=labs[id],boxes=labObstacles(r);
 assert.equal(boxes.length,18);
 for(const d of r.doors){
   assert.equal(doorAt(r,d.z).id,d.id);
   assert.equal(doorAt(r,d.z+.72),undefined);
   assert.equal(collides(r,...approach(r,d)),false);
 }
 for(const z of r.rows)for(const x of r.columns)assert.ok(collides(r,x,z));
 // Sample multiple positions in the aisles and between the desk rows; every
 // valid region point should connect to either open entrance without a collision.
 const [xmin,xmax,zmin,zmax]=r.bounds;
 for(let z=zmin+.55;z<zmax-.55;z+=1.43)for(let x=xmin+.34;x<xmax-.34;x+=1.33){
   if(collides(r,x,z))continue;
   const from=[x,z],to=approach(r,r.doors[0]),path=labPath(r,from,to);
   assert.ok(path, id+' unreachable passage '+from);
   let prev=from;
   for(const pt of path){
     const n=Math.ceil(Math.hypot(pt[0]-prev[0],pt[1]-prev[1])/.04)||1;
     for(let i=1;i<=n;i++){
       const q=prev.map((v,j)=>v+(pt[j]-v)*i/n);
       assert.equal(collides(r,...q),false,id+' blocked route '+q);
     }
     prev=pt;
   }
   assert.deepEqual(path.at(-1),to);count++;
 }
 assert.equal(labPath(r,approach(r,r.doors[0]),[r.columns[0],r.rows[0]]),null);
 assert.ok(labPath(r,approach(r,r.doors[0]),approach(r,r.doors[1])));
}
console.log('PASS navigation:',count,'sampled aisle-to-door paths; both entrances; blocked furniture');
