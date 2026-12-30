import {createDraft} from './draft.js'
import {icon} from './icons.js'
import {adjustments, autoLight, buildControls, clamp, defaults, histogram, looks, recipe, sync} from './adjust.js'
import {cropOverlay, cropTools, original, size} from './crop.js'

const el = id => document.getElementById(id)
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b)
const photos = []
const picture = el('picture')
const stage = el('stage')
const before = el('before')
const result = el('result')
let photo, tab = 'adjust', comparing = false, holding = false, copy
let zoom = 1, panX = 0, panY = 0
let messageTimer, renderTimer, running = false, dirty = false, version = 0
let importing = 0
let scrubbing = false, draft, frame = 0
const isMac = /Mac/.test(navigator.platform)

function notify(text) {
  el('notice').textContent = text
  el('notice').hidden = false
  clearTimeout(messageTimer)
  messageTimer = setTimeout(() => {el('notice').hidden = true}, 4500)
}

function progress(text='') {
  el('progress').textContent = importing ? 'Opening photos…' : text
  el('progress').hidden = !el('progress').textContent
}

async function request(operation, file, options) {
  const headers = {'Content-Type':'application/octet-stream'}
  if (options) headers['X-Edit'] = JSON.stringify(options)
  const response = await fetch('/api/'+operation, {method:'POST', body:file, headers})
  if (!response.ok) {
    const json = await response.json().catch(() => ({}))
    throw Error(json.error || 'Could not process this file ('+response.status+')')
  }
  return response
}

function thumbnail(source, width) {
  const canvas = document.createElement('canvas')
  const scale = Math.min(1,width/Math.max(source.width,source.height))
  canvas.width = Math.max(1,Math.round(scale*source.width))
  canvas.height = Math.max(1,Math.round(scale*source.height))
  const ctx = canvas.getContext('2d')
  ctx.imageSmoothingQuality='high'
  ctx.drawImage(source,0,0,canvas.width,canvas.height)
  return canvas
}

async function add(file, sample=false) {
  if (file.size > 128*1024*1024) throw Error('File exceeds 128 MiB')
  const response = await request('open',file)
  const preview = await response.blob()
  const image = await createImageBitmap(preview)
  const thumb = thumbnail(image,240)
  const item = {file,sample,preview,image,thumb,width:+response.headers.get('X-Width'),
    height:+response.headers.get('X-Height'), kind:response.headers.get('X-Kind'),
    state:structuredClone(defaults),history:[structuredClone(defaults)],index:0}
  const card = document.createElement('div')
  card.className = 'thumb'
  card.tabIndex = 0
  card.role = 'button'
  card.title = file.name
  card.setAttribute('aria-label',file.name)
  const pic = new Image()
  pic.alt = file.name
  pic.src = thumb.toDataURL('image/jpeg',.9)
  const remove = document.createElement('button')
  remove.append(icon('close'))
  remove.title = 'Close '+file.name
  remove.setAttribute('aria-label',remove.title)
  remove.onclick = e => {
    e.stopPropagation()
    const index = photos.indexOf(item)
    photos.splice(index,1)
    card.remove()
    item.image.close()
    if (item === photo) select(photos[Math.min(index,photos.length-1)])
  }
  card.append(pic,remove)
  card.onclick = () => select(item)
  card.onkeydown = e => {if(e.target === card && ['Enter',' '].includes(e.key)) select(item)}
  item.card = card
  el('strip').append(card)
  photos.push(item)
  return item
}

async function openFiles(files) {
  importing++
  progress()
  let selected = false
  const errors = []
  for (const file of files) {
    try {
      const item = await add(file)
      if (!selected) {
        select(item)
        selected = true
      }
    } catch (error) {
      errors.push(file.name+': '+error.message)
    }
  }
  importing--
  progress()
  if (errors.length) notify(errors[0]+(errors.length>1 ? ' and '+(errors.length-1)+' more files failed.' : ''))
}

