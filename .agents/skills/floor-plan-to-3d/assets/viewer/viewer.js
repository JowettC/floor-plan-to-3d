import * as THREE from './vendor/three.module.min.js';
import { createNavigation } from './navigation.js';

const byId = id => document.getElementById(id);
const canvas = byId('scene');
const stage = byId('stage');
const status = byId('status');
const walkRadius = .19;
const headroom = 1.8;
const degrees = THREE.MathUtils.degToRad;

function bounds(points) {
  const box = {minX:Infinity,maxX:-Infinity,minZ:Infinity,maxZ:-Infinity};
  for (const [x,z] of points) {
    box.minX=Math.min(box.minX,x); box.maxX=Math.max(box.maxX,x);
    box.minZ=Math.min(box.minZ,z); box.maxZ=Math.max(box.maxZ,z);
  }
  return box;
}

function pointInRoom(x,z,room) {
  let inside=false;
  const pts=room.outline;
  for (let i=0,j=pts.length-1; i<pts.length; j=i++) {
    const [xi,zi]=pts[i],[xj,zj]=pts[j];
    if ((zi>z)!==(zj>z) && x < xi+(xj-xi)*(z-zi)/(zj-zi)) inside=!inside;
  }
  return inside;
}

// All rectangular obstructions use the same horizontal frame as their meshes.
function obstacle(x,z,width,depth,yaw) {
  return {x,z,hw:width/2,hd:depth/2,c:Math.cos(yaw),s:Math.sin(yaw)};
}
function meets(rect,x,z,radius) {
  const dx=x-rect.x,dz=z-rect.z;
  const u=Math.abs(dx*rect.c-dz*rect.s)-rect.hw;
  const v=Math.abs(dx*rect.s+dz*rect.c)-rect.hd;
  return Math.hypot(Math.max(0,u),Math.max(0,v))<radius;
}

