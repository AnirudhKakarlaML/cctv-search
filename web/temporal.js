'use strict'
;(()=>{
  const by=id=>document.getElementById(id)
  const dialog=by('temporal-workspace')
  if(!dialog)return
  let currentVideo=null,currentData=null,selectedKey=null
  const status=by('temporal-status'),summary=by('temporal-summary'),list=by('temporal-activity-list'),evidence=by('temporal-evidence'),filter=by('temporal-filter')
  const time=value=>{
    const seconds=Math.max(0,Math.floor(Number(value)||0))
    return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(x=>String(x).padStart(2,'0')).join(':')
  }
  const el=(tag,cls,text)=>{
    const item=document.createElement(tag)
    if(cls)item.className=cls
    if(text!==undefined)item.textContent=text
    return item
  }
  async function request(url){
    const response=await fetch(url)
    if(response.status===404)throw Error('Reprocess this recording to enable tracking and the activity timeline.')
    if(!response.ok)throw Error((await response.text()).slice(0,250)||'Could not load temporal analysis.')
    return response.json()
  }
  function open(videoId){
    const video=window.jarvisVideos?.find(item=>item.id===videoId)
    currentVideo=video||{id:videoId,name:'Selected recording'}
    currentData=null;selectedKey=null
    by('temporal-title').textContent='Activity timeline'
    by('temporal-subtitle').textContent=currentVideo.name+' · Evidence-linked activity from this recording'
    status.hidden=false;status.textContent='Loading the activity timeline…'
    summary.hidden=true;summary.replaceChildren();list.replaceChildren();evidence.replaceChildren()
    by('temporal-evidence-help').textContent='Select an activity to inspect its supporting frames.'
    filter.value='all'
    dialog.showModal()
    request('/temporal/'+encodeURIComponent(videoId)).then(data=>{
      if(currentVideo.id!==videoId)return
      currentData=data
      render()
    }).catch(error=>{status.textContent=error.message})
  }
  function activities(){
    if(!currentData)return []
    const obsById=new Map((currentData.observations||[]).map(item=>[item.observation_id,item]))
    const items=(currentData.activities||[]).map(item=>({...item,_key:'activity:'+item.activity_id,_observations:(item.evidence_refs||[]).map(ref=>obsById.get(ref)).filter(Boolean)}))
    const events=(currentData.events||[]).map((item,index)=>{
      const related=(currentData.observations||[]).filter(obs=>obs.track_id===item.track_id&&obs.class_name===item.class_name)
      const closest=related.sort((a,b)=>Math.abs(a.timestamp_seconds-item.timestamp_seconds)-Math.abs(b.timestamp_seconds-item.timestamp_seconds)).slice(0,2)
      return {...item,activity_type:item.event_type,_key:'event:'+index,_observations:closest,_event:true}
    })
    const at=item=>Number(item._event?item.timestamp_seconds:item.start_seconds)||0
    return [...items,...events].sort((a,b)=>at(a)-at(b))
  }
  function render(){
    status.hidden=true
    const tracks=currentData.trajectories||[],items=activities()
    summary.hidden=false;summary.replaceChildren()
    const stats=[
      [tracks.length,'Tracked object histories'],
      [items.length,'Timeline entries'],
      [(currentData.track_observation_count||0),'Sampled observations']
    ]
    for(const [value,label] of stats){
      const card=el('div','temporal-stat');card.append(el('strong','',String(value)),el('span','',label));summary.append(card)
    }
    drawList()
  }
  function drawList(){
    const all=activities(),choice=filter.value
    const shown=all.filter(item=>choice==='all'||(choice==='events'?item._event:!item._event&&item.activity_type===choice))
    list.replaceChildren()
    if(!shown.length){
      const observationCount=Number(currentData.track_observation_count)||0;
      const message=choice==='events'
        ? (observationCount
          ? 'No region crossings were detected in the saved tracking observations. The detector checks each tracked object centre path against your polygons, including crossings that happen between sampled frames. An object already inside at its first observation is not counted as entering. Try adjusting the region to cover the path.'
          : 'This recording has no saved tracking observations, so region events cannot be calculated. Reprocess the recording with temporal tracking enabled.')
        : 'No entries match this filter. Try another activity type.'
      list.append(el('div','temporal-empty',message));return
    }
    for(const item of shown){
      const button=el('button','temporal-activity')
      button.type='button';button.dataset.key=item._key;button.setAttribute('aria-pressed',String(item._key===selectedKey))
      const stamp=item._event?item.timestamp_seconds:item.start_seconds
      button.append(el('span','temporal-time',time(stamp)))
      const copy=el('span','temporal-activity-copy')
      const subject=item.class_name||'Object'
      const track='Track '+item.track_id
      const title=item._event?eventTitle(item):activityTitle(item)
      copy.append(el('strong','',title),el('small','',subject+' · '+track+(item._event?'':duration(item.start_seconds,item.end_seconds))))
      button.append(copy,el('span','temporal-tag',item.evidence_level==='observed'?'Observed':item.evidence_level==='derived'?'Movement estimate':item.estimated?'Estimated crossing':item._event?'Region event':'Activity'))
      button.addEventListener('click',()=>select(item._key))
      list.append(button)
    }
    if(!selectedKey&&shown.length)select(shown[0]._key)
    else if(selectedKey&&!shown.some(item=>item._key===selectedKey))select(shown[0]?._key)
  }
  function duration(start,end){
    const seconds=Math.max(0,Number(end)-Number(start))
    return seconds>0?' · '+seconds.toFixed(1)+'s':''
  }
  function activityTitle(item){
    const names={appeared:'First observed',last_observed:'Last observed',moving:'Moving',stationary:'Stationary'}
    const label=names[item.activity_type]||item.activity_type.replaceAll('_',' ')
    return item.direction&&item.activity_type==='moving'?label+' '+item.direction:label
  }
  function eventTitle(item){
    const labels={entered:'Entered region',exited:'Exited region',approaching:'Approached region'}
    return (labels[item.event_type]||String(item.event_type||'Region event').replaceAll('_',' '))+(item.region_name?' · '+item.region_name:'')
  }
  function select(key){
    selectedKey=key
    const item=activities().find(entry=>entry._key===key)
    if(!item)return
    for(const button of list.querySelectorAll('.temporal-activity'))button.setAttribute('aria-pressed',String(button.dataset.key===key))
    evidence.replaceChildren()
    by('temporal-evidence-help').textContent='Supporting sampled frames · select a frame to jump to that moment.'
    const refs=item._observations||[]
    if(!refs.length){evidence.append(el('div','temporal-empty','No linked sampled frames are available for this entry.'));return}
    for(const obs of refs.slice(0,4)){
      const button=el('button','temporal-frame');button.type='button'
      const image=document.createElement('img');image.loading='lazy';image.alt='Evidence frame at '+time(obs.timestamp_seconds)
      image.src='/temporal-frame/'+encodeURIComponent(currentVideo.id)+'/'+obs.frame_index
      button.append(image,el('span','',time(obs.timestamp_seconds)+' · '+Math.round((obs.confidence||0)*100)+'% detection confidence'))
      button.addEventListener('click',()=>{dialog.close();document.dispatchEvent(new CustomEvent('jarvis:temporal-seek',{detail:{videoId:currentVideo.id,time:obs.timestamp_seconds}}))})
      evidence.append(button)
    }
  }
  filter.addEventListener('change',()=>{selectedKey=null;drawList()})
  by('temporal-close').addEventListener('click',()=>dialog.close())
  document.addEventListener('click',event=>{
    const button=event.target.closest('.temporal-open')
    if(button)open(button.dataset.videoId)
  })
  document.addEventListener('jarvis:videos-ready',event=>{window.jarvisVideos=event.detail||[]})
  window.jarvisVideos=window.jarvisVideos||[]
})()
