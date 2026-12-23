import {answer} from './nova-model.js'

const launch=document.querySelector('#nova-launch')
const panel=document.querySelector('#nova')
const log=panel.querySelector('[role=log]')
const input=panel.querySelector('input')
const form=panel.querySelector('form')
const prompts=panel.querySelector('.nova-prompts')
let previous
function focusSearch(){
  if(page!==0)show(0)
  query.scrollIntoView({block:'center',behavior:motion.matches?'instant':'smooth'})
  query.focus({preventScroll:true})
}
const actions={
  upload:['Add footage',()=>by('add').click()],
  library:['Open library',()=>show(1)],
  history:['View history',()=>show(2)],
  filters:['Open search filters',()=>{if(page!==0)show(0);by('filter').click()}],
  search:['Go to search',focusSearch],
  theme:['Switch theme',()=>themeButton.click()],
  motion:['Toggle motion',()=>motionButton.click()]
}
function message(text,author,action){
  const bubble=document.createElement('div')
  bubble.className='nova-bubble '+author
  bubble.setAttribute('aria-label',author==='mine'?'You':'Nova')
  bubble.textContent=text
  if(action){
    const [name,go]=actions[action]
    const btn=document.createElement('button')
    btn.textContent=name+' ↗'
    btn.onclick=()=>{
      closeChat()
      go()
      if(action==='library'||action==='history')window.scrollTo(0,0)
    }
    bubble.append(btn)
  }
  log.append(bubble)
  while(log.childElementCount>50)log.firstElementChild.remove()
  log.scrollTop=log.scrollHeight
}
function ask(text){
  if(!text)return
  prompts.hidden=true
  message(text,'mine')
  input.value=''
  const reply=answer(text,previous,videos)
  previous=reply.intent
  message(reply.text,'reply',reply.action)
  input.focus({preventScroll:true})
}
function resetChat(){
  previous=undefined
  log.replaceChildren()
  prompts.hidden=false
  input.value=''
  message('Hi, I’m Nova. What would you like to do in JARVIS?','reply')
  input.focus({preventScroll:true})
}
function closeChat(){
  panel.close()
  launch.setAttribute('aria-expanded','false')
  launch.focus({preventScroll:true})
}
launch.onclick=()=>{
  if(panel.open)return closeChat()
  panel.showModal()
  launch.setAttribute('aria-expanded','true')
  if(!log.childElementCount)resetChat()
  else input.focus({preventScroll:true})
  log.scrollTop=log.scrollHeight
}
panel.oncancel=e=>{e.preventDefault();closeChat()}
panel.onclick=e=>{
  if(e.target!==panel)return
  const r=panel.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeChat()
}
panel.querySelector('.nova-close').onclick=closeChat
panel.querySelector('.nova-clear').onclick=resetChat
prompts.querySelectorAll('button').forEach(b=>b.onclick=()=>ask(b.textContent))
form.onsubmit=e=>{e.preventDefault();ask(input.value.trim())}
