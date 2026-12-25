import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const $ = s=>document.querySelector(s);
const keys=['server','lab','equipment'];
const modes={normal:'Normal',heat:'Surchauffe',humidity:'Humidité élevée',offline:'Déconnexion',fault:'Capteur défectueux'};
const colors={normal:'#087c66',warning:'#b65b00',critical:'#ce3041',unknown:'#62768d'};
const markers={}, panels={};
let focusRoom=()=>{}, draw=()=>{}, busy=false;
for(const [i,key] of keys.entries()){
  const card=document.createElement('article');
  card.innerHTML=`<div class="row"><button></button><span class="tag push">…</span></div>
  <small class="device"></small><div class="values"><div><b>—</b><small>Température</small></div><div><b>—</b><small>Humidité</small></div></div>
  <div class="note"></div><label>Scénario<select>${Object.entries(modes).map(([v,t])=>'<option value="'+v+'">'+t+'</option>').join('')}</select></label>`;
  $('#cards').append(card);
  const find=s=>card.querySelector(s);
  find('button').textContent=['Salle des serveurs','Laboratoire','Salle des équipements'][i];
  find('button').onclick=()=>focusRoom(key);
  find('select').onchange=e=>command(key,e.target.value);
  panels[key]=card;
}
function display(data){
  const alerts=data.alerts||[];
  const firing=alerts.filter(a=>a.state==='firing').length;
  $('#live').textContent=data.rooms?'●  En direct · '+new Date().toLocaleTimeString('fr-FR'):'Données indisponibles';
  $('#live').style.color=data.rooms?'#79ead5':'#ffc277';
  $('#alarm').textContent=data.alerts?(alerts.length?firing+' alerte(s) active(s) · '+(alerts.length-firing)+' en attente':'Aucune alerte'):'Prometheus indisponible';
  $('#infra').textContent=alerts.filter(a=>!a.labels.room).map(a=>a.labels.alertname).join(' · ');
  for(const key of keys){
    const r=data.rooms?.[key], p=r?.latest, card=panels[key];
    const fresh=p&&['normal','out_of_range'].includes(r.status);
    const incidents=alerts.filter(a=>a.labels.room===key);
    const red=incidents.some(a=>a.state==='firing');
    const level=red?'critical':incidents.length?'warning':!fresh?'unknown':r.status==='normal'?'normal':'warning';
    const tag=card.querySelector('.tag');
    tag.style.setProperty('--c',colors[level]);
    tag.textContent=red?'Alerte':incidents.length?'En attente':!r?'Indisponible':({normal:'Normal',no_data:'Sans données',stale:'Données anciennes',out_of_range:'Hors plage'})[r.status];
    card.querySelector('.device').textContent=r?r.device_id.toUpperCase()+'  ·  '+(p?new Date(p.time).toLocaleTimeString('fr-FR'):'—'):'—';
    const b=card.querySelectorAll('b');
    b[0].textContent=fresh?p.temperature.toFixed(1)+' °C':'—';
    b[1].textContent=fresh?p.humidity.toFixed(1)+' %':'—';
    card.querySelector('.note').textContent=incidents.map(a=>a.labels.alertname).join(' · ')||
      (r?'Plages : '+r.temperature_range.join('–')+' °C  /  '+r.humidity_range.join('–')+' %':'Vérifier la connexion API');
    const select=card.querySelector('select');
    if(data.modes&&select!==document.activeElement) select.value=data.modes[key];
    if(markers[key]){
      markers[key].color.set(({normal:0x14cda0,warning:0xff9f00,critical:0xf33246,unknown:0x8899aa})[level]);
      markers[key].emissive.copy(markers[key].color).multiplyScalar(.5);
    }
  }
  draw();
}
let version=0;
async function refresh(){
  const v=++version;
  try{
    const res=await fetch('/state',{cache:'no-store',signal:AbortSignal.timeout(5500)});
    if(!res.ok) throw Error();
    const state=await res.json();
    if(v===version)display(state);
  }catch{if(v===version)display({});}
}
async function command(room,mode){
  busy=true;version++;
  $('#error').textContent='';
  const controls=document.querySelectorAll('select,#reset');
  controls.forEach(el=>el.disabled=true);
  try{
    const res=await fetch('/scenario/'+room+'/'+mode,{method:'POST',headers:{'X-Demo':'local'},signal:AbortSignal.timeout(4000)});
    if(!res.ok)throw Error();
  }catch{$('#error').textContent='Commande non confirmée. Vérifier le simulateur.';}
  finally{await refresh();busy=false;controls.forEach(el=>el.disabled=false);}
}
$('#reset').onclick=()=>command('all','normal');
refresh();
setInterval(()=>{if(!busy)refresh()},5000);

