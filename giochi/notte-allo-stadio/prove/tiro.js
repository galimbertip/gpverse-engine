// tiro: caricamento, il pallone parte all'impatto, niente comandi durante il calcio; esultanza dopo il gol
const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch(),u='file://'+__dirname+'/../index.html';
const uno=async(n,o)=>{const x=await b.newContext(o),p=await x.newPage(),er=[];p.on('pageerror',e=>er.push(e.message));await p.goto(u);await p.click('#gioca');const f=k=>p.screenshot({path:`${__dirname}/scatti/a_${n}${k}.png`});
 await p.evaluate(()=>{Object.assign(scena.g,{x:2620,y:560,verso:'destra',lato:1,dx:1,dy:0,fermo:1});Object.assign(scena.p,{x:2660,y:566,z:0,vx:0,vy:0,vz:0,stato:'gioco'});Object.assign(scena.d,{x:2420,y:610})});await p.waitForTimeout(900);
 await p.keyboard.down('Space');await p.waitForTimeout(330);await f(0);
 const t=p.evaluate(()=>new Promise(si=>{const v=[];const g=()=>{const s=scena;v.push([+s.g.calcio.toFixed(3),Math.round(s.p.vx)]);(s.g.calcio<0&&v.some(a=>a[0]>=0))||v.length>90?si(v):requestAnimationFrame(g)};g()}));
 await p.keyboard.up('Space');await p.waitForTimeout(150);await f(1);const v=(await t).filter(a=>a[0]>=0);
 const prima=v.filter(a=>a[0]<.06).every(a=>a[1]===0),dopo=v.find(a=>a[1]>500);
 await p.waitForFunction(()=>scena.gol===1,null,{timeout:5000});await p.waitForFunction(()=>scena.g.festa>.35);await f(2);await p.waitForFunction(()=>scena.g.festa>.7||scena.g.festa===0);await f(3);
 await p.keyboard.down('ArrowLeft');await p.waitForTimeout(250);const r=await p.evaluate(()=>[scena.g.festa,scena.g.fermo]);await p.keyboard.up('ArrowLeft');
 // calcio a vuoto: nessun pallone vicino
 await p.evaluate(()=>Object.assign(scena.p,{x:1700,y:560,vx:0,vy:0,stato:'gioco'}));await p.keyboard.press('Space');await p.waitForTimeout(600);const w=await p.evaluate(()=>[scena.g.calcio,Math.round(scena.p.vx)]);
 console.log(n,{fermoPrimaDellImpatto:prima,parteA:dopo,correndoNonEsulta:r,aVuoto:w,er});await x.close()};
await Promise.all([uno('pc',{viewport:{width:1280,height:720}}),uno('tel',{...devices['iPhone 13']}),uno('calmo',{viewport:{width:960,height:540},reducedMotion:'reduce'})]);await b.close()})()
