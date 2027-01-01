'use strict'
const $ = id => document.getElementById(id)
const icons = {
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 2.8q-1 .4-1 2.2 M12 17h.01',
  folder:'M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v2M3 6v12a2 2 0 0 0 2 2h13a2 2 0 0 0 2-1.5L22 11H7l-3 8',
  film:'M3 3h18v18H3zM7 3v18M17 3v18M3 9h4m10 0h4M3 15h4m10 0h4M7 12h10',
  plus:'M5 12h14M12 5v14',
  settings:'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10 M11 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  reset:'M3 4v6h6M3 10a9 9 0 1 1 2 8',
  undo:'M9 5l-6 6 6 6M3 11h11q7 0 7 8',
  sparkles:'M10 3q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9zM19 2v6m-3-3h6m-2 11v4m-2-2h4',
  wand:'M3 19L15 7l3 3L6 22zM12 10l3 3M6 2v6M3 5h6M19 15v6m-3-3h6M20 2v4m-2-2h4',
  cpu:'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3',
  gear:'M9.5 3l.5-1h4l1 3 2 .9 3-.6 2 3.5-2.3 2.4v2l2.3 2-2 3.5-3-.6-2 .9-1 3h-4l-1-3-2-.9-3 .6-2-3.5 2.3-2v-2L2 8.8l2-3.5 3 .6L9 5z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
  timeline:'M3 4h18M3 9h8v4H3zM14 9h7v4h-7zM3 17h4v4H3zM10 17h11v4H10z',
  export:'M12 16V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  refresh:'M3 4v6h6M3 10a9 9 0 0 1 17-2M21 20v-6h-6m6 0a9 9 0 0 1-17 2',
  x:'M6 6l12 12M18 6L6 18',
  left:'M20 12H4m6-6-6 6 6 6',
  right:'M4 12h16m-6-6 6 6-6 6'
}
function icon(node, name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg')
  for (const [attr,val] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',
    'stroke-width':1.8,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':true})) svg.setAttribute(attr,val)
  const path = document.createElementNS(svg.namespaceURI,'path')
  path.setAttribute('d', icons[name])
  svg.append(path)
  node.append(svg)
}
document.querySelectorAll('[data-icon]').forEach(el => icon(el,el.dataset.icon))
function add(parent, tag, text='', cls='') {
  const el = document.createElement(tag)
  el.textContent = text
  el.className = cls
  parent.append(el)
  return el
}
function tool(parent, name, title, action) {
  const button = add(parent,'button')
  button.title = title
  button.setAttribute('aria-label',title)
  const span = add(button,'span')
  span.dataset.icon = name
  icon(span,name)
  button.onclick = action
  return button
}
async function call(path,data={}) {
  let res
  try {
    res = await fetch('/'+path,{method:'POST', headers:{'X-Key':location.pathname.slice(1),
      'Content-Type':'application/json'},body:JSON.stringify(data)})
  } catch {
    throw Error('Lost connection to Storycut. Check that the terminal is still running and reload.')
  }
  if (!res.ok) throw Error('Reopen Storycut from the terminal link.')
  const response = await res.json()
  if (response.error) throw Error(response.error)
  return response
}
const moods = {
  Cinematic:'Slow opening, rising motion, quiet ending.',
  Film:'Longer takes with a natural, steady pace.',
  Vintage:'Short, bright moments with a slower finish.'
}
const defaults = {seconds:30,style:'Cinematic',idea:'',ai:false,model:'auto'}
let style = defaults.style, selected = defaults.model, custom = false
let files = [], project = null, route = 0, orders = [], scripts = [], historyByRoute = []
let busy = true, building = false, models = [], checking = false, discovering = false
let saved = {}
try { saved = JSON.parse(sessionStorage.getItem(location.pathname)) || {} } catch {}
function brief() {
  return {seconds:$('seconds').valueAsNumber, style, idea:$('idea').value, ai:$('ai').checked, model:selected}
}
function remember() {
  try {
    const edit = project ? {route,orders,scripts,id:project.id} : {}
    // A reload during a rebuild must keep edits from the last complete result until commit.
    if (building && !project && saved.id) return
    saved = {...edit,brief:brief()}
    sessionStorage.setItem(location.pathname,JSON.stringify(saved))
  } catch {} // Allow use when browser storage is disabled.
}
function restore(b) {
  $('seconds').value = b.seconds || 30
  custom = ![15,30,60].includes(b.seconds)
  style = b.style
  $('idea').value = b.idea
  $('ai').checked = b.ai
  selected = b.model
  modelOptions()
}
function isDirty() {
  const b = brief(), base = project?.brief
  return base && (b.style!==base.style || b.idea.trim()!==base.idea.trim() || b.seconds!==base.seconds ||
    b.ai!==base.ai || (b.ai && b.model!==base.model))
}
function hasEdits() {
  return project && orders.some((order,r) => order.length!==project.boards[r].length ||
    order.some((id,j)=>id!==j) || scripts[r]!==project.scripts[r])
}
function allowReplacement() {
  return !hasEdits() || confirm('This will replace your shot and voiceover edits. Continue?')
}
function sync() {
  $('inputs').disabled = busy
  for (const id of ['pick','add','defaults']) $(id).disabled = busy
  $('files').inert = busy
  $('edit').inert = busy
  $('run').disabled = busy || !files.length || ($('ai').checked && checking)
  $('buildText').textContent = building ? 'Building cuts…' : project ? 'Rebuild 3 cuts' : 'Build 3 cuts'
  $('export').disabled = busy || !project
  $('sequence').disabled = busy || !project || orders[route].length<2
  $('working').hidden = !building
  $('edit').hidden = building
  $('results').hidden = $('routes').hidden = $('bar').hidden = !project
  $('track').hidden = !!project
  $('trackHint').textContent = files.length ? 'Build your cuts to see the shots here' : 'Your shots will appear here'
  $('check').disabled = busy || checking || discovering || !activeModel()
  $('modelChoice').disabled = busy || checking || discovering || !models.length
  $('refresh').disabled = checking || discovering
  $('model').disabled = checking || discovering || !models.length
  $('pending').textContent = !busy && isDirty() ? 'Rebuild to apply settings. Export uses the current timeline.' : ''
}
function change() {
  $('counter').textContent = $('idea').value.length+' / 800'
  $('customRow').hidden = !custom
  for (const button of $('presets').children)
    button.setAttribute('aria-pressed',custom ? button.id==='custom' : Number(button.dataset.sec)===brief().seconds)
  for (const button of $('styles').children) button.setAttribute('aria-pressed',button.dataset.style===style)
  $('mood').textContent = moods[style]
  $('aiHint').textContent = !$('ai').checked ? 'Use Ollama for shot selection and voiceover.' :
    (activeModel() || discovering ? 'Analyze frames and write scripts on this PC.' : 'Model unavailable. Recheck Ollama or use templates.')
  if (!project) ruler(brief().seconds || 30)
  sync()
  remember()
}
for (const button of $('presets').children) button.onclick = () => {
  custom = button.id==='custom'
  if (!custom) $('seconds').value = button.dataset.sec
  change()
  if (custom) $('seconds').select()
}
for (const button of $('styles').children) button.onclick = () => {style=button.dataset.style; change()}
for (const id of ['seconds','idea','ai']) $(id).oninput = change
$('defaults').onclick = () => {restore(defaults); change()}
$('guide').onclick = () => $('help').showModal()
$('manage').onclick = $('connection').onclick = () => $('modelPanel').showModal()
document.querySelectorAll('.close').forEach(btn => btn.onclick=()=>btn.closest('dialog').close())

// Ollama is optional. Discovery never blocks footage import or a template build.
function activeModel() {
  return selected==='auto' ? models[0] : models.find(m=>m.name===selected)
}
function modelOptions() {
  for (const id of ['model','modelChoice']) {
    const select = $(id)
    const auto = models.length ? 'Auto · '+models[0].name : 'Auto-detect'
    select.replaceChildren(new Option(auto,'auto'))
    for (const m of models) select.add(new Option(m.name+(m.running?' · loaded':''),m.name))
    if (selected!=='auto' && !activeModel()) select.add(new Option(selected+' · unavailable',selected))
    select.value = selected
  }
}
function modelInfo(text,good=false) {
  $('modelInfo').textContent = text
  $('modelInfo').classList.toggle('good',good)
}
function describe() {
  const m = activeModel()
  if (m) modelInfo(m.name+(m.running?' is loaded.':' is installed. First load can take a few minutes.'),true)
  else modelInfo(models.length?'Selected model unavailable. Choose another model.':'No local vision models found. Install one in Ollama, then refresh.')
}
async function discover() {
  discovering = true
  sync()
  modelInfo('Checking installed vision models…')
  $('status').textContent = 'Checking Ollama'
  $('connection').className = 'plain'
  try {
    models = (await call('models')).models
    $('status').textContent = models.length ? 'Ollama connected' : 'No vision model'
    $('connection').classList.add(models.length?'online':'offline')
    describe()
  } catch (err) {
    models = []
    $('status').textContent = 'Ollama offline'
    $('connection').classList.add('offline')
    modelInfo(err.message)
  } finally {
    discovering = false
    modelOptions()
    change()
  }
}
for (const id of ['model','modelChoice']) $(id).onchange = event => {
  selected = event.target.value
  $('ai').checked = true
  modelOptions()
  describe()
  change()
}
$('refresh').onclick = discover
$('check').onclick = async () => {
  checking = true
  sync()
  modelInfo('Testing a sample image. The first load can take a few minutes…')
  try {
    const {name} = await call('check',{model:selected})
    modelInfo('Vision test passed · '+name,true)
  } catch (err) { modelInfo(err.message) }
  finally { checking=false; sync() }
}

function clock(seconds) {
  const n = Math.max(0,Math.round(seconds))
  const parts = [Math.floor(n/60)%60,n%60]
  if (n>=3600) parts.unshift(Math.floor(n/3600))
  return parts.map(x=>String(x).padStart(2,'0')).join(':')
}
function ruler(seconds) {
  $('target').textContent = clock(seconds)
  const ticks = $('ticks')
  ticks.replaceChildren()
  const steps = [6,5,4,3,2,1].find(n=>seconds%n===0 && (n>=3 || seconds<=2)) || 4
  for (let i=0; i<=steps; i++) {
    const time = seconds*i/steps
    add(ticks,'span',Number.isInteger(time) || seconds>=60 ? clock(time) : Number(time.toFixed(2))+'s')
  }
}
let binVersion = 0
function showFiles(names) {
  files = names
  $('bin').hidden = !files.length
  $('empty').hidden = !!files.length
  $('count').textContent = files.length+(files.length===1?' clip':' clips')
  $('files').replaceChildren()
  const version = ++binVersion
  const boxes = files.map((name,index) => {
    const el = add($('files'),'div','','clip')
    const box = add(el,'div','Loading…')
    add(el,'p',name).title = name
    tool(el,'x','Remove '+name,()=>selectFiles('remove',{index}))
    return box
  })
  async function previews(first) {
    for (let index=first; index<boxes.length && version===binVersion; index+=3) {
      const box = boxes[index]
      try {
        const {thumb,seconds} = await call('preview',{index})
        box.replaceChildren()
        const img = add(box,'img')
        img.alt = ''
        img.src = 'data:image/jpeg;base64,'+thumb
        if (seconds) add(box.parentElement,'small',clock(seconds))
      } catch { box.textContent = 'Preview unavailable' }
    }
  }
  for (let i=0; i<3; i++) previews(i)
}
async function selectFiles(endpoint,data) {
  if (busy || !allowReplacement()) return
  $('message').textContent = ''
  busy=true
  sync()
  let error = ''
  try {
    const names = await call(endpoint,data)
    if (names.length!==files.length) {
      project = null
      orders = scripts = []
      $('saved').textContent = ''
      $('duration').textContent = '00:00'
      $('shotCount').textContent = ''
      showFiles(names)
      ruler(brief().seconds || 30)
      remember()
    }
  } catch (e) { error=e.message }
  finally { busy=false; sync(); if(error) $('message').textContent=error }
}
$('pick').onclick = $('add').onclick = () => selectFiles('pick')

function loadProject(result,draft) {
  project = result
  const restoreEdits = draft?.id===result.id
  orders = restoreEdits ? draft.orders : result.boards.map(board=>board.map((_,index)=>index))
  scripts = restoreEdits ? draft.scripts : [...result.scripts]
  historyByRoute = orders.map(()=>[])
  $('routes').replaceChildren()
  project.routes.forEach((name,index)=>{
    const button = add($('routes'),'button',name)
    button.onclick = () => showRoute(index)
  })
  $('tip').textContent = project.tip
  showRoute(restoreEdits ? draft.route : 0)
}
function showRoute(index) {
  route = index
  Array.from($('routes').children).forEach((el,i)=>el.setAttribute('aria-pressed',i===route))
  $('script').value = scripts[route]
  $('scriptSource').textContent = project.script_ai[route] ? project.model : 'Template'
  $('film').scrollLeft = 0
  draw()
}
function total() {
  return orders[route].reduce((sum,id)=>sum+project.boards[route][id].length,0)/30
}
function readTime() {
  const n = scripts[route].trim().split(/\s+/).filter(Boolean).length
  $('reading').textContent = n ? n+' words · about '+Math.ceil(n/2.3)+'s spoken'+(n/2.3>total()?' · Trim to fit':'') : 'Subtitles off'
}
$('script').oninput = () => {
  scripts[route] = $('script').value
  $('saved').textContent = ''
  readTime()
  remember()
}
function setOrder(next,focus,record=true) {
  if (record) {
    const stack = historyByRoute[route]
    stack.push(orders[route])
    if (stack.length>50) stack.shift()
  }
  orders[route] = next
  draw()
  if (focus!==undefined) {
    const node = $('film').children[Math.min(focus,next.length-1)]
    node.focus({preventScroll:true})
    node.scrollIntoView({block:'nearest',inline:'nearest'})
  }
}
function move(from,to) {
  const next = [...orders[route]]
  if (from===to || from<0 || from>=next.length) return
  const [id] = next.splice(from,1)
  if (to!==null) next.splice(to,0,id)
  setOrder(next,to??from)
}
$('undo').onclick = () => setOrder(historyByRoute[route].pop(),undefined,false)
$('reset').onclick = () => setOrder(project.boards[route].map((_,id)=>id))
function draw() {
  const film = $('film'), order = orders[route], length = total()
  const scroll = film.scrollLeft
  $('saved').textContent = ''
  $('warning').textContent = [...project.warnings,...(length<project.seconds ?
    ['Below target. Add more footage or restore removed shots.']:[])].join('\n')
  $('duration').textContent = length.toFixed(2)+'s'
  $('shotCount').textContent = order.length+(order.length===1?' shot':' shots')+
    (project.ai?' · '+project.model:' · Visual analysis')
  $('undo').disabled = !historyByRoute[route].length
  $('reset').disabled = order.length===project.boards[route].length && order.every((id,j)=>id===j)
  $('sequence').disabled = busy || order.length<2
  $('sequence').title = order.length<2 ? 'Keep at least two shots to get ideas' : 'Ask ChatGPT or Claude for alternative orders'
  film.replaceChildren()
  $('bar').replaceChildren()
  ruler(length)
  $('target').textContent = project.seconds+'s target'
  let elapsed = 0, dragIndex = null
  order.forEach((id,j)=>{
    const shot = project.boards[route][id]
    const el = add(film,'article','','shot')
    el.tabIndex = -1
    el.draggable = true
    el.ondragstart = event => {
      dragIndex = j
      event.dataTransfer.effectAllowed = 'move'
      event.dataTransfer.setData('text/plain', String(j))
    }
    el.ondragend = () => {dragIndex=null}
    el.ondragover = event => {
      if (dragIndex===null) return
      event.preventDefault()
      el.classList.add('over')
    }
    el.ondragleave = () => el.classList.remove('over')
    el.ondrop = event => {
      event.preventDefault()
      el.classList.remove('over')
      if (dragIndex!==null) move(dragIndex,j)
    }
    const img = add(el,'img')
    img.src = 'data:image/jpeg;base64,'+shot.thumb
    img.alt = shot.label
    img.draggable = false
    add(el,'strong',(j+1)+'. '+shot.name).title = shot.name+' · Source in '+shot.start+'s'
    add(el,'small',(elapsed/30).toFixed(2)+'s · '+(shot.length/30).toFixed(2)+'s long')
    elapsed+=shot.length
    add(el,'p',shot.label)
    const controls = add(el,'div','','row')
    tool(controls,'left','Move shot '+(j+1)+' earlier',()=>move(j,j-1)).disabled = j===0
    tool(controls,'right','Move shot '+(j+1)+' later',()=>move(j,j+1)).disabled = j===order.length-1
    tool(controls,'x','Remove shot '+(j+1),()=>move(j,null)).disabled = order.length===1
    add($('bar'),'i').style.flex = shot.length
  })
  film.scrollLeft = scroll
  readTime()
  remember()
}
async function build(resume=false) {
  busy = building = true
  $('message').textContent = ''
  $('saved').textContent = ''
  $('progress').textContent = 'Preparing footage…'
  $('cancel').disabled = false
  sync()
  $('timeline').scrollIntoView({block:'nearest'})
  let message = ''
  try {
    if (!resume) await call('run',brief())
    while (true) {
      await new Promise(resolve=>setTimeout(resolve,450))
      const status = await call('status')
      if (status.status==='busy') {
        $('progress').textContent = status.message
        continue
      }
      message = status.message
      if (status.result && status.result.id!==project?.id) loadProject(status.result,saved)
      break
    }
  } catch (e) { message=e.message }
  finally {
    building = busy = false
    sync()
    if (message) $('message').textContent = message
    if (project && !message) $('timeline').scrollIntoView({block:'start'})
  }
}
$('settings').onsubmit = event => {
  event.preventDefault()
  if (!$('run').disabled && allowReplacement()) build()
}
document.addEventListener('keydown',event=>{
  if (event.ctrlKey && event.key==='Enter' && !document.querySelector('dialog[open]')) {
    event.preventDefault()
    if (!$('run').disabled) $('settings').requestSubmit()
  }
})
$('cancel').onclick = async () => {
  $('cancel').disabled = true
  try { await call('cancel') }
  catch (e) { $('progress').textContent=e.message }
}
$('export').onclick = async () => {
  busy = true
  sync()
  try {
    const result = await call('export',{id:project.id,route,order:orders[route],script:scripts[route]})
    $('saved').textContent = result.folder ? 'Saved to '+result.folder+'\nIn Resolve, choose File → Import → Timeline and open Rough cut.fcpxml.' : ''
  } catch (e) { $('saved').textContent=e.message }
  finally { busy=false; sync() }
}
async function init() {
  sync()
  try {
    const status = await call('status')
    building = status.status==='busy'
    restore(saved.brief || status.brief || status.result?.brief || defaults)
    showFiles(status.files)
    if (status.result) loadProject(status.result,saved)
    busy = false
    change()
    discover()
    if (status.status==='busy') build(true)
    else if (status.status==='error') $('message').textContent = status.message
  } catch (e) { $('message').textContent = e.message }
}
// Suggestions are a separate, explicit action. Building a cut never calls a cloud API.
let advice = null
function advicePayload(action) {
  return {action,id:project.id,route,order:orders[route],brief:$('sequenceBrief').value}
}
function adviceMode(api) {
  $('apiOptions').hidden = !api
  $('pasteOptions').hidden = $('chatOptions').hidden = api
  $('chatMode').setAttribute('aria-pressed',!api)
  $('apiMode').setAttribute('aria-pressed',api)
  const provider = $('provider').value
  const config = advice.providers[provider]
  $('apiHint').textContent = config.configured
    ? config.model+' · '+config.variable+' detected. API charges may apply.'
    : 'Set '+config.variable+' in your environment and restart Storycut, or choose Use a chat.'
  $('getIdeas').disabled = api && !config.configured
  $('getIdeas').textContent = api ? 'Send prompt to '+(provider==='openai'?'OpenAI':'Anthropic') : 'Preview ideas'
  $('sequenceStatus').textContent = ''
}
$('chatMode').onclick = () => adviceMode(false)
$('apiMode').onclick = $('provider').onchange = () => adviceMode(true)
$('adviser').onclose = () => { advice=null }
function setupAdvice(setup) {
  $('sequenceSetup').hidden = !setup
  $('suggestions').hidden = $('backToPrompt').hidden = setup
  $('sequenceStatus').textContent = ''
  $('adviser').scrollTop = 0
}
$('backToPrompt').onclick = () => setupAdvice(true)
$('sequence').onclick = async () => {
  const current = advice = {}
  $('adviser').showModal()
  setupAdvice(true)
  $('sequenceSetup').inert = true
  $('sequenceBrief').value = $('idea').value
  $('sequenceStatus').textContent = ''
  $('sequenceReply').value = ''
  $('copyPrompt').textContent = 'Copy prompt'
  $('promptDetails').open = false
  $('sequenceContext').textContent = 'Preparing shot descriptions…'
  try {
    const preview = await call('sequence',advicePayload('preview'))
    if (current!==advice) return
    current.providers = preview.providers
    current.groups = preview.groups
    $('promptText').value = preview.prompt
    const count = orders[route].length
    const size = preview.groups.length
    $('sequenceContext').textContent = project.routes[route]+' · '+count+' shots'+
      (size<count ? ' grouped into '+size+' beats. Shots within each beat stay together.' : '')+
      (project.ai ? ' · Local vision descriptions' : ' · Light and motion descriptions')
    adviceMode(false)
    $('sequenceSetup').inert = false
  } catch (e) {
    if (current===advice) {
      $('sequenceSetup').hidden = true
      $('sequenceContext').textContent = e.message
    }
  }
}
$('sequenceBrief').oninput = () => {
  $('copyPrompt').textContent = 'Copy prompt'
  $('promptText').value = ''
  $('promptDetails').open = false
  $('sequenceStatus').textContent = ''
}
async function refreshPrompt() {
  if ($('promptText').value) return $('promptText').value
  const current = advice, payload = advicePayload('preview')
  const preview = await call('sequence',payload)
  if (current!==advice || payload.brief!==$('sequenceBrief').value) return ''
  $('promptText').value = preview.prompt
  return preview.prompt
}
$('promptDetails').ontoggle = async () => {
  if (!$('promptDetails').open) return
  try { await refreshPrompt() }
  catch (e) { $('sequenceStatus').textContent=e.message }
}
$('copyPrompt').onclick = async () => {
  try {
    const text = await refreshPrompt()
    if (!text) return
    await navigator.clipboard.writeText(text)
    $('copyPrompt').textContent = 'Copied · Paste in chat'
  } catch (e) {
    $('promptDetails').open = true
    $('promptText').select()
    $('sequenceStatus').textContent = $('promptText').value ? 'Press Ctrl + C to copy the selected prompt.' : e.message
  }
}
function previewIdeas(ideas) {
  const list = $('suggestions')
  list.replaceChildren()
  add(list,'p','Choose an order to apply. Shot lengths and voiceover stay unchanged. Check the narration afterward or use Undo.')
  for (const idea of ideas) {
    const item = add(list,'article')
    add(item,'strong',idea.title)
    add(item,'p',idea.reason)
    const strip = add(item,'div','','previewStrip')
    for (const n of idea.beats) {
      const beat = add(strip,'div')
      const ids = advice.groups[n-1]
      const shot = project.boards[route][ids[0]]
      const img = add(beat,'img')
      img.src = 'data:image/jpeg;base64,'+shot.thumb
      img.alt = shot.label
      beat.title = shot.label
      add(beat,'span',String(n))
    }
    const apply = add(item,'button','Apply order')
    apply.onclick = () => {
      setOrder(idea.order,0)
      $('adviser').close()
      $('film').scrollLeft = 0
      $('saved').textContent = 'Applied “'+idea.title+'”. Review the voiceover or use Undo to restore the previous order.'
    }
  }
  setupAdvice(false)
}
$('getIdeas').onclick = async () => {
  const current = advice
  const api = !$('apiOptions').hidden
  const payload = advicePayload(api?'api':'parse')
  if (api) payload.provider = $('provider').value
  else payload.reply = $('sequenceReply').value
  $('sequenceSetup').inert = true
  $('sequenceStatus').textContent = api ? 'Waiting for sequencing ideas…' : 'Checking the proposed orders…'
  $('sequenceStatus').scrollIntoView({block:'nearest'})
  try {
    const result = await call('sequence',payload)
    if (current===advice) previewIdeas(result.ideas)
  } catch (err) {
    if (current===advice) {
      $('sequenceStatus').textContent = err.message
      $('sequenceStatus').scrollIntoView({block:'nearest'})
    }
  } finally {
    if (current===advice) $('sequenceSetup').inert = false
  }
}
init()
