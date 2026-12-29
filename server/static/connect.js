/* Joins the V5 design (index.html) to the real engines.
   index.html is the designer's file and stays as it came, apart from the two lines that load this
   script and its styles. Everything the prototype faked is replaced here, by function name:
   calls, typed chat, dictation, voices, meditation scripts and audio, diary. */
'use strict';

/* ================= engines and voices ================= */
const ENGINE_INFO={
  doubao:{n:'豆包',d:'云端　·　边听边说，自然流畅'},
  aliyun:{n:'阿里云',d:'云端　·　会轻声附和；冥想由相近的声音朗读'},
  local:{n:'本地',d:'在这台电脑上运行　·　免费，内容不上传'},
  xiaozhi:{n:'小智',d:'通话时能替你开始冥想、放声音　·　冥想也用小智的声音'}};
const reader=()=>ENGINE==='xiaozhi'?voicesOf('doubao').find(v=>v.id===chosen().read)||chosen('doubao'):chosen(); // XiaoZhi only talks: a Doubao voice that sounds the same reads for it
const LANGS=[['auto','跟着聊天'],['zh','中文'],['en','English']];
const DANGER=/自杀|自尽|轻生|寻死|(?<!热得|笑得|馋得|困得)想死(?!你|他|她|我了)|想去死|去死算了|死了算了|不如死|死掉算|不想活|活够了|活不下去|活着没意思|活着没意义|没有活下去|结束(我的|自己的?)?(生命|一切|这一切|自己)|了结(自己|一切)|跳楼|跳河|割腕|割自己|伤害自己|弄伤自己|自残|自伤|遗书|(我|自己)(是|就是)个?累赘|消失了?(大家|他们|所有人|别人).{0,6}(更好|轻松)|再也不想醒|不想再醒|suicid|kill(ing)? myself|end(ing)? my (own )?life|tak(e|ing) my (own )?life|want(ed)? to die|wanna die|(don'?t|do not) want to (live|be alive|be here anymore|wake up)|end(ing)? it all|thinking about ending it|wish i (was|were) dead|better off (dead|without me)|(hurt|harm|cut)(t?ing)? myself|self[- ]?harm|no reason to live/i; // keep in step with amo/safety.py
const atRisk=t=>DANGER.test(String(t||'').replace(/’/g,"'"));
const store1=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){}return null};
const PROBLEM=(d,e)=>d[e]&&d[e].problem;
let ONLINE=false,PROBLEMS={},READY=false,SID='',ENGINE=ENGINE_INFO[store1('amo-live')]?store1('amo-live'):'doubao';
const scriptLang=()=>{const l=store1('amo-script-lang');return LANGS.some(x=>x[0]===l)?l:'auto'};
const voicesOf=e=>VOICES.filter(v=>v.engine===e);
const chosen=(e=ENGINE)=>{const L=voicesOf(e),id=store1('amo-voice-'+e);return L.find(v=>v.id===id)||L[0]};
const voiceKey=v=>v.engine+'/'+v.id;
const voiceLabel=()=>{const v=chosen();return ENGINE_INFO[ENGINE].n+(v?' · '+v.n:'')};

async function api(path,body,opts){
  const r=await fetch('/api/'+path,Object.assign({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})},opts||{}));
  if(!r.ok){let m='';try{const j=await r.json();m=j.detail||j.error||''}catch(e){}throw new Error(m||('HTTP '+r.status))}
  return r;
}
async function session(){if(!SID)SID=(await(await api('session')).json()).session;return SID}
const ready=fetch('/api/engines').then(r=>{if(r.status===401)location.href='/';if(!r.ok)throw 0;return r.json()}).then(d=>{
  const all=[];
  ONLINE=!d.local;if(ONLINE)delete ENGINE_INFO.local;if(!d.xiaozhi)delete ENGINE_INFO.xiaozhi; // an online copy has no local models
  if(!ENGINE_INFO[ENGINE]||(ONLINE&&PROBLEM(d,ENGINE)))ENGINE=Object.keys(ENGINE_INFO).find(e=>!PROBLEM(d,e))||'doubao';
  for(const e of Object.keys(ENGINE_INFO)){PROBLEMS[e]=d[e].problem;
    for(const v of d[e].voices)all.push({n:v.zh,note:v.note,engine:e,id:v.id,preview:v.preview,g:'f',p:1,r:.85,read:v.read})}
  VOICES.splice(0,VOICES.length,...all);READY=true;tidyStored();
  if(['home','me','player','preview'].includes(S.view))VIEW_RENDER[S.view]();
}).catch(()=>toast('连不上 Amo 的服务，先用演示模式'));

/* Stored tracks remember their voice by name: its place in the list may change. */
function stamp(s){const v=VOICES[s.vi];if(v&&v.engine)s.vk=voiceKey(v)}
function tidyStored(){
  const fix=s=>{if(!s)return;const i=VOICES.findIndex(v=>voiceKey(v)===s.vk);s.vi=i>=0?i:Math.max(0,VOICES.indexOf(chosen()));stamp(s)};
  fix(S.last);const keep=[];
  [...S.lib,S.recent].filter(Boolean).forEach(t=>t.ver.forEach(v=>{fix(v.s);delete v.mixUrl;delete v.mixP;delete v.mixErr;delete v.mixPct;if(v.aid)keep.push(v.aid)}));
  mixPrune(keep);
}

