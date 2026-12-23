'use strict';
;(()=>{
  const by=id=>document.getElementById(id), dialog=by('region-workspace');
  if(!dialog)return;
  const image=by('region-frame'),canvas=by('region-canvas'),ctx=canvas.getContext('2d');
  const name=by('region-name'),type=by('region-type'),list=by('region-list');
  const add=by('region-add'),status=by('region-status'),instructions=by('region-instructions');
  let videoId=null,regions=[],points=[],width=0,height=0;
  const colors=['#42d6ad','#ffb454','#83a5ff','#f18ac8','#b9a0ff'];
  const request=async(url,body)=>{
    const response=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
    if(!response.ok)throw Error((await response.text()).slice(0,250)||'Request failed');
    return response.json();
  };
  const makeId=()=> 'region-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,7);
  function resize(){
    if(!width||!height)return;
    // CSS follows the image through dialog animations and viewport changes.
    canvas.width=width;canvas.height=height;
    draw();
  }
  function draw(){
    if(!width||!height)return;
    ctx.clearRect(0,0,width,height);
    regions.forEach((region,index)=>paint(region.polygon,colors[index%colors.length],region.name,true));
    if(points.length)paint(points, '#ffcb55',name.value||'New region',false);
  }
  function paint(vertices,color,label,closed){
    if(!vertices.length)return;
    ctx.save();ctx.lineWidth=Math.max(2,width/500);ctx.strokeStyle=color;ctx.fillStyle=color+'30';
    ctx.beginPath();
    vertices.forEach(([x,y],index)=>index?ctx.lineTo(x*width,y*height):ctx.moveTo(x*width,y*height));
    if(closed&&vertices.length>=3)ctx.closePath();
    ctx.fill();ctx.stroke();
    vertices.forEach(([x,y],index)=>{
      ctx.beginPath();ctx.arc(x*width,y*height,Math.max(4,width/180),0,Math.PI*2);
      ctx.fillStyle='#07101d';ctx.fill();ctx.strokeStyle=color;ctx.lineWidth=Math.max(2,width/600);ctx.stroke();
      if(index===0){ctx.fillStyle=color;ctx.fill()}
    });
    if(label&&vertices.length){
      const x=vertices[0][0]*width,y=vertices[0][1]*height;
      ctx.font='600 '+Math.max(13,width/75)+'px system-ui';
      const text=label, pad=7, h=Math.max(22,width/55), w=ctx.measureText(text).width+pad*2;
      ctx.fillStyle=color;ctx.fillRect(x,Math.max(0,y-h),w,h);
      ctx.fillStyle='#07101d';ctx.fillText(text,x+pad,Math.max(0,y-h)+h*.72);
    }
    ctx.restore();
  }
  function renderList(){
    list.replaceChildren();by('region-count').textContent=String(regions.length);
    if(!regions.length){const empty=document.createElement('p');empty.className='region-note';empty.textContent='No regions yet. Draw one on the frame to get started.';list.append(empty)}
    regions.forEach((region,index)=>{
      const row=document.createElement('div');row.className='region-item';
      const dot=document.createElement('i');dot.style.cssText='width:9px;height:9px;border-radius:50%;background:'+colors[index%colors.length];
      const label=document.createElement('span');label.textContent=region.name+' · '+region.region_type;
      const remove=document.createElement('button');remove.type='button';remove.textContent='Remove';remove.setAttribute('aria-label','Remove '+region.name);
      remove.onclick=()=>{regions.splice(index,1);renderList();draw()};
      row.append(dot,label,remove);list.append(row);
    });
  }
  function updateInstructions(){
    instructions.textContent=points.length+' point'+(points.length===1?'':'s')+' added. '+(points.length<3?'Add at least '+(3-points.length)+' more.':'Ready to add this region.');
    add.disabled=points.length<3||!name.value.trim();
  }
  const save=by('region-save');
  async function open(id){
    save.disabled=true; width=height=0; image.removeAttribute('src'); canvas.width=0;
    videoId=id;regions=[];points=[];status.textContent='Loading reference frame…';
    dialog.showModal();
    try{
      const data=await request('/regions/'+encodeURIComponent(id));
      if(videoId!==id)return;
      regions=data.regions||[];
      width=data.width;height=data.height;
      image.onload=()=>{resize();save.disabled=!data.tracking;status.textContent=data.tracking?'':'Reprocess this recording first to enable tracking and region events.';};
      image.onerror=()=>{status.textContent='Could not load a reference frame for this recording.'};
      image.src=data.frame_url||'';
      name.value='';type.value='custom';renderList();updateInstructions();
    }catch(error){status.textContent=error.message}
  }
  canvas.addEventListener('click',event=>{
    if(!width||!height)return;
    const rect=canvas.getBoundingClientRect();
    points.push([Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))]);
    draw();updateInstructions();
  });
  by('region-undo').onclick=()=>{points.pop();draw();updateInstructions()};
  by('region-clear').onclick=()=>{points=[];draw();updateInstructions()};
  name.addEventListener('input',updateInstructions);
  add.onclick=()=>{
    if(points.length<3||!name.value.trim())return;
    regions.push({region_id:makeId(),name:name.value.trim(),region_type:type.value,polygon:points.map(p=>[...p])});
    points=[];name.value='';type.value='custom';renderList();draw();updateInstructions();
  };
  save.onclick=async()=>{
    if(points.length){status.textContent='Add the drawn region or clear its points before saving.';return}
    const savingId=videoId;
    save.disabled=true;
    status.textContent='Saving regions and recalculating entry/exit events…';
    try{
      const result=await request('/api/regions',{video_id:videoId,regions});
      if(videoId!==savingId)return;
      regions=result.regions||regions;renderList();draw();
      const examined='Examined '+result.tracks_examined+' tracked histories and '+result.observations_examined+' observations ('+result.tracks_with_multiple_observations+' histories had multiple observations).';
      const breakdown=Object.entries(result.event_counts||{}).map(([kind,count])=>count+' '+kind).join(', ');
      status.textContent='Saved '+result.saved+' region(s). Found '+result.events+' event(s)'+(breakdown?' ('+breakdown+')':'')+'. '+examined+' Open the activity timeline to review them.';
      document.dispatchEvent(new CustomEvent('jarvis:regions-saved',{detail:{videoId,events:result.events}}));
    }catch(error){if(videoId===savingId)status.textContent=error.message}
    finally{if(videoId===savingId)save.disabled=false}
  };
  by('region-close').onclick=()=>dialog.close();
  document.addEventListener('click',event=>{
    const button=event.target.closest('.region-open');
    if(button)open(button.dataset.videoId);
  });
})();
