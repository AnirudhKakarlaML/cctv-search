'use strict'
const $ = s => document.querySelector(s), all = s => [...document.querySelectorAll(s)]
const by = id => document.getElementById(id)
function node(tag, parent, text='', cls=''){
  const el=document.createElement(tag)
  el.textContent=text
  el.className=cls
  parent.append(el)
  return el
}
const grid=by('grid'), msg=by('message'), query=by('query'), more=by('more')
let videos=[], page=0, generation=0, boxes=true, historyList=[], clips=0
const root=document.documentElement
const motion={get matches(){return root.dataset.motion==='off'}}
const themeButton=by('theme'), motionButton=by('motion')
function save(key,value){
  try{localStorage.setItem('jarvis-'+key,value)}catch{}
}
function syncControls(){
  const dark=root.dataset.theme==='dark'
  themeButton.title=dark?'Switch to light mode':'Switch to dark mode'
  themeButton.setAttribute('aria-label',themeButton.title)
  motionButton.title=motion.matches?'Play motion':'Pause motion'
  motionButton.setAttribute('aria-label',motionButton.title)
}
syncControls()
themeButton.onclick=()=>{
  const rect=themeButton.getBoundingClientRect()
  root.style.setProperty('--cx',rect.left+rect.width/2+'px')
  root.style.setProperty('--cy',rect.top+rect.height/2+'px')
  function swap(){
    root.dataset.theme=root.dataset.theme==='light'?'dark':'light'
    save('theme',root.dataset.theme)
    syncControls()
    window.dispatchEvent(new Event('jarvis-theme'))
  }
  if(!motion.matches){
    const wave=document.createElement('div')
    wave.className='themeWave'
    wave.style.backgroundColor=getComputedStyle(document.body).backgroundColor
    document.body.append(wave)
    wave.animate([{clipPath:'circle(150vmax at var(--cx) var(--cy))',opacity:.58},{clipPath:'circle(0px at var(--cx) var(--cy))',opacity:0}],{duration:580,easing:'ease-out'}).finished.finally(()=>wave.remove())
    themeButton.querySelector('svg').animate([{rotate:'-150deg',scale:.45},{rotate:'0deg',scale:1}],{duration:480})
  }
  swap()
}
function setMotion(off){
  root.dataset.motion=off?'off':'on'
  syncControls()
  window.dispatchEvent(new Event('jarvis-motion'))
  if(off){
    document.getAnimations().forEach(a=>{if(a.id==='jarvis')a.cancel()})
    by('go').style.transform=''
  }
}
motionButton.onclick=()=>{setMotion(!motion.matches);save('motion',root.dataset.motion)}
matchMedia('(prefers-reduced-motion: reduce)').onchange=e=>setMotion(e.matches)
function animateUI(el,keyframes,duration,delay=0){
  if(!motion.matches) el.animate(keyframes,{id:'jarvis',duration,delay,easing:'cubic-bezier(.18,.8,.22,1)',fill:'backwards'})
}
const nav=$('nav')
function positionNav(){
  const active=nav.querySelector('.active')
  nav.style.setProperty('--start',active.offsetLeft+'px')
  nav.style.setProperty('--width',active.offsetWidth+'px')
}
new ResizeObserver(positionNav).observe(nav)
function sectionMotion(){
  positionNav()
  animateUI(by('content'),[{opacity:.2,translate:'0 16px'},{opacity:1,translate:'0 0'}],420)
}
document.addEventListener('pointerdown',event=>{
  const b=event.target.closest('button:not(:disabled),a.accent')
  if(b)animateUI(b,[{scale:1},{scale:.94,offset:.23},{scale:1}],270)
})
by('hero').addEventListener('pointermove',e=>{
  if(motion.matches||e.pointerType!=='mouse')return
  const art=$('.art'),rect=art.getBoundingClientRect()
  art.style.setProperty('--x',Math.min(85,Math.max(15,(e.clientX-rect.left)/rect.width*100))+'%')
  art.style.setProperty('--y',Math.min(80,Math.max(20,(e.clientY-rect.top)/rect.height*100))+'%')
})
new MutationObserver(records=>{
  for(const record of records)for(const item of record.addedNodes){
    if(item.nodeType!==1)continue
    const delay=Math.min(8,Array.prototype.indexOf.call(grid.children,item))*48
    animateUI(item,[{opacity:0,translate:'0 22px',rotate:'x -10deg'},{opacity:1,translate:'0 0',rotate:'x 0deg'}],500,delay)
    item.querySelectorAll('.cells button').forEach((b,i)=>animateUI(b,[{clipPath:'inset(100% 0 0 0)'},{clipPath:'inset(0 0 0 0)'}],510,delay+i*48))
  }
}).observe(grid,{childList:true})