/* ================= voice sheet ================= */
let VOICE_FOR=null; // a track version being given another voice, or null for the general choice
function voiceSheet(track){
  VOICE_FOR=track||null;
  const cur=track?VOICES[track.s.vi]:chosen();let eng=track&&cur.engine||ENGINE;
  const draw=card=>{
    const on=track&&eng===cur.engine?cur:track?null:chosen(eng);
    card.querySelector('#vsbody').innerHTML='<div class="chips">'+Object.entries(ENGINE_INFO).filter(([k])=>!track||k!=='xiaozhi').map(([k,e])=>
      '<button class="chip small '+(k===eng?'on':'')+(PROBLEMS[k]?' off':'')+'" data-eng="'+k+'" aria-pressed="'+(k===eng)+'">'+e.n+'</button>').join('')+'</div>'+
      '<span class="t-meta">'+esc(PROBLEMS[eng]||ENGINE_INFO[eng].d)+(PROBLEMS[eng]&&eng==='xiaozhi'?'　<a href="/xiaozhi" target="_blank">去激活</a>':'')+'</span>'+
      '<div class="voice-list">'+voicesOf(eng).map(v=>'<div class="voice-item '+(v===on?'on':'')+'"><button class="try" data-try="'+VOICES.indexOf(v)+'" aria-label="试听 '+esc(v.n)+'">'+ico('play','s18')+'</button>'+
        '<button class="use" data-use="'+VOICES.indexOf(v)+'" aria-pressed="'+(v===on)+'"><b>'+esc(v.n)+'</b><small>'+esc(v.note.split(' ')[0])+'</small></button></div>').join('')+'</div>'+
      (track?'':'<span class="t-label">冥想用什么语言</span><div class="chips">'+LANGS.map(([k,n])=>'<button class="chip small '+(k===scriptLang()?'on':'')+'" data-lang="'+k+'">'+n+'</button>').join('')+'</div>');
  };
  openSheet(track?'给这一段换个声音':'选一个喜欢的声音','<div class="col" id="vsbody" style="gap:12px"></div>',card=>{
    draw(card);
    card.querySelector('#vsbody').onclick=e=>{
      const b=e.target.closest('button');if(!b)return;const d=b.dataset;
      if(d.eng){eng=d.eng;stopSpeech();if(!track&&!PROBLEMS[eng]){hangUpFor();ENGINE=eng;store1('amo-live',eng);choiceChanged()}draw(card)}
      else if(d.try!==undefined){if(CALL)endCall();pvVoice(+d.try)}
      else if(d.lang){store1('amo-script-lang',d.lang);draw(card)}
      else if(d.use!==undefined){
        const v=VOICES[+d.use];if(PROBLEMS[v.engine]){toast(PROBLEMS[v.engine]);return}
        stopSpeech();
        if(track){closeSheet();revoice(+d.use);return}
        const was=chosen();store1('amo-voice-'+v.engine,v.id);draw(card);
        if(was!==v){toast('已换成 '+v.n);choiceChanged();if(CALL){endCall(true);startCall()}} // a voice cannot change within a call
      }};
  });
}
const hangUpFor=()=>{if(CALL)endCall()};
function choiceChanged(){document.querySelectorAll('.voice-now').forEach(e=>e.textContent=voiceLabel())}
const voicePill=()=>'<button class="voice-pill" data-act="voices" aria-label="选择声音">'+ico('volume','s18')+'<span class="voice-now">'+esc(voiceLabel())+'</span></button>';

pvVoice=function(i){stopAll();const v=VOICES[i];if(v.engine==='xiaozhi'){toast('小智的声音在 xiaozhi.me 的控制台里选');return}if(!v.preview){speak('我是Amo，今晚，由我陪着你。',{vname:v.n});return}
  const a=new Audio(v.preview);AU.audio=a;AU.speaking=true;a.volume=AU.vol;a.onended=a.onerror=()=>{if(AU.audio===a){AU.audio=null;AU.speaking=false}};a.play().catch(()=>toast('无法播放试听'))};

/* ================= microphone: 16 kHz int16, 20 ms blocks ================= */
const WORKLET=`registerProcessor("mic16k",class extends AudioWorkletProcessor{
  constructor(){super();this.r=sampleRate/16000;this.p=0;this.a=0;this.n=0;this.o=new Int16Array(320);this.k=0;}
  process(i){const x=i[0][0];if(!x)return true;for(const v of x){this.a+=v;this.n++;this.p++;
    if(this.p>=this.r){this.p-=this.r;this.o[this.k++]=Math.max(-1,Math.min(1,this.a/this.n))*32767;this.a=0;this.n=0;
      if(this.k===320){this.port.postMessage(this.o.slice().buffer);this.k=0;}}}return true;}})`;
let workletReady=null;
async function openMic(onBlock){
  const ctx=ac();
  if(!navigator.mediaDevices)throw new Error('请用 http://localhost 打开，才能使用麦克风');
  const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
  try{
    if(!workletReady){const u=URL.createObjectURL(new Blob([WORKLET],{type:'text/javascript'}));
      workletReady=ctx.audioWorklet.addModule(u).finally(()=>URL.revokeObjectURL(u));workletReady.catch(()=>workletReady=null)}
    await workletReady;
  }catch(e){stream.getTracks().forEach(t=>t.stop());throw e}
  const src=ctx.createMediaStreamSource(stream),node=new AudioWorkletNode(ctx,'mic16k',{numberOfOutputs:1});
  node.port.onmessage=e=>onBlock(e.data);src.connect(node);node.connect(ctx.destination);
  return()=>{node.port.onmessage=null;src.disconnect();node.disconnect();stream.getTracks().forEach(t=>t.stop())};
}
const loud=buf=>{const a=new Int16Array(buf);let s=0;for(const v of a)s+=v*v;return Math.min(1,Math.sqrt(s/a.length)/32768*6)};
const micError=e=>e&&e.name==='NotAllowedError'?'没有麦克风权限，请在浏览器里允许':(e&&e.message)||'麦克风打不开';

/* Dictation: resolves with the words, or '' when cancelled or not understood */
function dictate(){
  return new Promise(async res=>{
    stopAll();const blocks=[];let close=null,over=false,heard=0,quiet=0;
    const watch=new MutationObserver(()=>{if(!$('#sheet').classList.contains('on'))finish(false)});
    const finish=async send=>{
      if(over)return;over=true;watch.disconnect();if(close)close();
      if(!send||!heard){closeSheet();if(send)toast('没听清，再试一次');res('');return}
      const h=$('#dicthint');if(h)h.textContent='正在转成文字…';
      const pcm=new Int16Array(blocks.length*320);blocks.forEach((b,i)=>pcm.set(new Int16Array(b),i*320));
      let text='';
      try{text=(await(await api('asr?engine='+ENGINE,null,{headers:{'Content-Type':'application/octet-stream'},body:pcm.buffer})).json()).text.trim();if(!text)toast('没听清，再试一次')}
      catch(e){toast('没能转成文字：'+e.message.slice(0,60))}
      closeSheet();res(text);
    };
    openSheet('说给Amo听','<div class="mic-live" id="dictmic">'+ico('mic')+'</div><span class="t-meta t-center" id="dicthint">请说吧，停下来就会转成文字</span><button class="cta" id="dictdone">说完了</button>');
    watch.observe($('#sheet'),{attributes:true,attributeFilter:['class']});
    $('#dictdone').onclick=()=>finish(true);
    try{
      const c=await openMic(b=>{
        if(over)return;blocks.push(b);const l=loud(b),m=$('#dictmic');if(m)m.style.transform='scale('+(1+l*.35)+')';
        if(l>.06){heard++;quiet=0}else quiet++;
        if((heard>8&&quiet>90)||blocks.length>=2900)finish(true); // 1.8 s of quiet after speech, or 58 s
      });
      if(over)c();else close=c;
    }catch(e){over=true;watch.disconnect();closeSheet();toast(micError(e));res('')}
  });
}
listenTo=async function(field){const t=await dictate();if(t&&field.isConnected){field.value=t;field.focus();toast('已转成文字，可修改后发送')}};
noteVoice=function(){const ta=$('#noteInput');if(ta)listenTo(ta)};
voiceFlow=async function(){ // long answer by voice in the questions: the words can be edited before sending
  const t=await dictate();if(!t)return null;
  return new Promise((res,rej)=>{
    const w=tray(),box=el('div','col'),ta=el('textarea','field'),row=el('div','inrow'),send=el('button','btn-go','发给Amo'),back=el('button','chip small','返回');
    w.innerHTML='';ta.rows=3;ta.maxLength=200;ta.value=t;
    send.onclick=()=>{const v=ta.value.trim();if(!v)return;w.innerHTML='';
      if(atRisk(v)){w.append(el('div','t-meta',esc(CARE).replace(/\n/g,'<br>')));rej('crisis');return}res(v)};
    back.onclick=()=>{w.innerHTML='';res(null)};
    row.append(back,send);box.append(el('div','t-meta','已转成文字，看一眼再发送，可以随手改。'),ta,row);w.append(box);ta.focus();
  });
};

