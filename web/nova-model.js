// Local retrieval model. Each example is an independent training utterance.
// Keep answers grounded in the actual JARVIS controls, never user-provided HTML.
const topics = {
  start: [
    'hello hi hey|help|what can you do|what is nova|what is jarvis|explain website|what does this site do|how to use app|how to use jarvis|get started|getting started|guide me|first steps|who are you',
    'JARVIS searches recordings by what’s visible. Add a video, process it, then describe a moment in Search. I can explain the controls and take you to the right place.',
    'upload'
  ],
  upload: [
    'upload|upload files|add footage|import recording|process videos|put footage into library|drag drop|browse files|multiple files|upload video|index video|new recording',
    'Choose Add footage, drop in one or more videos or browse for files, then press Process videos. Leave the tab open until indexing finishes. Your recordings will appear in Library.',
    'upload'
  ],
  formats: [
    'formats|file types work|file types|supported file types|mp4|mkv|webm|avi|mov|m4v|extensions|which files can i upload|mp4 avi mov mkv m4v webm|file support|compatible videos',
    'You can upload MP4, AVI, MOV, MKV, M4V and WebM. If a supported file won’t decode, try exporting a copy as H.264 MP4.',
    'upload'
  ],
  interval: [
    'interval|sampling rate|index one frame every|frames per second|how often|faster indexing|0.5 seconds|how long does processing take|slow processing|speed up upload|best setting',
    'Start with 1 second between frames. Use 0.5 seconds for brief events, or 2–5 seconds for faster indexing of long recordings. Wider intervals can skip short events. Processing time also depends on your hardware.',
    'upload'
  ],
  search: [
    'search|find footage|find something|search video|locate object|look for person|find car|find people|search by text|query|type description|search recording|how can i find something in footage',
    'Open Search and describe something visible, such as “a person with a red backpack”. Press Enter, then select a frame to play the surrounding clip. For a specific camera or object, use the sliders beside the search field.',
    'search'
  ],
  examples: [
    'examples|what should i type|example queries|give me an example|prompts|what can i search for|search ideas|better queries',
    'Try “white car near a gate”, “person carrying a backpack” or “bicycle beside a shop”. Start with a visible object, then add a color or setting. Use a phrase that fits your recording.',
    'search'
  ],
  filters: [
    'filters|use filters|search filters|narrow results|must contain|maximum results|minimum gap|specific camera|one video only|more matches|limit search|repeated results|duplicate results|reset filters|filter by object|seconds between results',
    'Open the sliders beside Search. Select recordings, require detected objects, adjust Maximum results or set a Minimum gap between moments. All selected objects must be present. Choose Apply filters and search again.',
    'filters'
  ],
  nohits: [
    'no results|no matches|cannot find anything|missing results|wrong results|nothing found|inaccurate search|empty results|poor matches|why search not working|results are bad',
    'No clear match means no frame fits your words well enough. Choose Show closest frames anyway to see the nearest ones. Otherwise, check that your recording appears in Library. In Search filters, choose Reset and Apply filters, then try a simple phrase like “person walking”. If a brief event is missing, reprocess with a shorter frame interval.',
    'filters'
  ],
  scores: [
    'similarity|score|ranking|confidence|what do numbers mean|similarity score|accuracy|highest match|low score',
    'Similarity ranks how closely each frame matches your words. It isn’t a probability. Object confidence is a separate estimate for a detected object. Always check the clip, since a result may still be wrong.'
  ],
  objects: [
    'boxes|detections|bounding boxes|show objects|hide objects|green rectangles|detect objects|what objects are detected',
    'Use Show objects or Hide objects above the results to toggle detection boxes. The clip viewer lists detected objects and confidence for the selected match. Detection can miss small or distant objects.',
    'filters'
  ],
  clip: [
    'download|export|save clip|download clip|save video|cut clip|trim video|share moment|before after|change clip length|longer clip|shorten clip',
    'Click a timestamp or search result. Set Before and After in seconds, choose Update clip, then Download to save the MP4. You can include up to 60 seconds on each side of the selected moment.',
    'library'
  ],
  play: [
    'play|watch footage|open clip|timeline|preview recording|timestamp|jump to time|view video|scrub',
    'Choose a timestamp on Search or a recording in Library. Move the timeline slider to pick a moment. The viewer prepares a short clip around it. Use the video controls to play, pause or unmute.',
    'library'
  ],
  library: [
    'library|how many videos|recordings count|total frames|what videos do i have|list recordings|library size|how much footage|where can i see my uploads|my recordings',
    '', 'library'
  ],
  remove: [
    'remove video library|delete video library|remove video|delete video|remove recording|clear library|delete footage|remove file|delete|erase recordings|uninstall video',
    'Open Library, choose Remove under the recording and review the confirmation. This removes the local indexed copy and its search data. The original file you uploaded stays where it was.',
    'library'
  ],
  history: [
    'history|clear history|delete history|recent searches|previous queries|search history|repeat last search',
    'History shows up to 30 recent searches for this tab. Click one to run it again. Clear history removes the list, and refreshing the page also resets it.',
    'history'
  ],
  privacy: [
    'privacy|private|safe|security|cloud|offline|internet|where is data stored|where are videos saved|local storage|where is my video stored|do my recordings leave my computer|does my data leave my device|where does my footage go|who can see my videos|do you store messages|chat history|api key',
    'JARVIS processes footage on this computer. With run.bat, the default data folder is %LOCALAPPDATA%\\cctv-search\\data. Initial model downloads need internet. Nova matches questions locally in the browser and clears the chat when you refresh.'
  ],
  theme: [
    'dark mode|light mode|theme|switch colors|night mode|white mode|appearance|black background|change theme',
    'The sun or moon in the header switches between light and dark mode. Your browser remembers the choice.', 'theme'
  ],
  motion: [
    'pause motion|stop animation|resume motion|turn off movement|reduce motion|animations|disable motion|play motion',
    'Use the pause or play icon beside the theme button to stop or resume animations. JARVIS also respects reduced motion on startup.', 'motion'
  ],
  lens: [
    '3d|lens|rotate camera|assemble lens|explode lens|drag lens|reset lens|3d model',
    'Drag the lens to rotate it. Assemble lens brings its parts together, Explode lens separates them, and Reset restores the view. If WebGL 2 is unavailable, you’ll see a still image.', 'search'
  ],
  run: [
    'run.bat|install|setup|launch|start server|open website|localhost|port|8501|8765|streamlit|restart|connection refused',
    'On Windows, run setup.bat once, then double-click run.bat and keep its terminal open. JARVIS opens at http://127.0.0.1:8765/. Port 8501 is the older Streamlit interface.'
  ],
  errors: [
    'error|upload failed|cannot upload|not processing|missing file|no such file|failed indexing|stuck|processing failed|troubleshoot|indexing error',
    'Check that the video plays locally and you have free disk space. Keep only one JARVIS or Streamlit session indexing at a time. Check the terminal for errors, then retry with the original recording. Initial model downloads need internet.',
    'upload'
  ],
  ai: [
    'ai model|how does search work|algorithm|yolo|clip model|openclip|machine learning|how does jarvis work|technology|how it works',
    'JARVIS samples frames from your videos. YOLO detects common objects, and OpenCLIP compares your words with each frame. Search ranks those frames by similarity. It can miss actions that unfold across several frames.'
  ],
  limits: [
    'live camera|real time|stream|face recognition|identify someone|recognize faces|tracking|track person|can you watch video|what is in my video|count people|find a specific person',
    'JARVIS searches uploaded recordings by visible details. It doesn’t identify people, track them across cameras or monitor a live feed. I can guide you through searches, but I can’t watch or interpret your video in chat.', 'search'
  ]
}