async function samples() {
  for (const slug of ['mirror','fields','petals','blossom']) {
    const response = await fetch('/'+slug+'.jpg')
    if (!response.ok) continue
    const sample = new File([await response.blob()], slug[0].toUpperCase()+slug.slice(1)+'.jpg')
    const item = await add(sample,true)
    if (!photo) select(item)
  }
}

function select(item) {
  if (photo === item && item) return
  photo = item
  scrubbing = false
  draft = null
  cancelAnimationFrame(frame)
  frame = 0
  if (item) item.renderKey = null
  version++
  dirty = false
  clearTimeout(renderTimer)
  renderTimer = 0
  for (const pic of photos) {
    pic.card.classList.toggle('active',pic===item)
    pic.card.setAttribute('aria-pressed',String(pic===item))
  }
  el('picture').hidden = !item
  el('empty').hidden = !!item
  el('export').disabled = !item
  el('filename').textContent = item?.file.name || ''
  el('kind').textContent = item ? (item.sample ? 'Sample' : item.kind) : ''
  el('dimensions').textContent = item ? item.width+' × '+item.height : ''
  el('compare').disabled = !item
  document.querySelector('aside').inert = !item
  if (!item) {
    el('histogram').getContext('2d').clearRect(0,0,512,136)
    sync(defaults)
    buttons()
    return
  }
  item.card.scrollIntoView({block:'nearest',inline:'nearest'})
  el('ratio').value = '0'
  resetZoom()
  show(item.image)
  update(true)
  if (tab==='presets' && photo) presetCards()
}

function buttons() {
  el('undo').disabled = !photo || photo.index === 0
  el('redo').disabled = !photo || photo.index >= photo.history.length-1
  el('reset').disabled = !photo || same(photo.state,defaults)
  photo?.card.classList.toggle('modified', !el('reset').disabled)
}

el('groups').addEventListener('pointerdown', e => {
  if (e.target.type === 'range' || e.target.id === 'curve') scrubbing = true
})
function finishDrag() {
  if (!scrubbing) return
  scrubbing = false
  draft = null
  if (photo) update()
}
window.addEventListener('pointerup', finishDrag)
window.addEventListener('pointercancel', finishDrag)
window.addEventListener('blur', finishDrag)

function commit() {
  if (!photo || same(photo.history[photo.index],photo.state)) return
  photo.history.splice(photo.index+1)
  photo.history.push(structuredClone(photo.state))
  if (photo.history.length>100) photo.history.shift()
  photo.index = photo.history.length-1
  buttons()
}

function move(step) {
  if (!photo || !photo.history[photo.index+step]) return
  photo.index += step
  photo.state = structuredClone(photo.history[photo.index])
  el('ratio').value = '0'
  update(true)
}

function edit(changes) {
  if (!photo) return
  if (changes.point) {
    const [i,y] = changes.point
    photo.state.curve[i]=y
  } else {
    Object.assign(photo.state,structuredClone(changes))
  }
  const geometry = 'rotation' in changes || 'mirror' in changes || 'crop' in changes
  if (geometry) update(true)
  else if (!frame) frame=requestAnimationFrame(() => {
    frame=0
    if (photo) update(false,true)
  })
}

function apply(changes) {
  edit(changes)
  commit()
}

function show(bitmap) {
  result.width = bitmap.width
  result.height = bitmap.height
  result.getContext('2d').drawImage(bitmap,0,0)
  histogram(result)
  fit()
}

function update(geometry=false, live=false) {
  cancelAnimationFrame(frame)
  frame = 0
  version++
  const crop = tab==='crop'
  if (geometry) {
    draft = null
    original(before,photo.image,photo.state,crop)
    if (crop) cropOverlay(photo)
    el('dimensions').textContent = size(photo).join(' × ')
  }
  sync(photo.state)
  buttons()
  clearTimeout(renderTimer)
  renderTimer = 0
  const native = {...photo.state,crop:crop ? defaults.crop : photo.state.crop}
  if (same(adjustments(native),adjustments(defaults))) {
    dirty=false
    photo.renderKey=null
    show(before)
    progress()
    return
  }
  if (geometry && (result.width !== before.width || result.height !== before.height)) show(before)
  if (geometry && crop && photo.renderKey===JSON.stringify(native)) {fit();return}
  if (live) {
    draft ??= createDraft(before)
    show(draft(recipe(native)))
    photo.renderKey = null
  }
  dirty = !scrubbing
  if (dirty) renderTimer=setTimeout(refresh, live ? 110 : 0)
}

