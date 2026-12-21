const $ = id => document.getElementById(id);
const cl = (x,a=0,b=1) => Math.min(b,Math.max(a,x));
const p = (t,a,d) => cl((t-a)/d);
const out = x => 1-Math.pow(1-x,3);
const back = x => x<=0?0:x>=1?1:1+2.7*Math.pow(x-1,3)+1.7*Math.pow(x-1,2);
const io = x => x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
const mix = (a,b,x) => a+(b-a)*x;
const tf = (e,x=0,y=0,s=1,r=0) => { e.style.transform = `translate(${x}px,${y}px) rotate(${r}deg) scale(${s})`; };
const O = "#14204a";

/* ---------- own character: the clothes follow the look of the guide ---------- */
const HAT={
 bucket:`<path d="M-104-168Q-96-286 0-286Q96-286 104-168Z" fill="${TH.cap}" stroke="${O}" stroke-width="10" stroke-linejoin="round"/><path d="M-106-196Q0-232 106-196" fill="none" stroke="${TH.b}" stroke-width="20"/><path d="M-102-176Q-172-140-160-116Q0-182 160-116Q172-140 102-176Q0-206-102-176Z" fill="${TH.cap}" stroke="${O}" stroke-width="10" stroke-linejoin="round"/>`,
 straw:`<path d="M-96-158Q-104-292 0-292Q104-292 96-158Z" fill="#f2cf7c" stroke="${O}" stroke-width="10" stroke-linejoin="round"/><path d="M-99-190Q0-166 99-190L96-152H-96Z" fill="${TH.cap}" stroke="${O}" stroke-width="7"/><path d="M-190-150Q0-196 190-150Q206-120 150-118Q0-150-150-118Q-206-120-190-150Z" fill="#f2cf7c" stroke="${O}" stroke-width="10" stroke-linejoin="round"/>`,
 cap:`<path d="M-122-148Q-122-262 0-262Q122-262 122-148Z" fill="${TH.cap}" stroke="${O}" stroke-width="10" stroke-linejoin="round"/><path d="M-138-148Q0-186 138-148Q150-122 118-124Q0-152-118-124Q-150-122-138-148Z" fill="${TH.pack}" stroke="${O}" stroke-width="9"/><circle cy="-212" r="26" fill="#fff" stroke="${O}" stroke-width="7"/><path d="M-12-206L14-222L4-200Z" fill="#e5263b"/>`};