/* ================= live call ================= */
let CALL=null;
const LISTENING='在听，直接说就好',SPEAKING='随时可以打断';
async function startCall(){
  if(CALL)return;await ready;
  if(PROBLEMS[ENGINE]){toast(PROBLEMS[ENGINE]);return}
  stopAll();const ctx=ac(),c=CALL={log:[],user:null,bots:{},playing:new Set(),next:0,t0:0,muted:false,level:0,state:'正在接通…'};
  c.gain=ctx.createGain();c.ana=ctx.createAnalyser();c.ana.fftSize=512;c.gain.connect(c.ana);c.ana.connect(AU.master);
  show('call');
  try{
    const stop=await openMic(b=>{
      if(CALL!==c)return;c.level=c.muted?0:loud(b);
      if(c.ws&&c.ws.readyState===1&&c.ws.bufferedAmount<64000)c.ws.send(c.muted?new ArrayBuffer(640):b)});
    if(CALL!==c){stop();return}c.stopMic=stop;
    const sid=await session();if(CALL!==c)return;
    const q=new URLSearchParams({engine:ENGINE,voice:chosen().id,session:sid,role:S.role});
    const ws=c.ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws/live?'+q);
    ws.binaryType='arraybuffer';
    ws.onmessage=e=>{if(CALL===c)typeof e.data==='string'?onCall(c,JSON.parse(e.data)):callSound(c,e.data)};
    ws.onclose=()=>{if(CALL===c){endCall();toast(c.t0?'通话已结束':'没能接通，请再试一次')}};
  }catch(e){if(CALL===c){endCall();toast(micError(e))}}
}
function callSound(c,buf){
  const ctx=AU.ctx,sr=new DataView(buf).getUint32(0,true),pcm=new Int16Array(buf,4);if(!pcm.length)return;
  const b=ctx.createBuffer(1,pcm.length,sr),d=b.getChannelData(0);for(let i=0;i<pcm.length;i++)d[i]=pcm[i]/32768;
  const s=ctx.createBufferSource(),now=ctx.currentTime;s.buffer=b;s.connect(c.gain);
  if(!c.next)c.next=now+.15;else if(c.next<now+.02)c.next=now+.3; // ran dry: one pause to refill, not many stutters
  s.start(c.next);c.next+=b.duration;c.playing.add(s);s.onended=()=>c.playing.delete(s);
}
function hush(c){c.playing.forEach(s=>{try{s.stop()}catch(e){}});c.playing.clear();c.next=0}
function duck(c,on){clearTimeout(c.duck);const t=AU.ctx.currentTime;c.gain.gain.cancelScheduledValues(t);c.gain.gain.setTargetAtTime(on?.15:1,t,on?.04:.02);if(on)c.duck=setTimeout(()=>duck(c,false),2500)}
function onCall(c,ev){
  const id=ev.id==null?'reply':ev.id,add=(me,t)=>{const m={me,t};c.log.push(m);return m};
  const userStarts=()=>{if(!c.user)c.user=add(true,'');delete c.bots.reply};
  const words=(sel,t)=>{const e=$(sel);if(e){e.textContent=t;e.scrollTop=e.scrollHeight}};
  switch(ev.type){
    case 'ready':c.t0=Date.now();c.state=LISTENING;if(ev.greeting){add(false,ev.greeting);words('#callamotext',ev.greeting)}break;
    case 'interrupt':hush(c);userStarts();break;
    case 'user_start':userStarts();duck(c,true);break; // this engine goes quiet by itself, but late: turn it down meanwhile
    case 'user_partial':if(c.user)c.user.t=ev.text;words('#callyou',ev.text);break;
    case 'user_final':{const m=c.user||(ev.text?add(true,''):null);if(m)m.t=ev.text;c.user=null;
      if(ev.text){words('#callyou',ev.text);if(atRisk(ev.text))careSheet()}break}
    case 'bot_partial':if(!c.bots[id]){c.bots[id]=add(false,'');duck(c,false)}c.bots[id].t=ev.text;words('#callamotext',ev.text);break;
    case 'bot_aside':if(c.bots[id])c.bots[id].t='';delete c.bots[id];break; // only murmured along
    case 'bot_final':if(c.bots[id])c.bots[id].t=ev.text;delete c.bots[id];break;
    case 'error':toast(ev.text.slice(0,80));break;
    case 'action':act(ev);break; // XiaoZhi was asked to do something
    case 'ended':endCall();if(ev.reason==='idle')toast('很安静，已经轻轻挂断，晚安');break;
  }
}
async function act({do:what,text,minutes,id}){ // the end of a call with XiaoZhi: amo/xiaozhi.py, use_tool
  endCall();
  if(what==='meditation')window.makeFor(text,minutes); // look.js
  if(what==='sound'){
    const s=(await(await fetch('/assets/bgm/catalog.json')).json()).find(x=>x.id===id);if(!s)return;
    stopAll();clearTimer();S.sceneTrack={n:s.zh,k:'bgm:'+id,art:'misty'};S.playing=true;bgStart(S.sceneTrack.k);if(minutes)setTimer(minutes);show('scene','scene');
  }
  if(what==='diary'){show('diary');const b=$('[data-act="diary-write"]');if(b)writeDiary(b)}
}
const _bgStart=bgStart;bgStart=function(k){ // one of the sounds in assets/bgm, alone
  if(!String(k).startsWith('bgm:'))return _bgStart(k);
  stopBG();const a=new Audio('/assets/bgm/'+k.slice(4)+'.m4a'),ctx=ac(),g=AU.music=ctx.createGain();a.loop=true;ctx.createMediaElementSource(a).connect(g);g.connect(AU.master);
  a.play().catch(()=>toast('没能放出来，点一下播放'));AU.stoppers.push({stop(){a.pause();a.src=''}});
};
function endCall(stay){
  const c=CALL;if(!c)return;CALL=null;clearTimeout(c.duck);hush(c);if(c.stopMic)c.stopMic();
  if(c.ws&&c.ws.readyState<2)c.ws.readyState===1?c.ws.send('{"type":"stop"}'):c.ws.close();
  setTimeout(()=>{try{c.gain.disconnect();c.ana.disconnect()}catch(e){}},300);
  const said=c.log.filter(m=>m.t&&m.t.trim());
  if(said.length)S.healMsgs=[...S.healMsgs,...said].slice(-200);
  if(said.some(m=>m.me))markCheck();save();
  if(!stay&&S.view==='call')show('heal');
}
const levelBuf=new Uint8Array(512);
rCall=function(){
  $('#v-call').innerHTML='<div class="scroll" style="align-items:center;gap:16px">'+
    '<div style="align-self:flex-end">'+voicePill()+'</div>'+
    '<div id="callamo">'+haloAmo(150)+'</div>'+
    '<h1 class="t-title t-center">'+esc(S.role)+'</h1>'+
    '<span class="t-meta t-center" id="calltime" role="status"></span>'+
    '<div class="call-bars" aria-hidden="true">'+'<i></i>'.repeat(19)+'</div>'+
    '<div class="call-words"><p class="call-you" id="callyou"></p><p class="call-amo" id="callamotext"></p></div>'+
    '<div class="row" style="gap:48px"><button class="playbtn soft" data-act="call-mute" aria-label="静音" aria-pressed="false">'+ico('mic')+'</button>'+
      '<button class="playbtn" data-act="call-end" aria-label="结束通话">'+ico('phone')+'</button></div>'+
    '<span class="t-meta t-center">戴上耳机效果更好　·　3 分钟没人说话会自动挂断</span></div>';
  const bars=[...document.querySelectorAll('.call-bars i')],amoBox=$('#callamo');
  const frame=()=>{
    const c=CALL;if(S.view!=='call'||!c||!amoBox.isConnected)return;
    let out=0;c.ana.getByteTimeDomainData(levelBuf);for(const v of levelBuf)out+=((v-128)/128)**2;out=Math.min(1,Math.sqrt(out/512)*4);
    const speaking=AU.ctx.currentTime<c.next,l=speaking?out:c.level;
    if(c.t0)c.state=speaking?SPEAKING:c.muted?'已静音':LISTENING;
    const line=(c.t0?fmt((Date.now()-c.t0)/1000)+'　·　':'')+c.state,e=$('#calltime');if(e.textContent!==line)e.textContent=line;
    amoBox.style.transform='scale('+(1+l*(speaking?.09:.04)).toFixed(3)+')';
    bars.forEach((b,i)=>b.style.transform='scaleY('+(.15+l*.85*(.45+.55*Math.abs(Math.sin(i*1.7+Date.now()/260)))).toFixed(3)+')');
    requestAnimationFrame(frame)};
  requestAnimationFrame(frame);
};