for(let i=0;i<8;i++) by('iris').innerHTML+='<use href="#blade" transform="rotate('+i*45+' 20 20)"/>'
async function request(url,body){
  const r=await fetch(url,body?{method:'POST',body:body instanceof FormData?body:JSON.stringify(body)}:{})
  if(!r.ok) throw Error((await r.text()).slice(0,400))
  return r.json()
}
function time(t){
  return [Math.floor(t/3600),Math.floor(t/60)%60,Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
}
function checked(id){return all('#'+id+' :checked').map(input=>input.value)}
function options(id,values){
  const old=checked(id), target=by(id)
  target.replaceChildren()
  for(const [value,name] of values){
    const label=node('label',target)
    Object.assign(node('input',label),{type:'checkbox',value,checked:old.includes(value)})
    label.append(name)
  }
  if(!values.length) target.textContent='None available'
}
async function refresh(){
  const data=await request('/library')
  videos=data.videos
  options('sources',videos.map(v=>[v.id,v.name]))
  options('classes',data.classes.map(x=>[x,x]))
  show(page)
}
function show(p){
  by('content').classList.toggle('sheets',p===0&&videos.length>0)
  generation++
  by('content').classList.remove('pending')
  page=p
  all('nav button').forEach((b,i)=>b.classList.toggle('active',i===p))
  by('hero').hidden=p!==0
  sectionMotion()
  grid.replaceChildren()
  msg.textContent=''
  by('heading').textContent=['Recent footage','Library','Search history'][p]
  more.hidden=p===1
  more.textContent=p===0?'View all ↗':'Clear history'
  more.onclick=()=>{if(p===0)show(1);else{historyList=[];show(2)}}
  if(p===2){
    msg.textContent=historyList.length?'This session only. Select a query to search again.':'No searches in this session.'
    for(const q of historyList) node('button',grid,q+'  ↗','entry').onclick=()=>{show(0);run(q)}
    return
  }
  if(!videos.length) node('button',grid,'＋ Add your first recording','entry').onclick=()=>by('add').click()
  if(p===0){
    if(videos.length===1 && videos[0].count>=18){
      for(let i=0;i<3;i++) sheet(videos[0],i,3)
    }else videos.slice(0,3).forEach((v,i)=>sheet(v,i,1))
  }else videos.forEach(v=>card(v))
}
all('nav button').forEach((btn,i)=>btn.onclick=()=>show(i))
function card(v,result){
  const a=node('article',grid), b=node('button',a,'','card')
  const src=i=>'/frame/'+v.id+'/'+i
  const index=result?.index??Math.floor(v.count*.25)
  const img=node('img',b)
  img.alt='Open '+v.name
  img.loading='lazy'
  img.src=src(index)
  if(result){img.style.objectFit="contain"}
  if(result && boxes){
    const paint=()=>{
      const c=node('canvas',b),ctx=c.getContext('2d')
      c.width=img.naturalWidth;c.height=img.naturalHeight
      img.hidden=true
      ctx.drawImage(img,0,0)
      ctx.strokeStyle='#9effec';ctx.lineWidth=Math.max(2,c.width/320)
      for(const d of result.objects){
        const [x,y,r,s]=d.box
        ctx.strokeRect(x,y,r-x,s-y)
      }
    }
    if(img.complete&&img.naturalWidth)paint()
    else img.onload=paint
  }
  node('b',b,v.name)
  node('time',b,time(result?.time??v.duration))
  b.onclick=()=>watch(v,result)
  if(result){
    node('small',a,'Similarity '+result.score.toFixed(3)+' · '+([...new Set(result.objects.map(d=>d.name))].join(', ')||'No detected objects'))
  }else{
    let timer
    b.onmouseenter=()=>{
      if(motion.matches||v.count<2)return
      let i=index
      timer=setInterval(()=>{
        if(motion.matches||!b.isConnected)return clearInterval(timer)
        if(img.complete) img.src=src(i=(i+1)%v.count)
      },340)
    }
    b.onmouseleave=()=>{clearInterval(timer);img.src=src(index)}
    if(page===1){
      const row=node('div',a,'','row')
      node('small',row,v.size+' · '+v.count+' frames')
      node('button',row,'Remove').onclick=async()=>{
        if(confirm('Remove '+v.name+' and its index? Your original file stays untouched.')){
          try{await request('/api/remove',{id:v.id});await refresh()}catch(e){msg.textContent=e.message}
        }
      }
    }
  }
  temporalPanel(a,v)
}

async function temporalPanel(parent,video){
  const details=node('details',parent,'','temporal-panel')
  const summary=node('summary',details,'Temporal analysis')
  let loaded=false
  details.addEventListener('toggle',async()=>{
    if(!details.open||loaded)return
    loaded=true
    const body=node('div',details,'','temporal-body')
    body.textContent='Loading tracks and events…'
    try{
      const data=await request('/temporal/'+encodeURIComponent(video.id))
      body.replaceChildren()
      node('p',body,data.track_observation_count+' tracked observations · '+data.trajectories.length+' tracks · '+data.window_count+' time windows','temporal-counts')
      if(data.trajectories.length){
        const tracks=node('div',body,'','temporal-tracks')
        for(const track of data.trajectories.slice(0,8)){
          const line=node('p',tracks)
          line.textContent='#'+track.track_id+' · '+track.class_name+' · '+track.motion.direction+' · '+track.motion.average_speed_pixels_per_second.toFixed(1)+' px/s · '+time(track.start_seconds)+'–'+time(track.end_seconds)
        }
        if(data.trajectories.length>8)node('small',body,'Showing 8 of '+data.trajectories.length+' tracks.')
      }else node('p',body,'No tracked objects were found. Try processing this recording with a shorter sampling interval.')
      if(data.events.length){
        node('strong',body,'Region events')
        for(const event of data.events){
          const line=node('p',body)
          line.textContent=event.class_name+' #'+event.track_id+' '+event.event_type+' '+event.region_name+' at '+time(event.timestamp_seconds)
        }
      }else node('small',body,'No region events recorded. Region polygons must be configured during ingestion to detect entries, exits and approaches.')
      summary.textContent='Temporal analysis · '+data.trajectories.length+' tracks'
    }catch(error){body.textContent=error.message;loaded=false}
  })
}

function run(text){query.value=text;by('search').requestSubmit()}
all('#suggest button').forEach(btn=>btn.onclick=()=>run(btn.textContent))
by('filter').onclick=()=>by('filters').showModal()
by('reset').onclick=()=>{
  all('#filters input[type=checkbox]').forEach(i=>i.checked=false)
  by('limit').value=9;by('gap').value=3
}
by('apply').onclick=()=>by('filters').close()
by('filters').onclose=()=>by('filter').classList.toggle('enabled',!!$('#filters :checked')||by('limit').value!=9||by('gap').value!=3)
by('search').onsubmit=async e=>{
  e.preventDefault()
  const q=query.value.trim()
  if(!q)return
  if(!videos.length)return by('add').click()
  by('content').classList.remove('sheets')
  const token=++generation
  grid.replaceChildren()
  by('heading').textContent='Searching footage…'
  by('content').classList.add('pending')
  more.hidden=true
  msg.textContent='The first search may take a moment while the model loads.'
  try{
    const hits=await request('/api/search',{query:q,limit:by('limit').value||9,gap:by('gap').value||0,videos:checked('sources'),objects:checked('classes')})
    if(token!==generation)return
    historyList=[q,...historyList.filter(x=>x!==q)].slice(0,30)
    by('heading').textContent='Closest matches for “'+q+'”'
    msg.textContent=hits.length?'Similarity ranks frames relative to each other. Verify matches in the video.':'No matching frames. Try relaxing your filters.'
    more.hidden=!hits.length
    function draw(){
      more.textContent=boxes?'Hide objects':'Show objects'
      grid.replaceChildren()
      for(const r of hits){
        const video=videos.find(v=>v.id===r.id)
        if(video)card(video,r)
      }
    }
    more.onclick=()=>{boxes=!boxes;draw()}
    draw()
    by('content').scrollIntoView({behavior:motion.matches?'instant':'smooth'})
  }catch(error){if(token===generation){by('heading').textContent='Search failed';msg.textContent=error.message}}
  finally{if(token===generation)by('content').classList.remove('pending')}
}
all('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close())
const viewer=by('viewer'), player=$('video'), timeline=by('timeline')
const overlay=by('overlay'), showBoxes=by('showBoxes'), screenBox=by('screen')
let activeClip=null, paintHandle=0
function paintObjects(){
  const ctx=overlay.getContext('2d')
  ctx.clearRect(0,0,overlay.width,overlay.height)
  if(!showBoxes.checked||!activeClip||player.readyState<2)return
  const frames=activeClip.frames, t=player.currentTime
  const right=frames.findIndex(f=>f.time>t)
  const a=right<0?frames.at(-1):frames[right-1], b=frames[right]
  const closest=!a?b:!b||t-a.time<=b.time-t?a:b
  if(!closest||Math.abs(t-closest.time)>1.02)return
  const scale=Math.max(1,overlay.width/800)
  ctx.lineWidth=2*scale
  ctx.font='600 '+14*scale+'px system-ui'
  ctx.textBaseline='top'
  for(const obj of closest.objects){
    let box=obj.box
    if(obj.track!=null&&a&&b&&b.time-a.time<=1.1){
      const next=(closest===a?b:a)
      const other=next.objects.find(o=>o.track===obj.track&&o.name===obj.name)
      if(other){
        const fraction=(t-closest.time)/(next.time-closest.time)
        box=box.map((v,i)=>v+(other.box[i]-v)*fraction)
      }
    }
    const [x,y,r,s]=box
    const label=obj.name+(obj.track!=null?' #'+obj.track:'')
    const w=ctx.measureText(label).width+10*scale, h=21*scale
    const left=Math.max(0,Math.min(x,overlay.width-w)), top=Math.max(0,y-h)
    ctx.strokeStyle=ctx.fillStyle='#91ffdf'
    ctx.strokeRect(x,y,r-x,s-y)
    ctx.fillRect(left,top,w,h)
    ctx.fillStyle='#062621'
    ctx.fillText(label,left+5*scale,top+2*scale)
  }
}
function updateOverlay(){
  cancelAnimationFrame(paintHandle)
  paintObjects()
  if(activeClip&&showBoxes.checked&&!player.paused&&!player.ended)
    paintHandle=requestAnimationFrame(updateOverlay)
}
for(const event of ['loadeddata','play','pause','seeked','ended'])player.addEventListener(event,updateOverlay)
showBoxes.onchange=updateOverlay
by('expand').hidden=!document.fullscreenEnabled
by('expand').onclick=()=>screenBox.requestFullscreen()
screenBox.ondblclick=()=>document.fullscreenElement?document.exitFullscreen():by('expand').click()
viewer.onclose=()=>{clips++;activeClip=null;updateOverlay();player.pause();player.removeAttribute('src');player.load()}
function watch(v,result){
  by('reportNotes').value=''
  by('title').textContent=v.name
  timeline.max=v.duration
  timeline.value=result?.time??0
  timeline.oninput=()=>by('moment').textContent=time(+timeline.value)
  timeline.oninput()
  viewer.showModal()
  async function cut(){
    const token=++clips, t=+timeline.value
    by('download').hidden=true
    by('report').disabled=true
    by('info').textContent='Preparing clip…'
    player.pause()
    activeClip=null
    updateOverlay()
    try{
      const clip=await request('/api/clip',{id:v.id,time:t,before:by('before').value,after:by('after').value})
      if(token!==clips)return
      const hasOverlay=Array.isArray(clip.frames)&&clip.width>0&&clip.height>0
      showBoxes.disabled=!hasOverlay
      if(hasOverlay){
        overlay.width=clip.width
        overlay.height=clip.height
        activeClip=clip
      }
      player.src=clip.url
      by('report').disabled=false
      by('report').onclick=()=>openReport(v,clip,t)
      Object.assign(by('download'),{href:clip.url,hidden:false,download:v.name+'-'+Math.floor(t)+'s.mp4'})
      by('info').textContent='Clip '+time(clip.start)+' – '+time(clip.end)+' · Selected frame at +'+(t-clip.start).toFixed(1)+'s'
      if(!hasOverlay){
        by('info').textContent+=' · Boxes unavailable. Close the old JARVIS server, reopen run.bat and refresh this page.'
      }else if(!clip.frames.some(f=>f.objects.length&&f.time>=0&&f.time<=clip.end-clip.start)){
        by('info').textContent+=' · No objects detected in the sampled frames of this clip.'
      }
      if(result?.objects&&Math.abs(result.time-t)<.1) by('info').textContent+='  '+result.objects.map(d=>d.name+' '+Math.round(d.score*100)+'%').join(', ')
    }catch(e){if(token===clips)by('info').textContent=e.message}
  }
  by('cut').onclick=timeline.onchange=cut
  cut()
}
function openReport(video,clip,selected){
  player.pause()
  const dialog=by('reportDialog'), save=by('saveReport'), status=by('reportStatus')
  const moment=Math.max(clip.start,Math.min(clip.end,selected))
  by('reportRange').textContent='Clip '+time(clip.start)+' – '+time(clip.end)+' · Selected moment '+time(moment)
  status.textContent=''
  const controller=new AbortController()
  dialog.onclose=()=>controller.abort()
  save.disabled=false
  save.onclick=async()=>{
    save.disabled=true
    status.textContent='Preparing PDF…'
    try{
      const response=await fetch('/api/report',{
        method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:video.id,start:clip.start,end:clip.end,moment,notes:by('reportNotes').value})
      })
      if(!response.ok)throw Error((await response.text()).slice(0,250))
      const file=await response.blob()
      if(controller.signal.aborted)return
      const link=document.createElement('a')
      link.href=URL.createObjectURL(file)
      link.download='JARVIS-'+video.id+'-'+Math.floor(moment)+'s.pdf'
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),60000)
      status.textContent='PDF ready. Check your browser downloads.'
    }catch(e){
      if(!controller.signal.aborted)status.textContent='PDF export failed. '+e.message
    }finally{
      if(!controller.signal.aborted)save.disabled=false
    }
  }
  dialog.showModal()
}
const upload=by('upload'), drop=by('drop'), start=by('process'), stage=by('stage'), bar=$('progress')
let files=[],busy=false
by('add').onclick=()=>upload.showModal()
function choose(list){
  if(busy)return
  files=Array.from(list)
  by('queue').textContent=files.map(f=>f.name).join('\n')
  start.disabled=!files.length
}
by('files').onchange=e=>choose(e.target.files)
drop.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();by('files').click()}}
drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')}
drop.ondragleave=()=>drop.classList.remove('over')
drop.ondrop=e=>{e.preventDefault();drop.ondragleave();choose(e.dataTransfer.files)}
start.onclick=async()=>{
  busy=true;start.disabled=true;bar.hidden=false
  by('add').textContent='Indexing…'
  const errors=[]
  for(const file of files){
    const job=crypto.randomUUID(), data=new FormData()
    data.append('file',file);data.append('job',job);data.append('interval',by('interval').value)
    stage.textContent='Uploading '+file.name
    bar.removeAttribute('value')
    let active=true
    const timer=setInterval(async()=>{
      try{
        const p=await request('/progress/'+job)
        if(p&&active){stage.textContent=file.name+' · '+p.stage+' '+Math.round(p.value*100)+'%';bar.value=p.value}
      }catch{}
    },450)
    try{await request('/api/upload',data)}catch(e){errors.push(file.name+' · '+e.message)}
    finally{active=false;clearInterval(timer)}
  }
  busy=false;bar.hidden=true;choose([]);by('files').value=''
  by('add').textContent='＋ Add footage'
  try{await refresh()}catch(e){errors.push(e.message)}
  stage.textContent=errors.join('\n')||'Indexing complete. Your footage is ready to search.'
  if(!errors.length)upload.close()
  else if(!upload.open)upload.showModal()
}
refresh().catch(e=>msg.textContent='Library unavailable. '+e.message)