async function refresh() {
  renderTimer = 0
  if (running || !photo || !dirty) return
  const tag = version
  const state = structuredClone(photo.state)
  if (tab==='crop') state.crop=defaults.crop
  const key = JSON.stringify(state)
  dirty = false
  running = true
  const timer=setTimeout(()=>{if (version===tag) progress('Rendering…')},230)
  try {
    const response=await request('preview',photo.preview,{edits:recipe(state)})
    const image=await createImageBitmap(await response.blob())
    if (version===tag) {
      draft = null
      show(image)
      photo.renderKey=key
    }
    image.close()
  } catch (e) {
    if (tag===version) notify(e.message)
  } finally {
    running=false
    clearTimeout(timer)
    progress()
    if (dirty && !renderTimer) refresh()
  }
}

function fit() {
  if (!photo || !result.width) return
  const s = Math.min(stage.clientWidth/result.width,stage.clientHeight/result.height)*zoom
  const w=result.width*s, h=result.height*s
  const dx=Math.max(0,(w-stage.clientWidth)/2),dy=Math.max(0,(h-stage.clientHeight)/2)
  panX=clamp(panX,-dx,dx)
  panY=clamp(panY,-dy,dy)
  Object.assign(picture.style,{width:w+'px',height:h+'px',
    left:(stage.clientWidth-w)/2+panX+'px',top:(stage.clientHeight-h)/2+panY+'px',
    cursor:zoom>1?'grab':'default'})
  el('fit').textContent = zoom===1 ? 'Fit' : Math.round(zoom*100)+'%'
  el('out').disabled=zoom===1
  el('in').disabled=zoom>=8
}

function resetZoom() {
  zoom=1
  panX=panY=0
  fit()
}

function magnify(factor) {
  if (!photo || tab==='crop') return
  zoom=clamp(zoom*factor,1,8)
  fit()
}

let drag
stage.onpointerdown = e => {
  if (zoom===1 || e.target!==el('result')) return
  stage.setPointerCapture(e.pointerId)
  drag=[panX-e.clientX,panY-e.clientY]
}
stage.onpointermove = e => {
  if (!drag) return
  panX=drag[0]+e.clientX
  panY=drag[1]+e.clientY
  fit()
}
stage.onlostpointercapture = () => {drag=null}
stage.onwheel=e => {e.preventDefault();magnify(e.deltaY>0 ? .85 : 1/.85)}
stage.ondblclick=e => {
  if (e.target===result) zoom===1 ? magnify(2) : resetZoom()
}
new ResizeObserver(fit).observe(stage)
el('fit').onclick=resetZoom
el('out').onclick=()=>magnify(.8)
el('in').onclick=()=>magnify(1.25)

function compare() {
  el('compare').setAttribute('aria-pressed',String(comparing))
  el('divider').hidden = !comparing || holding
  before.hidden=!holding && !comparing
  el('original').setAttribute('aria-pressed',String(holding))
  const split = el('split').value+'%'
  before.style.clipPath=holding?'none':'inset(0 calc(100% - '+split+') 0 0)'
  el('divider').style.setProperty('--position',split)
}

function hold(on) {
  holding=on
  compare()
}

el('split').oninput=compare
el('compare').onclick=() => {
  if (tab==='crop') switchTab('adjust')
  comparing=!comparing
  compare()
}
el('original').onpointerdown=e=>{
  el('original').setPointerCapture(e.pointerId)
  hold(true)
}
el('original').onlostpointercapture=()=>hold(false)
window.addEventListener('blur',()=>hold(false))
el('fullscreen').onclick=async()=>{
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await el('workspace').requestFullscreen()
  } catch {notify('This browser cannot enter full screen.')}
}

