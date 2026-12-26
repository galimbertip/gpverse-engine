// gol mentre il drago sta già passando: nessuno scatto; e filmato della picchiata
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:960,height:540}});await p.goto('file://'+__dirname+'/../index.html');await p.click('#gioca');
await p.waitForFunction(()=>scena.r.via>2.6);
const m=await p.evaluate(()=>new Promise(si=>{Object.assign(scena.g,{x:2700,y:560});Object.assign(scena.p,{x:2990,y:560,z:0,vx:700,vy:0,vz:0,stato:'gioco'});let y=scena.r.y,t=performance.now(),max=0;const f=()=>{const n=performance.now(),dt=Math.max(8,n-t);if(scena.r.vola)max=Math.max(max,Math.abs(scena.r.y-y)/dt);y=scena.r.y;t=n;scena.r.vola?requestAnimationFrame(f):si([scena.gol,max.toFixed(2)+' unità/ms'])};f()}));console.log('gol a metà passaggio',m);await b.close()})()