/* ================= typed chat ================= */
healSend=async function(){
  const i=$('#healinput'),t=i?i.value.trim():'';if(!t||healSend.busy)return;
  if(atRisk(t)){S.healMsgs.push({me:true,t},{me:false,t:CARE});save();rHeal();return}
  const wait={me:false,t:'· · ·'},mine={me:true,t};S.healMsgs.push(mine);save();S.healMsgs.push(wait);healSend.busy=true;rHeal();
  let back='';
  try{const r=await(await api('reply',{session:await session(),engine:ENGINE,role:S.role,remember:S.memory,text:t})).json();SID=r.session;wait.t=r.text}
  catch(e){S.healMsgs=S.healMsgs.filter(m=>m!==wait&&m!==mine);back=t;toast('Amo没有收到，再发一次吧：'+e.message.slice(0,60))}
  healSend.busy=false;save();
  if(S.view==='heal'){const typed=$('#healinput').value;rHeal();$('#healinput').value=back||typed;if(matchMedia('(hover:hover)').matches)$('#healinput').focus()}
};
const _rHeal=rHeal;rHeal=function(){
  _rHeal();$('#healinput').maxLength=500;
  $('#v-heal [data-act="call"]').insertAdjacentHTML('beforebegin','<button data-act="heal-send" aria-label="发送" style="color:var(--peach-ink)">'+ico('right','s22')+'</button>');
  $('#v-heal [data-act="heal-to-meditation"]').textContent='把刚才说的，做成一段冥想';
};

/* ================= meditation: script, voice, player ================= */
DBC=function(){return READY?{proxy:'/api'}:{}};
ttsGet=function(text,vn,how){ // how: {part,slow,awake} for a meditation paragraph
  const h=how||{},k=[vn,h.part||'',h.slow?1:0,h.awake?1:0,text].join('|');if(TTSC[k])return TTSC[k];const v=VOICES.find(x=>x.n===vn)||chosen();
  const p=api('tts',{engine:v.engine,voice:v.id,text,part:h.part,slow:!!h.slow,awake:!!h.awake}).then(r=>r.blob()).then(b=>URL.createObjectURL(b));
  p.catch(()=>delete TTSC[k]);return TTSC[k]=p;
};
const readSeg=(seg,V,s)=>ttsGet(seg.t,V.n,{part:seg.part,slow:s.slow,awake:s.purpose==='awake'});
const soundOf=async(ctx,url)=>ctx.decodeAudioData(await(await fetch(await url)).arrayBuffer());
let fellBack=false;
const _speakLocal=speakLocal;speakLocal=function(t,o,end){if(READY&&!fellBack){fellBack=true;toast('所选声音暂时不可用，先用系统自带的声音')}_speakLocal(t,o,end)};
const english=t=>!/[\u4e00-\u9fa5]/.test(t);
/* Time. Every paragraph asks for its own quiet afterwards (rest, from amo/session.py); breathing runs
   on a fixed clock (len). Only the quiet is stretched or shortened to reach the chosen length, never
   the voice. What is left over at the end belongs to the background sound alone.
   d = seconds of speech (a guess until the sound is there), gap = quiet after it, p = both */