function buildPlan(plan) {
  const root=new THREE.Group(),full=new THREE.Group(),low=new THREE.Group();
  root.add(full,low);
  const materials=new Map();
  function paint(color) {
    if (!materials.has(color)) materials.set(color,new THREE.MeshStandardMaterial({color,roughness:.84}));
    return materials.get(color);
  }
  const wallPaint=paint('#ece8dc'), capPaint=paint('#d3cdbd'), framePaint=paint('#59665f');
  const glass=new THREE.MeshStandardMaterial({color:'#a9cfdd',transparent:true,opacity:.24,depthWrite:false,roughness:.22,side:THREE.DoubleSide});
  const boxGeo=new THREE.BoxGeometry(1,1,1);
  function box(parent,material,x,y,z,width,height,depth,yaw=0) {
    if (Math.min(width,height,depth)<.0001) return;
    const mesh=new THREE.Mesh(boxGeo,material);
    mesh.scale.set(width,height,depth); mesh.position.set(x,y,z); mesh.rotation.y=yaw;
    mesh.castShadow=material!==glass; mesh.receiveShadow=material!==glass; parent.add(mesh);
  }
  const footprint=plan.rooms.flatMap(room=>room.outline);
  const extents=bounds([...footprint,...plan.walls.flatMap(wall=>[wall.a,wall.b])]);
  const blockers=[],bridges=[];
  const rooms=plan.rooms;
  const neutralFloors=['#d5c4ac','#d1c2ac','#dbd0bd','#cbbfae'];
  rooms.forEach((room,i)=>{
    const shape=new THREE.Shape();
    room.outline.forEach(([x,z],j)=>j ? shape.lineTo(x,-z) : shape.moveTo(x,-z));
    shape.closePath();
    const geometry=new THREE.ExtrudeGeometry(shape,{depth:.055,bevelEnabled:false}).rotateX(-Math.PI/2);
    const mesh=new THREE.Mesh(geometry,paint(room.color??neutralFloors[i%neutralFloors.length]));
    mesh.position.y=-.055; mesh.receiveShadow=true; root.add(mesh);
  });

  for (const wall of plan.walls) {
    const dx=wall.b[0]-wall.a[0],dz=wall.b[1]-wall.a[1],length=Math.hypot(dx,dz);
    const ux=dx/length,uz=dz/length,yaw=-Math.atan2(dz,dx),thickness=wall.thickness??.12;
    const height=plan.ceilingHeight, cut=Math.min(1.02,height*.44);
    const rect=(lo,hi,depth)=>obstacle(wall.a[0]+ux*(lo+hi)/2,wall.a[1]+uz*(lo+hi)/2,hi-lo,depth,yaw);
    function section(lo,hi,bottom,top,mat,depth=thickness) {
      const r=rect(lo,hi,depth);
      box(full,mat,r.x,(top+bottom)/2,r.z,hi-lo,top-bottom,depth,yaw);
      const shortened=Math.min(top,cut);
      if (shortened<=bottom) return;
      box(low,mat,r.x,(shortened+bottom)/2,r.z,hi-lo,shortened-bottom,depth,yaw);
      if (top>cut && mat===wallPaint) box(low,capPaint,r.x,cut+.001,r.z,hi-lo,.002,depth,yaw);
    }
    function solid(lo,hi) {
      if (hi<=lo) return;
      section(lo,hi,0,height,wallPaint);
      blockers.push(rect(lo,hi,thickness));
    }
    let from=0;
    for (const op of [...(wall.openings??[])].sort((a,b)=>a.offset-b.offset)) {
      const lo=op.offset,hi=lo+op.width,bottom=op.sill??0,top=bottom+op.height;
      solid(from,lo); section(lo,hi,0,bottom,wallPaint); section(lo,hi,top,height,wallPaint);
      if (op.type==='window') {
        const rail=Math.min(.032,op.width/5,op.height/5);
        const depth=Math.min(.065,thickness);
        section(lo,lo+rail,bottom,top,framePaint,depth); section(hi-rail,hi,bottom,top,framePaint,depth);
        section(lo+rail,hi-rail,bottom,bottom+rail,framePaint,depth); section(lo+rail,hi-rail,top-rail,top,framePaint,depth);
        section(lo+rail,hi-rail,bottom+rail,top-rail,glass,.009);
        // Mark glazing on the cut surface even when the real sill is higher.
        // The full-height layer always keeps the drawn head and sill heights.
        if (top>cut) {
          const line=rect(lo+rail/2,hi-rail/2,depth);
          box(low,paint('#709797'),line.x,cut+.004,line.z,op.width-rail,.003,Math.min(.04,depth),yaw);
        }
      }
      if (op.type==='window' || bottom>.001 || top<headroom) blockers.push(rect(lo,hi,thickness));
      else {
        const bridge=rect(lo,hi,thickness+.012);
        bridges.push(bridge);
        // Some drawings stop room finishes at the jamb faces. The threshold
        // lies 3 mm below flush so a centreline-traced floor hides it cleanly.
        box(root,paint('#c9bfad'),bridge.x,-.027,bridge.z,hi-lo,.048,thickness+.012,yaw);
      }
      from=hi;
    }
    solid(from,length);
  }
  for (const item of plan.furniture??[]) {
    const [x,z]=item.center,yaw=degrees(item.yaw??0);
    box(root,paint(item.color??'#9a7861'),x,item.height/2,z,item.width,item.height,item.depth,yaw);
    blockers.push(obstacle(x,z,item.width,item.depth,yaw));
  }
  function canStand(x,z,radius=walkRadius) {
    if (!rooms.some(room=>pointInRoom(x,z,room)) && !bridges.some(rect=>meets(rect,x,z,.001))) return false;
    return blockers.every(rect=>!meets(rect,x,z,radius));
  }
  function roomView(room) {
    const b=bounds(room.outline),w=b.maxX-b.minX,d=b.maxZ-b.minZ;
    const cx=(b.minX+b.maxX)/2,cz=(b.minZ+b.maxZ)/2;
    if (pointInRoom(cx,cz,room) && canStand(cx,cz)) return {x:cx,z:cz,yaw:0,pitch:0};
    // Search the whole concave polygon. Sparse initial samples handle normal
    // rooms, and an offset mesh then catches smaller accessible pockets.
    for (const n of [9,24,61]) {
      let nearest=null,distance=Infinity;
      for (let i=0;i<n;i++) for (let j=0;j<n;j++) {
        const x=b.minX+w*(i+.5)/n,z=b.minZ+d*(j+.5)/n,delta=Math.hypot(x-cx,z-cz);
        if (delta<distance && pointInRoom(x,z,room) && canStand(x,z)) {
          nearest={x,z,yaw:Math.atan2(x-cx,z-cz),pitch:0}; distance=delta;
        }
      }
      if (nearest) return nearest;
    }
    return null;
  }
  const roomViews=rooms.map(roomView);
  let spawn=roomViews.find(Boolean);
  if (plan.start && canStand(...plan.start.position)) {
    spawn={x:plan.start.position[0],z:plan.start.position[1],yaw:degrees(plan.start.yaw??0),pitch:0};
  }
  let walk=false;
  function setWalls() {
    full.visible=walk || !byId('cutaway').checked;
    low.visible=!full.visible;
  }
  setWalls();
  return {root,footprint,bounds:extents,ceilingHeight:plan.ceilingHeight,walkRadius,walkable:Boolean(spawn),
    spawn:spawn??{x:extents.minX,z:extents.minZ,yaw:0,pitch:0}, roomViews,canStand,setWalls,
    setWalkMode(enabled){walk=enabled;setWalls();}};
}