function switchTab(name) {
  const cropping = tab==='crop' || name==='crop'
  tab=name
  for (const button of document.querySelectorAll('[data-tab]')) {
    const active=button.dataset.tab===tab
    button.setAttribute('aria-pressed',String(active))
    el(button.dataset.tab).hidden=!active
  }
  el('panels').scrollTop=0
  el('selection').hidden=tab!=='crop'
  if (cropping && photo) {
    comparing=false
    compare()
    resetZoom()
    update(true)
  }
  if (tab==='presets' && photo) presetCards()
}

for (const button of document.querySelectorAll('[data-tab]')) {
  button.onclick=()=>switchTab(button.dataset.tab)
}
el('applyCrop').onclick=()=>switchTab('adjust')
el('undo').onclick=()=>move(-1)
el('redo').onclick=()=>move(1)
el('reset').onclick=()=>{
  el('ratio').value='0'
  apply(defaults)
  resetZoom()
}
el('auto').onclick=()=>apply(autoLight(photo.image))
buildControls(edit,commit)
cropTools(()=>photo,edit,commit)
sync(defaults)

let saved = []
try {saved=JSON.parse(localStorage.getItem('digikam.presets') || '[]')} catch {}

function persist() {
  try {localStorage.setItem('digikam.presets',JSON.stringify(saved))}
  catch {notify('Browser storage unavailable. Presets will last for this session.')}
}

function presetCards() {
  const item = photo
  const base = adjustments(defaults)
  const root = el('looks')
  root.replaceChildren()
  for (const [label, values] of Object.entries(looks)) {
    const button=document.createElement('button')
    const img=new Image()
    const span=document.createElement('span')
    span.textContent=label
    img.alt=''
    img.src=item.card.querySelector('img').src
    button.className='look'
    button.append(img,span)
    const settings = {...base,...values}
    button.classList.toggle('active',same(adjustments(item.state),settings))
    button.onclick=()=>{
      apply(settings)
      for (const child of root.children) child.classList.toggle('active',child===button)
    }
    root.append(button)
    const preview = thumbnail(item.thumb,160)
    preview.toBlob(async blob=>{
      if (!button.isConnected) return
      try {
        const res=await request('preview',blob,{edits:recipe({...defaults,...settings})})
        const bitmap=await createImageBitmap(await res.blob())
        img.src=thumbnail(bitmap,160).toDataURL()
        bitmap.close()
      } catch(e) {notify(e.message)}
    })
  }
  customCards()
}

function customCards() {
  el('custom').replaceChildren()
  saved.forEach(({name,values},index)=>{
    const row=document.createElement('div')
    row.className='row'
    const use=document.createElement('button')
    use.textContent=name
    use.onclick=()=>apply(values)
    const remove=document.createElement('button')
    remove.title='Delete '+name
    remove.append(icon('close'))
    remove.onclick=()=>{
      saved.splice(index,1)
      persist()
      customCards()
    }
    row.append(use,remove)
    el('custom').append(row)
  })
}

el('copy').onclick=()=>{
  copy=structuredClone(adjustments(photo.state))
  el('paste').disabled=false
  notify('Adjustments copied')
}
el('paste').onclick=()=>apply(copy)
el('save').onclick=()=>{
  el('presetName').value=''
  el('presetDialog').showModal()
}
el('presetForm').onsubmit=e=>{
  e.preventDefault()
  const name=el('presetName').value.trim()
  if (!name) return
  saved.unshift({name,values:structuredClone(adjustments(photo.state))})
  persist()
  customCards()
  el('presetDialog').close()
}

function exportInfo() {
  const [w,h]=size(photo)
  const max=Number(el('edge').value)
  const factor=max ? Math.min(1,max/Math.max(w,h)) : 1
  el('exportSize').textContent=[w,h].map(n=>Math.max(1,Math.round(n*factor))).join(' × ')+' px  ·  sRGB'
  el('qLabel').hidden=el('format').value==='png'
  el('qValue').textContent=el('quality').value
  el('quality').style.setProperty('--pos',(el('quality').value-40)/.6+'%')
  el('quality').style.setProperty('--base','0%')
}

