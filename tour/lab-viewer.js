import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {loadLabLayout,labCenter,approach} from './lab-navigation.mjs';

const id=document.body.dataset.room, $=name=>document.getElementById(name);
const root=$('view'),loading=$('loading');
let model,control,camera,renderer,cfg,screenDown=false,viewMode='perspective';
const error=message=>{
 $('loading-text').textContent=message;
 $('status-actions').hidden=false;loading.hidden=false;
};
function setScreen(down){
 screenDown=down;
 for(const name of [id+'_projection_screen_screen',id+'_projection_bar_metal']){
   const part=model?.getObjectByName(name);if(part)part.visible=down;
 }
 $('screen').setAttribute('aria-pressed',String(down));
 $('screen').textContent=down?'전동 스크린 올리기':'전동 스크린 내리기';
}
function cutaway(mode){
 if(!model)return;
 model.traverse(node=>{
   if(!node.isMesh)return;
   const n=node.name;
   if(n.startsWith(id+'_ceiling')||n.startsWith(id+'_walls')||n.startsWith(id+'_wall_trim')||n.startsWith(id+'_windows')||n.startsWith(id+'_window_frames')){
     node.visible=mode==='entrance';
   }
 });
}
function view(mode){
 if(!model)return;
 viewMode=mode;cutaway(mode);
 const [xmin,xmax,zmin,zmax]=cfg.bounds,[cx,cz]=labCenter(cfg);
 const length=zmax-zmin,width=xmax-xmin,front=cfg.front,frontZ=(front===-1?zmin:zmax)-cz;
 const aspect=innerWidth/innerHeight;
 const scale=Math.max(1, .76/aspect);
 const set=(pos,target)=>{
   camera.position.set(...pos);control.target.set(...target);control.update();
 };
 if(mode==='entrance'){
   const [x,z]=approach(cfg,cfg.doors[0]);
   set([x-cx,1.64,z-cz],[0,1.35,0]);
 }else if(mode==='front'){
   set([0,3.0,frontZ-front*6.2],[0,1.9,frontZ-front*.2]);
 }else{
   set([width*.93*scale,length*.88*scale,-front*length*.89*scale],[0,.55,0]);
 }
}
async function init(){
 try{
   cfg=(await loadLabLayout())[id];if(!cfg)throw new Error('Unknown lab');
   const scene=new T.Scene();scene.background=new T.Color('#dce5eb');
   renderer=new T.WebGLRenderer({antialias:!matchMedia('(pointer:coarse)').matches,alpha:false,powerPreference:'high-performance'});
   renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.24;
   renderer.setPixelRatio(Math.min(devicePixelRatio,1.6));renderer.setSize(innerWidth,innerHeight);root.append(renderer.domElement);
   camera=new T.PerspectiveCamera(55,innerWidth/innerHeight,.07,250);
   const hemi=new T.HemisphereLight(0xf8faff,0xb0bbcc,2.0);scene.add(hemi);
   const sun=new T.DirectionalLight(0xfff4e9,1.8);sun.position.set(-7,18,10);scene.add(sun);
   for(const z of [-6,0,6]){const l=new T.PointLight(0xf7fbff,8,14,2);l.position.set(0,3,z);scene.add(l)}
   control=new OrbitControls(camera,renderer.domElement);control.enableDamping=true;control.dampingFactor=.07;control.minDistance=.8;control.maxDistance=110;control.maxPolarAngle=Math.PI*.495;
   model=(await new GLTFLoader().loadAsync('/tour/models/room-'+id+'.glb')).scene;
   model.traverse(n=>{if(n.isMesh)n.receiveShadow=false});scene.add(model);
   setScreen(false);view('perspective');loading.hidden=true;window.labViewerReady=true;
   $('perspective').addEventListener('click',()=>view('perspective'));
   $('entrance').addEventListener('click',()=>view('entrance'));
   $('front').addEventListener('click',()=>view('front'));
   $('screen').addEventListener('click',()=>{setScreen(!screenDown);view('front')});
   addEventListener('resize',()=>{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight);if(viewMode==='perspective')view(viewMode)});
   function frame(){requestAnimationFrame(frame);control.update();renderer.render(scene,camera)}frame();
 }catch(e){console.error('Lab view loading error',e);error('3D 모델을 열 수 없습니다. WebGL 지원 또는 네트워크 상태를 확인해 주세요.')}
}
$('retry').addEventListener('click',()=>location.reload());
init();