const limb = (x,y,w,c) => `<path d="M0 0L${x} ${y}" stroke="${O}" stroke-width="${w+16}" stroke-linecap="round"/><path d="M0 0L${x} ${y}" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/>`;
const SK = "#c88a5a";
function arm(n){ return `<g data-k="u${n}">${limb(0,112,50,TH.shirt)}<g transform="translate(0 112)"><g data-k="f${n}">${limb(0,92,40,SK)}<g transform="translate(0 108)"><circle r="34" fill="${SK}" stroke="${O}" stroke-width="8"/><path d="M-20 14V42M-4 20V50M13 17V44" stroke="${O}" stroke-width="26" stroke-linecap="round"/><path d="M-20 14V42M-4 20V50M13 17V44" stroke="${SK}" stroke-width="13" stroke-linecap="round"/></g></g></g></g>`; }
function makeChar(id){ $(id).innerHTML = `<svg viewBox="0 0 500 1000" width="400" height="800">
 <ellipse cx="250" cy="985" rx="170" ry="20" fill="rgba(10,16,50,.25)"/>
 <g data-k="all">
 <g transform="translate(212 650)">${limb(-8,270,74,TH.pants)}</g><g transform="translate(290 650)">${limb(8,270,74,TH.pants)}</g>
 <path d="M140 975q0-52 62-52h44v52zM360 975q0-52-62-52h-44v52z" fill="#fff" stroke="${O}" stroke-width="9" stroke-linejoin="round"/>
 <rect x="126" y="372" width="248" height="250" rx="60" fill="${TH.pack}" stroke="${O}" stroke-width="10"/>
 <path d="M165 382Q250 338 335 382L350 690H150Z" fill="${TH.shirt}" stroke="${O}" stroke-width="10" stroke-linejoin="round"/>${TH.stripe?`<path d="M161 470H339L344 560H156Z" fill="${TH.stripe}" stroke="${O}" stroke-width="8"/>`:""}<path d="M205 372Q250 412 295 372" fill="none" stroke="${O}" stroke-width="9"/><path d="M186 378L176 690M314 378L324 690" stroke="${O}" stroke-width="30"/><path d="M186 378L176 690M314 378L324 690" stroke="${TH.pack}" stroke-width="16"/>${TH.stripe?`<image href="assets/rb.png" x="205" y="477" width="90" height="80" preserveAspectRatio="xMidYMid meet"/>`:`<image href="assets/rb.png" x="200" y="430" width="100" height="90" preserveAspectRatio="xMidYMid meet"/>`}
 <rect x="222" y="315" width="56" height="62" fill="${SK}" stroke="${O}" stroke-width="9"/>
 <g transform="translate(160 408)">${arm("L")}</g><g transform="translate(340 408)">${arm("R")}</g>
 <g transform="translate(250 330)"><g data-k="head">
  <circle cx="-112" cy="-98" r="24" fill="${SK}" stroke="${O}" stroke-width="9"/><circle cx="112" cy="-98" r="24" fill="${SK}" stroke="${O}" stroke-width="9"/>
  <path d="M-112-130Q-112 18 0 18Q112 18 112-130Q112-210 0-210Q-112-210-112-130Z" fill="${SK}" stroke="${O}" stroke-width="10"/>
  <path d="M-116-100V-160H116V-100Q100-132 84-142H-84Q-100-132-116-100Z" fill="#231a2b"/>
${HAT[TH.hat]}
  <g data-k="eyes"><ellipse cx="-42" cy="-84" rx="21" ry="25" fill="#fff" stroke="${O}" stroke-width="6"/><ellipse cx="42" cy="-84" rx="21" ry="25" fill="#fff" stroke="${O}" stroke-width="6"/><circle cx="-39" cy="-81" r="11" fill="${O}"/><circle cx="45" cy="-81" r="11" fill="${O}"/></g>
  <path d="M-5-70Q-14-44 6-46" fill="none" stroke="${O}" stroke-width="7" stroke-linecap="round"/>
  <g transform="translate(0 -18)"><g data-k="mouth"><path d="M-34-8Q0-2 34-8Q30 24 0 24Q-30 24-34-8Z" fill="#7a1622" stroke="${O}" stroke-width="6" stroke-linejoin="round"/><path d="M-16 17Q0 6 16 17Q0 26-16 17Z" fill="#ff7d86"/></g></g>
  <path data-k="smile" d="M-30-22Q0 4 30-22" fill="none" stroke="${O}" stroke-width="8" stroke-linecap="round"/>
 </g></g></g></svg>`; }
const K = {};
for (const i of [1]) { makeChar("c"+i); K[i] = {}; $("c"+i).querySelectorAll("[data-k]").forEach(e => K[i][e.dataset.k]=e); }
/* pose = [uL,fL,uR,fR] degrees; positive uL swings the left arm outward */
function pose(i,t,a,hop=0){
  const k=K[i], w=Math.sin(t*5.2), v=ENV[Math.min(ENV.length-1,Math.floor(t*30))]||0;
  k.all.setAttribute("transform",`translate(0 ${(-6-6*Math.sin(t*4.4)-hop).toFixed(2)}) rotate(${(1.2*Math.sin(t*2.2)).toFixed(2)} 250 980)`);
  k.head.setAttribute("transform",`rotate(${(4*Math.sin(t*2.7)+v*3).toFixed(2)})`);
  k.uL.setAttribute("transform",`rotate(${(a[0]+3*w).toFixed(2)})`); k.fL.setAttribute("transform",`rotate(${(a[1]+5*w).toFixed(2)})`);
  k.uR.setAttribute("transform",`rotate(${(-a[2]-3*w).toFixed(2)})`); k.fR.setAttribute("transform",`rotate(${(-a[3]-5*w).toFixed(2)})`);
  const b=(t%2.6)>2.48?.1:1; k.eyes.setAttribute("transform",`translate(0 ${-84*(1-b)}) scale(1 ${b})`);
  const talk=v>.12; k.mouth.style.display=talk?"":"none"; k.smile.style.display=talk?"none":"";
  k.mouth.setAttribute("transform",`scale(${(1-.12*v).toFixed(2)} ${(.3+.95*v).toFixed(2)})`);
}
const lerpPose=(a,b,x)=>a.map((v,i)=>mix(v,b[i],x));
