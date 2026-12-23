'use strict';
(() => {
const $=id=>document.getElementById(id), data=window.TOUCH_DATA, player=$('music'),example=$('example'),canvas=$('roll'),ctx=canvas.getContext('2d'),stage=$('stage');
const choices=Array.from(document.querySelectorAll('[data-piece]')),reduced=window.matchMedia('(prefers-reduced-motion:reduce)').matches;
const copy=['移动键铺出低音，动作键接上旋律。','走位、闪避和停顿，组成一段小调。','从左手引子开始，七下 J 接住开头的主题。'];
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)), clock=t=>Math.floor(Math.max(0,t)/60)+':'+String(Math.floor(Math.max(0,t))%60).padStart(2,'0');
let current=0,tune,ev,position=0,index=-1,game=false,ended=false,preparing=false,paused=true,token=0,allowTap=false,countFrom=0,initialSeek=0;
let hits,streak=0,best=0,correct=0,extra=0,precise=0,frame=0,mid=0,flashAt=-1,flashOK=true,light='#ffeecc',accent='#ffc070',lastPaint=0,staticAt=0,W=0,H=0;
const piece=idx=>data.tracks[idx];
function sizeCanvas(){
 const rr=canvas.getBoundingClientRect();let k=Math.min(window.devicePixelRatio||1,2);
 W=Math.max(2,rr.width);H=Math.max(2,rr.height);canvas.width=Math.round(W*k);canvas.height=Math.round(H*k);
 ctx.setTransform(k,0,0,k,0,0);paint();schedule()
}
function resized(){if(tune)sizeCanvas()}
function stopExample(){example.pause();document.querySelectorAll('.sample').forEach(b=>b.classList.remove('on'))}
function styleProgress(field,p){field.style.setProperty('--pos',clamp(p)*100+'%')}
function msg(t){$('help').textContent=t}
function text(id,t){const p=$(id);if(String(t)!==p.textContent)p.textContent=t}
function select(i){
 if(!Number.isInteger(i)||i<0||i>2)return;
 token++;player.pause();stopExample();tune=piece(i);current=i;ev=tune.events;
 choices.forEach((b,n)=>b.setAttribute('aria-pressed',String(i===n)));
 stage.dataset.song=tune.id;const colors=getComputedStyle(stage);light=colors.getPropertyValue('--light').trim();accent=colors.getPropertyValue('--v').trim();
 text('source',tune.game+'　/　'+tune.mode);text('song',tune.title);text('context',copy[i]);
 text('fact',ev.length+' 次按键，'+tune.known+' 次可估计速度'+(ev.length===tune.known?'。':'，其余保留节奏、强弱用均值。'));
 $('seek').max=tune.length;text('length',clock(Math.round(tune.length)));
 player.src=tune.audio;player.load();reset();sizeCanvas()
}
function reset(){
 ++token;player.pause();if(player.readyState)player.currentTime=0;
 game=false;ended=false;preparing=false;paused=true;allowTap=false;position=0;hits=new Int8Array(ev.length);streak=best=correct=extra=precise=0;flashAt=-1;
 stage.classList.remove('active');$('seek').disabled=false;
 $('readout').classList.remove('hidden');$('result').classList.add('hidden');
 text('playlabel','听一遍');text('challenge','跟弹挑战');text('tapHint','亮点经过竖线时按空格或点这里');
 msg('听一遍，再跟着光点敲节奏。');refresh(true);paint()
}
function schedule(){if(!frame)frame=requestAnimationFrame(tick)}
function usePlayer(){
 let id=++token;paused=false;
 player.play().then(()=>{if(id===token){text('playlabel','暂停');schedule()}}).catch(()=>{
  if(token!==id)return;
  paused=true;preparing=false;allowTap=false;msg('未能播放，请重新点击播放或用 Chrome、Edge 打开解压后的页面。');text('playlabel','播放')
 });
}
function setPause(){
 token++;paused=true;player.pause();allowTap=false;preparing=false;text('playlabel','继续');msg(game?'暂停中。点继续，接着跟弹。':'已暂停，可以拖动进度条。');paint()
}
function listen(){
 if(!paused){setPause();return}
 if(ended)reset();
 stopExample();
 if(game){allowTap=true;text('tapHint','光点到线就敲');msg('空格或点光点区域，音符跟随原局。')}
 else {msg('横向位置是按下时刻，条长表示按住多久。');text('mode','按键回放')}
 usePlayer()
}
function startChallenge(){
 reset();stopExample();
 game=true;ended=false;paused=false;preparing=true;allowTap=false;countFrom=performance.now();position=-1.7;
 $('seek').disabled=true;stage.classList.add('active');$('readout').classList.add('hidden');$('result').classList.remove('hidden');
 text('playlabel','暂停');text('challenge','重新挑战');text('judgement','准备');text('tally','0 / '+ev.length);
 text('stats','每次按下对应一个光点');msg('按空格或点演奏区。和弦同时响，敲一下就算。');
 // Start from the direct user gesture to unlock local playback on touch devices.
 const id=++token;player.muted=true;const job=player.play();
 job.then(()=>{if(id!==token){player.muted=false;return}
    player.pause();player.currentTime=0;player.muted=false;countFrom=performance.now();schedule()
 }).catch(()=>{if(id!==token)return;player.muted=false;preparing=false;allowTap=true;usePlayer()});
}
function advance(u){
 if(!game||preparing||ended)return;
 for(let i=0;i<ev.length;i++){
   let q=ev[i];
   if(hits[i]===0&&u-q.t>.185){hits[i]=-1;streak=0;text('judgement','再跟上');text('stats','连中 '+streak+'　/　最好 '+best)}
 }
}
function tap(){
 if(!game||ended){if(!game)listen();return}
 if(paused){listen();return}
 if(!allowTap||preparing)return;
 const now=player.currentTime;advance(now);
 let m=.185,k=-1;
 for(let i=0;i<ev.length;i++){
  let offset=Math.abs(ev[i].t-now);if(!hits[i]&&offset<=m){m=offset;k=i}
 }
 flashAt=performance.now();flashOK=k>=0;
 if(k>=0){
  hits[k]=1;correct++;streak++;best=Math.max(best,streak);if(m<.074)precise++;
  text('judgement',m<.074?'正好':ev[k].t>now?'稍早':'稍晚');text('tally',correct+' / '+ev.length)
 }else{extra++;streak=0;text('judgement','没对上')}
 text('stats','连中 '+streak+'　/　最好 '+best+'　/　正好 '+precise);schedule()
}
function finish(){
 token++;preparing=false;paused=true;ended=true;allowTap=false;position=tune.length;
 if(game){
  advance(position);
  const score=Math.max(0,Math.round(100*(correct-.4*extra)/ev.length));
  text('judgement',score===100?'全中':'这局得分');text('tally',score+' 分');
  text('stats','命中 '+correct+' / '+ev.length+'　最长连中 '+best);text('challenge','再来一局');
  text('tapHint','正好 '+precise+' 次，多敲 '+extra+' 次');msg('每次多敲扣 0.4 个命中，满分 100。')
 }else{msg('听完了。换首曲子，或用空格试一局。');text('mode','回放结束')}
 text('playlabel','重新听');$('seek').disabled=false;refresh(true);paint()
}
function refresh(force=false){
 let u=Math.max(0,position),j=-1;
 for(let i=0;i<ev.length&&ev[i].t<=u+.0005;i++)j=i;
 let a=ev[Math.max(j,0)];
 if(index!==j||force){
   index=j;text('key',a.key==='LShift'?'Shift':a.key);text('note',a.note.split('·').join(' · '));
   text('metric',j<0?'下一次按键':a.v===null?'速度未测出，强弱用均值':a.v.toFixed(3)+' m/s　→　'+a.level.toFixed(1)+' dBFS');
   text('numbers',String(j+1).padStart(2,'0')+' / '+ev.length);
   if(!reduced&&!game&&j>=0)$('key').animate([{transform:'scale(1.15)',color:light},{transform:'scale(1)',color:accent}],{duration:190})
 }
 text('elapsed',clock(ended?Math.round(tune.length):u));$('seek').value=u;styleProgress($('seek'),u/tune.length);
}
function point(x,y,r,color){
 if(r<=0)return;ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill()
}
function ray(x,y,x1,y1,c,w=1){ctx.lineWidth=w;ctx.strokeStyle=c;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x1,y1);ctx.stroke()}
function shine(x,y,r,col){
 if(r<1)return;
 const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,col+'6f');g.addColorStop(1,col+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,2*r+1,2*r+1)
}
function paint(){
 if(!W||!H||!ev)return;
 const u=position,now=performance.now()/1000,dx=W<680?Math.max(134,W*.254):W*.208,cursor=W*(W<640?.28:.37);
 ctx.clearRect(0,0,W,H);
 const lead=reduced?0:u+1.4,c=accent,center=H*.466;
 const intensity=tune.shape[Math.floor(clamp(u/tune.length)*511)]||0;
 ctx.save();ctx.lineJoin='round';ctx.lineCap='round';
 for(let i=0;i<28;i++){
  const f=i/27;
  ctx.beginPath();ctx.lineWidth=i%7===0?1.3:.85;ctx.strokeStyle=i%6===0?light:c;
  ctx.globalAlpha=(.055+.16*Math.sin(f*Math.PI))*(game?.65:.92);
  for(let j=0;j<=113;j++){
   const a=j/113,b=Math.sin(a*Math.PI)**.64,ph=f*4.1+lead*1.54;
   const y=center+b*H*(.21+.065*intensity)*(Math.sin(a*7.5+ph)*.87+.55*Math.cos(a*11+1.11*lead-f*3.5));
   if(!j)ctx.moveTo(a*W,y);else ctx.lineTo(a*W,y)
  }
  ctx.stroke()
 }
 ctx.globalAlpha=1;
 for(let j=-2;j<=2;j++)ray(0,center+j*.112*H,W,center+j*.112*H,'#fff2d52b',1);
 const focus=Math.exp(-Math.max(0,now-flashAt/1000)*6.4);
 shine(cursor,center,Math.min(H*.72,136)*(1+focus),flashOK?light:'#fd5343');
 let last=-500;
 for(let i=0;i<ev.length;i++){
  const q=ev[i],dt=u-q.t,x=cursor-dt*dx,end=x+dx*q.h;
  if(end<-32||x>W+60)continue;
  const arrived=dt>=0,down=arrived&&dt<=q.h,hit=hits[i],alpha=clamp((W+13-x)/(.14*W))*clamp((x+Math.max(30,dx*q.h))/(.13*W));
  let color=game&&hit===-1?'#968886':game&&hit===1?'#baffdf':arrived?c:light;
  const y=game?center:center+(58-q.p[0])*H*.012;
  ctx.globalAlpha=alpha;
  if(game){
    const b=clamp(1-Math.abs(x-cursor)/52);
    ray(x,center-7,x,center+7,color,3.4);
    point(x,center,hit===1?6:8+b*4,color);
    if(b>.05)shine(x,center,23+b*28,color);
    if(hit===1)point(x,center,3,'#174439')
  }else{
    for(let p of q.p){
      const y1=center+(58-p)*H*.012,h=2.9+(q.level+23.4)*.34,glow=arrived?Math.exp(-dt*6):0;
      ray(x,y1,Math.max(x+5,end),y1,color+(down?'df':arrived?'89':'91'),h);
      point(x,y1,4.25+glow*4,color);if(glow>.08)shine(x,y1,glow*50,color)
    }
  }
  if(x-last>(W<670?22:30)&&x>12){
   ctx.fillStyle=color;ctx.font='600 '+(W<700?12:16)+'px Consolas,monospace';ctx.textAlign='center';ctx.fillText(q.key==='LShift'?'⇧':q.key,x,game?H*.744:H*.892);last=x
  }
 }
 ctx.globalAlpha=1;
 const cc=focus>.32?flashOK?'#beffdf':'#ff9982':light;ray(cursor,.105*H,cursor,.808*H,cc,2.3+focus*3);
 ctx.fillStyle=cc;ctx.beginPath();ctx.moveTo(cursor-7,H*.1);ctx.lineTo(cursor,H*.1+9);ctx.lineTo(cursor+7,H*.1);ctx.fill();
 if(game&&focus>.1&&!reduced){ctx.globalAlpha=focus;ctx.lineWidth=2;ctx.strokeStyle=cc;ctx.beginPath();ctx.arc(cursor,center,52*(1-focus)+10,0,Math.PI*2);ctx.stroke()}
 ctx.restore()
}
function tick(ms){
 frame=0;
 if(preparing&&!paused){
    const delta=ms-countFrom;position=Math.min(0,(delta-1750)/1000);text('judgement',delta<720?'准备':delta<1200?'跟上':'开始');
    if(delta>=1750){preparing=false;allowTap=true;player.currentTime=0;usePlayer()}
 }else if(!paused&&!ended)position=player.currentTime;
 advance(position);refresh();
 if(ms-lastPaint>(reduced?26:9)||paused){paint();lastPaint=ms}
 if(!paused&&!ended&&!document.hidden)schedule()
}
$('start').onclick=listen;$('challenge').onclick=startChallenge;$('reset').onclick=()=>{reset();stopExample()};
$('seek').addEventListener('input',()=>{
 const x=clamp(Number($('seek').value),0,tune.length);
 if(ended||game)reset();
 position=x;player.currentTime=position;refresh(true);paint()
});
$('pad').addEventListener('pointerdown',e=>{if(e.button!==0)return;if(e.pointerType==='touch')e.preventDefault();tap()});
$('pad').addEventListener('click',e=>{if(e.detail===0)tap()});
for(let b of choices)b.onclick=()=>select(Number(b.dataset.piece));
player.addEventListener('ended',finish);
player.addEventListener('error',()=>msg('音轨无法加载。请解压全部文件，再打开页面。'));
document.addEventListener('keydown',e=>{
 if(e.repeat||e.isComposing||e.ctrlKey||e.metaKey||e.altKey||document.hidden)return;
 if(e.code==='Escape'&&!paused){setPause();return}
 if(e.code!=='Space'||!game||ended)return;
 e.preventDefault();tap()
});
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(!paused)setPause();stopExample()}else{refresh(true);paint()}});
function changeSpeed(){
 const v=Number($('speed').value),ref=data.vel,m=data.model;
 const lower=ref.filter(a=>a<v).length,upper=ref.filter(a=>a<=v).length;
 const p=(lower+upper)/(2*ref.length),t=70-48*p,d=clamp(m.slope*Math.log10(1000/t)+m.intercept,m.minimum,m.maximum);
 text('speedLabel',v.toFixed(4));text('rank',(p*100).toFixed(1)+'%');text('duration',t.toFixed(1)+' ms');text('level',d.toFixed(2).replace('-','−')+' dBFS');
 styleProgress($('speed'),(v-.03)/.52)
}
$('speed').oninput=changeSpeed;
$('how').onclick=()=>{if(!paused)setPause();$('mapping').scrollIntoView({behavior:reduced?'instant':'smooth'})};
$('back').onclick=()=>{stopExample();window.scrollTo({top:0,behavior:reduced?'instant':'smooth'})};
for(let b of document.querySelectorAll('.sample'))b.onclick=()=>{
 if(!paused)setPause();stopExample();const i=Number(b.dataset.tap);$('speed').value=i?.3482:.1684;changeSpeed();
 example.src=data.sample[i];b.classList.add('on');
 example.play().then(()=>text('sampleStatus','刚才播放的是同一台琴的 A4，采用第 '+(i+1)+' 次按键的强弱。')).catch(()=>text('sampleStatus','本机没有打开试听音轨。请重新解压文件。'))
};
example.onended=stopExample;
window.addEventListener('resize',resized);select(0);changeSpeed();
})();