function startViewer(plan) {
  byId('plan-title').textContent=plan.title;
  document.title=plan.title;
  byId('scale').textContent=plan.scale==='measured'?'Measured scale':'Approximate scale';
  for (const note of plan.notes??[]) {
    const li=document.createElement('li'); li.textContent=note; byId('notes-list').append(li);
  }
  byId('plan-notes').hidden=!plan.notes?.length;
  const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:false});
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1,1.7));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  const scene=new THREE.Scene();
  scene.background=new THREE.Color('#f4f3eb');
  const model=buildPlan(plan);
  scene.add(model.root);
  const {minX,maxX,minZ,maxZ}=model.bounds;
  const span=Math.max(maxX-minX,maxZ-minZ,model.ceilingHeight,2);
  const cx=(minX+maxX)/2,cz=(minZ+maxZ)/2;
  const hemisphere=new THREE.HemisphereLight(0xfffaf0,0xb7bfc1,2.35); scene.add(hemisphere);
  const sun=new THREE.DirectionalLight(0xffedcf,2.15);
  sun.position.set(cx-span*.6,span*1.55,cz+span*.65);
  sun.target.position.set(cx,0,cz); scene.add(sun,sun.target);
  sun.castShadow=true; sun.shadow.mapSize.set(1024,1024);
  Object.assign(sun.shadow.camera,{left:-span,right:span,top:span,bottom:-span,near:.05,far:span*4});
  sun.shadow.camera.updateProjectionMatrix(); sun.shadow.bias=-.00035; sun.shadow.normalBias=.008;
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(span*10,span*10),new THREE.ShadowMaterial({opacity:.14}));
  ground.rotation.x=-Math.PI/2;ground.position.set(cx,-.058,cz);ground.receiveShadow=true;scene.add(ground);
  const camera=new THREE.PerspectiveCamera(42,1,.025,span*35);
  let dirty=true;
  const touch=matchMedia('(pointer:coarse)');
  function hint(mode) {
    byId('hint').textContent=mode==='walk' ?
      (touch.matches?'Hold arrows to walk · Drag to look':'WASD to walk · Drag to look · Esc to exit') :
      (touch.matches?'Drag to orbit · Pinch to zoom · Two fingers to pan':'Drag to orbit · Space + drag to pan · Scroll to zoom');
  }
  function modeChanged(mode) {
    stage.dataset.mode=mode;
    byId('orbit').setAttribute('aria-pressed',String(mode==='orbit'));
    byId('walk').setAttribute('aria-pressed',String(mode==='walk'));
    hint(mode);ground.visible=mode==='orbit';renderer.shadowMap.needsUpdate=true;dirty=true;
  }
  const nav=createNavigation({THREE,camera,canvas,model,onModeChange:modeChanged});
  modeChanged('orbit');
  touch.addEventListener('change',()=>hint(nav.mode));
  byId('walk').disabled=!model.walkable;
  byId('room').disabled=!model.walkable;
  const focus=()=>canvas.focus({preventScroll:true});
  byId('orbit').onclick=()=>{nav.setMode('orbit'); focus();};
  byId('walk').onclick=()=>{nav.setMode('walk'); focus();};
  byId('reset').onclick=()=>{nav.reset(); focus();};
  byId('zoom-in').onclick=()=>{nav.zoomBy(1.23);focus();};
  byId('zoom-out').onclick=()=>{nav.zoomBy(1/1.23);focus();};
  byId('cutaway').onchange=()=>{model.setWalls();renderer.shadowMap.needsUpdate=true;dirty=true;};
  plan.rooms.forEach((room,i)=>{
    if (model.roomViews[i]) byId('room').append(new Option(room.name,String(i)));
  });
  byId('room').onchange=e=>{
    if (e.target.value!=='') nav.visit(model.roomViews[Number(e.target.value)]);
    e.target.value='';focus();
  };
  function resize() {
    const {width,height}=canvas.getBoundingClientRect();
    renderer.setSize(width,height,false);nav.resize(width,height);dirty=true;
  }
  new ResizeObserver(resize).observe(stage);resize();
  const previous=new THREE.Matrix4(),projection=new THREE.Matrix4();
  let last=performance.now();
  function tick(now) {
    nav.update((now-last)/1000);last=now;
    if (dirty || !previous.equals(camera.matrixWorld) || !projection.equals(camera.projectionMatrix)) {
      renderer.render(scene,camera);previous.copy(camera.matrixWorld);projection.copy(camera.projectionMatrix);dirty=false;
    }
    requestAnimationFrame(tick);
  }
  status.hidden=true;
  for (const id of ['top-tools','zoom-tools','view-tools']) byId(id).hidden=false;
  requestAnimationFrame(tick);
}

async function openPlan() {
  let response;
  try { response=await fetch('./plan.json'); }
  catch { throw new Error('Serve the viewer folder over local HTTP to open plan.json.'); }
  if (!response.ok) throw new Error('The viewer could not load plan.json.');
  const plan=await response.json();
  if (!plan.rooms?.length || !Array.isArray(plan.walls)) throw new Error('The plan needs room outlines and a walls array.');
  startViewer(plan);
}
openPlan().catch(error=>{
  status.hidden=false;
  status.textContent=/webgl/i.test(error.message)?'This 3D viewer needs WebGL 2. Enable browser graphics acceleration or use a WebGL-capable browser.':error.message;
});
