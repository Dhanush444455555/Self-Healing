// @ts-nocheck
import * as THREE from 'three'
import React,{useState,useRef,useEffect,useMemo} from 'react'
import {NODES,COL,initial,apply} from '../lib/swarm'
const GUIDE=[['Hi, I am Aegis','I am an autonomous reliability engineer for AI agents. I test a workflow, find why it broke, fix it safely and prove the fix works before it goes live.','#00e5ff'],
['Step 1: Recon','First I read your workflow graph, prompts and tool schemas. Then I mark the risky points: tools that can write, external API calls and strict schemas.','#00e5ff'],
['Step 2: Red-team','Next I attack it with purpose: broken JSON, missing keys, HTTP 429 and 500 errors and prompt injection, all inside a safe sandbox.','#ff2d3d'],
['Step 3: Trace forensics','When something fails I read every step of the run: thought, tool call, observation and output. I find the exact step that went wrong and name the failure.','#8b5cf6'],
['Step 4: Patch','Then I write a targeted fix myself: stricter validation, retry and fallback logic, or clearer prompt rules.','#22e5c8'],
['Step 5: Regression check','I re-test every patch against the full old test suite and the new attacks in isolation, so a fix cannot silently break something else.','#3b82f6'],
['Step 6: Release gate','I compare pass rate, latency and token cost before and after. I block regressions and show you a clean Git-style diff to approve or reject.','#ffb020'],
['Step 7: Live dashboard','You can watch all of this live: a node graph, real-time agent logs, fault switches and a before-versus-after view. Inject a fault and watch me fix it.','#00e5ff'],
['Step 8: Proof in numbers','I report Mean Time to Diagnosis, Patch Pass Rate and Guardrail Catch Rate, so every improvement is backed by numbers.','#22e5c8'],
['Situation 1: a clean run','If every attack is blocked, I find nothing to fix. The run passes the gatekeeper and is approved, so the workflow ships unchanged.','#22e5c8'],
['Situation 2: prompt injection','If a hidden instruction breaks a guardrail, I trace it to the exact line, patch it with an input guard, re-test it and ask you to approve.','#ff2d3d'],
['Situation 3: API faults','If an API returns 429, 500, a timeout, bad JSON or a renamed field, I add retries, fallbacks or strict validation and prove nothing else breaks.','#ffb020'],
['Situation 4: the fix fails','If my patch fails regression, I try again. After two failed attempts I stop and block the release, so a bad fix never goes live.','#ff2d3d'],
['Situation 5: you say no','If you reject the patch, nothing goes live. I roll back safely and keep the record for your audit.','#8b5cf6'],
['Ready to see it?','That is Aegis: test, diagnose, repair and verify before release. Launch the Command Center and watch a break and heal happen live.','#00e5ff']];
const PRE=[t=>[[0,2.5+Math.sin(t*6)*.25],[0,-.15]],()=>[[-1.3,.3],[0,-.15]],()=>[[0,1],[0,-1]],()=>[[-2,.2],[0,-.15]],()=>[[-1.2,.15],[-1.2,-.15]]];
const GO=id=>['agent_started',id],DN=id=>['agent_completed',id],APP=['release_approved','approval'];
const BH=[GO('intake'),DN('intake'),GO('recon'),DN('recon'),GO('redteam'),DN('redteam'),GO('sandbox'),['test_failed','sandbox'],GO('forensics'),['failure_detected','forensics'],GO('patch'),['patch_created','patch'],GO('regression'),['regression_completed','regression'],['approval_required','approval']];
const HP=[GO('intake'),DN('intake'),GO('recon'),DN('recon'),GO('redteam'),DN('redteam'),GO('sandbox'),DN('sandbox'),GO('gatekeeper'),['approval_required','approval'],APP];
const RL=[...BH.slice(0,12),GO('regression'),['test_failed','regression'],GO('patch'),['patch_created','patch'],GO('regression'),['test_failed','regression'],['test_failed','gatekeeper']];
const FR=evs=>{let s=initial();const o=[s.nodes];evs.forEach(([t,id])=>{s=apply(s,t,id,'');o.push(s.nodes)});return o};
const CIN=[{ev:[...BH,APP],foc:4.5,z:14,cap:'The whole loop: break, diagnose, heal, verify'},{ev:BH.slice(0,5),foc:1,z:7,cap:'Recon maps the risky points of the workflow'},
{ev:BH.slice(0,8),foc:2.7,z:7,cap:'A red-team attack lands inside the sandbox'},{ev:BH.slice(0,10),foc:3.8,z:7,cap:'Forensics pinpoints the exact failing step'},
{ev:BH.slice(0,12),foc:4.8,z:7,cap:'The patch agent writes the fix'},{ev:BH.slice(0,14),foc:5.8,z:7,cap:'The regression sandbox re-tests everything'},
{ev:BH,foc:7.6,z:7,cap:'The gatekeeper pauses and waits for a human'},{ev:[...BH,APP],foc:4.5,z:14,cap:'Every step streams live to the dashboard'},
{ev:[...BH,APP],foc:4.5,z:14,cap:'Every run feeds the reliability numbers'},{ev:HP,foc:4.5,z:14,cap:'Situation: a clean run, nothing to fix'},
{ev:[...BH,APP],foc:4.5,z:14,cap:'Situation: prompt injection is blocked, then healed'},{ev:[...BH,APP],foc:4.5,z:14,cap:'Situation: an API fault is retried, then healed'},
{ev:RL,foc:5.5,z:11,cap:'Situation: the fix fails twice and the release is blocked'},{ev:[...BH,['release_rejected','approval']],foc:6.5,z:11,cap:'Situation: a human rejects the patch, safe rollback'},
{ev:HP,foc:4.5,z:14,cap:'Ready when you are'}];
const NP=NODES.map((_,i)=>new THREE.Vector3((i-4.5)*1.9,Math.sin(i*.9)*.6,Math.cos(i*.9)*.8));
function lbl(text){const c=document.createElement('canvas');c.width=256;c.height=48;const x=c.getContext('2d');x.font='bold 24px Arial';x.fillStyle='#d8e6f2';x.textAlign='center';x.fillText(text,128,32);
 const s=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(c),transparent:true}));s.scale.set(2.2,.41,1);return s}
