// Shared helpers
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(url,opt={}){
  if(opt.body&&typeof opt.body!=='string'&&!(opt.body instanceof FormData)){opt.body=JSON.stringify(opt.body);opt.headers={'Content-Type':'application/json'};}
  const r=await fetch(url,opt);const j=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(j.error||'Request failed');return j;
}
function toast(m){const t=document.getElementById('toast');t.textContent=m;t.classList.add('on');setTimeout(()=>t.classList.remove('on'),2200);}
function openModal(html){const bg=document.getElementById('modalBg');document.getElementById('modal').innerHTML=html;bg.classList.add('on');lucide.createIcons();return bg;}
function closeModal(){document.getElementById('modalBg').classList.remove('on');}
function confirmBox(msg){
  return new Promise(res=>{
    openModal(`<h3>Please confirm</h3><p>${esc(msg)}</p><div class="row"><button class="btn ghost" id="cNo">Cancel</button><button class="btn danger" id="cYes">Delete</button></div>`);
    cNo.onclick=()=>{closeModal();res(false)};cYes.onclick=()=>{closeModal();res(true)};
  });
}
// lines -> html (ordered list for steps, bullets for lists, paragraph for single line)
function fmt(text,ordered){
  const lines=String(text||'').split('\n').map(s=>s.trim()).filter(Boolean);
  if(!lines.length)return '';
  if(lines.length===1)return `<p>${esc(lines[0])}</p>`;
  const tag=ordered?'ol':'ul';return `<${tag}>${lines.map(l=>`<li>${esc(l)}</li>`).join('')}</${tag}>`;
}
function showSummary(s,onBack){
  const v=document.getElementById('summaryView');
  const secs=(s.sections||[]).map((x,i)=>`<h3>${i+3}. ${esc(x.heading)}</h3>${x.heading==='Cooking Procedure'?fmt(x.body,true):x.body.split('\n\n').map(p=>fmt(p)).join('')}`).join('');
  v.innerHTML=`<div class="bar"><button class="btn ghost" id="sBack"><i data-lucide="arrow-left"></i>Back</button>
   <button class="btn" onclick="window.print()"><i data-lucide="printer"></i>Print / Save as PDF</button></div>
   <article class="sum"><div class="top"><img src="${esc(s.image)}" alt=""><div><span class="badge">Food Summary${s.generated_at?' · '+esc(s.generated_at):''}</span>
   <h2>1. ${esc(s.food_name)}</h2><p><b>2. Country of Origin:</b> ${esc(s.country)}</p><p>${esc(s.description||'')}</p></div></div>${secs}</article>`;
  v.hidden=false;sBack.onclick=()=>{v.hidden=true;onBack&&onBack();window.scrollTo(0,0);};lucide.createIcons();window.scrollTo(0,0);
}
document.addEventListener('DOMContentLoaded',()=>{
  lucide.createIcons();
  document.getElementById('menuBtn').onclick=()=>document.getElementById('sidebar').classList.toggle('open');
  document.getElementById('modalBg').addEventListener('click',e=>{if(e.target.id==='modalBg')closeModal();});
});
