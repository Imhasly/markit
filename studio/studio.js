"use strict";
const $ = id => document.getElementById(id);
const colors = ["#B44532","#176C9D","#26745B","#804FA0","#946115"];
const colorNames = ["Brick","Blue","Green","Violet","Ochre"];
const icons = {
  Select:"M5 3l13 9-6 1-3 6z", Pin:"M12 20s6-6 6-11a6 6 0 0 0-12 0c0 5 6 11 6 11z M12 7a2 2 0 1 0 .1 0",
  Highlight:"M4 15l8-10 6 4-8 10-5 1z M12 6l5 4 M3 21h13", Arrow:"M4 19L19 4 M10 4h9v9",
  Text:"M4 7V4h16v3 M12 4v16 M8 20h8", edit:"M4 20l4-1 12-12-4-4L4 15z M14 5l4 4",
  trash:"M4 6h16 M9 6V3h6v3 M7 7l1 13h8l1-13 M10 10v7 M14 10v7"
};
function icon(name) {
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");
  const p=document.createElementNS(svg.namespaceURI,"path");p.setAttribute("d",icons[name]);svg.append(p);return svg;
}
function el(tag,text,cls) {
  const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;
}
function on(node,event,fn) {node.addEventListener(event,e=>Promise.resolve().then(()=>fn(e)).catch(showError));}
function button(text,fn,cls) {const b=el("button",text,cls);on(b,"click",fn);return b;}
function status(s){$("status").textContent=s;}
function showError(e){status(e.message||String(e));if(!$("modal").open)notice("MarkIt",e.message||String(e));}
let token="",known=[],pending="",review=null,version="",view=null,photo=null;
let tool="Pin",fixedColor=null,weight=1,selected=null,hovered=null,gesture=null,positions=new Map();
let zoom=1,pan={x:0,y:0},frame=null,dirty=false,saving=null,saveTimer=null,opening=0,exporting=false;
const history=new Map(), canvas=$("canvas"), ctx=canvas.getContext("2d");
const imageURL=v=>"/image/"+encodeURIComponent(review.Id)+"/"+encodeURIComponent(v.Image);
const copy=v=>JSON.parse(JSON.stringify(v));
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
const nextColor=()=>fixedColor||colors[((review?.NextNumber||1)-1)%colors.length];
async function api(path,data) {
  const opt=data?{method:"POST",headers:{"Content-Type":"application/json","X-Draftmark":token},body:JSON.stringify(data)}:{};
  const res=await fetch(path,opt),r=await res.json();if(!res.ok)throw Error(r.error||"Request failed.");return r;
}
function changed(){
  dirty=true;status("Saving…");clearTimeout(saveTimer);saveTimer=setTimeout(()=>flush().catch(e=>status(e.message)),300);
}
async function flush(){
  if(saving)return saving;if(!dirty||!review)return;
  saving=(async()=>{
    while(dirty){
      dirty=false;
      try {
        const q={id:review.Id,version,next:review.NextNumber,instructions:review.Instructions,
          views:review.Views.map(v=>({Image:v.Image,Name:v.Name,Marks:v.Marks}))};
        version=(await api("/api/save",q)).version;
      } catch(e){dirty=true;throw e;}
    }
    status("Saved on this PC");
  })();
  try{await saving;}finally{saving=null;}
}
function modal(title){
  const dialog=$("modal");if(dialog.open)dialog.close();
  const body=$("dialog-body");body.replaceChildren(el("h2",title));dialog.style.width="440px";dialog.showModal();return body;
}
function notice(title,message){const b=modal(title);b.append(el("p",message));const row=el("div",undefined,"buttons");row.append(button("Done",()=>$("modal").close(),"primary"));b.append(row);}
function inputDialog(title,label,value,multiline=true,mark=null){
  return new Promise(resolve=>{
    const b=modal(title), d=$("modal"), field=el(multiline?"textarea":"input");
    if(!multiline)field.type="text";field.value=value||"";field.id="dialog-input";
    if(mark){const head=el("div",undefined,"change-head section");head.style.setProperty("--c",mark.Color);head.append(badge(mark),el("span",mark.Kind));b.append(head);}
    const l=el("label",label,"field-label");l.htmlFor=field.id;b.append(l,field);
    const row=el("div",undefined,"buttons");let result=null;
    const apply=()=>{result=field.value.trim();d.close();};
    row.append(button("Cancel",()=>d.close()),button("Apply",apply,"primary"));b.append(row);
    d.addEventListener("close",()=>resolve(result),{once:true});
    field.addEventListener("keydown",e=>{if(e.key==="Enter"&&(!multiline||e.ctrlKey)){e.preventDefault();apply();}});
    field.focus();field.select();
  });
}
function popup(anchor,items){
  const m=$("menu");m.replaceChildren();
  for(const item of items){
    const b=button(item[0],()=>{m.hidden=true;return item[1]();});
    if(item[2]){const s=el("span",undefined,"swatch");s.style.setProperty("--c",item[2]);b.prepend(s);}
    m.append(b);
  }
  m.hidden=false;const a=anchor.getBoundingClientRect();
  m.style.left=clamp(a.left,8,innerWidth-m.offsetWidth-8)+"px";
  m.style.top=(a.bottom+m.offsetHeight<innerHeight?a.bottom+4:a.top-m.offsetHeight-4)+"px";
}
document.addEventListener("pointerdown",e=>{if(!$("menu").contains(e.target))$("menu").hidden=true;});
function badge(m){const b=el("span",String(m.Number),"badge");b.style.setProperty("--c",m.Color);b.style.setProperty("--fg",badgeText(m.Color));return b;}
function badgeText(c){const rgb=[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722>.179?"#142019":"#ffffff";}
async function library(first=false){
  const data=await api("/api/library");token=data.token;
  const entries=data.reviews,ids=entries.map(r=>r.id);
  if(!first && JSON.stringify(ids)===JSON.stringify(known))return;
  const select=$("library");select.replaceChildren();
  for(const r of entries){const o=el("option",r.title);o.value=r.id;select.append(o);}
  if(review)select.value=review.Id;
  const added=ids.find(id=>!known.includes(id)&&!id.startsWith("example-"));known=ids;
  if(first){
    const requested=new URLSearchParams(location.search).get("review"),last=localStorage.getItem("draftmark-last");
    const newest=ids.find(id=>!id.startsWith("example-")),seen=localStorage.getItem("draftmark-seen");
    const pick=[requested,seen&&seen!==newest?newest:null,last,ids[0]].find(id=>ids.includes(id));if(pick)await openReview(pick);else status("Ready");
  }else if(added){
    if(!review||(!dirty&&!gesture&&!exporting&&!$("modal").open&&!review.Instructions&&!review.Views.some(v=>v.Marks.length)))await openReview(added);
    else {pending=added;$("delivery").lastElementChild.textContent="Open new CAD review";}
  }
  if(ids.length)localStorage.setItem("draftmark-seen",ids.find(id=>!id.startsWith("example-"))||"");
}
async function openReview(id){
  if(!id)return;const order=++opening;await flush();
  const r=await api("/api/review/"+encodeURIComponent(id));if(order!==opening)return;
  review=r.review;version=r.version;dirty=false;history.clear();$("brief").value=review.Instructions||"";
  $("library").value=id;localStorage.setItem("draftmark-last",id);document.title=review.Title+" · MarkIt";
  if(pending===id){pending="";$("delivery").lastElementChild.textContent="Listening for CAD";}
  await showView(review.Views[0]);status("Saved on this PC");
}
async function showView(v){
  if(!v)return;cancelGesture();view=v;selected=hovered=null;photo=null;zoom=1;pan={x:0,y:0};frame=null;positions.clear();
  $("angle").textContent=v.Name;renderViews();renderMarks();paint();
  const img=new Image();img.src=imageURL(v);await img.decode();if(view!==v)return;
  photo=img;$("canvas-empty").hidden=true;paint();
}
function renderViews(){
  const nav=$("views");nav.replaceChildren();$("view-count").textContent=review.Views.length;
  for(const v of review.Views){
    const tile=button("",()=>showView(v),"tile"+(v===view?" active":""));tile.setAttribute("aria-current",String(v===view));
    const img=new Image();img.alt="";img.src=imageURL(v);const label=el("span");label.append(el("strong",v.Name));
    if(v.Marks.length)label.append(el("small",v.Marks.length+(v.Marks.length===1?" change":" changes")));tile.append(img,label);nav.append(tile);
  }
}
function inkLabel(){
  const label=selected?"Change "+selected.Number+" color":fixedColor?"New mark color":"Auto color";
  $("ink-label").textContent=label;$("ink").style.setProperty("--c",selected?.Color||nextColor());
}
const matches=()=>{for(const card of $("marks").children)card.classList.toggle("match",!!hovered&&Number(card.dataset.number)===hovered.Number);};
function setHover(m){if(hovered===m)return;hovered=m;matches();paint();}
function renderMarks(){
  const list=$("marks");list.replaceChildren();const all=view?.Marks||[];$("mark-count").textContent=all.length;inkLabel();
  if(!all.length)list.append(el("p","Place a pin on a feature or highlight an area to add a change.","empty"));
  for(const m of all){
    const c=el("article",undefined,"change"+(m===selected?" selected":""));c.tabIndex=0;c.dataset.number=m.Number;c.style.setProperty("--c",m.Color);
    c.setAttribute("aria-label","Change "+m.Number+", "+m.Kind+", "+(m.Text||"visual markup"));
    const head=el("div",undefined,"change-head");head.append(badge(m),el("span",m.Kind));
    if(m===selected){const actions=el("div",undefined,"row-tools");
      for(const [name,fn] of [["edit",()=>editNote(m)],["trash",()=>removeMark(m)]]){
        const b=el("button");b.title=(name==="edit"?"Edit":"Delete")+" change "+m.Number;b.setAttribute("aria-label",b.title);b.append(icon(name));
        b.addEventListener("click",e=>{e.stopPropagation();Promise.resolve(fn()).catch(showError);});actions.append(b);}
      head.append(actions);}
    c.append(head,el("p",m.Text||"Add a note",m.Text?"":"missing"));
    c.addEventListener("click",()=>selectMark(m,true));c.addEventListener("dblclick",()=>editNote(m).catch(showError));
    c.addEventListener("keydown",e=>{if(e.target===c&&e.key==="Enter"){e.preventDefault();selectMark(m,true);editNote(m).catch(showError);}});
    c.addEventListener("pointerenter",()=>setHover(m));c.addEventListener("pointerleave",()=>setHover(null));list.append(c);
  }
  matches();const h=view&&history.get(view.Image);$("undo").disabled=!h?.undo.length;$("redo").disabled=!h?.redo.length;
}
function selectMark(m,reveal=false){
  if(m&&reveal)setTool("Select",false);
  selected=m;hovered=null;
  if(m&&reveal&&frame){
    const tag=positions.get(m),[mx,my]=tag?[tag.x+tag.d/2,tag.y+tag.d/2]:m.Points[0];
    const sx=frame.x+mx*frame.s,sy=frame.y+my*frame.s;
    if(sx<18||sx>canvas.clientWidth-18||sy<18||sy>canvas.clientHeight-18){pan.x+=canvas.clientWidth/2-sx;pan.y+=canvas.clientHeight/2-sy;}
  }
  renderMarks();paint();
  if(m&&!reveal)$("marks").querySelector('[data-number="'+m.Number+'"]')?.scrollIntoView({block:"nearest"});
}
function record(){
  if(!history.has(view.Image))history.set(view.Image,{undo:[],redo:[]});
  const h=history.get(view.Image);h.undo.push(copy(view.Marks));if(h.undo.length>60)h.undo.shift();h.redo=[];
}
function step(back){
  if(!view||gesture)return;const h=history.get(view.Image),from=h?.[back?"undo":"redo"];if(!from?.length)return;
  h[back?"redo":"undo"].push(copy(view.Marks));view.Marks=from.pop();selected=hovered=null;modified();
}
function modified(){changed();renderViews();renderMarks();paint();}
async function editNote(m){
  const v=view,t=await inputDialog("Change "+m.Number,m.Kind==="Text"?"Text on drawing":"What should change?",m.Text,true,m);
  if(t===null||view!==v||t===m.Text||(!t&&m.Kind==="Text"))return;
  record();m.Text=t;selected=m;modified();
}
function removeMark(m){record();view.Marks=view.Marks.filter(x=>x!==m);selected=hovered=null;modified();}
function setTool(name,clear=true){
  cancelGesture();tool=name;if(clear){selected=hovered=null;renderMarks();}
  document.querySelectorAll("[data-tool]").forEach(b=>{const active=b.dataset.tool===name;b.classList.toggle("active",active);b.setAttribute("aria-pressed",String(active));});
  const extra=["Pen","Box","Ellipse","Pan"].includes(name);$("more").textContent=extra?name+" ▾":"More ▾";$("more").classList.toggle("active",extra);
  canvas.style.cursor=name==="Select"?"default":name==="Pan"?"grab":"crosshair";paint();
}
function rect(a,b){return {x:Math.min(a[0],b[0]),y:Math.min(a[1],b[1]),w:Math.abs(a[0]-b[0]),h:Math.abs(a[1]-b[1])};}
function wrapped(g,text,width){
  const lines=[];
  for(const paragraph of String(text||"").split(/\r?\n/)){
    let current="";
    for(const word of paragraph.split(/\s+/)){
      const trial=current?current+" "+word:word;
      if(current&&g.measureText(trial).width>width){lines.push(current);current=word;}else current=trial;
      if(g.measureText(current).width>width){let part="";for(const ch of current){if(part&&g.measureText(part+ch).width>width){lines.push(part);part="";}part+=ch;}current=part;}
    }
    lines.push(current);
  }return lines;
}
function labelGeometry(g,m,w,h,d){
  const fs=Math.max(.2,m.Width*4.6),pad=m.Width*1.7;g.font="600 "+fs+"px 'Segoe UI', sans-serif";
  const textWidth=Math.max(1,w*.46-d-3*pad);const lines=wrapped(g,m.Text,textWidth);
  const width=Math.min(w,Math.max(1,...lines.map(s=>g.measureText(s).width))+d+3*pad);
  const height=Math.min(h,Math.max(d,lines.length*fs*1.32)+2*pad);
  return {x:clamp(m.Points[0][0],0,w-width),y:clamp(m.Points[0][1],0,h-height),w:width,h:height,fs,pad,lines};
}
function intersects(a,b){return a.x<b.x+b.d+2&&a.x+a.d+2>b.x&&a.y<b.y+b.d+2&&a.y+a.d+2>b.y;}
function layout(g,marks,w,h,minBadge){
  const map=new Map(),d=Math.min(w,h,Math.max(Math.min(w,h)*.045,minBadge));
  for(const m of marks){
    const [ax,ay]=m.Points[0];let x=ax-d*(m.Kind==="Pin"?.5:.82),y=ay-d*(m.Kind==="Pin"?.5:.82),box=null;
    if(m.Kind==="Text"){box=labelGeometry(g,m,w,h,d);x=box.x+box.pad;y=box.y+box.pad;}
    const home={x:clamp(x,0,w-d),y:clamp(y,0,h-d),d};let tag={...home};
    const earlier=[...map.values()];
    if(earlier.some(b=>intersects(tag,b))){
      outer:for(let ring=1;ring<=6;ring++)for(let i=0;i<8*ring;i++){
        const t=i*Math.PI/(4*ring);tag={x:clamp(home.x+Math.cos(t)*d*ring*1.12,0,w-d),y:clamp(home.y+Math.sin(t)*d*ring*1.12,0,h-d),d};
        if(!earlier.some(b=>intersects(tag,b)))break outer;
      }
    }
    map.set(m,{...tag,box,displaced:Math.abs(tag.x-home.x)+Math.abs(tag.y-home.y)>1});
  }return map;
}
function circle(g,x,y,r){g.beginPath();g.arc(x,y,Math.max(0,r),0,Math.PI*2);}
function drawBadge(g,x,y,d,m){
  circle(g,x+d/2,y+d/2,d/2);g.fillStyle=m.Color;g.fill();g.strokeStyle="white";g.lineWidth=d*.065;g.stroke();
  g.fillStyle=badgeText(m.Color);g.font="700 "+d*(m.Number<100?.53:.42)+"px 'Segoe UI', sans-serif";g.textAlign="center";g.textBaseline="middle";g.fillText(m.Number,x+d/2,y+d*.51);
  g.textAlign="left";g.textBaseline="alphabetic";
}
function shape(g,m,tag){
  const a=m.Points[0],b=m.Points.at(-1),r=rect(a,b);g.lineWidth=m.Width;g.strokeStyle=m.Color;g.fillStyle=m.Color;g.lineJoin=g.lineCap="round";
  if(m.Kind==="Highlight"||m.Kind==="Box"){
    if(m.Kind==="Highlight"){g.fillStyle=m.Color+"38";g.fillRect(r.x,r.y,r.w,r.h);}g.strokeRect(r.x,r.y,r.w,r.h);
  }else if(m.Kind==="Ellipse"){g.beginPath();g.ellipse(r.x+r.w/2,r.y+r.h/2,r.w/2,r.h/2,0,0,Math.PI*2);g.stroke();}
  else if(m.Kind==="Arrow"){
    const angle=Math.atan2(b[1]-a[1],b[0]-a[0]),head=Math.min(Math.hypot(b[0]-a[0],b[1]-a[1])*.65,m.Width*5.5),sx=Math.cos(angle),sy=Math.sin(angle);
    const bx=b[0]-sx*head,by=b[1]-sy*head;g.beginPath();g.moveTo(...a);g.lineTo(bx,by);g.stroke();g.beginPath();g.moveTo(...b);g.lineTo(bx-sy*head*.49,by+sx*head*.49);g.lineTo(bx+sy*head*.49,by-sx*head*.49);g.closePath();g.fill();
  }else if(m.Kind==="Pen"){
    g.beginPath();g.moveTo(...a);for(const p of m.Points.slice(1))g.lineTo(...p);g.stroke();if(m.Points.length===1){circle(g,...a,m.Width/2);g.fill();}
  }else if(m.Kind==="Text"){
    const b=tag.box;g.fillStyle="white";g.fillRect(b.x,b.y,b.w,b.h);g.strokeStyle=m.Color;g.lineWidth=Math.max(.2,m.Width*.5);g.strokeRect(b.x,b.y,b.w,b.h);
    g.save();g.beginPath();g.rect(b.x,b.y,b.w,b.h);g.clip();g.font="600 "+b.fs+"px 'Segoe UI', sans-serif";g.fillStyle=m.Color;g.textBaseline="top";g.textAlign="left";
    b.lines.forEach((s,i)=>g.fillText(s,b.x+tag.d+2*b.pad,b.y+b.pad+i*b.fs*1.32));g.restore();
  }
}
function drawMarks(g,marks,w,h,minimum,focus=null){
  g.save();g.beginPath();g.rect(0,0,w,h);g.clip();const tags=layout(g,marks,w,h,minimum);
  for(const m of marks)if(m!==focus)shape(g,m,tags.get(m));if(focus&&tags.has(focus))shape(g,focus,tags.get(focus));
  for(const [m,t] of tags)if(t.displaced){
    g.beginPath();g.moveTo(t.x+t.d/2,t.y+t.d/2);g.lineTo(...m.Points[0]);g.strokeStyle="white";g.lineWidth=t.d*.13;g.stroke();g.strokeStyle=m.Color;g.lineWidth=t.d*.06;g.stroke();
    circle(g,...m.Points[0],t.d*.07);g.fillStyle=m.Color;g.fill();
  }
  for(const [m,t] of tags)drawBadge(g,t.x,t.y,t.d,m);
  if(focus&&tags.has(focus)){const t=tags.get(focus);circle(g,t.x+t.d/2,t.y+t.d/2,t.d*.64);g.strokeStyle=focus.Color;g.lineWidth=t.d*.075;g.stroke();}
  g.restore();return tags;
}
function paint(){
  const W=canvas.clientWidth,H=canvas.clientHeight;if(!W||!H)return;
  const dpr=Math.min(devicePixelRatio||1,2);if(canvas.width!==Math.round(W*dpr)||canvas.height!==Math.round(H*dpr)){canvas.width=Math.round(W*dpr);canvas.height=Math.round(H*dpr);}
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);if(!photo||!view)return;
  const w=photo.naturalWidth,h=photo.naturalHeight,s=Math.max(.001,Math.min((W-30)/w,(H-30)/h)*zoom);
  frame={x:(W-s*w)/2+pan.x,y:(H-s*h)/2+pan.y,s,w,h};
  ctx.save();ctx.translate(frame.x,frame.y);ctx.scale(s,s);ctx.shadowColor="#28372d2a";ctx.shadowBlur=5/s;ctx.shadowOffsetY=2/s;ctx.fillStyle="white";ctx.fillRect(0,0,w,h);ctx.shadowColor="transparent";ctx.drawImage(photo,0,0);
  const marks=gesture?.kind==="draw"?[...view.Marks,gesture.mark]:view.Marks;
  positions=drawMarks(ctx,marks,w,h,25/s,hovered||selected);
  if(tool==="Select"&&selected&&["Highlight","Arrow","Box","Ellipse"].includes(selected.Kind))for(const p of selected.Points){ctx.fillStyle="white";ctx.strokeStyle=selected.Color;ctx.lineWidth=1.4/s;ctx.fillRect(p[0]-3/s,p[1]-3/s,6/s,6/s);ctx.strokeRect(p[0]-3/s,p[1]-3/s,6/s,6/s);}
  ctx.restore();$("fit").textContent=Math.abs(zoom-1)<.01?"Fit":Math.round(zoom*100)+"%";
}
new ResizeObserver(paint).observe($("board"));
function locationInCanvas(e){const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top];}
function point(e,limit=true){const [x,y]=locationInCanvas(e),p=[(x-frame.x)/frame.s,(y-frame.y)/frame.s];return limit?[clamp(p[0],0,frame.w-1),clamp(p[1],0,frame.h-1)]:p;}
function tagAt(p){return [...positions].reverse().find(([m,t])=>view.Marks.includes(m)&&Math.hypot(p[0]-t.x-t.d/2,p[1]-t.y-t.d/2)<=t.d*.55)?.[0];}
function distance(p,a,b){const dx=b[0]-a[0],dy=b[1]-a[1],t=clamp(((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1),0,1);return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);}
function hit(p){
  const nearby=tagAt(p);if(nearby)return nearby;const tol=6/frame.s;
  for(const m of [...view.Marks].reverse()){const a=m.Points[0],b=m.Points.at(-1);
    if(m.Kind==="Pin"){if(Math.hypot(p[0]-a[0],p[1]-a[1])<tol)return m;}
    else if(m.Kind==="Arrow"||m.Kind==="Pen"){if(m.Points.some((b,i)=>distance(p,m.Points[Math.max(0,i-1)],b)<tol+m.Width/2))return m;}
    else {const r=positions.get(m)?.box||rect(a,b);if(p[0]>=r.x-tol&&p[0]<=r.x+r.w+tol&&p[1]>=r.y-tol&&p[1]<=r.y+r.h+tol)return m;}
  }return null;
}
function cancelGesture(){
  if(gesture?.kind==="move")gesture.m.Points=gesture.orig;
  gesture=null;
}
function zoomAt(factor,x=canvas.clientWidth/2,y=canvas.clientHeight/2){
  const old=zoom;zoom=clamp(zoom*factor,.4,12);const k=zoom/old;
  pan={x:(pan.x+canvas.clientWidth/2-x)*k-canvas.clientWidth/2+x,y:(pan.y+canvas.clientHeight/2-y)*k-canvas.clientHeight/2+y};paint();
}
async function finishMark(m,v){
  if(["Pin","Text","Highlight"].includes(m.Kind)){
    const t=await inputDialog("Change "+m.Number,m.Kind==="Text"?"Text on drawing":"What should change?","",true,m);
    if(t===null||view!==v||(!t&&m.Kind==="Text")){paint();return;}m.Text=t;
  }
  if(v!==view)return;record();view.Marks.push(m);review.NextNumber++;selected=m;hovered=null;modified();
}
canvas.addEventListener("pointerdown",e=>{
  if(!frame||!photo||gesture||exporting)return;e.preventDefault();canvas.focus({preventScroll:true});
  if(e.button===1||(tool==="Pan"&&e.button===0)){gesture={kind:"pan",at:locationInCanvas(e),orig:{...pan}};canvas.setPointerCapture(e.pointerId);return;}
  if(e.button!==0)return;const raw=point(e,false);if(raw[0]<0||raw[1]<0||raw[0]>=frame.w||raw[1]>=frame.h)return;
  const p=point(e),badgeHit=tagAt(p);
  if(tool==="Select"||badgeHit){
    const m=badgeHit||hit(p);if(badgeHit&&tool!=="Select")setTool("Select",false);selectMark(m);
    if(!m)return;
    const handle=["Arrow","Box","Ellipse","Highlight"].includes(m.Kind)?m.Points.findIndex(q=>Math.hypot(q[0]-p[0],q[1]-p[1])<8/frame.s):-1;
    gesture={kind:"move",m,orig:copy(m.Points),at:p,handle,previous:copy(view.Marks)};canvas.setPointerCapture(e.pointerId);return;
  }
  selected=hovered=null;const m={Kind:tool,Color:nextColor(),Width:Math.min(frame.w,frame.h)/200*weight,Number:review.NextNumber,Text:"",Points:[p]};
  if(["Text","Pin"].includes(tool)){finishMark(m,view).catch(showError);return;}
  if(tool!=="Pen")m.Points.push([...p]);gesture={kind:"draw",mark:m,at:p};canvas.setPointerCapture(e.pointerId);renderMarks();paint();
});
function movePointer(e){
  if(!frame)return;const p=point(e);
  if(!gesture){const raw=point(e,false);setHover(hit(raw));return;}
  if(gesture.kind==="pan"){const pos=locationInCanvas(e);pan={x:gesture.orig.x+pos[0]-gesture.at[0],y:gesture.orig.y+pos[1]-gesture.at[1]};}
  if(gesture.kind==="draw"){const m=gesture.mark;if(m.Kind==="Pen"){if(distance(p,m.Points.at(-1),m.Points.at(-1))*frame.s>=1)m.Points.push(p);}else m.Points[1]=p;}
  if(gesture.kind==="move"){const g=gesture;if(g.handle>=0)g.m.Points[g.handle]=p;else{
    let dx=p[0]-g.at[0],dy=p[1]-g.at[1];for(const q of g.orig){dx=clamp(dx,-q[0],frame.w-1-q[0]);dy=clamp(dy,-q[1],frame.h-1-q[1]);}g.m.Points=g.orig.map(q=>[q[0]+dx,q[1]+dy]);
  }}paint();
}
canvas.addEventListener("pointermove",movePointer);
canvas.addEventListener("pointerup",e=>{
  if(!gesture)return;movePointer(e);const g=gesture;gesture=null;if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);
  if(g.kind==="draw"){if(g.mark.Kind==="Pen"||distance(g.mark.Points[1],g.at,g.at)*frame.s>=3)finishMark(g.mark,view).catch(showError);}
  if(g.kind==="move"&&JSON.stringify(g.m.Points)!==JSON.stringify(g.orig)){
    if(!history.has(view.Image))history.set(view.Image,{undo:[],redo:[]});const h=history.get(view.Image);h.undo.push(g.previous);if(h.undo.length>60)h.undo.shift();h.redo=[];modified();
  }paint();
});
canvas.addEventListener("pointercancel",()=>{cancelGesture();paint();});
canvas.addEventListener("pointerleave",()=>{if(!gesture)setHover(null);});
canvas.addEventListener("dblclick",e=>{if(tool==="Select"&&frame){const m=hit(point(e));if(m)editNote(m).catch(showError);}});
canvas.addEventListener("wheel",e=>{e.preventDefault();if(!gesture)zoomAt(e.deltaY<0?1.16:1/1.16,...locationInCanvas(e));},{passive:false});
const asData=file=>new Promise((resolve,reject)=>{const r=new FileReader();r.onerror=()=>reject(Error("File could not be read."));r.onload=()=>resolve(String(r.result).split(",")[1]);r.readAsDataURL(file);});
async function importFiles(files,url=""){
  if(!url&&!files.length)return;await flush();const b=modal("Preparing CAD views");b.append(el("p","The review will open when all views are ready."));
  try{
    const payload=url?{url}:{files:await Promise.all(Array.from(files,async f=>({name:f.name,data:await asData(f)})))};
    const result=await api("/api/import",payload);$("modal").close();await library();await openReview(result.id);
  }catch(e){$("modal").close();throw e;}
}
function importMenu(){
  const b=modal("Import CAD");const files=button("Choose STL or images…",()=>{$("modal").close();$("cad-files").click();},"wide");b.append(files);
  const section=el("div",undefined,"section"),l=el("label","Onshape tab link","field-label"),input=el("input");input.type="url";input.id="onshape-url";input.placeholder="https://cad.onshape.com/documents/…";l.htmlFor=input.id;section.append(l,input);b.append(section);
  const row=el("div",undefined,"buttons");row.append(button("Cancel",()=>$("modal").close()),button("Import Onshape",()=>{if(!input.value.trim()){input.focus();return;}return importFiles([],input.value.trim());},"primary"));b.append(row);
}
async function addCapture(data,name,source){
  if(!review||review.Example){const r=await api("/api/import",{title:name,files:[{name:name+".png",data}]});await library();await openReview(r.id);return;}
  await flush();const id=review.Id;const r=await api("/api/add",{id,version,name,data,source});version=r.version;
  const result=await api("/api/review/"+id);review=result.review;version=result.version;await showView(review.Views.at(-1));status("View added");
}
async function addFiles(files){
  for(const file of files)await addCapture(await asData(file),file.name.replace(/\.[^.]+$/,""),file.name);
}
async function snip(){
  if(!navigator.mediaDevices?.getDisplayMedia)throw Error("Use the Windows snip shortcut, then paste the capture into MarkIt with Ctrl+V.");
  let stream;try{stream=await navigator.mediaDevices.getDisplayMedia({video:true,audio:false});}
  catch(e){if(e.name==="NotAllowedError"||e.name==="AbortError"){status("Capture cancelled");return;}throw e;}
  const screen=document.createElement("canvas");
  try{
    const video=document.createElement("video");video.muted=true;video.srcObject=stream;await video.play();
    if(video.requestVideoFrameCallback)await Promise.race([new Promise(r=>video.requestVideoFrameCallback(r)),new Promise(r=>setTimeout(r,220))]);
    screen.width=video.videoWidth;screen.height=video.videoHeight;if(!screen.width)throw Error("The selected window could not be captured.");
    screen.getContext("2d").drawImage(video,0,0);
  }finally{stream.getTracks().forEach(t=>t.stop());}
  const body=modal("Crop your snip");$("modal").style.width="840px";body.append(el("p","Drag a rectangle around the detail, or keep the whole capture."));
  const preview=document.createElement("canvas");preview.width=screen.width;preview.height=screen.height;body.append(preview);
  const g=preview.getContext("2d");let start=null,region=null;
  const at=e=>{const r=preview.getBoundingClientRect();return [clamp((e.clientX-r.left)*screen.width/r.width,0,screen.width),clamp((e.clientY-r.top)*screen.height/r.height,0,screen.height)];};
  function redraw(){g.drawImage(screen,0,0);if(region){g.fillStyle="#14291f77";g.fillRect(0,0,screen.width,screen.height);const {x,y,w,h}=region;if(w&&h)g.drawImage(screen,x,y,w,h,x,y,w,h);g.strokeStyle="white";g.lineWidth=Math.max(2,screen.width/700);g.strokeRect(x,y,w,h);}}
  redraw();preview.onpointerdown=e=>{start=at(e);region=null;preview.setPointerCapture(e.pointerId);};preview.onpointermove=e=>{if(start){region=rect(start,at(e));redraw();}};preview.onpointerup=e=>{if(start)region=rect(start,at(e));start=null;if(region&&(region.w<3||region.h<3))region=null;redraw();};
  const l=el("label","View name","field-label");l.htmlFor="snip-name";const input=el("input");input.id="snip-name";input.type="text";input.value="Detail "+((review?.Views.length||0)+1);body.append(l,input);
  const row=el("div",undefined,"buttons");row.append(button("Cancel",()=>$("modal").close()),button("Add to review",async()=>{
    const a=region||{x:0,y:0,w:screen.width,h:screen.height},out=document.createElement("canvas");out.width=Math.max(1,Math.round(a.w));out.height=Math.max(1,Math.round(a.h));
    out.getContext("2d").drawImage(screen,a.x,a.y,a.w,a.h,0,0,out.width,out.height);$("modal").close();await addCapture(out.toDataURL().split(",")[1],input.value.trim()||"Screen snip","Screen snip");
  },"primary"));body.append(row);
}
async function renderExport(v,index){
  const img=new Image();img.src=imageURL(v);await img.decode();
  const out=document.createElement("canvas"),g=out.getContext("2d");
  const scale=Math.min(1,3200/Math.max(img.width,img.height)),iw=Math.round(img.width*scale),ih=Math.round(img.height*scale);
  const W=Math.max(720,iw),pad=Math.max(22,Math.round(W*.025)),head=Math.max(80,Math.round(W*.067)),x=(W-iw)/2;
  const fs=Math.max(16,Math.round(W*.014)),d=fs*1.9,line=fs*1.4;
  const rows=[];let legend=0;g.font=fs+"px 'Segoe UI',sans-serif";
  if(v.Marks.length){
    legend=pad*1.4+line;
    for(const m of v.Marks){
      if(legend>5000){rows.push({more:true});legend+=line+pad;break;}
      let lines=wrapped(g,m.Text||"See the marked feature.",W-3*pad-d);
      if(lines.length>5)lines=[...lines.slice(0,4),lines[4]+" …"];
      const h=Math.max(d,line*(1+lines.length))+pad*.6;rows.push({m,lines,h});legend+=h;
    }legend+=pad*.5;
  }
  out.width=W;out.height=Math.ceil(head+ih+legend);g.fillStyle="white";g.fillRect(0,0,W,out.height);
  g.fillStyle="#21372d";g.fillRect(0,0,W,head);g.fillStyle="white";g.font="600 "+head*.35+"px 'Segoe UI',sans-serif";g.fillText(v.Name,pad,head*.46,W*.72);
  g.fillStyle="#cce2cc";g.font=head*.205+"px 'Segoe UI',sans-serif";g.fillText(review.Title,pad,head*.79,W*.74);
  g.textAlign="right";g.fillText("View "+(index+1)+" / "+review.Views.length,W-pad,head*.55);g.textAlign="left";
  g.save();g.translate(x,head);g.scale(scale,scale);g.drawImage(img,0,0);drawMarks(g,v.Marks,img.width,img.height,0);g.restore();
  if(legend){let y=head+ih+pad;g.fillStyle="#263b30";g.font="600 "+fs+"px 'Segoe UI',sans-serif";g.fillText("Changes on this view",pad,y+fs);y+=line+pad*.5;
    for(const r of rows){if(r.more){g.fillText("Additional changes in Change request.txt",pad,y+fs);break;}
      drawBadge(g,pad,y,d,r.m);const tx=pad+d+pad*.45;g.fillStyle=r.m.Color;g.font="650 "+fs+"px 'Segoe UI',sans-serif";g.fillText(r.m.Kind,tx,y+fs);
      g.fillStyle="#25352d";g.font=fs+"px 'Segoe UI',sans-serif";r.lines.forEach((s,i)=>g.fillText(s,tx,y+fs+(i+1)*line,W-tx-pad));y+=r.h;}
  }
  return {data:out.toDataURL("image/png").split(",")[1],w:img.width,h:img.height};
}
async function exportReview(){
  if(!review||exporting)return;exporting=true;
  try{
    await flush();const body=modal("Exporting review");const msg=el("p");body.append(msg);
    const images=[],brief=["CAD CHANGE REQUEST",review.Title,"Source: "+review.Source,"Review ID: "+review.Id,"Captured: "+review.Created,"",review.Instructions||"",""];
    for(const [i,v] of review.Views.entries()){
      msg.textContent="Preparing "+v.Name+" ("+(i+1)+" of "+review.Views.length+")…";
      const r=await renderExport(v,i);images.push(r.data);brief.push("View "+(i+1)+" · "+v.Name);
      if(v.Source&&v.Source!==review.Source)brief.push("View source: "+v.Source);if(!v.Marks.length)brief.push("Reference view.");
      for(const m of v.Marks){const pos=p=>(p[0]/r.w*100).toFixed(1)+"%, "+(p[1]/r.h*100).toFixed(1)+"%";
        brief.push("#"+m.Number+" "+m.Kind+" ["+m.Color+"] at "+pos(m.Points[0])+(m.Points.length>1?" to "+pos(m.Points.at(-1)):"")+" from top-left: "+(m.Text||"See visual markup."));}brief.push("");
    }
    const p=await api("/api/export",{id:review.Id,version,images,brief:brief.join("\n")});
    const result=modal("Review ready for ChatGPT");const help=el("p",p.count+" view images and the written change request are ready. Copy the files and paste them into your chat.");result.append(help);
    const row=el("div",undefined,"buttons");const a=el("a","Download ZIP");a.href="/packet/"+p.token;a.download="MarkIt review.zip";
    row.append(a,button("Open folder",()=>api("/api/folder",{token:p.token})),button("Copy files",async()=>{await api("/api/copy",{token:p.token});help.textContent="Files copied. Paste into ChatGPT, or drag the files from the export folder.";}, "primary"));
    result.append(row,button("Done",()=>$("modal").close(),"quiet"));status("Review exported");
  }catch(e){$("modal").close();throw e;}finally{exporting=false;}
}
function colorMenu(){
  const m=selected,items=[];
  if(!m)items.push(["Automatic colors",()=>{fixedColor=null;inkLabel();}]);
  colors.forEach((c,i)=>items.push([colorNames[i],()=>{if(m){record();m.Color=c;modified();}else{fixedColor=c;inkLabel();}},c]));popup($("ink"),items);
}
document.querySelectorAll("[data-tool]").forEach(b=>{b.prepend(icon(b.dataset.tool));on(b,"click",()=>setTool(b.dataset.tool));});
on($("more"),"click",()=>popup($("more"),[...["Pen","Box","Ellipse","Pan"].map(t=>[t,()=>setTool(t)]),...["Fine","Standard","Bold"].map((n,i)=>[n+" stroke",()=>{weight=[.65,1,1.6][i];}])]));
on($("ink"),"click",colorMenu);on($("undo"),"click",()=>step(true));on($("redo"),"click",()=>step(false));
on($("plus"),"click",()=>zoomAt(1.25));on($("minus"),"click",()=>zoomAt(.8));on($("fit"),"click",()=>{zoom=1;pan={x:0,y:0};paint();});
on($("library"),"change",()=>openReview($("library").value));on($("delivery"),"click",()=>pending?openReview(pending):$("library").focus());
on($("rename"),"click",async()=>{if(!view)return;const v=view,n=await inputDialog("Rename view","View name",v.Name,false);if(n&&view===v){v.Name=n;$("angle").textContent=n;modified();}});
on($("import"),"click",importMenu);on($("snip"),"click",snip);on($("export"),"click",exportReview);
on($("add"),"click",()=>$("images").click());on($("images"),"change",async()=>{const list=[...$("images").files];$("images").value="";await addFiles(list);});
on($("cad-files"),"change",async()=>{const list=[...$("cad-files").files];$("cad-files").value="";await importFiles(list);});
$("brief").addEventListener("input",()=>{if(review){review.Instructions=$("brief").value;changed();}});
document.addEventListener("paste",e=>{if(e.target.matches("textarea,input")||$("modal").open)return;const item=[...e.clipboardData.items].find(i=>i.type.startsWith("image/"));if(item){e.preventDefault();asData(item.getAsFile()).then(d=>addCapture(d,"Detail "+((review?.Views.length||0)+1),"Clipboard")).catch(showError);}});
document.addEventListener("keydown",e=>{
  if($("modal").open||e.target.matches("textarea,input,select"))return;
  const k=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey;
  if(ctrl&&k==="z"){e.preventDefault();step(!e.shiftKey);}else if(ctrl&&k==="y"){e.preventDefault();step(false);}
  else if(ctrl&&k==="e"){e.preventDefault();exportReview().catch(showError);}
  else if(ctrl&&e.shiftKey&&k==="s"){e.preventDefault();snip().catch(showError);}
  else if(!ctrl){if(k==="delete"&&selected){e.preventDefault();removeMark(selected);}else if(k==="escape"){cancelGesture();setTool("Select");$("menu").hidden=true;}
    else{const t={v:"Select",n:"Pin",g:"Highlight",a:"Arrow",t:"Text",p:"Pen",r:"Box",o:"Ellipse",h:"Pan"}[k];if(t)setTool(t);if(k==="f")$("fit").click();}}
});
window.addEventListener("beforeunload",e=>{if(dirty||saving){e.preventDefault();e.returnValue="";}});
setTool("Pin");library(true).catch(showError);setInterval(()=>{if(!gesture&&!saving&&!exporting&&!$("modal").open)library().catch(e=>status(e.message));},1900);