export function Cinema({cin}){
 const ref=useRef(),cr=useRef();cr.current={cin,fr:useMemo(()=>FR(cin.ev),[cin])};
 useEffect(()=>{const el=ref.current;let gl;try{gl=new THREE.WebGLRenderer({antialias:true})}catch(e){el.innerHTML='<div class="empty">WebGL unavailable on this device.</div>';return}
  const W=()=>el.clientWidth||600,H=()=>el.clientHeight||300;gl.setPixelRatio(Math.min(devicePixelRatio,1.75));gl.setSize(W(),H());el.appendChild(gl.domElement);
  const sc=new THREE.Scene(),cam=new THREE.PerspectiveCamera(45,W()/H(),.1,80);cam.position.set(0,1.4,14);sc.fog=new THREE.Fog(0x05060a,12,32);
  const grid=new THREE.GridHelper(70,70,0x0a8ba0,0x0b2a4a);grid.position.y=-1.7;sc.add(grid);sc.add(new THREE.AmbientLight(0xffffff,.5));const L=new THREE.PointLight(0x00e5ff,2.5,30);L.position.set(0,4,5);sc.add(L);
  const ms=NODES.map((n,i)=>{const m=new THREE.Mesh(new THREE.OctahedronGeometry(.45),new THREE.MeshStandardMaterial({color:0x3b4a63,emissive:0x3b4a63}));m.position.copy(NP[i]);sc.add(m);const l=lbl(n.label);l.position.set(NP[i].x,NP[i].y-.9,NP[i].z);sc.add(l);return m});
  const lines=[],flows=[];for(let i=0;i<9;i++){const l=new THREE.Line(new THREE.BufferGeometry().setFromPoints([NP[i],NP[i+1]]),new THREE.LineBasicMaterial({color:0x1b2a44}));sc.add(l);lines.push(l);
   const f=new THREE.Mesh(new THREE.SphereGeometry(.09,8,8),new THREE.MeshBasicMaterial({color:0x00e5ff}));f.visible=false;sc.add(f);flows.push(f)}
  const lp=(a,b,k)=>a+(b-a)*k;let fi=0,ft=performance.now(),last=null,flash=0,pf=false,raf;
  const tick=()=>{raf=requestAnimationFrame(tick);const now=performance.now(),t=now/1000,{cin,fr}=cr.current;
   if(last!==cin){last=cin;fi=0;ft=now}if(now-ft>(fi>=fr.length-1?2400:800)){fi=(fi+1)%fr.length;ft=now}
   const nd=fr[Math.min(fi,fr.length-1)],bad=Object.values(nd).some(n=>n.status==='failed');if(bad&&!pf)flash=1;pf=bad;flash*=.94;
   gl.setClearColor(bad?0x1c060a:0x05060a,1);L.color.set(bad?0xff2d3d:0x00e5ff);
   ms.forEach((m,i)=>{const s=nd[NODES[i].id].status,c=new THREE.Color(COL[s]);m.material.color.copy(c);m.material.emissive.copy(c).multiplyScalar(s==='pending'?.15:.9);m.scale.setScalar(s==='running'||s==='wait'?1.1+Math.sin(t*6)*.15:1);m.rotation.y+=.02});
   lines.forEach((l,i)=>{const s=nd[NODES[i+1].id].status;l.material.color.set(s==='pending'?0x1b2a44:COL[s]);flows[i].visible=s==='running';if(s==='running')flows[i].position.lerpVectors(NP[i],NP[i+1],(t*.9)%1)});
   const fx=(cin.foc-4.5)*1.9;cam.position.x=lp(cam.position.x,fx+Math.sin(t*.4)*1.2,.04)+Math.sin(t*70)*.06*flash;cam.position.y=lp(cam.position.y,1.4+Math.sin(t*.3)*.4,.04);cam.position.z=lp(cam.position.z,cin.z,.04);cam.lookAt(fx,0,0);gl.render(sc,cam)};tick();
  const rs=()=>{gl.setSize(W(),H());cam.aspect=W()/H();cam.updateProjectionMatrix()};addEventListener('resize',rs);
  return()=>{cancelAnimationFrame(raf);removeEventListener('resize',rs);gl.dispose();el.innerHTML=''}},[]);
 return <div className="cin"><div ref={ref} style={{position:'absolute',inset:0}}/><i className="bar" style={{top:0}}/><i className="bar" style={{bottom:0}}/><div className="sub">{cin.cap}</div></div>}