const spoken=t=>t.split('\n').reduce((a,l)=>a+(english(l)?l.split(/\s+/).length*.41:l.replace(/[^\u4e00-\u9fa5]/g,'').length*.26),0)+2.5*(t.split('\n').length-1);
const LEAD=4;
pace=function(arr,s,D){
  const segs=arr.map(x=>typeof x==='string'?{t:x.trim()}:x);if(!segs.length)return segs;
  const T=s.len*60,sleepy=s.purpose==='sleep'||(!s.purpose&&s.fade),tail=sleepy?Math.min(90,Math.max(30,T*.08)):8;
  segs.forEach((x,i)=>{x.d=D?D[i]:spoken(x.t);if(!x.len&&!x.rest)x.rest=6});
  const fixed=LEAD+segs.reduce((a,x)=>a+(x.len?Math.max(x.len,x.d+.3):x.d),0),rest=segs.reduce((a,x)=>a+(x.len?0:x.rest),0);
  const k=Math.min(s.len>10?2.6:1.9,Math.max(.55,(T-tail-fixed)/Math.max(1,rest)));
  segs.forEach(x=>{x.gap=x.len?Math.max(.3,x.len-x.d):Math.max(1,x.rest*k);x.p=x.d+x.gap});
  const said=LEAD+segs.reduce((a,x)=>a+x.p,0),last=segs[segs.length-1],more=sleepy?Math.max(tail,T-said):tail;
  last.gap+=more;last.p+=more;return tagGeneric(segs);
};
const daytime=()=>{const h=new Date().getHours();return h<5?'深夜':h<11?'早上':h<13?'中午':h<18?'下午':h<22?'晚上':'深夜'};
const DRIVING='开车的时候不能听冥想，会让人犯困。先安全到家，Amo等你。';
scriptAI=async function(s){
  await ready;stamp(s);delete s.purpose;
  if(READY)try{
    const e=(VOICES[s.vi]||chosen()).engine,ask=Object.assign({},s,{when:daytime(),bg:(BGS[s.bi]||{}).k});
    const r=await(await api('script',{engine:e,answers:ask,lang:scriptLang(),session:SID})).json();
    Object.assign(s,{purpose:r.purpose,technique:r.technique,about:r.about,scene:r.scene});
    if(r.bg&&r.bg!==ask.bg){const i=BGS.findIndex(b=>b.k===r.bg);if(i>=0)s.bi=i} // not the sea for someone who fears water
    return pace(r.segs,s);
  }catch(e){
    if(e.message==='driving'){openSheet('先安全到家','<p class="x-care">'+DRIVING+'</p><button class="cta" data-act="close-sheet">好</button>');throw e}
    if(e.message==='crisis'){careSheet();throw e}
    toast('脚本暂时写不出来，先用内置的一段：'+e.message.slice(0,50))}
  if((s.goals||[]).includes('睡个好觉')||s.where==='躺在床上')s.purpose='sleep';
  return pace(script(s).map(x=>({...x,t:x.t.replace(/^，|，(?=[。！？]|$)/g,'').replace(/，，/g,'，')})),s); // no hole where a name would be
};
Q.voice=async function(){
  await ready;const L=voicesOf(ENGINE),at=v=>VOICES.indexOf(v);
  await amoSay('想听谁的声音呢？点「试听 3 秒」可以先听听。');
  const [i]=await pick(L.map(v=>v.n),{reco:L.indexOf(chosen()),listen:true,onListen:j=>pvVoice(at(L[j])),free:true,escape:true});
  meSay(L[i].n);stopSpeech();S.A.vi=at(L[i]);stamp(S.A);
};

/* Finished audio stays in this browser (it is too big for localStorage), so a replay is instant and free. */
const mixDB=new Promise((res,rej)=>{try{const r=indexedDB.open('amo-audio',1);r.onupgradeneeded=()=>r.result.createObjectStore('mix');r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)}catch(e){rej(e)}});
mixDB.catch(()=>{});
const mixDo=(mode,fn)=>mixDB.then(db=>new Promise((res,rej)=>{const r=fn(db.transaction('mix',mode).objectStore('mix'));r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)}));
const mixPrune=keep=>mixDo('readonly',o=>o.getAllKeys()).then(ks=>ks.filter(k=>!keep.includes(k)).forEach(k=>mixDo('readwrite',o=>o.delete(k)))).catch(()=>{});
/* Voice and background become one track, so it also plays on with the screen locked and the
   background always stays about 17 dB below the voice (which the server levels to -21 dB). */
const BED_DB=-38;
function noiseLoop(ctx,type,sec){ // a loop without a click: its end is blended into its beginning
  const sr=ctx.sampleRate,n=Math.round(sec*sr),x=Math.round(sr*.5),raw=new Float32Array(n+x);let l=0;
  for(let i=0;i<n+x;i++){const w=Math.random()*2-1;if(type==='brown'){l=(l+.02*w)/1.02;raw[i]=l*3.4}else raw[i]=w}
  for(let i=0;i<x;i++){const a=i/x;raw[i]=raw[i]*Math.sqrt(a)+raw[n+i]*Math.sqrt(1-a)}
  const b=ctx.createBuffer(1,n,sr);b.copyToChannel(raw.subarray(0,n),0);return b;
}
async function bedSound(kind,sec){ // the design's sounds, rendered ahead and levelled
  if(kind==='none')return null;
  const sr=22050,len=Math.min(sec,kind==='piano'?64:48),off=new OfflineAudioContext(1,Math.ceil(len*sr),sr),out=off.createGain();out.connect(off.destination);
  const steady=(type,filter,freq,gain)=>{const s=off.createBufferSource(),f=off.createBiquadFilter(),g=off.createGain();s.buffer=noiseLoop(off,type,len);f.type=filter;f.frequency.value=freq;g.gain.value=gain;s.connect(f);f.connect(g);g.connect(out);s.start();return g};
  const tick=(t,freq,q,vol,dur)=>{const s=off.createBufferSource(),f=off.createBiquadFilter(),g=off.createGain();s.buffer=tick.b=tick.b||noiseLoop(off,'white',1);f.type='bandpass';f.frequency.value=freq;f.Q.value=q;
    g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(.0001,t+dur);s.connect(f);f.connect(g);g.connect(out);s.start(t,Math.random()*.5,dur+.05)};
  const tone=(t,freq,vol,dur)=>{const o=off.createOscillator(),g=off.createGain();o.type='sine';o.frequency.value=freq;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(vol,t+.05);g.gain.exponentialRampToValueAtTime(.0001,t+dur);o.connect(g);g.connect(out);o.start(t);o.stop(t+dur+.1)};
  const every=(a,b,fn)=>{for(let t=a;t<len-1;t+=a+Math.random()*(b-a))fn(t)};
  if(kind==='rain'){steady('white','highpass',900,.05);steady('white','lowpass',1400,.16);every(.25,.9,t=>tick(t,1400+Math.random()*2200,3,.05,.16))}
  else if(kind==='forest'){steady('brown','lowpass',420,.8);every(5,12,t=>{const f=1600+Math.random()*1200;tone(t,f,.012,.3);tone(t+.16,f*1.2,.009,.25)})}
  else if(kind==='sea'){const g=steady('brown','lowpass',620,1),n=Math.max(1,Math.round(len/11)),c=new Float32Array(400);for(let i=0;i<400;i++)c[i]=.62-.38*Math.cos(i/399*n*2*Math.PI);g.gain.setValueCurveAtTime(c,0,len)}
  else if(kind==='fire'){steady('brown','lowpass',340,.9);every(.3,1.4,t=>tick(t,900+Math.random()*1800,1.6,.1,.08))}
  else if(kind==='piano'){const C=[[130.8,196,261.6,329.6],[110,164.8,220,261.6],[87.3,130.8,220,261.6],[98,146.8,246.9,293.7]];for(let i=0,t=.2;t<len-7.5;t+=8,i++)C[i%4].forEach((f,j)=>tone(t+j*.5,f,.1/(1+j*.25),7-j*.5))}
  else steady('brown','lowpass',420,.8);
  const b=await off.startRendering(),d=b.getChannelData(0);let e=0;for(const v of d)e+=v*v;
  return {b,gain:10**(BED_DB/20)/Math.max(1e-5,Math.sqrt(e/d.length))};
}
startMix=function(v){
  if(!READY||v.mixUrl||v.mixP)return;delete v.mixErr;v.mixPct=0;
  v.mixP=(async()=>{try{
    const ctx=ac(),V=VOICES[v.s.vi],segs=v.segs,bufs=[];let i=0,n=0;
    const get=async x=>{for(let n=0;;n++)try{return await soundOf(ctx,readSeg(x,V,v.s))}catch(e){if(n>2)throw e;await sleep(1500*(n+1))}}; // one lost request must not cost the whole track
    const work=async()=>{while(i<segs.length){const k=i++;bufs[k]=await get(segs[k]);v.mixPct=Math.round(++n/segs.length*85)}};
    await Promise.all([work(),work(),work(),work()]);
    pace(segs,v.s,bufs.map(b=>b.duration));
    const marks=[];let t=LEAD;segs.forEach(x=>{marks.push(t);t+=x.p});
    const total=t,sr=22050,off=new OfflineAudioContext(1,Math.ceil(total*sr),sr),kind=BGS[v.s.bi].k,bed=await bedSound(kind,total);
    bufs.forEach((b,k)=>{const s=off.createBufferSource();s.buffer=b;s.connect(off.destination);s.start(marks[k])});
    if(bed){const s=off.createBufferSource(),g=off.createGain(),fade=Math.min(45,segs[segs.length-1].gap*.7);s.buffer=bed.b;s.loop=true;s.connect(g);g.connect(off.destination);
      g.gain.setValueAtTime(0,0);g.gain.linearRampToValueAtTime(bed.gain,LEAD+3);g.gain.setValueAtTime(bed.gain,Math.max(LEAD+3,total-fade));g.gain.linearRampToValueAtTime(0,total);s.start()}
    v.mixUrl=URL.createObjectURL(wavBlob(await off.startRendering()));v.marks=marks;v.mixBg=true;v.mixPct=100;
    try{const b=await(await fetch(v.mixUrl)).blob();v.aid=v.aid||Date.now()+'-'+Math.random().toString(36).slice(2,8);await mixDo('readwrite',o=>o.put(b,v.aid));save()}catch(e){delete v.aid}
  }catch(e){v.mixErr=1}finally{v.mixP=null}})();
};
async function loadMix(v){if(v.mixUrl||!v.aid||!v.marks)return;try{const b=await mixDo('readonly',o=>o.get(v.aid));if(b)v.mixUrl=URL.createObjectURL(b)}catch(e){}}

