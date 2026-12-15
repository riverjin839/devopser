// usage: node shot_ig.js <html_dir> <out_dir> [w=838] [h=625]
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const [dir,out,w='838',h='625']=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:+w,height:+h}});
const errs=[];p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});p.on('pageerror',e=>errs.push(String(e)));
for(const f of fs.readdirSync(dir).filter(x=>x.endsWith('.html'))){errs.length=0;
 await p.goto('file://'+path.resolve(dir,f));await p.waitForTimeout(2500);
 const r=await p.evaluate(()=>{const s=document.querySelector('#container svg');if(!s)return {svg:false};
   const vb=s.viewBox&&s.viewBox.baseVal;return {svg:true,vb:vb?[Math.round(vb.width),Math.round(vb.height)]:null,texts:s.querySelectorAll('text').length};});
 await p.screenshot({path:path.join(out,f.replace('.html','.png'))});
 console.log(f,JSON.stringify(r),errs.slice(0,3).join(' | ').slice(0,300));}
await b.close();})();