async function init(){
  const canvas=$('canvas'), scene=new T.Scene();
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.7));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  const cam=new T.OrthographicCamera(-10,10,6,-6,.1,130);
  const orbit=new OrbitControls(cam,canvas);
  orbit.enablePan=false;orbit.minPolarAngle=.16;orbit.maxPolarAngle=1.49;
  orbit.minZoom=.55;orbit.maxZoom=6;
  draw=()=>renderer.render(scene,cam);
  orbit.addEventListener('change',draw);
  scene.add(new T.HemisphereLight(0xffffff,0xb9dbff,1.85));
  const sun=new T.DirectionalLight(0xfff6e2,2.1);
  sun.position.set(-7,16,9);sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-13,right:13,top:13,bottom:-13});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.025;
  scene.add(sun);
  const model=(await new GLTFLoader().loadAsync('/facility.glb')).scene;
  scene.add(model);
  model.traverse(obj=>{if(obj.isMesh){obj.castShadow=true;obj.receiveShadow=true;}});
  for(const [i,key] of keys.entries()){
    const sensor=model.getObjectByName('sensor_'+key);
    markers[key]=sensor.material=sensor.material.clone();
    const rail=new T.Mesh(new T.BoxGeometry(5.95,.1,.14),markers[key]);
    rail.position.set((i-1)*6.45,3.42,-3);scene.add(rail);
    const disc=new T.Mesh(new T.SphereGeometry(.18,20,12),markers[key]);
    disc.position.set((i-1)*6.45,3.62,-3);scene.add(disc);
  }
  renderer.shadowMap.needsUpdate=true;
  let aspect=1,selected;
  focusRoom=key=>{
    selected=key;
    const x=key?(keys.indexOf(key)-1)*6.45:0;
    orbit.target.set(x,1.2,0);
    cam.position.set(x+3.6,17,24);
    cam.zoom=1;
    if(key)cam.zoom=Math.min(cam.right/4.5,cam.top/4.5);
    for(const k of keys) panels[k].style.borderColor=k===key?'#2685cf':'';
    orbit.update();cam.updateProjectionMatrix();draw();
  };
  new ResizeObserver(()=>{
    const w=canvas.clientWidth,h=canvas.clientHeight;
    aspect=w/h;
    const span=Math.max(11.1,5.35*aspect);
    Object.assign(cam,{left:-span,right:span,top:span/aspect,bottom:-span/aspect});
    renderer.setSize(w,h,false);focusRoom(selected);
  }).observe(canvas);
  const ray=new T.Raycaster();
  let down;
  canvas.onpointerdown=e=>down=[e.clientX,e.clientY];
  canvas.onpointerup=e=>{
    if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;
    const r=canvas.getBoundingClientRect();
    ray.setFromCamera({x:2*(e.clientX-r.left)/r.width-1,y:1-2*(e.clientY-r.top)/r.height},cam);
    let obj=ray.intersectObject(model,true)[0]?.object;
    while(obj&&!keys.includes(obj.name))obj=obj.parent;
    if(obj)focusRoom(obj.name);
  };
  $('#home').onclick=()=>focusRoom();
  for(const [id,k] of [['plus',1.22],['minus',1/1.22]])$('#'+id).onclick=()=>{
    cam.zoom=T.MathUtils.clamp(cam.zoom*k,.55,6);cam.updateProjectionMatrix();draw();
  };
  $('#load').hidden=true;
  refresh();
}
init().catch(e=>{console.error(e);$('#load').textContent='3D indisponible · vérifier WebGL 2';});