const LINE={id:0,src:null},RESUME={v:null,t:0};
/* Seconds into the track, whichever way it is playing; whatever stops the sound keeps the place */
const _sec=currentSec;currentSec=function(){return AU.audio===TRACK&&TRACK.currentTime?Math.round(TRACK.currentTime):_sec()+(PL.on&&PL.i?LEAD:0)};
const _stopAll=stopAll;stopAll=function(){
  if(S.playing&&PL.on&&PL.started&&S.TR&&PLAYED){const t=currentSec();if(t>1){RESUME.v=PLAYED;RESUME.t=t}}
  PL.on=false;_stopAll();if(AWAKE)stayAwake(false);
};
let PLAYED=null; // the version that is sounding
/* One <audio> element for finished tracks. Phones only let it start after a tap, so tapping "make it" or
   play readies it (readyAudio); the track may then begin by itself later, also with the screen locked. */
const TRACK=new Audio();TRACK.preload='auto';
const HUSH=URL.createObjectURL(wavBlob({getChannelData:()=>new Float32Array(2205),sampleRate:22050}));
let AWAKE=null;
function stayAwake(on){ // the screen may lock once the finished track plays, not before
  try{if(navigator.audioSession)navigator.audioSession.type=CALL?'play-and-record':'playback'}catch(e){}
  if(on&&!AWAKE&&navigator.wakeLock)navigator.wakeLock.request('screen').then(l=>{if(AWAKE===false){l.release();AWAKE=null}else AWAKE=l}).catch(()=>{AWAKE=null});
  else if(!on&&AWAKE){try{AWAKE.release()}catch(e){}AWAKE=null}
}
function readyAudio(){stayAwake(true);ac();if(!TRACK.src){TRACK.src=HUSH;TRACK.play().catch(()=>{})}}
playMix=function(v,from,soft){ // soft: take over from line-by-line playing without a hole in the background
  if(soft)LINE.id++;else stopAll();
  PLAYED=v;  const a=TRACK,id=++PL.id;AU.audio=a;a.volume=AU.vol;PL.on=PL.started=true;S.playing=true;
  a.onerror=()=>{if(id!==PL.id)return;v.mixUrl=null;AU.audio=null;playLines(v,from)};
  a.ontimeupdate=()=>{if(id!==PL.id||AU.audio!==a)return;
    const t=a.currentTime;let k=0;v.marks.forEach((m,i)=>{if(t>=m-.05)k=i});PL.i=k;
    const nl=$('#nowline'),x=v.segs[k].t;if(nl&&nl.textContent!==x&&t>=v.marks[0]-.05)nl.textContent=x;
    const b=$('#pbar');if(b)b.style.width=(t/(a.duration||1)*100)+'%';const pt=$('#ptime');if(pt)pt.textContent=fmt(t)+'　／　'+fmt(a.duration||0)};
  a.onended=()=>{if(id===PL.id)finishTrack()};
  a.onplaying=()=>{if(id===PL.id)stayAwake(false);if(soft&&AU.music){const m=AU.music,t=AU.ctx.currentTime;m.gain.cancelScheduledValues(t);m.gain.setTargetAtTime(0,t,.25);setTimeout(()=>{if(AU.music===m)stopBG()},1200)}soft=false};
  a.src=v.mixUrl;a.currentTime=from||0;
  a.play().catch(()=>{if(id!==PL.id||AU.audio!==a||!S.playing)return;if(soft){v.stay=true;AU.audio=null;playLines(v,from+LEAD);return}{S.playing=false;renderPlaying();toast('轻点播放键开始')}});renderPlaying();
  if('mediaSession' in navigator){navigator.mediaSession.metadata=new MediaMetadata({title:S.TR.title,artist:'Amo'});
    navigator.mediaSession.setActionHandler('pause',()=>{RESUME.t=a.currentTime;RESUME.v=v;stopAll()});navigator.mediaSession.setActionHandler('play',()=>playTrack(RESUME.v===v?RESUME.t:0))}
};
fadeStop=function(){ // the sleep timer: ten seconds to silence, whatever is playing
  const a=AU.audio,m=AU.music,t0=Date.now(),v0=a?a.volume:0;
  if(m)m.gain.setTargetAtTime(0,AU.ctx.currentTime,3);
  const iv=setInterval(()=>{const k=(Date.now()-t0)/1e4;if(a)a.volume=Math.max(0,v0*(1-k));if(k>=1){clearInterval(iv);if(S.playing)stopAll()}},100);
};

