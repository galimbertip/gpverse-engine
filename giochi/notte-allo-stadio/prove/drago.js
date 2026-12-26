const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch(),u='file://'+__dirname+'/../index.html';
const uno=async(nome,opt)=>{const x=await b.newContext(opt),p=await x.newPage(),er=[];p.on('pageerror',e=>er.push(e.message));p.on('console',m=>m.type()=='error'&&!/ERR_|Failed to load/.test(m.text())&&er.push(m.text()));
 await p.goto(u,{waitUntil:'load'});await p.waitForTimeout(1500);const fermo=await p.evaluate(()=>scena.r.vola);await p.click('#gioca');
 await p.waitForFunction(()=>scena.r.vola,null,{timeout:8000});await p.waitForFunction(()=>scena.r.via>2.2);await p.screenshot({path:`${__dirname}/scatti/e_${nome}1.png`});
 // giro completo: esce e poi torna dall'altra parte
 const v1=await p.evaluate(()=>scena.r.verso);await p.waitForFunction(()=>!scena.r.vola,null,{timeout:20000});
 // gol vero: pallone spinto in rete
 await p.evaluate(()=>{scena.g.x=2700;scena.g.y=560;Object.assign(scena.p,{x:2990,y:560,z:0,vx:700,vy:0,vz:0,stato:'gioco'})});
 await p.waitForFunction(()=>scena.gol===1,null,{timeout:5000});const f=await p.evaluate(()=>[scena.r.festa,scena.r.verso]);
 let max=0;for(let i=0;i<7;i++){await p.waitForTimeout(180);if(i>1)await p.screenshot({path:`${__dirname}/scatti/e_${nome}g${i}.png`});max=Math.max(max,await p.evaluate(()=>scena.r.y))}
 await p.waitForFunction(()=>!scena.r.vola,null,{timeout:9000});
 console.log(nome,{primaDiGioca:fermo,versi:[v1,f[1]],festa:f[0],yMax:Math.round(max),er});await x.close()};
await Promise.all([uno('pc',{viewport:{width:1280,height:720}}),uno('tel',{...devices['iPhone 13']}),uno('calmo',{viewport:{width:1280,height:720},reducedMotion:'reduce'})]);await b.close()})()
