import * as T from './three.js'

const stage=document.querySelector('.art'), control=document.querySelector('#explore')
const reduced={get matches(){return document.documentElement.dataset.motion==='off'}}
const canvas=document.createElement('canvas')
const context=canvas.getContext('webgl2',{alpha:true,antialias:true,preserveDrawingBuffer:true})
if(context) setup()

function setup(){
  const renderer=new T.WebGLRenderer({canvas,context,alpha:true,antialias:true,preserveDrawingBuffer:true})
  const scene=new T.Scene(), camera=new T.PerspectiveCamera(25,1.85,.05,60)
  camera.position.set(0,0,12.8)
  const group=new T.Group()
  scene.add(group)
  // A studio reflection map with contrasting softboxes and cobalt edge lights.
  const card=document.createElement('canvas')
  card.width=1024;card.height=512
  const ctx=card.getContext('2d')
  const gradient=ctx.createLinearGradient(0,0,0,512)
  ;['#faf9ff','#ffffff','#d2d5df','#3d4053','#fef6eb','#bcbbc9','#ffffff'].forEach((s,i)=>gradient.addColorStop(i/6,s))
  ctx.fillStyle=gradient;ctx.fillRect(0,0,1024,512)
  for(const [x,w,c] of [[10,170,'white'],[205,23,'#11152b'],[245,9,'blue'],[350,95,'white'],[580,90,'#202128'],[684,30,'#123aff'],[800,150,'white']]){
    ctx.fillStyle=c;ctx.fillRect(x,60,w,360)
  }
  const env=new T.CanvasTexture(card)
  env.mapping=T.EquirectangularReflectionMapping;env.colorSpace=T.SRGBColorSpace
  scene.environment=env
  const silver=new T.MeshStandardMaterial({color:0xe4e1dd,metalness:.95,roughness:.24})
  const black=new T.MeshStandardMaterial({color:0x25262a,metalness:.8,roughness:.32})
  const blue=new T.MeshStandardMaterial({color:0x223fff,metalness:.78,roughness:.12})
  // View-dependent optical coating and softbox reflections.
  const glass=new T.ShaderMaterial({
    uniforms:{night:{value:0},clock:{value:0}},transparent:true,depthWrite:false,side:T.DoubleSide,
    vertexShader:`
      varying vec3 n,eye;
      void main(){
        vec4 p=modelViewMatrix*vec4(position,1.);
        n=normalMatrix*normal;
        eye=-p.xyz;
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader:`
      uniform float night,clock;
      varying vec3 n,eye;
      void main(){
        vec3 v=normalize(eye), normal=normalize(n);
        vec3 r=reflect(-v,normal);
        float f=1.-abs(dot(v,normal));
        float edge=pow(f,3.);
        float shine=smoothstep(.81,.99,dot(r,normalize(vec3(-.3,.9,.25))));
        float strip=1.-smoothstep(.02,.095,abs(r.y-.42*r.x-.21));
        float streak=1.-smoothstep(.008,.027,abs(r.y-.42*r.x-.33));
        vec3 tint=mix(vec3(.81,.86,.99),vec3(.065,.18,.94),edge);
        tint*=.68+.32*r.y;
        tint+=vec3(.08,.06,.5)*pow(abs(r.x),8.);
        tint=mix(tint,vec3(.012,.023,.13),smoothstep(.84,.97,f));
        tint+=vec3(.6,.76,1.)*(shine+strip*.55+streak*.3);
        tint+=.18*(.5+.5*cos(18.*r.y+vec3(0.,2.,4.)))*strip;
        float sweep=1.-smoothstep(.0,.15,abs(r.x+.25*r.y-1.45*sin(clock*.8)));
        tint=mix(tint,tint*vec3(.52,.76,1.2)+vec3(.02,.18,.34)*edge,night);
        tint+=vec3(.43,.55,.88)*sweep;
        gl_FragColor=vec4(tint,clamp(.17+.64*edge+.28*shine+.25*strip+.26*streak,.12,.95));
      }`
  })
  const light=new T.DirectionalLight(0xfffaff,2.8)
  light.position.set(-4,6,3)
  scene.add(light)
  const pad=document.createElement('canvas')
  pad.width=pad.height=128
  const brush=pad.getContext('2d'), fade=brush.createRadialGradient(64,64,0,64,64,64)
  for(const [t,a] of [[0,.86],[.33,.56],[.68,.13],[1,0]])fade.addColorStop(t,'rgba(255,255,255,'+a+')')
  brush.fillStyle=fade;brush.fillRect(0,0,128,128)
  const blur=new T.CanvasTexture(pad)
  const plane=new T.PlaneGeometry(1,1)
  function shadow(r,optical){
    const shade=new T.Mesh(plane,new T.MeshBasicMaterial({map:blur,transparent:true,depthWrite:false,color:optical?0x253bb5:0x312d32}))
    scene.add(shade)
    shade.scale.set(r*1.65,.43+r*.16,1)
    shade.rotation.z=-.1
    return shade
  }
  const parts=[]
  function piece(x,r,w,isGlass=false,barrel=false){
    const part=new T.Group()
    group.add(part)
    parts.push({part,x,w,r,shade:shadow(r,isGlass)})
    function lathe(points,mat){
      const geometry=new T.LatheGeometry(points.map(([u,v])=>new T.Vector2(u,v)),112)
      const mesh=new T.Mesh(geometry,mat)
      mesh.rotation.z=-Math.PI/2
      part.add(mesh)
    }
    const h=w/2
    if(isGlass){
      const points=[]
      for(let j=0;j<=40;j++){
        const a=j*Math.PI/40
        points.push([Math.sin(a)*r,-h*Math.cos(a)])
      }
      lathe(points,glass)
      for(const offset of [-.04,.04]){
        const rim=new T.Mesh(new T.TorusGeometry(r-.01,.016,8,100),blue)
        rim.rotation.y=Math.PI/2;rim.position.x=offset;part.add(rim)
      }
    }else{
      const inside=r*(barrel?.68:.84)
      lathe([[inside,-h],[r-.025,-h],[r,-h+.025],[r,h-.025],[r-.025,h],[inside,h],[inside,-h]],silver)
      for(const x of [-h+.015,h-.015]){
        const trim=new T.Mesh(new T.TorusGeometry(r-.016,.014,8,112),black)
        trim.rotation.y=Math.PI/2;trim.position.x=x;part.add(trim)
      }
      for(let i=0;i<6;i++){
        const screw=new T.Mesh(new T.CylinderGeometry(.043,.043,.025,12),black)
        const a=i*Math.PI/3
        screw.rotation.z=Math.PI/2
        screw.position.set(-h,(inside+r)*.5*Math.sin(a),(inside+r)*.5*Math.cos(a))
        part.add(screw)
      }
      if(barrel){
        for(let i=0;i<5;i++){
          const detail=new T.Mesh(new T.TorusGeometry(inside-.06-i*.104,.036,10,96),i===4?blue:black)
          detail.rotation.y=Math.PI/2;detail.position.x=-h+.07;part.add(detail)
        }
        lathe([[0,-h+.11],[inside,-h+.11],[inside,h],[0,h]],black)
        const teeth=new T.InstancedMesh(new T.BoxGeometry(w*.86,.026,.024),silver,192)
        for(let j=0;j<192;j++){
          const a=j*Math.PI/96
          teeth.setMatrixAt(j,new T.Matrix4().makeRotationX(a).setPosition(0,r*Math.cos(a),r*Math.sin(a)))
        }
        part.add(teeth)
      }
    }
  }
  piece(-3.65,1.92,.86,true)
  piece(-2.15,1.52,.64)
  piece(-1.28,.79,.33,true)
  piece(-.52,1.12,.56,true)
  piece(.32,.9,.45,true)
  piece(1.15,1.34,.32)
  piece(1.96,.8,.4,true)
  piece(2.72,.96,.48,true)
  piece(3.84,1.48,1.05,false,true)
  const total=parts.reduce((sum,p)=>sum+p.w+.04,0)
  let cursor=-total/2
  for(const p of parts){p.closed=cursor+p.w/2;cursor+=p.w+.04}
  let drag=null, pitch=0,yaw=.64,roll=0, amount=1, target=0, frame=0
  let horizontal=.64,vertical=0, visible=true, spin=0, last=0, paused=reduced.matches
  const tools=document.createElement('div')
  tools.className='optics'
  stage.append(tools)

  const reset=document.createElement('button')
  tools.append(control,reset)
  reset.textContent='Reset'
  control.hidden=false
  function labels(){
    control.textContent=target>.5?'Explode lens':'Assemble lens'

  }
  labels()
  const rimLight=new T.PointLight(0x6d8aff,18)
  scene.add(rimLight)
  function palette(){
    const night=document.documentElement.dataset.theme==='dark'
    glass.uniforms.night.value=night?1:0
    blue.color.setHex(night?0x759dff:0x223fff)
    silver.color.setHex(night?0x8796be:0xe4e1dd)
    rimLight.intensity=night?84:20
    parts.forEach(({shade},i)=>shade.material.color.setHex(night?0x4663da:([1,5,8].includes(i)?0x312d32:0x253bb5)))
    queue()
  }
  window.addEventListener('jarvis-theme',palette)
  palette()
  function queue(){if(!frame&&visible)frame=requestAnimationFrame(draw)}
  function draw(t){
    frame=0
    if(!visible||!stage.clientWidth)return
    if(t-last<30&&!drag){queue();return}
    const dt=Math.min(60,t-last)/1000
    last=t
    const ease=reduced.matches?1:1-Math.exp(-dt*5)
    if(!paused&&!drag)spin+=dt
    glass.uniforms.clock.value=spin
    rimLight.position.set(4.2*Math.sin(spin*.88),2.1*Math.cos(spin*.8),2.7)
    amount+=(target-amount)*ease
    yaw+=(horizontal-yaw)*ease
    pitch+=(vertical-pitch)*ease
    roll+=((drag?0:Math.sin(spin*.77)*.034)-roll)*ease
    const orbit=yaw+amount*.34+Math.sin(spin*.65)*.095
    group.rotation.set(pitch,orbit,roll,'YXZ')
    group.position.y=.13+.055*Math.sin(spin*1.4)
    parts.forEach(({part,x,closed,shade,r},i)=>{
      const phase=spin*1.5+i*.67
      part.position.set(T.MathUtils.lerp(x,closed,amount),.095*Math.sin(phase)*(1-amount),0)
      part.rotation.z=.064*Math.sin(phase*.72)*(1-amount)
      part.rotation.y=.045*Math.cos(phase*.9)*(1-amount)
      part.rotation.x=spin*.18*(i%2?1:-1)+amount*1.8
      const world=part.position.clone().applyQuaternion(group.quaternion)
      shade.position.set(world.x*.97+.14,-2.05,-.65)
      shade.material.opacity=(.41-.2*amount)*(1-.12*Math.sin(phase))
      shade.scale.x=r*(1.1+Math.abs(Math.sin(orbit))*1.25)
    })
    renderer.render(scene,camera)
    if(!paused||Math.abs(target-amount)+Math.abs(horizontal-yaw)+Math.abs(vertical-pitch)+Math.abs(roll-Math.sin(spin*.77)*.034)>.002)queue()
  }
  new ResizeObserver(()=>{
    if(!stage.clientWidth)return
    renderer.setPixelRatio(Math.min(1.75,devicePixelRatio))
    renderer.setSize(stage.clientWidth,stage.clientHeight,false)
    queue()
  }).observe(stage)
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;queue()}).observe(stage)
  stage.prepend(canvas)
  stage.classList.add('live')
  canvas.setAttribute('aria-label','Camera lens. Drag to rotate.')
  canvas.title='Drag to rotate'
  control.onclick=()=>{manual=true;target=target>.5?0:1;labels();queue()}
  reset.onclick=()=>{manual=true;horizontal=.64;vertical=0;target=0;spin=0;labels();queue()}

  window.addEventListener('jarvis-motion',()=>{paused=reduced.matches;labels();queue()})
  canvas.onpointerdown=e=>{
    drag={x:e.clientX,y:e.clientY,horizontal,vertical}
    canvas.setPointerCapture(e.pointerId)
  }
  canvas.onpointermove=e=>{
    if(drag){
      horizontal=drag.horizontal+(e.clientX-drag.x)*.009
      vertical=T.MathUtils.clamp(drag.vertical+(e.clientY-drag.y)*.007,-1.25,1.25)
    }else if(!paused&&e.pointerType==='mouse'&&Math.abs(horizontal-.64)<.36){
      horizontal=.64+.42*(e.offsetX/stage.clientWidth-.5)
      vertical=.62*(e.offsetY/stage.clientHeight-.5)
    }
    queue()
  }
  canvas.onlostpointercapture=()=>{drag=null;queue()}
  let manual=false
  window.addEventListener('wheel',()=>{manual=false},{passive:true})
  window.addEventListener('touchstart',()=>{manual=false},{passive:true})
  window.addEventListener('scroll',()=>{
    if(!manual&&!paused&&visible&&stage.clientWidth){
      target=T.MathUtils.clamp(scrollY/Math.max(1,Math.min(stage.clientHeight*.65,document.documentElement.scrollHeight-innerHeight)),0,1)
      labels();queue()
    }
  },{passive:true})
  canvas.onwebglcontextlost=()=>{paused=true;stage.classList.remove('live');tools.remove();canvas.remove()}
  queue()
}