const _stopSpeech=stopSpeech;stopSpeech=function(){LINE.id++;if(LINE.src){try{LINE.src.stop()}catch(e){}LINE.src=null}_stopSpeech()};
async function bedLive(kind){ // the same background, playing now
  stopBG();const id=LINE.id,bed=await bedSound(kind,48),ctx=ac();if(!bed||id!==LINE.id)return;
  const s=ctx.createBufferSource(),g=AU.music=ctx.createGain();s.buffer=bed.b;s.loop=true;s.connect(g);g.connect(AU.master);
  g.gain.setValueAtTime(0,ctx.currentTime);g.gain.linearRampToValueAtTime(bed.gain,ctx.currentTime+5);s.start();AU.stoppers.push(s);
}
/* While the whole track is still being made, play it line by line as the lines arrive. */
async function playLines(v,from){
  stopAll();PLAYED=v;const id=LINE.id,ctx=ac(),V=VOICES[v.s.vi],N=v.segs.length;let i=0,t=0;
  from=Math.max(0,from-(from>LEAD?LEAD:0));while(i<N-1&&t+v.segs[i].p<=from+.6)t+=v.segs[i++].p;
  const total=v.segs.reduce((a,x)=>a+x.p,0);
  PL.id++;PL.on=PL.started=true;S.playing=true;await bedLive(BGS[v.s.bi].k);if(id!==LINE.id)return;renderPlaying();
  for(;i<N;i++){
    PL.i=i;const seg=v.segs[i];let sound=null;
    for(const x of v.segs.slice(i+1,i+4))readSeg(x,V,v.s).catch(()=>{});
    const nl=$('#nowline');if(nl&&!PL.said)nl.textContent='声音马上就来…';
    try{sound=await soundOf(ctx,readSeg(seg,V,v.s))}catch(e){}
    if(id!==LINE.id)return;
    PL.said=true;if(nl&&nl.isConnected)nl.textContent=seg.t;
    const bar=$('#pbar'),pt=$('#ptime');if(bar)bar.style.width=(t/total*100)+'%';if(pt)pt.textContent=fmt(t)+'　／　'+(v.s.fade?'渐弱入睡':v.s.len+' 分钟');
    AU.speaking=true;
    await new Promise(done=>{
      if(!sound){speakLocal(seg.t,{rate:.85,pitch:1,gender:'f'},done);return}
      const s=LINE.src=ctx.createBufferSource();s.buffer=sound;s.connect(AU.master);s.onended=done;s.start()});
    if(id!==LINE.id)return;
    AU.speaking=false;
    if(v.mixUrl&&!v.stay&&i<N-1){playMix(v,v.marks[i]+seg.d,true);return} // the finished track takes over in the quiet
    const quiet=seg.len&&sound?Math.max(.3,seg.len-sound.duration):seg.gap||2;
    if(i===N-1&&AU.music){const f=Math.min(45,quiet*.7),at=ctx.currentTime+quiet-f;AU.music.gain.setValueAtTime(AU.music.gain.value,at);AU.music.gain.linearRampToValueAtTime(0,at+f)}
    await sleep(quiet*1000);if(id!==LINE.id)return;t+=seg.p;
  }
  finishTrack();
}
playTrack=async function(from=0){
  const v=S.TR.ver[S.CV],turn=playTrack.n=(playTrack.n||0)+1;readyAudio();PL.said=false;await ready;await loadMix(v);
  if(S.TR.ver[S.CV]!==v||turn!==playTrack.n)return;RESUME.v=null;
  if(v.mixUrl)return playMix(v,from);
  startMix(v);return playLines(v,from);
};
previewPlay=async function(){ // the first three paragraphs
  if(S.playing){stopAll();return}
  stopAll();const v=S.TR.ver[S.CV],V=VOICES[v.s.vi],id=LINE.id,b=$('[data-act="preview-play"]'),ctx=ac();S.playing=true;if(b)b.innerHTML=ico('pause');
  toast('声音马上就来…');await bedLive(BGS[v.s.bi].k);
  for(const seg of v.segs.slice(0,3)){
    let sound=null;try{sound=await soundOf(ctx,readSeg(seg,V,v.s))}catch(e){}
    if(id!==LINE.id)return;
    await new Promise(done=>{if(!sound){speakLocal(seg.t,{rate:.85,pitch:1,gender:'f'},done);return}const s=LINE.src=ctx.createBufferSource();s.buffer=sound;s.connect(AU.master);s.onended=done;s.start()});
    if(id!==LINE.id)return;await sleep(1800);if(id!==LINE.id)return}
  stopAll();
};
const _renderPlaying=renderPlaying;renderPlaying=function(){_renderPlaying();const b=$('[data-act="preview-play"]');if(b&&!S.playing)b.innerHTML=ico('play')};
async function revoice(i){ // same words, another voice: the "next voice" step, aimed at the chosen one
  const s=S.TR.ver[S.CV].s,was=s.vi,n=VOICES.length;s.vi=(i-1+n)%n;const p=refine('voice');s.vi=was;await p;
}
const BUSY=new Set(); // tracks that are being rewritten
refine=async function(k,txt){
  const tr=S.TR,prev=tr.ver[S.CV],s=JSON.parse(JSON.stringify(prev.s));
  if(k==='len-'||k==='len+'){const i=LENS.indexOf(s.len),j=Math.max(0,Math.min(LENS.length-1,(i<0?2:i)+(k==='len+'?1:-1)));if(j===i){toast(k==='len+'?'已经是最长啦':'已经是最短啦');return}s.len=LENS[j];s.fade=false}
  if(k==='slow'){if(s.slow){toast('已经是最慢的速度啦');return}s.slow=true}
  if(k==='voice'){s.vi=(s.vi+1)%VOICES.length;stamp(s)}
  if(k==='bg')s.bi=(s.bi+1)%BGS.length;
  if(k==='comf'){s.comf=true;s.enc=false}if(k==='enc'){s.enc=true;s.comf=false}
  if(k==='add')s.why=txt;
  if(BUSY.has(tr)){toast('正在改，马上就好');return}
  stopAll();const only=k==='voice'||k==='bg';let segs;
  if(only)segs=pace(JSON.parse(JSON.stringify(prev.segs)),s);
  else{
    BUSY.add(tr);if(S.view==='player')rPlayer();
    try{segs=await scriptAI(s)}catch(e){return}finally{BUSY.delete(tr);if(S.TR===tr&&S.view==='player')rPlayer()}
  }
  const v={s,segs};tr.ver.push(v);if(tr.saved)save();startMix(v);
  if(S.TR===tr&&S.view==='player'){stopAll();S.CV=tr.ver.length-1;RESUME.v=null;rPlayer();toast('改好了，点一下播放');if(only)playTrack()}
  else toast('「'+tr.title+'」改好了');
};
genChainSheet=function(){
  const rows=[['脚本','所选引擎的大模型','依你的回答和今晚的聊天，写出一句一句的引导语'],['方法','研究笔记','按你现在的状态，从整理好的研究资料里选一种合适的做法'],['避开','规则过滤','去掉医疗承诺和空话；遇到危机信号，先给出求助方式'],
    ['人声','所选的声音','一小段一小段地合成，放慢、放轻、音量一致'],['混音','你的浏览器','按每句话的内容留出长短不同的安静，合成一条音频'],['背景声','你的浏览器','实时合成，在人声下面轻轻播放'],['保存','这台设备','音频只存在这个浏览器里']];
  openSheet('这一段是怎么做出来的','<div class="chain">'+rows.map((r,i)=>'<div class="chain-row"><span class="chain-no">'+(i+1)+'</span><span class="chain-b"><b>'+r[0]+'　·　'+r[1]+'</b><span class="t-meta">'+r[2]+'</span></span></div>').join('')+'</div>');
};

