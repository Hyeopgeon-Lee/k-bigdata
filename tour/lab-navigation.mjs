// Shared plan-based navigation. Coordinates are approximate metres.
// The GLB builder reads the same lab-layout.json; keep door/furniture locations aligned.
export const LAB_IDS = ['8316','8320'];
export async function loadLabLayout(url=new URL('./lab-layout.json',import.meta.url)){
 const response=await fetch(url);
 if(!response.ok)throw new Error('실습실 배치 정보를 불러오지 못했습니다.');
 const layout=await response.json();
 for(const id of LAB_IDS){
   const r=layout[id];
   if(!r||r.columns.length!==3||r.rows.length!==5||r.doors.length!==2)throw new Error('Invalid lab layout '+id);
 }
 return layout;
}
export function labCenter(r){
 const [xmin,xmax,zmin,zmax]=r.bounds;
 return [(xmin+xmax)/2,(zmin+zmax)/2];
}
export function doorX(r){return r.bounds[r.doorSide===1?1:0]}
export function labObstacles(r){
 // Pair desk plus its two occupied chairs, with passage width between rows.
 const result=[];
 const station=(x,z,width,direction)=>{
   const rear=-direction;
   result.push([x-width/2,x+width/2,Math.min(z-.39,z+rear*1.0),Math.max(z+.39,z+rear*1.0)]);
 };
 for(const z of r.rows)for(const x of r.columns)station(x,z,r.deskWidth,r.front);
 station(...r.teacher,1.70,-r.front);
 const [mx,mz]=r.meeting;
 result.push([mx-1.075,mx+1.075,Math.min(mz-.4,mz+r.front*.95),Math.max(mz+.4,mz+r.front*.95)]);
 const [sx,sz]=r.shelf;
 result.push([sx-.60,sx+.60,sz-.23,sz+.23]);
 return result;
}
export function collides(r,x,z,pad=.17,obstacles=labObstacles(r)){
 return obstacles.some(([a,b,c,d])=>x>a-pad&&x<b+pad&&z>c-pad&&z<d+pad);
}
export function doorAt(r,z){return r.doors.find(d=>Math.abs(d.z-z)<r.doorWidth/2-.12)}
export function approach(r,door){return [doorX(r)-r.doorSide*.40,door.z]}
export function nearestDoor(r,z){return [...r.doors].sort((a,b)=>Math.abs(a.z-z)-Math.abs(b.z-z))[0]}
export function labPath(r,from,to){
 // Grid BFS is deterministic and keeps the route inside the room. Exact start/goal
 // are joined only when the segment is walkable; no furniture or diagonal shortcuts.
 const [xmin,xmax,zmin,zmax]=r.bounds, step=.20, margin=.18;
 const boxes=labObstacles(r);
 const open=(x,z)=>x>=xmin+margin&&x<=xmax-margin&&z>=zmin+margin&&z<=zmax-margin&&!collides(r,x,z,.17,boxes);
 const segment=(a,b)=>{
   if(!open(...a)||!open(...b))return false;
   // Exact slab intersection with expanded obstacles prevents cutting across
   // corners between samples (especially between the narrower 8320 aisles).
   for(const [x0,x1,z0,z1] of boxes){
     let lo=0,hi=1;
     for(const [k,min,max] of [[0,x0-.17,x1+.17],[1,z0-.17,z1+.17]]){
       const delta=b[k]-a[k];
       if(Math.abs(delta)<1e-10){if(a[k]<=min||a[k]>=max){lo=1;hi=0;break;}continue;}
       const t0=(min-a[k])/delta,t1=(max-a[k])/delta;
       lo=Math.max(lo,Math.min(t0,t1));hi=Math.min(hi,Math.max(t0,t1));
     }
     if(lo<hi)return false;
   }
   return true;
 };
 if(!open(...to))return null;
 if(segment(from,to))return [to];
 const nx=Math.floor((xmax-xmin-2*margin)/step)+1,nz=Math.floor((zmax-zmin-2*margin)/step)+1;
 const xy=k=>[xmin+margin+(k%nx)*step,zmin+margin+Math.floor(k/nx)*step];
 const nearest=p=>{
   let best=-1,bestD=Infinity;
   for(let k=0;k<nx*nz;k++){const q=xy(k),d=Math.hypot(q[0]-p[0],q[1]-p[1]);if(d<bestD&&d<=.50&&open(...q)&&segment(p,q)){best=k;bestD=d;}}
   return best;
 };
 // A player may have just crossed the region boundary. Pull only that small
 // exterior margin inwards before finding the nearest grid point.
 const startPoint=[Math.min(xmax-margin,Math.max(xmin+margin,from[0])),Math.min(zmax-margin,Math.max(zmin+margin,from[1]))];
 const start=nearest(startPoint),goal=nearest(to);
 if(start<0||goal<0)return null;
 const prev=new Int32Array(nx*nz).fill(-2),queue=[start];prev[start]=-1;
 for(let head=0;head<queue.length&&prev[goal]===-2;head++){
   const k=queue[head],i=k%nx,j=Math.floor(k/nx);
   for(const [u,v] of [[i-1,j],[i+1,j],[i,j-1],[i,j+1]]){
     if(u<0||u>=nx||v<0||v>=nz)continue;
     const p=v*nx+u;
     if(prev[p]!==-2||!open(...xy(p))||!segment(xy(k),xy(p)))continue;
     prev[p]=k;queue.push(p);
   }
 }
 if(prev[goal]===-2)return null;
 const raw=[to];for(let k=goal;k!==-1;k=prev[k])raw.push(xy(k));
 raw.push(startPoint);raw.reverse();
 const points=[];let anchor=startPoint,i=1;
 if(Math.hypot(...[startPoint[0]-from[0],startPoint[1]-from[1]])>.001)points.push(startPoint);
 while(i<raw.length){
   let far=i;while(far+1<raw.length&&segment(anchor,raw[far+1]))far++;
   points.push(raw[far]);anchor=raw[far];i=far+1;
 }
 return points;
}
