/* Lalwani Enterprise FX layer: loader, particles, tilt, reveals, page wipe, confetti. No dependencies. */
(()=>{'use strict';
const D=document.documentElement,RM=matchMedia('(prefers-reduced-motion:reduce)').matches,FINE=matchMedia('(pointer:fine)').matches;
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
D.classList.add('fx-js');
let first=true;try{first=!sessionStorage.getItem('fx-seen');sessionStorage.setItem('fx-seen','1');}catch{}
if(!RM)D.classList.add('fx-loading');
const mouse={x:-999,y:-999};
/* ---------- Loader ---------- */
function loader(done){
 if(RM){done();return;}
 const full=first||document.body.dataset.page==='home';
 const el=document.createElement('div');el.id='fx-loader';
 el.className=full?'le-intro':'le-intro le-quick';
 el.setAttribute('aria-label','Opening Lalwani Enterprise');
 el.innerHTML='<div class="le-intro-center"><img class="le-intro-logo" src="assets/le-logo.svg" width="100" height="100" alt=""><div class="le-name" role="status" aria-label="Lalwani Enterprise"><div class="le-row le-top" aria-hidden="true"><span class="le-initial">L</span><span class="le-tail le-tail-top">ALWANI</span></div><div class="le-row le-bottom" aria-hidden="true"><span class="le-initial">E</span><span class="le-tail le-tail-bottom">NTERPRISE</span></div></div></div><button class="le-skip" type="button">Skip intro <span aria-hidden="true">↗</span></button>';
 document.body.append(el);
 const min=full?3800:800,t0=performance.now();let fin=false,frame=0;
 const regions=$$('header,main,footer');const wasInert=regions.map(x=>x.inert);regions.forEach(x=>x.inert=true);
 const finish=()=>{if(fin)return;fin=true;cancelAnimationFrame(frame);clearTimeout(safety);D.classList.remove('fx-loading');regions.forEach((x,i)=>x.inert=wasInert[i]);el.classList.add('out');if(el.contains(document.activeElement))$('.brand')?.focus();done();setTimeout(()=>el.remove(),650);};
 const safety=setTimeout(finish,8000);
 $('.le-skip',el).addEventListener('click',finish);
 addEventListener('pageshow',e=>{if(e.persisted)finish();},{once:true});
 frame=requestAnimationFrame(function tick(){
  const t=performance.now()-t0;
  if(t>950)el.classList.add('le-expand');
  const ready=document.readyState==='complete';
  if(t>=min&&(ready||t>6500)){finish();return;}
  frame=requestAnimationFrame(tick);
 });
}
/* ---------- Text split ---------- */
function split(h){if(RM||h.dataset.fx)return;h.dataset.fx=1;let i=0;h.setAttribute('aria-label',h.textContent.replace(/\s+/g,' ').trim());
 const walk=n=>[...n.childNodes].forEach(c=>{
  if(c.nodeType===3){const f=document.createDocumentFragment();
   c.textContent.split(/(\s+)/).forEach(t=>{if(!t)return;if(/^\s+$/.test(t)){f.append(' ');return;}
    const w=document.createElement('span');w.className='w';w.setAttribute('aria-hidden','true');
    [...t].forEach(ch=>{const s=document.createElement('span');s.className='ch';s.style.setProperty('--i',i++);s.textContent=ch;w.append(s);});f.append(w);});
   c.replaceWith(f);}
  else if(c.nodeType===1&&c.tagName!=='BR')walk(c);});
 walk(h);}
/* ---------- Image blur-up ---------- */
function images(){$$('.art img').forEach(img=>{if(img.dataset.fx)return;img.dataset.fx=1;const ok=()=>{img.classList.add('ld');img.parentElement.classList.add('ok');};
 img.complete&&img.naturalWidth?ok():(img.addEventListener('load',ok),img.addEventListener('error',ok));});}
/* ---------- Reveal / tilt / buttons (idempotent, re-run on re-render) ---------- */
let io;
function enhance(){
 $$('.hero-copy h1,.page-intro h1,.about-hero h1,.success-card h1').forEach(split);
 images();
 $$('.hero-copy h1,.page-intro h1,.about-hero h1,.success-card h1').forEach(h=>h.classList.add('fx-go'));
 if(RM)return;
 io=io||new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;const t=e.target;io.unobserve(t);t.classList.add('in');
  setTimeout(()=>t.classList.remove('fx-r','in'),1500+parseFloat(t.style.getPropertyValue('--d'))*1000);}),{threshold:.12});
 const sel='.explore-card,.loan-card,.step-card,.values-grid .card,.trust-item,.faq details,.mission,.cta-banner,.contact-item,.soft-callout,.calc-result,.calculator-controls,.section-heading,.works-image';
 $$(sel).forEach(el=>{if(el.dataset.fxr)return;el.dataset.fxr=1;
  const sib=[...el.parentElement.children].indexOf(el);el.style.setProperty('--d',Math.min(sib,6)*.09+'s');
  el.style.setProperty('--rx0',sib%2?'30px':'-30px');el.classList.add('fx-r');io.observe(el);});
 if(FINE)$$('.explore-card,.loan-card,.values-grid .card').forEach(c=>{if(c.dataset.fxt)return;c.dataset.fxt=1;c.classList.add('tilt');
  c.addEventListener('pointermove',e=>{const r=c.getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
   c.style.setProperty('--ry',((x-.5)*12)+'deg');c.style.setProperty('--rx',((.5-y)*12)+'deg');c.style.setProperty('--mx',x*100+'%');c.style.setProperty('--my',y*100+'%');});
  c.addEventListener('pointerleave',()=>{c.style.setProperty('--rx','0deg');c.style.setProperty('--ry','0deg');});});
 if(FINE)$$('.button').forEach(b=>{if(b.dataset.fxb)return;b.dataset.fxb=1;
  b.addEventListener('pointermove',e=>{const r=b.getBoundingClientRect();b.style.setProperty('--bx',((e.clientX-r.left-r.width/2)*.18)+'px');b.style.setProperty('--by',((e.clientY-r.top-r.height/2)*.28)+'px');});
  b.addEventListener('pointerleave',()=>{b.style.setProperty('--bx','0px');b.style.setProperty('--by','0px');});
  b.addEventListener('pointerdown',e=>{const r=b.getBoundingClientRect(),s=document.createElement('span');s.className='fx-rip';s.style.left=e.clientX-r.left+'px';s.style.top=e.clientY-r.top+'px';b.append(s);setTimeout(()=>s.remove(),700);});});
 if($('.success-symbol')&&!enhance.c){enhance.c=1;confetti();}
}
/* ---------- Particle constellation ---------- */
function field(){
 if(RM)return;const cv=document.createElement('canvas');cv.id='fx-canvas';document.body.prepend(cv);const g=cv.getContext('2d');
 let W,H,dpr,ps=[],bursts=[];
 const size=()=>{dpr=Math.min(devicePixelRatio||1,2);W=innerWidth;H=innerHeight;cv.width=W*dpr;cv.height=H*dpr;g.setTransform(dpr,0,0,dpr,0,0);
  const n=Math.round(Math.min(90,W*H/16000));ps=Array.from({length:n},()=>({x:Math.random()*W,y:Math.random()*H,vx:(Math.random()-.5)*.35,vy:(Math.random()-.5)*.35,r:Math.random()*1.6+.6,c:Math.random()<.5?'57,217,255':'163,82,255'}));};
 size();addEventListener('resize',size);
 addEventListener('pointerdown',e=>{for(let i=0;i<16;i++){const a=Math.PI*2*i/16,s=2+Math.random()*3;bursts.push({x:e.clientX,y:e.clientY,vx:Math.cos(a)*s,vy:Math.sin(a)*s,l:1,c:Math.random()<.5?'57,217,255':'163,82,255'});}});
 (function loop(){if(!document.hidden){g.clearRect(0,0,W,H);
  for(const p of ps){p.x+=p.vx;p.y+=p.vy;if(p.x<0||p.x>W)p.vx*=-1;if(p.y<0||p.y>H)p.vy*=-1;
   const dx=p.x-mouse.x,dy=p.y-mouse.y,d=Math.hypot(dx,dy);if(d<140){p.x+=dx/d*1.4;p.y+=dy/d*1.4;}
   g.beginPath();g.arc(p.x,p.y,p.r,0,6.283);g.fillStyle=`rgba(${p.c},.75)`;g.shadowBlur=8;g.shadowColor=`rgb(${p.c})`;g.fill();}
  g.shadowBlur=0;
  for(let i=0;i<ps.length;i++)for(let j=i+1;j<ps.length;j++){const a=ps[i],b=ps[j],d=Math.hypot(a.x-b.x,a.y-b.y);if(d<120){g.strokeStyle=`rgba(${a.c},${(1-d/120)*.25})`;g.beginPath();g.moveTo(a.x,a.y);g.lineTo(b.x,b.y);g.stroke();}}
  bursts=bursts.filter(b=>b.l>0);for(const b of bursts){b.x+=b.vx;b.y+=b.vy;b.vx*=.95;b.vy*=.95;b.l-=.025;g.fillStyle=`rgba(${b.c},${b.l})`;g.beginPath();g.arc(b.x,b.y,2.4*b.l+.5,0,6.283);g.fill();}}
  requestAnimationFrame(loop);})();
}
/* ---------- Cursor glow, parallax, scroll progress ---------- */
function ambient(){
 const bar=document.createElement('div');bar.id='fx-progress';document.body.prepend(bar);
 const onScroll=()=>{const m=D.scrollHeight-innerHeight;bar.style.setProperty('--p',m>0?scrollY/m:0);};addEventListener('scroll',onScroll,{passive:true});onScroll();
 if(RM||!FINE)return;
 const c=document.createElement('div');c.id='fx-cursor';document.body.append(c);let cx=innerWidth/2,cy=innerHeight/2;
 addEventListener('pointermove',e=>{mouse.x=e.clientX;mouse.y=e.clientY;const hv=$('.hero-visual');if(hv)hv.style.cssText+=`--px:${(e.clientX/innerWidth-.5)*-22}px;--py:${(e.clientY/innerHeight-.5)*-16}px`;});
 (function f(){cx+=(mouse.x-cx)*.12;cy+=(mouse.y-cy)*.12;c.style.transform=`translate3d(${cx}px,${cy}px,0)`;requestAnimationFrame(f);})();
}
/* ---------- Page wipe on navigation ---------- */
function wipe(){
 if(RM)return;const w=document.createElement('div');w.id='fx-wipe';document.body.append(w);
 document.addEventListener('click',e=>{const a=e.target.closest('a[href]');if(!a||e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||a.target||a.hasAttribute('download'))return;
  const u=new URL(a.href,location.href);if(u.origin!==location.origin||u.pathname===location.pathname&&u.search===location.search||!/\.html?$|\/$/.test(u.pathname))return;
  e.preventDefault();w.style.setProperty('--x',e.clientX+'px');w.style.setProperty('--y',e.clientY+'px');w.classList.add('go');setTimeout(()=>location.href=a.href,560);});
 addEventListener('pageshow',e=>{if(e.persisted)w.classList.remove('go');});
}
/* ---------- EMI number roll ---------- */
function rolls(){
 if(RM||!$('#emi'))return;
 $$('#emi,#principal,#interest,#total').forEach(el=>{el._last=el.textContent;el._v=parseInt(el.textContent.replace(/\D/g,''))||0;
  new MutationObserver(()=>{const t=el.textContent;if(t===el._last)return;const to=parseInt(t.replace(/\D/g,''));if(t==='—'||isNaN(to)){el._last=t;return;}
   const from=el._v,t0=performance.now();el.classList.remove('bump');void el.offsetWidth;if(el.id==='emi')el.classList.add('bump');
   (function s(now){const k=Math.min(1,(now-t0)/450),e=1-Math.pow(1-k,3),v=from+(to-from)*e;el._last='₹ '+Math.round(v).toLocaleString('en-IN');el.textContent=el._last;el._v=v;if(k<1)requestAnimationFrame(s);})(t0);
  }).observe(el,{childList:true,characterData:true,subtree:true});});
}
/* ---------- Confetti (success page) ---------- */
function confetti(){
 const cv=document.createElement('canvas');cv.id='fx-confetti';document.body.append(cv);const g=cv.getContext('2d');cv.width=innerWidth;cv.height=innerHeight;
 const cols=['#39d9ff','#a352ff','#ff6b8a','#5cffe0','#e3b04a','#fff'];
 const ps=Array.from({length:170},()=>({x:innerWidth/2,y:innerHeight*.35,vx:(Math.random()-.5)*16,vy:-Math.random()*14-3,w:Math.random()*8+4,h:Math.random()*5+3,r:Math.random()*6,vr:(Math.random()-.5)*.4,c:cols[Math.random()*6|0]}));
 (function f(){g.clearRect(0,0,cv.width,cv.height);let alive=0;for(const p of ps){p.vy+=.32;p.vx*=.992;p.x+=p.vx;p.y+=p.vy;p.r+=p.vr;if(p.y<cv.height+20){alive++;g.save();g.translate(p.x,p.y);g.rotate(p.r);g.fillStyle=p.c;g.fillRect(-p.w/2,-p.h/2,p.w,p.h);g.restore();}}
  alive?requestAnimationFrame(f):cv.remove();})();
}
/* ---------- Boot ---------- */
function boot(){
 field();ambient();wipe();rolls();
 const m=$('#main');if(m)new MutationObserver(()=>setTimeout(enhance,30)).observe(m,{childList:true});
 const go=()=>enhance();
 if(RM){go();return;}
 loader(go);
 setTimeout(()=>{D.classList.remove('fx-loading');},9000);
}
document.readyState==='loading'?document.addEventListener('DOMContentLoaded',boot):boot();
})();
