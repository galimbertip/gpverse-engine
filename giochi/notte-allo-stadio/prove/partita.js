const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch(),u='file://'+__dirname+'/../index.html';
const desk=async()=>{const p=await b.newPage({viewport:{width:1280,height:720}});const er=[];p.on('pageerror',e=>er.push(e.message));await p.goto(u,{waitUntil:'load'});await p.click('#gioca');await p.waitForTimeout(700);
 await p.screenshot({path:__dirname+'/scatti/d1.png'});
 await p.keyboard.down('ArrowRight');await p.waitForTimeout(1500);await p.screenshot({path:__dirname+'/scatti/d2.png'});
 const near=await p.evaluate(()=>scena.p.x-scena.g.x);await p.waitForTimeout(1100);
 await p.keyboard.down('Space');await p.waitForTimeout(350);await p.keyboard.up('Space');await p.keyboard.up('ArrowRight');
 let g=0;for(let i=0;i<30&&!g;i++){await p.waitForTimeout(80);g=await p.evaluate(()=>scena.gol)}
 await p.waitForTimeout(350);await p.screenshot({path:__dirname+'/scatti/d3.png'});
 await p.waitForTimeout(2600);const r=await p.evaluate(()=>[scena.p.stato,scena.p.x-scena.g.x]);
 await p.keyboard.down('ArrowLeft');await p.keyboard.down('ArrowUp');await p.waitForTimeout(900);await p.keyboard.up('ArrowLeft');await p.waitForTimeout(150);await p.screenshot({path:__dirname+'/scatti/d4.png'});
 console.log('desk',{near,gol:g,dopo:r,er})};
const tel=async()=>{const x=await b.newContext({...devices['iPhone 13']});const p=await x.newPage();const er=[];p.on('pageerror',e=>er.push(e.message));await p.goto(u,{waitUntil:'load'});await p.click('#gioca');await p.waitForTimeout(600);
 const l=await p.locator('#leva').boundingBox();const x0=await p.evaluate(()=>scena.g.x);
 await p.mouse.move(l.x+66,l.y+66);await p.mouse.down();await p.mouse.move(l.x+20,l.y+66);await p.waitForTimeout(700);await p.screenshot({path:__dirname+'/scatti/t1.png'});await p.mouse.up();
 console.log('tel',await p.evaluate(x0=>[scena.g.x-x0,document.documentElement.scrollWidth,innerWidth],x0),er);
 await p.setViewportSize({width:844,height:390});await p.waitForTimeout(500);await p.screenshot({path:__dirname+'/scatti/t2.png'})};
await Promise.all([desk(),tel()]);await b.close()})()