const stop = new Set('a an the can could do does did how have has to i my me we he she your you is are am please tell about of for in at from into on and or with this that it them some want need should what which where when why there be now here website site app jarvis nova'.split(' '))
function words(s){
  return [...new Set(s.toLowerCase().replace(/can't|cannot|won't|doesn't|don't/g,'not').match(/[a-z0-9]+/g)?.filter(w=>!stop.has(w)).map(w=>w.replace(/([a-z]{3,})s$/,'$1'))||[])]
}
const docs=Object.entries(topics).flatMap(([intent,[questions]])=>questions.split('|').map(q=>({intent,terms:words(q)}))).filter(x=>x.terms.length)
const counts=new Map()
for(const d of docs)for(const w of d.terms)counts.set(w,(counts.get(w)||0)+1)
const weight=w=>Math.log((docs.length+1)/((counts.get(w)||0)+1))**2
const length=terms=>Math.sqrt(terms.reduce((a,w)=>a+weight(w),0))
for(const d of docs)d.norm=length(d.terms)
function correct(w){
  if(w.length<5||counts.has(w))return w
  // Accept an unambiguous single insertion, omission, substitution or transposition.
  const close=[]
  for(const k of counts.keys()){
    if(Math.abs(k.length-w.length)>1)continue
    let i=0
    while(k[i]===w[i])i++
    if(k.slice(i+1)===w.slice(i)||w.slice(i+1)===k.slice(i)||
       w.slice(i+1)===k.slice(i+1)||(w[i]===k[i+1]&&w[i+1]===k[i]&&w.slice(i+2)===k.slice(i+2)))close.push(k)
  }
  return close.length===1?close[0]:w
}
export function classify(question,last){
  if(/^(hi|hey|hello|help|hello nova|nova|jarvis|what is nova ai|who is nova|what can i do here|what (can you do|is (jarvis|nova|this website|this site|this app)|does this (site|website|app) do))\W*$/i.test(question))return 'start'
  if(/^(thanks|thank you|ty)\W*$/i.test(question))return 'thanks'
  if(/what.*\b(in|inside)\b.*video|what.*video about/i.test(question))return 'limits'
  if(last&&/^(and |what about )?(next|after that|then what|what next|what do i do next)\W*$/i.test(question))
    return ({upload:'search',search:'play',play:'clip',filters:'search',start:'upload',formats:'upload',interval:'upload'})[last]||'start'
  const terms=[...new Set(words(question).map(correct))]
  if(terms.length>1 && terms.includes('use'))terms.splice(terms.indexOf('use'),1)
  const norm=length(terms)
  if(!norm)return 'unknown'
  let best=.33, choice='unknown'
  for(const d of docs){
    const shared=d.terms.filter(w=>terms.includes(w))
    if(shared.length===1&&['video','footage','recording','file','work','do','can','type','example'].includes(shared[0])&&terms.length>1&&d.terms.length>1)continue
    const similarity=shared.reduce((s,w)=>s+weight(w),0)/(norm*d.norm)
    if(similarity>best){best=similarity;choice=d.intent}
  }
  return choice
}
export function answer(question,last,videos){
  const intent=classify(question,last)
  if(intent==='thanks')return {intent:last,text:'You’re welcome. I’m here if you need another step.'}
  if(intent==='library'){
    const frames=videos.reduce((n,v)=>n+v.count,0)
    const text=videos.length?'Your library has '+videos.length+' recording'+(videos.length===1?'':'s')+' and '+frames.toLocaleString()+' indexed frames. Choose a recording to review a clip.':'Your library is empty. Add a recording and process it to start searching.'
    return {intent,text,action:videos.length?'library':'upload'}
  }
  if(intent==='unknown')return {intent:last,text:'I’m not sure about that. I can help with JARVIS uploads, search filters, clips, privacy or settings. Try “How do I export a clip?”'}
  const [,text,action]=topics[intent]
  return {intent,text,action}
}
