import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

const $=s=>document.querySelector(s);
const keys=['server','lab','equipment'];
const names=['Salle des serveurs','Laboratoire','Salle des équipements'];
const short=['Serveurs','Laboratoire','Équipements'];
const modes={normal:'Normal',heat:'Surchauffe',humidity:'Humidité élevée',offline:'Déconnexion',fault:'Capteur défectueux'};
const decimal=n=>n.toFixed(1).replace('.',',');
const palette=['#76d8b0','#ffbd57','#ff9086','#99aec6'];
const panels=[],pins=[],levels=[3,3,3],hist=[[],[],[]],events=[],previous={};
let selected=-1;
let focusRoom=()=>{},busy=false,demo=false,seq=0,drawState=()=>{},lastState={};
const fmt=x=>new Date(x).toLocaleTimeString('fr-FR');
function log(message){
  const at=new Date();
  events.unshift([at.toISOString(),message]);events.length=Math.min(events.length,250);
  $('#event').textContent=fmt(at)+'   ·   '+message;
  const el=document.createElement('p');el.textContent=$('#event').textContent;
  $('#events').prepend(el);if($('#events').children.length>250)$('#events').lastChild.remove();
}
$('#journal').onclick=()=>$('dialog').showModal();
$('#close').onclick=()=>$('dialog').close();
$('#export').onclick=()=>{
  const el=document.createElement('a');
  el.href=URL.createObjectURL(new Blob(['\ufeffDate UTC;Événement\n'+events.map(r=>r.join(';')).join('\n')],{type:'text/csv'}));
  el.download='CloudTwin-session.csv';el.click();setTimeout(()=>URL.revokeObjectURL(el.href),2000);
};
$('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
function chart(i,field,range){
  const line=field==='temperature'?'#ffb76e':'#62c5ff';
  const series=hist[i].filter(p=>Date.now()-Date.parse(p.time)<300000);
  if(!series.length||!range)return '';
  const values=series.map(p=>p[field]),lo=Math.min(...values,range[0]),hi=Math.max(...values,range[1]);
  const scale=v=>29-26*(v-lo)/(hi-lo);
  const top=scale(range[1]),bottom=scale(range[0]);
  let path='',last=0;
  for(const p of series){
    const t=Date.parse(p.time),x=150-(Date.now()-t)/2000,y=scale(p[field]);
    path+=(t-last>11000?'M':'L')+x.toFixed(1)+' '+y.toFixed(1);last=t;
  }
  return `<rect y="${top}" width="150" height="${bottom-top}" fill="#2a3d4d" stroke="none"/>
    <path d="M0 ${top}h150 M0 ${bottom}h150" stroke="#61798a" stroke-dasharray="3 4" stroke-width=".7"/>`+
    '<path d="'+path+'" stroke="'+line+'" stroke-width="1.6" vector-effect="non-scaling-stroke"/>';
}
for(const [i,key] of keys.entries()){
  const card=document.createElement('article');
  card.innerHTML=`<div class="flex"><button class="name"><span class="code">0${i+1}</span>${names[i]}</button><span class="pill push">…</span></div>
  <div class="id"></div><div class="metrics">${['Température','Humidité'].map(t=>'<section><small>'+t+'</small><b>—</b><svg viewBox="0 0 150 32" preserveAspectRatio="none" aria-label="Historique sur 5 minutes"></svg></section>').join('')}</div>
  <div class="note"></div><div class="flex bottom"><small>Scénario</small><select class="push" aria-label="Scénario · ${names[i]}">${Object.entries(modes).map(([v,t])=>'<option value="'+v+'">'+t+'</option>').join('')}</select></div>`;
  $('#cards').append(card);panels.push(card);
  const pin=document.createElement('div');pin.hidden=true;pin.className='pin';$('#stage').prepend(pin);pins.push(pin);
  card.querySelector('button').onclick=()=>focusRoom(i);
  card.querySelector('select').onchange=e=>command(key,e.target.value);
  fetch('/history/'+key).then(r=>r.json()).then(rows=>{
    if(Array.isArray(rows))hist[i]=[...new Map([...rows.reverse(),...hist[i]].map(p=>[p.time,p])).values()];
  }).catch(()=>{});
}
function inspect(){
  const i=selected,r=lastState.rooms?.[keys[i]],p=r?.latest;
  const detail=$('#detail');detail.hidden=i<0||!r;
  if(detail.hidden)return;
  const fresh=['normal','out_of_range'].includes(r.status);
  const messages=[];
  if(!fresh)messages.push('Vérifier la publication MQTT et les rejets de validation.');
  else for(const field of ['temperature','humidity']){
    const [lo,hi]=r[field+'_range'],v=p[field];
    if(v<lo||v>hi)messages.push((field==='temperature'?'Température':'Humidité')+' : '+decimal(Math.abs(v-(v<lo?lo:hi)))+(field==='temperature'?' °C':' points')+(v<lo?' sous le minimum.':' au-dessus du maximum.'));
  }
  detail.innerHTML='<div class="mono">CAPTEUR 0'+(i+1)+'</div><strong>'+names[i]+'</strong><p style="color:'+palette[levels[i]]+'">'+(messages.join(' ')||'Mesures dans les plages prévues.')+'</p><small>Température · '+r.temperature_range.join(' – ')+' °C</small><small>Humidité · '+r.humidity_range.join(' – ')+' %</small><small>Dernière mesure · '+(p?fmt(p.time):'—')+'</small>';
}
function display(data){
  lastState=data;
  const alerts=data.alerts||[],fired=alerts.filter(a=>a.state==='firing').length;
  $('#live').textContent=data.rooms?'EN DIRECT':'HORS LIGNE';
  $('#live').style.color=data.rooms?'#126a46':'#a4231b';
  $('#clock').textContent=fmt(Date.now());
  $('#alert').textContent=!data.alerts?'Prometheus indisponible':alerts.length?
    fired+' alerte'+(fired!==1?'s':'')+' · '+(alerts.length-fired)+' en attente':'Aucune alerte';
  $('#alert').style.color=fired?'#ab2924':alerts.length||!data.alerts?'#934803':'#425463';
  const infra=alerts.filter(a=>!a.labels.room).map(a=>a.labels.alertname).join(' · ');
  if(infra!==previous.infra){if(infra)log(infra);previous.infra=infra;}
  if(infra)$('#alert').textContent+=' · '+infra;
  if(data.elapsed!==undefined)demo=data.elapsed!=null;
  $('#play span').textContent=demo?'Arrêter la démo':'Démo guidée';
  $('#play').classList.toggle('stop',demo);
  $('#progress').hidden=!demo;$('#tips').hidden=demo;$('#camera').hidden=demo;
  if(demo&&data.elapsed!=null){
    const t=data.elapsed;
    $('#progress').style.setProperty('--pct',100*t/105+'%');
    $('#progress').textContent='DÉMO   '+t+' / 105 s   ·   '+(t<12?'01   Panne de refroidissement':t<24?'02   Hausse de l’humidité au laboratoire':t<62?'03   Perte du signal dans la salle des équipements':'04   Retour progressif à la normale');
  }
  keys.forEach((key,i)=>{
    const r=data.rooms?.[key],p=r?.latest,card=panels[i],pin=pins[i];
    const fresh=p&&['normal','out_of_range'].includes(r.status);
    const alarms=alerts.filter(a=>a.labels.room===key);
    const red=alarms.some(a=>a.state==='firing');
    const level=levels[i]=red?2:alarms.length?1:!fresh?3:r.status==='normal'?0:1;
      card.style.setProperty('--tone',palette[level]);
    const state=red?'Alerte':alarms.length?'En attente':!r?'Indisponible':({normal:'Normal',no_data:'Sans données',stale:'Signal perdu',out_of_range:'Hors plage'})[r.status];
    card.querySelector('.pill').textContent=state;
    card.querySelector('.id').textContent=r?r.device_id.toUpperCase()+'  /  '+(p?fmt(p.time):'—'):'—';
    if(p&&hist[i].at(-1)?.time!==p.time){hist[i].push(p);hist[i]=hist[i].slice(-61);}
    const wet=fresh&&(p.humidity<r.humidity_range[0]||p.humidity>r.humidity_range[1]);
    const temp=fresh?(wet?decimal(p.humidity)+' %':decimal(p.temperature)+' °C'):'—';
    pin.dataset.state=level;pin.innerHTML='<i>0'+(i+1)+'</i><span>'+short[i]+'</span>'+temp;
    card.querySelectorAll('section').forEach((section,j)=>{
      const field=j?'humidity':'temperature';
      section.querySelector('b').innerHTML=fresh?decimal(p[field])+' <em>'+(j?'%':'°C')+'</em>':'—';
      const range=r?.[field+'_range'];
      section.querySelector('small').innerHTML=(j?'Humidité':'Température')+'<span>'+(range?range.join('–')+(j?' %':' °C'):'')+'</span>';
      section.querySelector('svg').innerHTML=chart(i,field,range);
      section.title=r?'Plage : '+r[field+'_range'].join(' – ')+' · Historique 5 min':'';
    });
    const cause=alarms.map(a=>({TemperatureHorsPlage:'Température hors plage',HumiditeHorsPlage:'Humidité hors plage',MesuresAbsentes:'Aucune mesure récente'})[a.labels.alertname]||a.labels.alertname).join(' · ');
    card.querySelector('.note').textContent=cause;
    const entry=state+(cause?' · '+cause:'');
    if(previous[key]!==entry){log(short[i]+' — '+entry);previous[key]=entry;}
    const sel=card.querySelector('select');sel.disabled=demo||busy;
    if(data.modes)sel.value=data.modes[key];
  });
  drawState();inspect();
}
async function refresh(){
  const n=++seq;
  try{
    const res=await fetch('/state',{cache:'no-store',signal:AbortSignal.timeout(4600)});
    const d=await res.json();if(n===seq)display(d);
  }catch{if(n===seq)display({});}
}
async function command(room,mode){
  if(busy)return;
  busy=true;seq++;$('#error').textContent='';
  const controls=document.querySelectorAll('select,#play,#reset');
  controls.forEach(el=>el.disabled=true);
  try{
    const res=await fetch('/scenario/'+room+'/'+mode,{method:'POST',headers:{'X-Demo':'local'},signal:AbortSignal.timeout(4000)});
    if(!res.ok)throw Error();
    log((room==='all'?'Simulation':short[keys.indexOf(room)])+' · '+(modes[mode]||'Démo guidée'));
  }catch{$('#error').textContent='Commande non confirmée. Vérifier le simulateur.';}
  finally{await refresh();busy=false;controls.forEach(el=>el.disabled=demo&&el.tagName==='SELECT');}
}
$('#reset').onclick=()=>command('all','normal');
$('#play').onclick=()=>{focusRoom(-1);command('all',demo?'normal':'demo')};
refresh();setInterval(()=>{if(!busy)refresh()},5000);

async function init(){
  const canvas=$('canvas'),scene=new T.Scene(),cam=new T.OrthographicCamera(-12,12,7,-7,.1,150);
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
  const orbit=new OrbitControls(cam,canvas);
  orbit.enablePan=false;orbit.minPolarAngle=.16;orbit.maxPolarAngle=1.44;
  orbit.minZoom=.5;orbit.maxZoom=6;orbit.autoRotateSpeed=.55;
  const sun=new T.DirectionalLight(0xfff9ec,2.25);
  sun.position.set(-7,16,9);sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-14,right:14,top:13,bottom:-13});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.023;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
  scene.add(sun,new T.HemisphereLight(0xf2f7ff,0xa4b8cf,1.42));
  const rim=new T.DirectionalLight(0xc3dbff,1.45);rim.position.set(2,5,-10);scene.add(rim);
  const grid=new T.GridHelper(65,65,0x416889,0x416889);grid.position.y=-.91;
  grid.material.transparent=true;grid.material.opacity=.13;scene.add(grid);
  const ground=new T.Mesh(new T.PlaneGeometry(60,60),new T.ShadowMaterial({opacity:.19}));
  ground.rotation.x=-Math.PI/2;ground.position.y=-.92;ground.receiveShadow=true;scene.add(ground);
  const model=(await new GLTFLoader().loadAsync('/facility.glb')).scene;
  model.updateMatrixWorld(true);
  const groups=keys.map(()=>{const g=new T.Group();scene.add(g);return g});
  const rooms=[],bands=[],lights=[],fans=[],dots=[],lines=[],anchors=[];
  const xyz=i=>(i-1)*6.45;
  // Batch hundreds of Blender objects into one static mesh per room.
  for(const [i,key] of keys.entries()){
    const x=xyz(i),geos=[];
    model.getObjectByName(key).traverse(o=>{
      if(!o.isMesh)return;
      const g=o.geometry.clone().applyMatrix4(o.matrixWorld);
      for(const name in g.attributes)if(!['position','normal'].includes(name))g.deleteAttribute(name);
      const count=g.attributes.position.count,c=new Float32Array(count*3);
      for(let n=0;n<count;n++)o.material.color.toArray(c,n*3);
      g.setAttribute('color',new T.BufferAttribute(c,3));geos.push(g);
    });
    const mesh=new T.Mesh(mergeGeometries(geos),new T.MeshStandardMaterial({vertexColors:true,roughness:.64}));
    mesh.receiveShadow=mesh.castShadow=true;groups[i].add(mesh);rooms.push(mesh);
    const mat=new T.MeshBasicMaterial();bands.push(mat);
    function bar(a,b,c,w,h,d){
      const m=new T.Mesh(new T.BoxGeometry(w,h,d),mat);m.position.set(a,b,c);groups[i].add(m);
    }
    bar(x,3.44,-3,6.12,.065,.12);bar(x,-.19,3.214,1.12,.22,.04);
    bar(x,-.53,3.13,6.22,.054,.055);
    for(const s of [-1,1])bar(x+s*2.93,1.82,-2.55,.04,2.96,.05);
    const light=new T.PointLight(0xffffff,4,7);light.position.set(x,3.6,1.1);groups[i].add(light);lights.push(light);
    anchors.push(new T.Vector3(x,3.48,-3));
    const path=new T.CatmullRomCurve3([new T.Vector3(x,-.24,3.25),new T.Vector3(x,-.26,4.05),new T.Vector3(x*.8,-.26,4.62),new T.Vector3(0,-.26,4.64)]);
    if(i===1)path.points.splice(2,1);
    lines.push(path);
    const tube=new T.Mesh(new T.TubeGeometry(path,36,.022,5,false),new T.MeshBasicMaterial({color:0x426483}));
    tube.name='route';scene.add(tube);
    const dot=new T.Mesh(new T.SphereGeometry(.087,12,8),mat);scene.add(dot);dots.push(dot);
  }
  for(const x of [-1.8,1.8]){
    const fan=new T.Group();fan.position.set(x+xyz(0),1.17,1.44);
    for(let j=0;j<7;j++){
      const angle=j*Math.PI*2/7;
      const blade=new T.Mesh(new T.BoxGeometry(.3,.038,.107),new T.MeshStandardMaterial({color:0x7796af}));
      blade.position.set(Math.cos(angle)*.261,0,-Math.sin(angle)*.261);
      blade.rotation.set(.38,angle+.23,0,'YXZ');fan.add(blade);
    }
    fans.push(fan);groups[0].add(fan);
  }
  const hub=new T.Mesh(new T.CylinderGeometry(.27,.3,.16,6),new T.MeshBasicMaterial({color:0x20559a}));
  hub.position.set(0,-.26,4.64);scene.add(hub);
  const halo=new T.Mesh(new T.RingGeometry(.38,.41,48),hub.material);halo.rotation.x=-Math.PI/2;
  halo.position.copy(hub.position);scene.add(halo);
  let last=0,transition=null;
  const effects=keys.map((_,i)=>{
    const cloud=new T.InstancedMesh(new T.SphereGeometry(1,8,6),new T.MeshBasicMaterial({transparent:true,opacity:.82}),42);
    cloud.frustumCulled=false;groups[i].add(cloud);
    return cloud;
  });
  const dummy=new T.Object3D();
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  function stop(){orbit.autoRotate=false;$('#orbit').textContent='Rotation';transition=null;}
  orbit.addEventListener('start',stop);
  focusRoom=(i=-1,instant=false)=>{
    stop();selected=i;inspect();
    groups.forEach((g,k)=>g.visible=i<0||k===i);
    scene.children.filter(o=>o.name==='route').forEach(o=>o.visible=i<0);
    hub.visible=halo.visible=i<0;renderer.shadowMap.needsUpdate=true;
    const x=i<0?0:xyz(i),target=new T.Vector3(x,i<0?1.83:1.46,.2);
    const pos=target.clone().add(new T.Vector3(i<0?5.3:8,18,26));
    const zoom=i<0?1:Math.min(cam.right/4.9,cam.top/4.88);
    transition={start:performance.now(),from:cam.position.clone(),to:pos,prev:orbit.target.clone(),target,before:cam.zoom,zoom};
    if(instant||reduced)transition.start-=900;
    panels.forEach((p,j)=>p.classList.toggle('active',i===j));
    $('#camera').textContent=i<0?'BÂTIMENT A  /  NIVEAU 01':names[i].toUpperCase();
  };
  new ResizeObserver(()=>{
    const w=canvas.clientWidth,h=canvas.clientHeight;
    const span=Math.max(11.15,6.11*w/h);
    Object.assign(cam,{left:-span,right:span,top:span*h/w,bottom:-span*h/w});
    renderer.setSize(w,h,false);focusRoom(selected,true);
  }).observe(canvas);
  const ray=new T.Raycaster();
  let down;
  canvas.onpointerdown=e=>down=[e.clientX,e.clientY];
  canvas.onpointerup=e=>{
    if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;
    const r=canvas.getBoundingClientRect();
    ray.setFromCamera({x:2*(e.clientX-r.left)/r.width-1,y:1-2*(e.clientY-r.top)/r.height},cam);
    const hit=ray.intersectObjects(rooms.filter((_,i)=>groups[i].visible))[0];if(hit)focusRoom(rooms.indexOf(hit.object));
  };
  $('#home').onclick=()=>focusRoom();
  $('#orbit').onclick=()=>{orbit.autoRotate=!orbit.autoRotate;$('#orbit').textContent=orbit.autoRotate?'Pause':'Rotation';};
  for(const [id,k] of [['plus',1.22],['minus',1/1.22]])$('#'+id).onclick=()=>{
    stop();cam.zoom=T.MathUtils.clamp(cam.zoom*k,.55,6);cam.updateProjectionMatrix();
  };
  drawState=()=>levels.forEach((level,i)=>{
    bands[i].color.set([0x309c7b,0xe79021,0xe0362b,0x768591][level]);lights[i].color.set(level===0?0xf7fbff:bands[i].color);
    dots[i].visible=['normal','out_of_range'].includes(lastState.rooms?.[keys[i]]?.status);
  });
  drawState();$('#load').hidden=true;
  function frame(now){
    requestAnimationFrame(frame);
    if(now-last<32||document.hidden)return;
    const dt=Math.min(.1,(now-last)/1000);last=now;
    if(transition){
      const t=transition,a=T.MathUtils.smoothstep(now-t.start,0,720);
      cam.position.lerpVectors(t.from,t.to,a);orbit.target.lerpVectors(t.prev,t.target,a);
      cam.zoom=T.MathUtils.lerp(t.before,t.zoom,a);cam.updateProjectionMatrix();
      if(a===1)transition=null;
    }
    orbit.update(dt);
    if(!reduced&&dots[0].visible&&lastState.modes?.server!=='heat')fans.forEach(f=>f.rotation.y+=dt*3.6);
    for(let i=0;i<3;i++){
      const pulse=reduced?.5:(Math.sin(now*.004)+1)/2;
      lights[i].intensity=levels[i]===2?13+pulse*22:levels[i]===1?9:2;
      dots[i].visible=selected<0&&['normal','out_of_range'].includes(lastState.rooms?.[keys[i]]?.status);
      const r=lastState.rooms?.[keys[i]],cloud=effects[i];
      cloud.visible=r?.status==='out_of_range';
      if(cloud.visible){
        const wet=r.latest.humidity>r.humidity_range[1];
        cloud.material.color.set(wet?0x0869c8:0xe15d18);
        for(let n=0;n<42;n++){
          const f=((reduced?0:now*.00034)+n*.618)%1;
          dummy.position.set(xyz(i)+2.47*Math.sin(n*3.79),.35+3.75*(wet?1-f:f),2.48*Math.cos(n*7.13));
          dummy.scale.set(.034,.13*Math.sin(f*Math.PI),.034);dummy.updateMatrix();
          cloud.setMatrixAt(n,dummy.matrix);
        }
        cloud.instanceMatrix.needsUpdate=true;
      }
      lines[i].getPointAt(reduced?.5:((now*.00049+i*.29)%1),dots[i].position);
    }
    renderer.render(scene,cam);
    const w=canvas.clientWidth,h=canvas.clientHeight,occupied=[];
    for(const [i,a] of anchors.entries()){
      const p=a.clone().project(cam),x=(p.x+1)*w/2,y=(1-p.y)*h/2;
      const hide=selected>=0&&selected!==i||x<(w<851?36:94)||x>w-(w<851?36:94)||y<(w<851?41:51)||y>h||occupied.some(v=>Math.abs(v-x)<(w<850?90:181));
      pins[i].hidden=hide;
      if(!hide){occupied.push(x);pins[i].style.transform='translate('+x+'px,'+(y-17)+'px) translate(-50%,-100%)';}
    }
  }
  requestAnimationFrame(frame);
}
init().catch(e=>{console.error(e);$('#load').textContent='3D indisponible · vérifier WebGL 2';});