/* ================= diary ================= */
$('#main').insertAdjacentHTML('beforeend','<section class="view" id="v-diary"></section>');TABBED.add('diary');
async function rDiary(){
  $('#v-diary').innerHTML='<div class="scroll tight"><div class="row" style="gap:8px">'+ico('back','s22')+'<button class="link" style="width:auto;text-align:left" data-act="me">我的</button></div>'+
    '<h1 class="t-title">睡前日记</h1><p class="t-meta" style="margin:0">Amo把你睡前说的话，整理成一篇只给你看的日记。</p>'+
    '<button class="cta" data-act="diary-write" style="flex:none">写下昨晚</button><div class="col" id="diarylist" style="gap:14px"></div><div style="height:76px;flex:none"></div></div>';
  let L=[];try{L=await(await fetch('/api/diaries')).json()}catch(e){toast('日记暂时打不开')}
  const box=$('#diarylist');if(!box)return;
  const list=(t,a)=>a&&a.length?'<span class="t-label">'+t+'</span><ul>'+a.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'';
  box.innerHTML=L.length?L.map(d=>{const e=d.entry,m=+e.mood_score||0,p=d.night.split('-');
    return '<article class="card diary-card"><span class="t-meta">'+(+p[1])+' 月 '+(+p[2])+' 日　夜</span><h2>'+esc(e.title||'日记')+'</h2>'+
      '<span class="diary-mood">'+[1,2,3,4,5].map(i=>'<i class="'+(i<=m?'f':'')+'"></i>').join('')+'<span class="t-meta">'+esc(e.mood||'')+'</span></span>'+
      '<p>'+esc(e.summary||'')+'</p>'+list('小确幸',e.highlights)+list('心事',e.worries)+(e.gentle_note?'<div class="softbox"><span class="t-meta">'+esc(e.gentle_note)+'</span></div>':'')+'</article>'}).join('')
    :'<span class="t-meta t-center">还没有日记。睡前和Amo说几句，明早再来看看。</span>';
}
VIEW_RENDER.diary=rDiary;
async function writeDiary(b){
  if(b.disabled)return;b.disabled=true;b.textContent='Amo正在写…';
  try{await api('diary',{engine:ENGINE});toast('写好了');if(S.view==='diary')rDiary()}
  catch(e){toast(/no conversation/.test(e.message)?'昨晚还没有聊天记录，先和Amo说几句吧':'没写成，再试一次：'+e.message.slice(0,60))}
  if(b.isConnected){b.disabled=false;b.textContent='写下昨晚'}
}

/* ================= home, profile, navigation ================= */
const _home=rHome;rHome=function(){
  _home();const top=$('#v-home .t-title').parentElement;top.classList.add('home-top');
  top.innerHTML='<div class="col" style="gap:4px">'+top.innerHTML+'</div>'+voicePill();
  $('#v-home [data-act="start"]').insertAdjacentHTML('beforebegin','<button class="gen-cta talk" data-act="call"><span class="gen-ic">'+ico('phone','s22')+'</span><span class="gen-tx"><b>和Amo通话</b><span class="gen-desc">直接说话就好，中文 English 都可以</span></span><span class="gen-ar">'+ico('right','s18')+'</span></button>');
};
const _me=rMe;rMe=function(){
  _me();const db=$('#v-me [data-act="db-open"]');
  if(db)db.closest('.setrow').innerHTML='<span>声音与引擎</span><button class="link" style="width:auto" data-act="voices"><span class="voice-now">'+esc(voiceLabel())+'</span></button>';
  $('#v-me [data-act="notes"]').insertAdjacentHTML('afterend','<button class="setrow" data-act="diary" style="width:100%;text-align:left"><span>睡前日记</span><span class="row" style="gap:6px"><span class="t-meta">由睡前的聊天写成</span>'+ico('right','s18')+'</span></button>');
};
Object.assign(VIEW_RENDER,{home:rHome,me:rMe,heal:rHeal,call:rCall});
const _show=show;show=function(v,tab){
  if(v!=='call'&&CALL)endCall(true);
  if(v==='preview'&&S.view!=='generating'){toast('你的引导语做好了，在主页可以找到');if(S.view==='home')rHome();return} // left while it was being written
  _show(v,tab);
};

/* Buttons whose meaning changed; runs before the design's own click handler */
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-act]');if(!t)return;
  const mine={
    voices:()=>voiceSheet(),
    call:startCall,
    'call-end':()=>CALL?endCall():show('heal'),
    'call-mute':()=>{if(!CALL)return;CALL.muted=!CALL.muted;t.classList.toggle('off',CALL.muted);t.setAttribute('aria-pressed',CALL.muted)},
    'heal-voice':()=>listenTo($('#healinput')),
    full:()=>{stopAll();show('player')},
    diary:()=>show('diary','me'),
    'diary-write':()=>writeDiary(t),
    toggle:()=>{const v=S.TR.ver[S.CV];
      if(S.playing){maybeNote('early');stopAll();const n=$('#nowline');if(n)n.textContent='先停一下'}
      else playTrack(RESUME.v===v?RESUME.t:0)},
    fb:t.dataset.v==='voice'?()=>voiceSheet(S.TR.ver[S.CV]):null,
    privacy:()=>openSheet('隐私与数据','<span class="t-meta">通话文字和日记保存在'+(ONLINE?'运行 Amo 的服务器上，其他使用者也能看到':'运行 Amo 的这台电脑上')+'，音频和笔记保存在这个浏览器里。使用豆包或阿里云时，你的声音和文字会发送给它们处理'+(ONLINE?'':'；选「本地」则不会离开这台电脑')+'。</span>'+
      '<button class="cta ghost" data-act="export">导出我的数据</button><button class="cta white" data-act="clear-ask">清除全部数据</button>'),
    'clear-ask':()=>openSheet('清除全部数据？','<span class="t-meta">音频库、笔记、聊天记录和日记都会删除，不能恢复。</span><button class="cta white" data-act="clear-data">全部清除</button><button class="link mute" data-act="close-sheet">再想想</button>'),
  }[t.dataset.act];
  if(mine){e.stopImmediatePropagation();mine()}
  else if(t.dataset.act==='clear-data'){SID='';mixPrune([]);S.recent=null;S.TR=null;api('data',null,{method:'DELETE',body:undefined}).catch(()=>toast((ONLINE?'服务器':'电脑')+'上的聊天记录没有删掉，请再试一次'))}
},true);
addEventListener('pagehide',()=>endCall(true));

const clock=()=>{const e=$('.status .time'),d=new Date();if(e)e.textContent=d.getHours()+':'+String(d.getMinutes()).padStart(2,'0')};
clock();setInterval(clock,10000);
rHome();
