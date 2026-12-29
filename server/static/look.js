/* Amo's look: one lamp in a dark room. Loaded last; replaces the home page, making a meditation, the
   player, the call and the tab bar by name, and recolours everything else through look.css.
   One question instead of a quiz, large serif words, cards and an immersive player: ideas we liked in
   the Stella app. Drawing, words, colours and code are our own. */
'use strict';
(()=>{
const root=document.documentElement,night=()=>root.dataset.night==='1';
const late=()=>{const h=new Date().getHours();return h>=20||h<6};
Object.assign(ICON,{
  up:I('<path d="M12 19 V5.5 M6 11 L12 5 L18 11"/>','style="stroke-width:2"'),
  down:I('<path d="M5.5 9 L12 15.5 L18.5 9"/>'),
  moon:I('<path d="M19.5 14.2 A8 8 0 1 1 9.8 4.5 A6.4 6.4 0 0 0 19.5 14.2 Z"/>'),
  book:I('<path d="M12 6.5 C10 5 7 4.6 4 5 V18.5 C7 18.1 10 18.5 12 20 C14 18.5 17 18.1 20 18.5 V5 C17 4.6 14 5 12 6.5 Z M12 6.5 V20"/>'),
  again:I('<path d="M19 12 A7 7 0 1 1 16.6 6.7 M17 3.5 V7 H13.5"/>'),
  back15:I('<path d="M5 12 A7 7 0 1 0 7.4 6.7 M7 3.5 V7 H10.5"/>'),
  playF:'<svg viewBox="0 0 24 24"><path d="M8.2 5.2 C8.2 4.3 9.2 3.8 10 4.3 L19.6 10.7 C20.4 11.3 20.4 12.6 19.6 13.2 L10 19.7 C9.2 20.2 8.2 19.7 8.2 18.8Z" fill="currentColor"/></svg>',
  pauseF:'<svg viewBox="0 0 24 24"><rect x="6.6" y="4.6" width="3.7" height="14.8" rx="1.6" fill="currentColor"/><rect x="13.7" y="4.6" width="3.7" height="14.8" rx="1.6" fill="currentColor"/></svg>'});
const lamp=(cls='',opts)=>'<div class="x-amo '+cls+'">'+mush(0,opts)+'</div>';
const hand=t=>'<span class="x-hand">'+t+'</span>';
const pill=()=>'<button class="x-pill" data-act="voices" aria-label="换个声音">'+ico('volume','s18')+'<span class="voice-now">'+esc((chosen()||{}).n||'声音')+'</span></button>';
choiceChanged=function(){document.querySelectorAll('.voice-now').forEach(e=>e.textContent=e.closest('.x-pill,.x-sum')?(chosen()||{}).n||'声音':voiceLabel())};

/* ================= day and night, large text ================= */
function applyNight(){const k=store1('amo-night')||'auto';root.dataset.night=k==='auto'?(late()?'1':'0'):k;
  const m=document.querySelector('meta[name=theme-color]');if(m)m.content=night()?'#120C12':'#F3E1DE'}
if(store1('amo-big')==='1'){S.big=true;root.dataset.big='1'}
if(store1('amo-motion')==='0')root.dataset.motion='0';
if(store1('amo-warm')==='0')S.warmOff=true;
function keepMe(){const e=$('#v-me .scroll'),y=e?e.scrollTop:0;rMe();const n=$('#v-me .scroll');if(n)n.scrollTop=y}
applyNight();setInterval(()=>{if((store1('amo-night')||'auto')==='auto'&&(root.dataset.night==='1')!==late()&&!S.playing&&!CALL){applyNight();if(S.view==='home')rHome()}},60000);

/* ================= pictures: one per background sound, drawn here ================= */
let SCID=0;
const DUSK={s0:'#4A3B57',s1:'#7B5563',hz:'#C78F78',g0:'#5C4250',g1:'#22151F',el:'#38273A',lt:'#FFD9AE'};
const DARK={s0:'#19121D',s1:'#33222F',hz:'#6E4A46',g0:'#38252F',g1:'#120B11',el:'#21161F',lt:'#EDB98F'};
const TINT={rain:['#433D5C','#6E5A70','#A98792'],sea:['#3E4A66','#6C6A80','#D9A088'],forest:['#3C4A4C','#5E6A5E','#C4A27C'],fire:['#42283A','#7E4640','#D58A60'],piano:['#4C3A5E','#85607A','#D3A09A']};
const TINTN={rain:['#17141F','#2C2632','#5B474C'],sea:['#141A26','#262A38','#6E504A'],forest:['#141B1B','#26302A','#62503C'],fire:['#1A0F16','#3A201F','#8A4F38'],piano:['#1A1322','#35263A','#6E4F50']};
function picture(kind,crop){
  const n=night(),P=n?DARK:DUSK,T=(n?TINTN:TINT)[kind]||[P.s0,P.s1,P.hz],id='xs'+(++SCID),H=333,hz=T[2];
  let seed=7;const r=(a,b)=>{seed=(seed*16807)%2147483647;return a+(b-a)*seed/2147483647},f=(x,d=0)=>x.toFixed(d);
  let back='',front='';
  if(kind==='sea'){
    back+='<circle cx="272" cy="'+(H-34)+'" r="30" fill="'+P.lt+'" opacity=".8"/><circle cx="272" cy="'+(H-34)+'" r="90" fill="url(#'+id+'l)"/>';
    for(let i=0;i<40;i++){const y=H+7+Math.pow(i/40,1.5)*330,sp=14+i*2.3,w=r(16,66)*(1-i/70),x=(crop?272:195)+r(-sp,sp)-w/2;front+='<rect x="'+f(x,1)+'" y="'+f(y,1)+'" width="'+f(w,1)+'" height="'+f(1.2+i*.05,1)+'" rx="1.5" fill="'+P.lt+'" opacity="'+f(.62*(1-i/44),2)+'"/>'}
  }else if(kind==='rain'){
    for(let i=0;i<13;i++)back+='<circle cx="'+f(r(0,390))+'" cy="'+f(r(150,H-10))+'" r="'+f(r(15,40))+'" fill="url(#'+id+'b'+i%3+')" opacity="'+f(r(.35,.85),2)+'"/>';
    for(let i=0;i<48;i++)back+='<path d="M'+f(r(0,390))+' '+f(r(0,H-60))+'v'+f(r(16,58))+'" stroke="#F6E3D6" stroke-width="'+f(r(.7,1.7),1)+'" stroke-linecap="round" opacity="'+f(r(.12,.4),2)+'"/>';
    for(let i=0;i<9;i++)front+='<ellipse cx="'+f(r(20,370))+'" cy="'+f(r(H+20,H+84))+'" rx="'+f(r(18,44))+'" ry="'+f(r(2,5),1)+'" fill="none" stroke="#F6E3D6" opacity="'+f(r(.08,.2),2)+'"/>';
  }else if(kind==='forest'){
    [[.28,17,1],[.55,12,1.7],[1,7,2.7]].forEach(([o,c,k])=>{for(let i=0;i<c;i++){const x=(i+r(.1,.9))*390/c,w=r(4,8)*k,lean=r(-6,6);if(o===1&&x>120&&x<270)continue;
      back+='<path d="M'+f(x-w/2,1)+' '+(H+14)+'L'+f(x-w*.34+lean,1)+' 0h'+f(w*.68,1)+'L'+f(x+w/2,1)+' '+(H+14)+'Z" fill="'+P.el+'" opacity="'+o+'"/>'}});
    front+='<path d="M0 '+(H+6)+'Q60 '+(H-12)+' 130 '+H+'T290 '+(H-2)+'T390 '+(H+4)+'V'+(H+60)+'H0Z" fill="'+P.g0+'"/>';
  }else if(kind==='fire'){
    back+='<path d="M0 '+(H+8)+'V190L34 120L62 200L92 96L124 236L142 214L166 296L195 '+(H-14)+'L226 292L250 206L270 232L300 108L330 200L356 130L390 190V'+(H+8)+'Z" fill="'+P.el+'" opacity=".72"/>';
    for(let i=0;i<30;i++)back+='<circle cx="'+f(195+r(-120,120))+'" cy="'+f(r(120,H))+'" r="'+f(r(.9,2.5),1)+'" fill="#FFC27E" opacity="'+f(r(.25,.85),2)+'"/>';
    if(crop)front+='<path d="M195 '+(H-52)+'C214 '+(H-28)+' 222 '+(H-14)+' 212 '+(H+4)+'C206 '+(H+14)+' 184 '+(H+14)+' 178 '+(H+4)+'C169 '+(H-12)+' 186 '+(H-24)+' 195 '+(H-52)+'Z" fill="#FFC27E" opacity=".9"/>';
    front+='<ellipse cx="195" cy="'+(H+14)+'" rx="170" ry="30" fill="url(#'+id+'f)"/>';
  }else if(kind==='piano'){
    for(let i=1;i<9;i++)back+='<circle cx="195" cy="'+(H-38)+'" r="'+(30+i*33)+'" fill="none" stroke="'+P.lt+'" stroke-width="1.3" opacity="'+f(.42-i*.042,2)+'"/>';
    for(let i=0;i<13;i++)front+='<path d="M'+(195+(i-6)*8)+' '+(H+2)+'L'+(195+(i-6)*92)+' 844" stroke="'+P.lt+'" stroke-width="1" opacity=".12"/>';
  }else{
    for(let i=0;i<54;i++)back+='<circle cx="'+f(r(0,390))+'" cy="'+f(r(150,H-20))+'" r="'+f(r(.7,1.9),1)+'" fill="#FFE9D2" opacity="'+f(r(.2,.7),2)+'"/>';
    front+='<path d="M0 '+(H+20)+'Q195 '+(H-22)+' 390 '+(H+20)+'V844H0Z" fill="url(#'+id+'g)"/>';
  }
  const g=(i,a,b,c)=>'<linearGradient id="'+id+i+'" x1="0" y1="0" x2="0" y2="1"><stop stop-color="'+a+'"/><stop offset=".55" stop-color="'+b+'"/><stop offset="1" stop-color="'+c+'"/></linearGradient>';
  return '<svg class="x-pic" viewBox="'+(crop?'20 '+(H-150)+' 350 220':'0 0 390 844')+'" preserveAspectRatio="'+(crop?'xMidYMid slice':'none')+'" aria-hidden="true"><defs>'+g('s',T[0],T[1],hz)+g('g',P.g0,P.g1,P.g1)+
    ['#F3B98C','#D88F8A','#B596C0'].map((c,k)=>'<radialGradient id="'+id+'b'+k+'"><stop stop-color="'+c+'" stop-opacity=".46"/><stop offset=".62" stop-color="'+c+'" stop-opacity=".36"/><stop offset="1" stop-color="'+c+'" stop-opacity="0"/></radialGradient>').join('')+
    '<radialGradient id="'+id+'f"><stop stop-color="#FFB46A" stop-opacity=".7"/><stop offset="1" stop-color="#FFB46A" stop-opacity="0"/></radialGradient><radialGradient id="'+id+'l"><stop stop-color="'+P.lt+'" stop-opacity=".55"/><stop offset="1" stop-color="'+P.lt+'" stop-opacity="0"/></radialGradient></defs>'+
    '<rect width="390" height="'+(H+4)+'" fill="url(#'+id+'s)"/>'+back+'<rect y="'+H+'" width="390" height="'+(844-H)+'" fill="url(#'+id+'g)"/>'+front+'</svg>';
}
const bgAt=k=>Math.max(0,BGS.findIndex(b=>b.k===k));

/* ================= home: one question ================= */
const X={text:'',len:0,fade:false,bi:null,over:null}; // what is being asked for
const HELLO=()=>{const h=new Date().getHours();return h<5?'夜深了':h<11?'早上好':h<13?'中午好':h<18?'下午好':h<22?'晚上好':'夜深了'};
const IDEAS={
  night:[['rain','把明天先放一放','脑子停不下来，一直在想明天的事',10],['fire','今天好累，什么都不用做','今天好累',10],['none','从脚到头，慢慢歇下来','想睡个好觉，慢慢走过身体',15],['sea','心里有点难过','今天有点难过，抱抱我',10]],
  day:[['forest','紧张的时候，先听听外面','有点紧张，心里不安',5],['piano','坐久了，松一松肩膀','坐了一天，肩膀很紧绷',5],['none','从一数到十，再开始','想专注一会儿',5],['rain','午休，眯一小会儿','午休想眯一会儿',10]]};
const SAY={night:['睡不着','脑子停不下来','今天好累','心里有点堵','抱抱我'],day:['有点紧张','想静一静','肩膀好酸','想专注一会儿','午休想眯一会儿']};
rHome=function(){
  const v=$('#v-home'),n=late()||night(),had=document.activeElement&&document.activeElement.id==='xprompt',top=v.querySelector('.x-frame')?v.scrollTop:0;
  const mine=S.lib.filter(t=>!t.deleted).slice(0,4),card=(act,val,kind,title,note)=>'<button class="x-card" data-act="'+act+'" data-v="'+esc(String(val))+'"><span class="x-cardpic">'+picture(kind,true)+'</span><b>'+esc(title)+'</b><small>'+esc(note)+'</small></button>';
  const of=t=>t.ver[t.ver.length-1].s,ideas=IDEAS[n?'night':'day'];
  v.innerHTML='<div class="x-frame"><div class="x-top"><span class="x-hello">'+HELLO()+'</span>'+pill()+'</div>'+
    '<h1 class="x-ask-q">'+(n?'今晚，想先<br>'+hand('放下')+'什么？':'这会儿，心里<br>'+hand('装着')+'什么？')+'</h1>'+
    '<div class="x-stage"><button class="x-pet" data-act="x-pet" aria-label="摸摸Amo">'+lamp()+'</button><span class="x-warm warm" id="warm" aria-hidden="true"></span></div>'+
    '<div class="x-bed"><form class="x-prompt" id="xform"><textarea id="xprompt" rows="1" maxlength="200" enterkeyhint="go" aria-label="说说现在的感觉" placeholder="'+(n?'比如，明天的汇报…':'比如，开会前有点紧张…')+'">'+esc(X.text)+'</textarea>'+
      '<button type="button" class="x-mic" data-act="x-mic" aria-label="用说的">'+ico('mic')+'</button><button class="x-send" aria-label="做一段给我听">'+ico('up')+'</button></form>'+
    '<div class="x-rail">'+SAY[n?'night':'day'].map(t=>'<button class="x-chip" data-act="x-say" data-v="'+t+'">'+t+'</button>').join('')+'</div>'+
    '<div class="x-doors"><button data-act="heal">'+ico('chat','s18')+'打字聊聊</button><button data-act="breath">'+ico('leaf','s18')+'呼吸跟练</button><button data-act="'+(n?'lk-open':'diary')+'">'+(n?ico('moon','s18')+'睡眠定时':ico('book','s18')+'昨晚日记')+'</button></div>'+
    '<div class="x-sec"><h2>'+(mine.length||recentOK()?'接着听，或换一段':'不知道说什么，就选一段')+'</h2><button data-act="lib">音频库'+ico('right','s18')+'</button></div>'+
    '<div class="x-rail x-cards">'+(recentOK()?card('recent','',BGS[of(S.recent).bi].k,S.recent.title,'刚做好 · 还没收藏'):'')+
      mine.map(t=>card('open',t.id,BGS[of(t).bi].k,t.title,(of(t).fade?'听到睡着':of(t).len+' 分钟')+' · 接着听')).join('')+
      ideas.map((d,i)=>card('x-idea',i,d[0],d[1],d[3]+' 分钟 · 为你现写')).join('')+'</div>'+
    '<div class="x-list">'+(S.last?'<button data-act="x-again">'+ico('again')+'<span>和上次一样，再来一段</span>'+ico('right','s18')+'</button>':'')+
      '<button data-act="start">'+ico('edit')+'<span>慢慢说，做一段更细的</span>'+ico('right','s18')+'</button>'+
      '<button data-act="'+(n?'diary':'lk-open')+'">'+(n?ico('book')+'<span>睡前日记</span>':ico('moon')+'<span>睡眠定时</span>')+ico('right','s18')+'</button></div>'+
    '<div class="x-room"></div></div></div>';
  v.scrollTop=top;grow($('#xprompt'));if(had)$('#xprompt').focus();
  scheduleWarm();
};
function grow(t){if(!t)return;t.style.height='48px';t.style.height=Math.min(124,Math.max(48,t.scrollHeight))+'px'}
document.addEventListener('input',e=>{if(e.target.id==='xprompt'){X.text=e.target.value;X.over=null;grow(e.target)}});
document.addEventListener('keydown',e=>{if(e.target.id==='xprompt'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();begin(e.target.value)}});
document.addEventListener('submit',e=>{if(e.target.id==='xform'){e.preventDefault();begin($('#xprompt').value)}});

/* ================= make: how long, which sound ================= */
$('#main').insertAdjacentHTML('beforeend','<section class="view" id="v-create"></section>');
const LEN=[3,5,10,15,20];
function begin(text,len,bg){
  text=(text||'').trim();if(atRisk(text)){careSheet();return}
  X.text=text;X.over=null;X.len=len||(late()?10:5);X.fade=false;
  X.bi=bg?bgAt(bg):S.last&&BGS[S.last.bi]?S.last.bi:0;show('create');
}
function rCreate(){
  const chip=(on,act,v,t)=>'<button class="x-chip '+(on?'on':'')+'" aria-pressed="'+on+'" data-act="'+act+'" data-v="'+v+'">'+t+'</button>';
  $('#v-create').innerHTML='<div class="x-frame"><div class="x-top"><button class="x-round" data-act="x-home" aria-label="返回">'+ico('down')+'</button>'+pill()+'</div>'+
    '<div class="x-stage small">'+lamp()+'</div><div class="x-bed x-make"><div class="x-pad"><button class="x-words" data-act="x-home" aria-label="改一改刚才说的话"><span>'+(X.text?'「'+esc(X.text)+'」':'什么都不说，也可以')+'</span><small>'+ico('edit','s18')+(X.text?'改一改':'说一句')+'</small></button>'+
    '<p class="x-lab">想听多久</p><div class="x-three" role="group" aria-label="时长">'+LEN.map(m=>chip(!X.fade&&X.len===m,'x-len',m,m+' 分钟')).join('')+chip(X.fade,'x-len','fade','听到睡着')+'</div>'+
    '<p class="x-lab">身边放点什么声音</p><div class="x-three" role="group" aria-label="背景声">'+BGS.map((b,i)=>'<button class="x-tile '+(i===X.bi?'on':'')+'" aria-pressed="'+(i===X.bi)+'" data-act="x-bg" data-v="'+i+'">'+picture(b.k,true)+'<span>'+b.n+'</span></button>').join('')+'</div>'+
    '</div><div class="x-foot"><p class="x-sum">'+(X.fade?'陪你 <b>听到睡着</b>':'<b>'+X.len+' 分钟</b>')+'，'+(BGS[X.bi].k==='none'?'只有人声':'伴着<b>'+BGS[X.bi].n+'</b>')+'，用<b class="voice-now">'+esc((chosen()||{}).n||'')+'</b>的声音</p><button class="x-cta" data-act="x-make">做给我听</button></div></div></div>';
}
VIEW_RENDER.create=rCreate;
/* What they typed says where they are and what they want; the server chooses the technique from it */
function guess(t){
  const has=r=>r.test(t),bed=late(),sleep=/睡不着|失眠|想睡|入睡|睡觉|睡个|睡前|can'?t sleep|fall asleep|insomnia|sleep better|help me sleep/i;
  if(has(/午休|午睡|眯一|小憩|\bnap\b/i))return{goals:['放松解压'],where:'午休小憩'};
  if(!has(sleep)&&has(/(地铁|公交|高铁|火车|飞机|车)(上|里)|挤地铁|路上|下班路|上班路|通勤|\bcommut|\bon (the|a|my) (train|bus|subway|metro|plane|way)\b/i)&&!has(/明天|明早|昨天|刚才|今天.{0,8}(了|过)|怕|tomorrow|yesterday|this morning/i))return{goals:['平静下来'],where:'在路上'};
  if(!has(sleep)&&has(/专注|集中|学习|写作业|focus|concentrat|study/i)&&!has(/好累|压力|难过|烦/))return{goals:['集中注意力'],where:'刚忙完，坐一会儿'};
  const goals=has(/抱抱|难过|委屈|想哭|\bsad\b|lonely/i)?['抱抱自己']:has(/自信|没信心|confiden/i)?['找回自信']:[];
  if(has(sleep)&&(bed||!has(/昨晚|昨天|last night/i)))return{goals:goals.length?goals:['睡个好觉'],where:'躺在床上'};
  if(!bed&&has(/躺(下|着|在|好)|床上|被窝|\bin bed\b|\blying\b/i)&&!has(/躺平|昨晚|昨天|刚才|last night/i))return{goals:goals.length?goals:['放松解压'],where:'午休小憩'}; // the same rule as in core.js
  return bed?{goals:goals.length?goals:['睡个好觉'],where:'躺在床上'}:{goals,where:'刚忙完，坐一会儿'};
}
async function make(over){
  readyAudio();await ready;
  S.A=Object.assign({name:(S.last||{}).name||'',moods:[],why:'',note:X.text,len:X.fade?15:X.len||10,fade:X.fade,vi:Math.max(0,VOICES.indexOf(reader())),bi:X.bi||0,
    slow:false,newbie:false,enc:false,travel:false,avoid:(S.last||{}).avoid||[]},guess(X.text),over||{});
  if(X.fade){S.A.goals=['睡个好觉'];S.A.where='躺在床上'}
  stamp(S.A);X.text='';X.over=null;await generate();
}

window.makeFor=(text,minutes)=>{ // asked for in a call with XiaoZhi: no more questions
  if(atRisk(text)){careSheet();return}
  X.text=text;X.over=null;X.fade=false;X.len=LEN.reduce((a,b)=>Math.abs(b-minutes)<Math.abs(a-minutes)?b:a);X.bi=S.last&&BGS[S.last.bi]?S.last.bi:0;make();
};

/* ================= writing ================= */
const STEPS=['我在读你说的话','一句一句，写给你听','快好了，再等我一下'];
const TITLES={scene:'去一个安静的地方',shuffle:'随机的小画面',outside:'先听听外面的声音',release:'收紧一点，再松开',heavy:'沉沉的，暖暖的',bodyscan:'慢慢走过身体',kind:'抱抱自己',allow:'让它待一会儿',steady:'你做到过的事',count:'从一数到十',eyesopen:'睁着眼睛歇一会儿'};
let MAKING=0;
generate=async function(){
  const mine=++MAKING;stopAll();clearTimer();readyAudio();
  $('#v-generating').innerHTML='<div class="x-frame"><div class="x-top"></div><h1 class="x-say">先闭上眼睛吧。<br>写好了，我会'+hand('轻轻')+'开口。</h1><div class="x-stage big">'+lamp('',{eye:'sleepy'})+'</div>'+
    '<div class="x-bed x-wait"><p id="xstep" role="status">'+STEPS[0]+'</p><div class="x-beads" aria-hidden="true"><i class="on"></i><i></i><i></i></div><button class="x-ghost" data-act="x-home">先回主页等</button><small>不用守着，写好了会放在主页</small></div></div>';
  show('generating');
  const go=k=>{if(mine!==MAKING)return;const p=$('#xstep');if(p){p.textContent=STEPS[k];document.querySelectorAll('.x-beads i').forEach((b,i)=>b.classList.toggle('on',i<=k))}},w=[setTimeout(()=>go(1),4000),setTimeout(()=>go(2),13000)];
  let segs;const a=S.A;
  try{segs=await scriptAI(a)}catch(e){w.forEach(clearTimeout);X.text=a.note||'';if(S.view==='generating')show('home','amo');return}
  w.forEach(clearTimeout);if(mine!==MAKING)return;
  S.last=JSON.parse(JSON.stringify(a));
  const place=a.scene||'',names=[(/[\u4e00-\u9fa5]/.test(place)?place.split('，').slice(0,2).join('，').slice(0,18):place.split(',')[0].slice(0,40))||TITLES[a.technique]||nm(a)[0],...nm(a).slice(0,2)];
  const v={s:JSON.parse(JSON.stringify(a)),segs};
  const tr={id:Date.now(),title:names[0],names,ver:[v],saved:false,created:Date.now(),playCount:0,lastPlayed:0,category:'',folders:[],tags:[],favorite:false,deleted:false,deletedAt:0};
  S.recent=tr;save();
  if(S.view==='generating'){S.TR=tr;S.CV=0;startMix(v);show('player');playTrack()} // otherwise something else may be open: leave it alone
  else{startMix(v);toast('写好了，在主页可以听');const p=$('#xprompt');if(S.view==='home'&&!(p&&(p.value||p===document.activeElement)))rHome()}
};

/* ================= player ================= */
const T=()=>S.TR&&S.TR.ver[S.CV];
rPlayer=function(){
  const v=T(),s=v.s,B=BGS[s.bi],V=VOICES[s.vi]||{n:''},el=$('#v-player');
  el.className='view'+(S.view==='player'?' on':'');
  el.innerHTML=picture(B.k,false)+'<div class="x-shade"></div><div class="x-play">'+
    '<div class="x-top"><button class="x-round" data-act="back-lib" aria-label="收起">'+ico('down')+'</button><button class="x-round" data-act="x-more" aria-label="更多">'+ico('more')+'</button></div>'+
    '<div class="x-stage mid">'+lamp('',{eye:'sleepy'})+'</div><div class="x-now"><p id="xline"></p></div>'+
    '<div class="x-deck"><div class="x-meta"><b id="xtitle">'+esc(S.TR.title)+'</b><span>'+esc(B.n)+' · '+esc(V.n)+'</span></div>'+
      '<div class="x-seek" id="xseek" role="slider" tabindex="0" aria-label="进度" aria-valuemin="0" aria-valuemax="100"><span><i id="pbar"></i></span></div>'+
      '<div class="x-times"><span id="ptime">00:00　／　'+fmt(s.len*60)+'</span><span id="xend"></span></div>'+
      '<div class="x-keys"><button data-act="x-back15" aria-label="后退 15 秒">'+ico('back15')+'<small>15 秒</small></button><button class="x-playbtn" data-act="toggle" aria-label="播放或暂停"></button>'+
        '<button data-act="x-save" aria-pressed="'+!!S.TR.saved+'" aria-label="收进音频库">'+ico('heart')+'<small>'+(S.TR.saved?'已收藏':'收藏')+'</small></button></div>'+
      '<div class="x-tools"><button data-act="timer">'+ico('clock','s18')+'<span>定时</span><b data-timerlabel></b></button><button data-act="vol">'+ico('volume','s18')+'<span>音量</span></button></div></div></div>'+
    '<div hidden><p id="nowline"></p><input id="ptitle" value="'+esc(S.TR.title)+'"><div id="names"></div><div id="fb"></div><div id="scriptbox"></div><div id="pstamps"></div><span id="reuseline"></span></div>';
  const now=S.playing&&v.segs[PL.i||0]?v.segs[PL.i||0].t:'',busy=BUSY.has(S.TR),at=RESUME.v===v?RESUME.t:0;$('#nowline').textContent=now;
  words(now||(S.playing?'':busy?'正在改，马上就好…':at?'先停一下':'躺好了，就点一下播放'),true);
  if(!S.playing&&at)place(at);if(busy)document.querySelector('.x-playbtn').disabled=true;
  new MutationObserver(()=>words($('#nowline').textContent)).observe($('#nowline'),{childList:true,characterData:true,subtree:true});
  const seek=$('#xseek'),jump=x=>{const r=seek.getBoundingClientRect(),k=Math.min(.98,Math.max(0,(x-r.left)/r.width));playTrack(k*(v.mixUrl&&TRACK.duration&&AU.audio===TRACK?TRACK.duration:s.len*60))};
  seek.onclick=e=>jump(e.clientX);seek.onkeydown=e=>{const d=e.key==='ArrowRight'?15:e.key==='ArrowLeft'?-15:0;if(d){e.preventDefault();playTrack(Math.max(0,currentSec()+d))}};
  $('#xend').textContent=s.purpose==='sleep'?'讲完以后，声音慢慢变小':'';
  renderPlaying();renderTimer();wake();
};
VIEW_RENDER.player=rPlayer;
function place(t){const n=T().s.len*60,b=$('#pbar'),p=$('#ptime');if(b)b.style.width=Math.min(100,t/n*100)+'%';if(p)p.textContent=fmt(t)+'　／　'+fmt(n)}
let SHOWN='';
function words(t,now){ // the sentence fades over; the lamp breathes along with breathing cues
  const p=$('#xline');if(!p||(!now&&t===SHOWN))return;SHOWN=t;
  const put=()=>{if(SHOWN!==t||!p.isConnected)return;const n=t.length;p.className=n>52?'s':n>30?'m':'';p.innerHTML=esc(t).split('\n').map(x=>'<span>'+x+'</span>').join('');p.style.fontSize='';
    for(let px=parseFloat(getComputedStyle(p).fontSize);px>16&&p.scrollHeight>p.parentElement.clientHeight-16;)p.style.fontSize=--px+'px'; // always the whole paragraph
    p.classList.remove('out')};
  if(now)put();else{p.classList.add('out');setTimeout(put,600)}
  const v=T(),seg=v&&S.playing&&v.segs[PL.i||0],a=$('#v-player .x-amo');if(!a)return;
  const b=seg&&seg.t===t&&seg.breath;a.style.setProperty('--bt',(b==='in'||b==='out'?seg.len:2)+'s');a.style.setProperty('--bs',b==='in'?1.22:b==='out'?.94:1);a.classList.toggle('breathing',b==='in'||b==='out');
}
const _rp=renderPlaying;renderPlaying=function(){_rp();const b=$('.x-playbtn');if(b){b.innerHTML=ico(S.playing?'pauseF':'playF');b.setAttribute('aria-label',S.playing?'暂停':'播放')}};
const sleepy=()=>{const v=T();return v&&(v.s.purpose==='sleep'||v.s.purpose==='nap'||v.s.fade)};
const _note=maybeNote;maybeNote=function(m){if(S.view==='player'&&(m==='early'||sleepy()))return;_note(m)}; // nothing may light up beside someone falling asleep
const _end=finishTrack;finishTrack=function(){_end();RESUME.v=null;if(S.view==='player'){$('#nowline').textContent=sleepy()?'':'这一段到这里。';if(sleepy())$('#v-player').classList.add('rest')}};
const _save=saveTrack;saveTrack=function(){const i=PL.i;_save();PL.i=i};

/* thirty quiet seconds: the picture goes dark, only the words and a faint pause button stay */
let idle=0;function wake(){clearTimeout(idle);const v=$('#v-player');v.classList.remove('rest');idle=setTimeout(()=>{if(S.view==='player'&&S.playing&&!$('#sheet').classList.contains('on'))v.classList.add('rest')},night()?20000:40000)}
let swallow=0;
document.addEventListener('pointerdown',e=>{if(S.view!=='player')return;const resting=$('#v-player').classList.contains('rest');wake();if(resting&&!e.target.closest('.x-playbtn'))swallow=Date.now()},true);

function moreSheet(){
  const v=T(),row=(act,val,icon,t,note)=>'<button class="sheet-item" data-act="'+act+'" data-v="'+val+'"><span class="x-row">'+ico(icon,'s18')+t+'</span>'+(note?'<span class="muted">'+esc(note)+'</span>':'')+'</button>';
  openSheet('这一段',(v.s.about?'<p class="x-about">这次用的方法：<b>'+esc(v.s.about)+'</b></p>':'')+
    '<p class="x-lab">哪里不对，点一下就改</p><div class="chips">'+[['len-','太长'],['len+','太短'],['slow','再慢一点'],['comf','多点安慰'],['enc','多点鼓励'],['bg','换背景声']].map(([k,t])=>'<button class="x-chip" data-act="x-fb" data-v="'+k+'">'+t+'</button>').join('')+'</div>'+
    '<form class="x-prompt" id="xfix"><input id="xfixin" maxlength="60" placeholder="或者，再说一句你的情况" aria-label="再说一句你的情况"><button class="x-send" aria-label="改一版">'+ico('up')+'</button></form>'+
    row('x-voice','','volume','换个声音',(VOICES[v.s.vi]||{}).n)+(S.TR.ver.length>1?'<div class="chips">'+S.TR.ver.map((_,i)=>'<button class="x-chip '+(i===S.CV?'on':'')+'" data-act="x-ver" data-v="'+i+'">第 '+(i+1)+' 版</button>').join('')+'</div>':'')+
    row('x-text','','book','看完整文字')+row('x-name','','edit','改个名字',S.TR.title)+row('x-note','','note','记一笔')+(S.TR.saved?row('libmore',S.TR.id,'folder','收藏夹、标签、删除'):'')+row('menu-share',S.TR.id,'share','做成一张卡片'));
}

/* ================= call ================= */
const lv=new Uint8Array(512);
rCall=function(){
  $('#v-call').innerHTML='<div class="x-frame"><div class="x-top"><span class="x-hello" id="xclock">'+esc(S.role)+'</span>'+pill()+'</div><p class="x-state" id="calltime" role="status"></p>'+
    '<div class="x-stage call" id="callamo">'+lamp()+'</div><div class="x-bed x-talk"><p class="x-you" id="callyou"></p><p class="x-says" id="callamotext"></p>'+
    '<div class="x-callkeys"><button data-act="call-mute" aria-pressed="false" aria-label="静音"><span>'+ico('mic')+'</span>静音</button><button data-act="call-end" class="end" aria-label="挂断"><span>'+ico('phone')+'</span>挂断</button><button data-act="heal" aria-label="改成打字"><span>'+ico('chat')+'</span>打字</button></div>'+
    '<small>三分钟没人说话，我会自己轻轻挂断</small></div></div>';
  const box=$('#callamo'),a=box.querySelector('.x-amo');let was='';
  const frame=()=>{
    const c=CALL;if(S.view!=='call'||!c||!box.isConnected)return;
    let out=0;c.ana.getByteTimeDomainData(lv);for(const v of lv)out+=((v-128)/128)**2;out=Math.min(1,Math.sqrt(out/512)*4);
    const speaking=AU.ctx.currentTime<c.next,l=speaking?out:c.level,st=!c.t0?'正在接通…':speaking?'随时可以打断':c.muted?'已静音':'在听，你慢慢说';c.state=st;
    if(st!==was){was=st;$('#calltime').textContent=st;box.classList.toggle('x-listen',!!c.t0&&!speaking)}
    const t=c.t0?fmt((Date.now()-c.t0)/1000):'',e=$('#xclock');if(t&&e.textContent!==t)e.textContent=t;
    a.style.setProperty('--lv',(1+l*.22).toFixed(3));requestAnimationFrame(frame)};
  requestAnimationFrame(frame);
};
VIEW_RENDER.call=rCall;

/* ================= tab bar, profile, focus, care ================= */
renderTabs=function(){
  const tab=([k,label,ik])=>'<button class="tab '+(S.tab===k?'on':'')+'" data-act="tab" data-v="'+k+'"'+(S.tab===k?' aria-current="page"':'')+'>'+ico(ik,'s22')+'<span>'+label+'</span></button>';
  $('#tabbar').innerHTML=TABS.slice(0,2).map(tab).join('')+'<button class="tab x-calltab" data-act="call" aria-label="和Amo通话">'+ico('phone')+'<span>通话</span></button>'+TABS.slice(2).map(tab).join('');
  $('#tabbar').setAttribute('aria-label','主导航');
};
const _rMe=rMe;rMe=function(){
  _rMe();const row=$('#v-me [data-act="set-night"]');if(!row)return;
  row.closest('.setrow').insertAdjacentHTML('beforebegin','<div class="setrow"><span>晚上自动变暗</span><button class="switch '+((store1('amo-night')||'auto')==='auto'?'on':'')+'" data-act="x-auto" aria-label="晚上自动变暗"></button></div>');
  const c=$('#v-me [data-act="crisis"]').closest('.setrow');c.firstElementChild.textContent='难受的时候，找真人帮忙';
};
VIEW_RENDER.me=rMe;
const _rScene=rScene;rScene=function(){_rScene();const p=$('.scene-photo');if(p){p.style.backgroundImage='none';p.innerHTML=picture({rain:'rain',sea:'sea',forest:'forest',fire:'fire',piano:'piano','bgm:rain':'rain','bgm:eaves':'rain','bgm:waves':'sea','bgm:deepsea':'sea','bgm:fire':'fire','bgm:stream':'forest','bgm:night':'forest','bgm:moonlight':'piano','bgm:rhodes':'piano'}[S.sceneTrack.k]||'none',false)}};
VIEW_RENDER.scene=rScene;
careSheet=()=>helpSheet('我有点担心你','你刚刚说的这些，比任何一段冥想都重要。如果你有伤害自己的念头，现在就找一个真人说说。');
function helpSheet(title,text){
  openSheet(title,'<p class="x-care">'+text+'</p><a class="x-cta x-dial" href="tel:12356">'+ico('phone')+'拨打 12356 心理援助热线</a>'+
    '<p class="x-care small">有紧急危险，请拨打 <a href="tel:120">120</a> 或 <a href="tel:110">110</a>。也可以现在就告诉身边信任的人。</p><button class="x-ghost" data-act="close-sheet">先回到 Amo 身边</button>');
}
const _shw=show;show=function(v,tab){const from=S.view;_shw(v,tab);$('#app').dataset.view=S.view;if(from!==S.view){const e=$('#v-'+S.view);if(e)e.scrollTop=0}};
Object.assign(VIEW_RENDER,{home:rHome});

/* Runs before every other click handler (window, capture) */
const CHAT0=S.healMsgs.length; // what was said before today's visit is not "just now"
const PET=['我在呢','今天辛苦了','不急，慢慢来','想说就说，不想说也行'];let pets=0;
window.addEventListener('click',e=>{
  if(swallow&&Date.now()-swallow<700){swallow=0;e.stopImmediatePropagation();e.preventDefault();return}
  const t=e.target.closest('[data-act]');if(!t)return;const val=t.dataset.v,a=t.dataset.act;
  if(a==='lk-set'||a==='lk-now')readyAudio(); // the sound will start later, without a tap
  const act={
    'x-pet':()=>{boing();const m=t.querySelector('.x-amo');m.classList.remove('poke');void m.offsetWidth;m.classList.add('poke');warmSay(PET[pets++%PET.length])},
    'x-mic':async()=>{const f=$('#xprompt');await listenTo(f);X.text=$('#xprompt')?$('#xprompt').value:X.text},
    'x-say':()=>begin(val),'x-idea':()=>{const d=IDEAS[late()||night()?'night':'day'][+val];begin(d[2],d[3],d[0])},
    'x-again':()=>{const l=S.last;X.text=l.note||l.why||'';X.len=l.len;X.fade=!!l.fade;X.bi=l.bi;show('create');X.over=JSON.parse(JSON.stringify(l))},
    'x-home':()=>{if(S.view==='chat')stopAll();show('home','amo')},
    'rename-save':()=>{const tr=S.lib.find(x=>x.id===+val),i=$('#rname');if(tr&&i&&i.value.trim()){tr.title=i.value.trim();save();toast('已重命名')}closeSheet();if(S.view==='library')rLibrary();if(tr===S.TR&&$('#xtitle')){$('#xtitle').textContent=tr.title;$('#ptitle').value=tr.title}},
    'note-share':()=>{const n=noteById(val);if(!n)return;const text=(n.text||n.body||n.content||'').slice(0,60);if(!n.shared&&atRisk(text)){careSheet();return}
      n.shared=!n.shared;n.shared_at=n.shared?Date.now():null;S.notesWall=(S.notesWall||[]).filter(x=>x.id!=='n'+n.note_id);if(n.shared&&text)S.notesWall.unshift({id:'n'+n.note_id,t:text,by:'me',ts:Date.now()});save();rNotes();toast(n.shared?'放到了你自己的同频墙上':'已从同频墙拿下来')},
    'x-len':()=>{X.fade=val==='fade';if(!X.fade)X.len=+val;const y=$('#v-create').scrollTop;rCreate();$('#v-create').scrollTop=y},
    'x-bg':()=>{X.bi=+val;const y=$('#v-create').scrollTop;rCreate();$('#v-create').scrollTop=y},
    'x-make':()=>make(X.over?{...X.over,len:X.fade?15:X.len,fade:X.fade,bi:X.bi,vi:Math.max(0,VOICES.indexOf(chosen()))}:null),
    'x-more':moreSheet,'x-back15':()=>{if(S.playing)playTrack(Math.max(0,currentSec()-15));else if(RESUME.v===T()){RESUME.t=Math.max(0,RESUME.t-15);place(RESUME.t)}},
    'x-save':()=>{if(S.TR.saved){toast('已经在音频库里了');return}saveTrack()},
    'x-fb':()=>{closeSheet();refine(val)},'x-voice':()=>voiceSheet(T()),'x-ver':()=>{closeSheet();stopAll();S.CV=+val;rPlayer()},
    'x-text':()=>openSheet('这一段说了什么','<div class="x-text">'+T().segs.filter(x=>!x.breath).map(x=>'<p>'+esc(x.t).replace(/\n/g,'<br>')+'</p>').join('')+'</div>'),
    'x-name':()=>openSheet('改个名字','<form id="xname"><input class="field" id="xnamein" maxlength="24" value="'+esc(S.TR.title)+'"><button class="x-cta">好了</button></form>'),
    'x-note':()=>{closeSheet();openNoteCard('manual')},
    'x-auto':()=>{const on=(store1('amo-night')||'auto')==='auto';store1('amo-night',on?root.dataset.night:'auto');applyNight();keepMe()},
    'set-night':()=>{store1('amo-night',night()?'0':'1');applyNight();keepMe()},
    'set-warm':()=>{S.warmOff=!S.warmOff;store1('amo-warm',S.warmOff?'0':'1');t.classList.toggle('on',S.warmOff);if(S.warmOff){clearTimeout(warmTimer);const w=$('#warm');if(w)w.classList.remove('on')}else scheduleWarm()},
    'set-big':()=>{S.big=!S.big;root.dataset.big=S.big?'1':'0';store1('amo-big',root.dataset.big);t.classList.toggle('on',S.big)},
    'set-motion':()=>{const off=root.dataset.motion!=='0';root.dataset.motion=off?'0':'1';store1('amo-motion',root.dataset.motion);t.classList.toggle('on',off)},
    'heal-to-meditation':()=>{const all=S.healMsgs,since=all.slice(Math.min(CHAT0,all.length)),said=(since.some(m=>m.me)?since:all.slice(-6)).filter(m=>m.me).slice(-6).map(m=>m.t).join('，');if(atRisk(said)){careSheet();return}stopAll();begin(said.slice(-200))},
    'breath-to-meditation':()=>{brId++;S.breathStage='intro';begin('')},
    crisis:()=>helpSheet('找真人帮忙','难受的时候，跟一个真人说说会有用。下面的电话随时可以打，替朋友问也可以。'),'call-mute':()=>{if(!CALL)return;CALL.muted=!CALL.muted;t.setAttribute('aria-pressed',CALL.muted);t.lastChild.textContent=CALL.muted?'已静音':'静音'},
  }[a];
  if(act){e.stopImmediatePropagation();e.preventDefault();act()}
},true);
document.addEventListener('submit',e=>{
  if(e.target.id==='xfix'){e.preventDefault();const t=$('#xfixin').value.trim();if(!t)return;if(atRisk(t)){careSheet();return}closeSheet();refine('add',t)}
  if(e.target.id==='xname'){e.preventDefault();const t=$('#xnamein').value.trim();if(t){S.TR.title=t;$('#ptitle').value=t;$('#xtitle').textContent=t;save()}closeSheet()}
});
/* ================= repairs to the older pages ================= */
TABBED.delete('chat'); // the questions need the room; a slip must not start a call and lose the answers
$('#v-chat').insertAdjacentHTML('afterbegin','<div class="x-top x-chattop"><button class="x-round" data-act="x-home" aria-label="先不做了">'+ico('close')+'</button></div>');
if(window.ResizeObserver)new ResizeObserver(()=>{msgs().scrollTop=msgs().scrollHeight}).observe(msgs()); // the question stays in sight above its answers
const _meSay=meSay;meSay=function(t){if(atRisk(t)){S.A.why=S.A.note='';show('home','amo');careSheet();throw 'crisis'}_meSay(t)};
Q.extra=async function(){
  await amoSay('最后一个啦，还有什么想告诉我的吗？可以多选，没有就跳过。');
  const s=await pick(EXTRA.slice(0,5),{multi:5,free:true,escape:true,skipVal:[]}),A=S.A;
  A.slow=s.includes(0);A.newbie=s.includes(1);A.enc=s.includes(4);A.avoid=[];A.travel=s.includes(3);
  if(s.includes(2)){await amoSay('想避开哪些内容？');const av=(await pick(AVOID,{multi:5})).map(i=>AVOID[i]);A.avoid=av.slice();
    if(av.includes('不想听到某个词')||av.includes('其他')){await amoSay('不想听到什么？写一个词就好。');const w=(await ask('比如，妈妈',12)).trim();meSay(w);A.avoid=A.avoid.filter(x=>x!=='不想听到某个词'&&x!=='其他').concat(w)}}
  const t=s.filter(i=>i!==2).map(i=>EXTRA[i]);meSay(t.length?t.join('　'):'没有啦，开始吧');
};
const _love=loveSend;loveSend=function(t){if(atRisk(t))return careSheet();_love(t)};
openTimerSheet=function(){const left=S.timerEnd?Math.max(1,Math.ceil((S.timerEnd-Date.now())/60000)):0;
  openSheet('多久以后停',[15,30,60].map(m=>'<button class="sheet-item" data-act="timer-set" data-v="'+m+'"><span>'+m+' 分钟</span><span class="muted">到点慢慢变小声</span></button>').join('')+'<button class="sheet-item" data-act="timer-off"><span>不定时</span><span class="muted">'+(left?'现在还有 '+left+' 分钟':'现在没有定时')+'</span></button>')};
const _rLock=rLock;rLock=function(){_rLock();[['lk-set','到点开始'],['lk-now','现在就睡']].forEach(([a,t])=>{const b=$('#v-lock [data-act="'+a+'"]');if(b)b.insertAdjacentHTML('beforeend','<small>'+t+'</small>')})};
VIEW_RENDER.lock=rLock;
const _lkEnd=lkEnd;lkEnd=function(done){const down=!done;_lkEnd(done);if(down){let up=()=>{swallow=Date.now();removeEventListener('pointerup',up,true)};addEventListener('pointerup',up,true)}}; // letting go of the lock must not press what lies under it
$('#sheet').setAttribute('role','dialog');$('#sheet').setAttribute('aria-modal','true');$('#toast').setAttribute('role','status');
if(new Date().getHours()>=20||sessionStorage.getItem('amo-in'))$('#welcome').classList.add('gone');
document.addEventListener('click',e=>{if(e.target.closest('[data-act="welcome-enter"]'))try{sessionStorage.setItem('amo-in','1')}catch(x){}});
$('#app').dataset.view=S.view;renderTabs();if(VIEW_RENDER[S.view])VIEW_RENDER[S.view]();
})();