export function RobotGuide({onLaunch}){
 const ref=useRef(),[i,setI]=useState(0),[n,setN]=useState(0),[auto,setAuto]=useState(false),[voice,setVoice]=useState(false);
 const st=useRef({}),vd=useRef(true);const [title,text,col]=GUIDE[i];st.current.i=i;st.current.col=col;
 useEffect(()=>{const s=st.current;setN(0);s.ty=true;s.sp=false;vd.current=true;let k=0;
  const iv=setInterval(()=>{k+=2;setN(k);if(k>=text.length){clearInterval(iv);s.ty=false}},22);
  if(voice&&window.speechSynthesis){speechSynthesis.cancel();vd.current=false;s.sp=true;const u=new SpeechSynthesisUtterance(title+'. '+text);u.onend=u.onerror=()=>{vd.current=true;s.sp=false};speechSynthesis.speak(u)}
  return()=>clearInterval(iv)},[i,voice]);
 useEffect(()=>{if(!auto||n<text.length)return;let t;const chk=()=>{if(vd.current)setI(x=>Math.min(x+1,GUIDE.length-1));else t=setTimeout(chk,400)};t=setTimeout(chk,voice?700:3500);return()=>clearTimeout(t)},[auto,n,i]);
 useEffect(()=>()=>{window.speechSynthesis&&speechSynthesis.cancel()},[]);
 useEffect(()=>{const el=ref.current;let gl;try{gl=new THREE.WebGLRenderer({antialias:true,alpha:true})}catch(e){el.innerHTML='<div class="empty">WebGL unavailable on this device.</div>';return}
  const W=()=>el.clientWidth||500,H=()=>el.clientHeight||500;gl.setPixelRatio(Math.min(devicePixelRatio,1.75));gl.setSize(W(),H());el.appendChild(gl.domElement);
  const sc=new THREE.Scene(),cam=new THREE.PerspectiveCamera(36,W()/H(),.1,50);cam.position.set(0,.6,8);cam.lookAt(0,.3,0);
  sc.add(new THREE.AmbientLight(0xffffff,.7));const dl=new THREE.DirectionalLight(0xffffff,.9);dl.position.set(3,4,6);sc.add(dl);const rim=new THREE.PointLight(0x00e5ff,2.2,20);rim.position.set(-4,1,-2);sc.add(rim);
  const M=(c,o)=>new THREE.MeshStandardMaterial({color:c,metalness:.55,roughness:.35,...o});
  const metal=M(0xd5dde8),dark=M(0x141a2e,{metalness:.3,roughness:.5}),glow=new THREE.MeshStandardMaterial({color:0x00e5ff,emissive:0x00e5ff,emissiveIntensity:1.4});
  const add=(p,geo,mat,x,y,z)=>{const m=new THREE.Mesh(geo,mat);m.position.set(x,y,z);p.add(m);return m};
  const bot=new THREE.Group();sc.add(bot);
  const body=add(bot,new THREE.SphereGeometry(1.35,32,24),metal,0,-1.1,0);body.scale.set(1,.9,.8);
  const chest=add(bot,new THREE.TorusGeometry(.42,.07,12,32),glow,0,-.95,1.05),core=add(bot,new THREE.IcosahedronGeometry(.2,0),glow,0,-.95,1.05);
  add(bot,new THREE.CylinderGeometry(.28,.34,.4,16),dark,0,.2,0);
  const head=new THREE.Group();head.position.y=.95;bot.add(head);
  add(head,new THREE.SphereGeometry(1,32,24),metal,0,0,0).scale.set(1.15,.95,.95);add(head,new THREE.BoxGeometry(1.7,.62,.5),dark,0,.05,.72);
  const eyes=new THREE.Group();head.add(eyes);add(eyes,new THREE.SphereGeometry(.12,16,12),glow,-.38,.14,.98);add(eyes,new THREE.SphereGeometry(.12,16,12),glow,.38,.14,.98);
  const mouth=add(head,new THREE.BoxGeometry(.5,.05,.05),glow,0,-.12,.98);
  [1,-1].forEach(s=>{const e=add(head,new THREE.CylinderGeometry(.24,.24,.2,20),dark,s*1.15,0,0);e.rotation.z=Math.PI/2});
  add(head,new THREE.CylinderGeometry(.03,.03,.5,8),metal,0,1.15,0);add(head,new THREE.SphereGeometry(.1,16,12),glow,0,1.45,0);
  const arms=[1,-1].map(s=>{const p=new THREE.Group();p.position.set(s*1.5,-.35,0);bot.add(p);add(p,new THREE.SphereGeometry(.28,16,12),dark,0,0,0);add(p,new THREE.CylinderGeometry(.16,.14,.9,12),metal,0,-.5,0);add(p,new THREE.SphereGeometry(.24,16,12),dark,0,-1.05,0);return p});
  const mouse={x:0,y:0};el.onpointermove=e=>{const r=el.getBoundingClientRect();mouse.x=(e.clientX-r.left)/r.width*2-1;mouse.y=(e.clientY-r.top)/r.height*2-1};
  const lp=(a,b,k)=>a+(b-a)*k,cur=[[0,0],[0,0]];let raf;
  const tick=()=>{raf=requestAnimationFrame(tick);const t=performance.now()/1000,s=st.current,talk=s.ty||s.sp,c=new THREE.Color(s.col||'#00e5ff');
   glow.color.lerp(c,.1);glow.emissive.lerp(c,.1);rim.color.lerp(c,.1);bot.position.y=-.2+Math.sin(t*1.6)*.07;
   head.rotation.y=lp(head.rotation.y,mouse.x*.45,.08);head.rotation.x=lp(head.rotation.x,mouse.y*.25+(talk?Math.sin(t*9)*.04:0),.08);
   mouth.scale.y=talk?.5+Math.abs(Math.sin(t*14))*4:.8;eyes.scale.y=(t%3.6)<.12?.1:1;
   const g=PRE[(s.i||0)%PRE.length](t);arms.forEach((a,k)=>{cur[k][0]=lp(cur[k][0],g[k][0],.07);cur[k][1]=lp(cur[k][1],g[k][1],.07);a.rotation.set(cur[k][0],0,cur[k][1])});
   chest.rotation.z+=.01;core.rotation.y+=.03;gl.render(sc,cam)};tick();
  const rs=()=>{gl.setSize(W(),H());cam.aspect=W()/H();cam.updateProjectionMatrix()};addEventListener('resize',rs);
  return()=>{cancelAnimationFrame(raf);removeEventListener('resize',rs);gl.dispose();el.innerHTML=''}},[]);
 return <><div className="gl" ref={ref}/><div className="gr"><div className="eyebrow">WHAT AEGIS DOES</div><Cinema cin={CIN[i]}/>
  <h3 style={{color:col,fontSize:22,marginBottom:10}}>{title}</h3>
  <div className="say">{text.slice(0,n)}<span style={{opacity:.6}}>{n<text.length?'|':''}</span></div>
  <div className="dots">{GUIDE.map((_,k)=><i key={k} className={k<=i?'on':''} onClick={()=>setI(k)} style={{cursor:'pointer'}}/>)}</div>
  <div className="row" style={{justifyContent:'flex-start'}}><button className="btn" disabled={i===0} onClick={()=>setI(i-1)}>Back</button>
   {i<GUIDE.length-1?<button className="btn" onClick={()=>setI(i+1)}>Next</button>:<button className="btn red" onClick={onLaunch}>Launch Command Center</button>}
   <button className="btn" onClick={()=>setAuto(a=>!a)}>{auto?'Stop auto-play':'Auto-play'}</button>
   <button className="btn" onClick={()=>setVoice(v=>{if(v&&window.speechSynthesis)speechSynthesis.cancel();return !v})}>{voice?'Voice on':'Voice off'}</button></div></div></>}