for(const dialog of document.querySelectorAll('dialog')) {
  dialog.querySelector('button[type=button]').onclick=()=>dialog.close()
}

el('export').onclick=()=>{
  if (!photo) return
  el('name').value=(photo.file.name.replace(/\.[^.]+$/,'').slice(0,140) || 'photo')+'-edited'
  el('edge').value=''
  el('exportError').textContent=''
  exportInfo()
  el('exportDialog').showModal()
}

el('exportForm').oninput=exportInfo
el('exportForm').onsubmit=async e=>{
  e.preventDefault()
  const download=el('download')
  if (download.disabled) return
  const format=el('format').value
  const filename=el('name').value+(format==='jpeg'?'.jpg':'.png')
  const item=photo
  const state=structuredClone(item.state)
  const button=download.querySelector('span')
  const label=button.textContent
  download.disabled=true
  button.textContent='Rendering…'
  el('exportError').textContent=''
  try {
    const response=await request('export',item.file,{edits:recipe(state),format,
      edge:Number(el('edge').value),quality:Number(el('quality').value)})
    const url=URL.createObjectURL(await response.blob())
    const anchor=document.createElement('a')
    anchor.href=url
    anchor.download=filename
    anchor.click()
    item.exported=state
    setTimeout(()=>URL.revokeObjectURL(url),30000)
    el('exportDialog').close()
    notify('Exported '+filename)
  } catch(error) {
    el('exportError').textContent=error.message
    if (!el('exportDialog').open) notify(error.message)
  } finally {
    button.textContent=label
    download.disabled=false
  }
}

for (const id of ['add','open','empty']) el(id).onclick=()=>el('files').click()
el('files').onchange=e=>{
  const files=Array.from(e.target.files)
  e.target.value=''
  if (files.length) openFiles(files)
}
window.addEventListener('dragover',event=>{
  event.preventDefault()
  if(event.dataTransfer.types.includes('Files')) el('drop').hidden=false
})
window.addEventListener('dragleave',event=>{if(!event.relatedTarget) el('drop').hidden=true})
window.addEventListener('drop',event=>{
  event.preventDefault()
  el('drop').hidden=true
  if (event.dataTransfer.files.length) openFiles(Array.from(event.dataTransfer.files))
})

window.addEventListener('keydown',event=>{
  if (document.querySelector('dialog[open]') || ['INPUT','SELECT','TEXTAREA'].includes(event.target.tagName)) return
  const key = event.key.toLowerCase()
  const mod = isMac ? event.metaKey : event.ctrlKey
  if (mod && key==='o') {event.preventDefault();el('files').click();return}
  if (!photo) return
  if (mod && (key==='z' || key==='y')) {
    event.preventDefault()
    move(key==='y'||event.shiftKey ? 1 : -1)
  } else if (!mod && key===' ' && event.target.tagName!=='BUTTON') {
    event.preventDefault()
    hold(true)
  } else if (!mod && !event.repeat) {
    if (key==='c') el('compare').click()
    if (key==='f') el('fullscreen').click()
    if (key==='escape') {
      if(tab==='crop') switchTab('adjust')
      else if(comparing) el('compare').click()
      else resetZoom()
    }
    if (key==='arrowright' || key==='arrowleft') {
      const step=key==='arrowright'?1:-1
      select(photos[(photos.indexOf(photo)+step+photos.length)%photos.length])
    }
  }
})
window.addEventListener('keyup',e=>{if(e.key===' ') hold(false)})
window.addEventListener('beforeunload',e=>{
  if (photos.some(p=>!same(p.state,defaults) && !same(p.state,p.exported))) {
    e.preventDefault()
    e.returnValue=true
  }
})

select(undefined)
switchTab('adjust')
compare()
samples().catch(e=>{notify(e.message);el('empty').hidden=!!photo})