// Show three chapters of a single recording, or one contact sheet per recording.
function sheet(v,i,parts){
  const part=parts===1?0:i
  const first=Math.floor(v.count*part/parts), last=Math.floor(v.count*(part+1)/parts)
  const wrap=node('article',grid,'','sheet')
  const header=node('div',wrap,'','sheetHead')
  node('strong',header,String(i+1).padStart(2,'0'))
  const title=node('button',header,v.name.replace(/\.[^.]+$/,'').replace(/[_-]+/g,' '))
  title.title=v.name
  const end=node('time',header,time(v.duration))
  title.onclick=()=>watch(v,{time:v.duration*part/parts})
  const cells=node('div',wrap,'','cells')
  const count=Math.min(6,last-first)
  for(let j=0;j<count;j++){
    const index=first+Math.round(j*(last-first-1)/Math.max(1,count-1))
    const tile=node('button',cells)
    const image=node('img',tile)
    image.alt=''
    const stamp=node('time',tile,'…')
    let t=index*v.duration/v.count
    function setTime(){
      stamp.textContent=time(t)
      tile.setAttribute('aria-label','Play '+v.name+' at '+time(t))
      if(j===0)title.onclick=()=>watch(v,{time:t})
      if(j===count-1&&part<parts-1)end.textContent=time(t)
    }
    setTime()
    tile.onclick=()=>watch(v,{time:t})
    fetch('/frame/'+v.id+'/'+index).then(async r=>{
      if(!r.ok)throw Error()
      t=Number(r.headers.get('X-Time')??t)
      setTime()
      const blob=await r.blob()
      if(!tile.isConnected)return
      image.onload=image.onerror=()=>URL.revokeObjectURL(image.src)
      image.src=URL.createObjectURL(blob)
    }).catch(()=>stamp.textContent='Open clip')
  }
}
const go=by('go')
go.onpointermove=e=>{
  if(motion.matches||e.pointerType!=='mouse')return
  const b=go.getBoundingClientRect()
  go.style.transform='translate('+((e.clientX-b.left-b.width/2)*.22)+'px,'+((e.clientY-b.top-b.height/2)*.22)+'px)'
}
go.onpointerleave=()=>go.style.transform=''
let raised
grid.addEventListener('pointermove',e=>{
  if(motion.matches||e.pointerType!=='mouse')return
  const el=e.target.closest('.cells button,.card')
  if(!el)return
  raised=el
  const b=el.getBoundingClientRect()
  const x=(e.clientX-b.left)/b.width,y=(e.clientY-b.top)/b.height
  el.style.setProperty('--rx',(0.5-y)*16+'deg')
  el.style.setProperty('--ry',(x-.5)*16+'deg')
  el.style.setProperty('--sx',x*100+'%')
  el.style.setProperty('--sy',y*100+'%')
})
grid.addEventListener('pointerout',e=>{
  if(raised&&!raised.contains(e.relatedTarget)){
    for(const name of ['--rx','--ry','--sx','--sy'])raised.style.removeProperty(name)
    raised=null
  }
})
