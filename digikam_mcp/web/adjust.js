import {icon} from './icons.js'

const el = id => document.getElementById(id)
export const clamp = (x, min, max) => Math.min(max, Math.max(min, x))
const sliders = new Map()
const scales = {
  temperature: '#6199fa,#dedbe5,#ffc260',
  tint: '#89d6a1,#cdccd3,#e285dc',
  saturation: '#60626e,#ba9bdf,#fb667e',
  vibrance: '#878593,#80c5e5,#c08afb',
  hue: '#e97575,#f5de86,#6cd397,#67b3f0,#d585fa,#e97575',
  red: '#4b3e47,#f08393', green: '#31483e,#96e9a5', blue: '#333b56,#779eff'
}

const bands = {
  Red:'#fb636a', Orange:'#ff9b52', Yellow:'#f5dc74', Green:'#69ce78',
  Aqua:'#51d6c7', Blue:'#6397fc', Purple:'#b581ff', Magenta:'#eb7ace'
}
const mixerFields = Object.keys(bands).flatMap(name =>
  ['Hue','Saturation','Lightness'].map(label => [name+label, label]))

const groups = [
  ['Light', 'light', [
    ['exposure', 'Exposure', -3, 3, .05, 0],
    ['contrast', 'Contrast', -50, 100],
    ['highlights', 'Highlights'], ['shadows', 'Shadows'],
    ['whites', 'Whites'], ['blacks', 'Blacks'], ['brightness', 'Brightness', -50, 50],
  ]],
  ['Color', 'color', [
    ['temperature', 'Temperature', 2500, 10000, 50, 6500],
    ['tint', 'Tint'], ['vibrance', 'Vibrance'], ['saturation', 'Saturation'], ['hue', 'Hue'],
  ]],
  ['Color mixer', 'rgb', mixerFields],
  ['Tone curve', 'curve', []],
  ['Channel balance', 'rgb', [
    ['red', 'Red', -50, 50], ['green', 'Green', -50, 50], ['blue', 'Blue', -50, 50],
  ]],
  ['Detail', 'detail', [['sharpen', 'Sharpening', 0], ['clarity', 'Clarity'], ['denoise', 'Noise reduction', 0]]],
  ['Effects', 'effects', [['vignette', 'Vignette'], ['grain', 'Grain', 0]]]
]

export const defaults = {curve:[0,25,50,75,100], rotation:0, mirror:false, crop:[0,0,1,1]}
for (const [, , fields] of groups) {
  for (const [key, , , , , initial = 0] of fields) defaults[key] = initial
}

export function adjustments(state) {
  const {rotation, mirror, crop, ...values} = state
  return values
}

export function recipe(state) {
  const {exposure, contrast, temperature, saturation, brightness, red, green, blue, ...extra} = state
  const basic = {exposure, temperature, contrast: 1 + contrast / 100, brightness: brightness / 100,
    saturation: 1 + saturation / 100, red: 1 + red / 100, green: 1 + green / 100, blue: 1 + blue / 100}
  const mixer = Object.keys(bands).map(name =>
    ['Hue','Saturation','Lightness'].map(label => {
      const key = name+label
      const value = extra[key]
      delete extra[key]
      return value
    }))
  return {basic, mixer, ...extra}
}

export const looks = {
  'Original': {},
  'Golden': {temperature:7350, contrast:8, exposure:-.15, saturation:11, shadows:10},
  'Nordic': {temperature:5100, contrast:-8, saturation:-25, blacks:25, highlights:-20},
  'Mono': {saturation:-100, contrast:18, clarity:18, shadows:20},
  'Velvia': {vibrance:52, saturation:12, contrast:14, highlights:-28, shadows:17},
  'Faded film': {temperature:7000, curve:[9,29,53,74,97], saturation:-15, grain:14},
  'Twilight': {temperature:5000, red:17, green:-12, blue:12, saturation:15, brightness:4},
  'Soft light': {contrast:-12, shadows:20, highlights:-35, clarity:-18, vibrance:14},
}

export function histogram(source, output=el('histogram')) {
  const sample = document.createElement('canvas')
  sample.width = 300
  sample.height = 180
  const ctx = sample.getContext('2d')
  ctx.drawImage(source, 0, 0, 300, 180)
  const data = ctx.getImageData(0, 0, 300, 180).data
  const channels = Array.from({length: 3}, () => new Uint32Array(256))
  for (let i=0; i<data.length; i+=4) {
    channels[0][data[i]]++
    channels[1][data[i+1]]++
    channels[2][data[i+2]]++
  }
  const peak = Math.max(...channels.flatMap(c => [...c.slice(2,254)]), 1)
  const g = output.getContext('2d')
  const {width:w, height:h} = output
  g.clearRect(0,0,w,h)
  g.strokeStyle = '#ffffff18'
  g.lineWidth = 1.5
  for (let i=0; i<=4; i++) {
    g.beginPath()
    g.moveTo(w*i/4,0)
    g.lineTo(w*i/4,h)
    g.stroke()
  }
  g.globalCompositeOperation = 'screen'
  channels.forEach((bins, channel) => {
    g.beginPath()
    g.moveTo(0,h)
    bins.forEach((n,i) => g.lineTo(w*i/255, h - h*.97*Math.sqrt(n/peak)))
    g.lineTo(w,h)
    g.fillStyle = ['#ff42559c','#35dc949c','#467affc4'][channel]
    g.fill()
  })
  g.globalCompositeOperation = 'source-over'
}

export function autoLight(source) {
  const canvas = document.createElement('canvas')
  canvas.width = 240
  canvas.height = 160
  const ctx = canvas.getContext('2d')
  ctx.drawImage(source,0,0,240,160)
  const rgb = ctx.getImageData(0,0,240,160).data
  const luma = []
  for (let i=0; i<rgb.length; i+=4) luma.push(.2126*rgb[i]+.7152*rgb[i+1]+.0722*rgb[i+2])
  luma.sort((a,b) => a-b)
  const quantile = p => luma[Math.floor(p*luma.length)]
  const low = quantile(.05), mid = quantile(.5), high = quantile(.97)
  const ev = clamp(Math.log2(114 / Math.max(mid, 5))*.5,-.65,.85)
  return {
    exposure: Math.round(ev*20)/20, contrast: Math.round(clamp((195-high+low)*.18,-10,19)),
    shadows: Math.round(clamp((50-low)*.5,0,22)),
    highlights: Math.round(clamp((220-high)*.85,-30,0)), vibrance:12
  }
}

function drawCurve(points) {
  const canvas = el('curve')
  const ctx = canvas.getContext('2d')
  const {width:w, height:h} = canvas
  ctx.clearRect(0,0,w,h)
  ctx.lineWidth = 2
  ctx.strokeStyle = '#383940'
  ctx.beginPath()
  for (let i=0; i<=4; i++) {
    ctx.moveTo(w*i/4,0)
    ctx.lineTo(w*i/4,h)
    ctx.moveTo(0,h*i/4)
    ctx.lineTo(w,h*i/4)
  }
  ctx.moveTo(0,h)
  ctx.lineTo(w,0)
  ctx.stroke()
  ctx.lineWidth = 4
  ctx.strokeStyle = '#b8a4ff'
  ctx.fillStyle = 'white'
  ctx.beginPath()
  points.forEach((p,i) => ctx.lineTo(i*w/4, (100-p)*h/100))
  ctx.stroke()
  points.forEach((p,i) => {
    ctx.beginPath()
    ctx.arc(i*w/4, (100-p)*h/100, 8, 0, 2*Math.PI)
    ctx.fill()
  })
}

export function sync(state) {
  for (const [key, {row, range, number}] of sliders) {
    const value = state[key]
    row.classList.toggle('changed', value !== defaults[key])
    range.value = value
    range.style.setProperty('--pos', 100*(value-range.min)/(range.max-range.min)+'%')
    if (number !== document.activeElement) number.value = format(key,value)
  }
  drawCurve(state.curve)
}

function format(key, value) {
  return key === 'exposure' ? value.toFixed(2) : String(value)
}

export function buildControls(edit, commit) {
  for (const [name, symbol, fields] of groups) {
    const section = document.createElement('details')
    section.open = ['Light','Color'].includes(name)
    const summary = document.createElement('summary')
    const reset = document.createElement('button')
    reset.title = 'Reset '+name
    reset.setAttribute('aria-label', reset.title)
    reset.append(icon('reset'))
    reset.onclick = e => {
      e.preventDefault()
      const values = fields.map(([key]) => [key, defaults[key]])
      if (symbol === 'curve') values.push(['curve', defaults.curve])
      edit(Object.fromEntries(values))
      commit()
    }
    const gap = document.createElement('span')
    gap.className='spacer'
    summary.append(icon(symbol), name, gap, reset, icon('down'))
    const body = document.createElement('div')
    body.className='sliders'
    section.append(summary, body)
    el('groups').append(section)

    if (symbol === 'curve') {
      const curve = document.createElement('canvas')
      curve.id = 'curve'
      curve.width = 560
      curve.height = 300
      curve.title = 'Drag to change the curve. Double-click to reset.'
      body.append(curve)
      let handle = 0
      const move = e => {
        const rect = curve.getBoundingClientRect()
        const value = clamp(Math.round((rect.bottom-e.clientY)*100/rect.height),0,100)
        edit({point:[handle,value]})
      }
      curve.onpointerdown = e => {
        curve.setPointerCapture(e.pointerId)
        const rect = curve.getBoundingClientRect()
        handle = clamp(Math.round((e.clientX-rect.left)*4/rect.width),0,4)
        move(e)
      }
      curve.onpointermove = e => { if (curve.hasPointerCapture(e.pointerId)) move(e) }
      curve.onlostpointercapture = commit
      curve.ondblclick = () => {edit({curve:defaults.curve}); commit()}
    }
    if (fields === mixerFields) {
      const swatches = document.createElement('div')
      swatches.className = 'swatches'
      body.append(swatches)
      for (const [name,color] of Object.entries(bands)) {
        const swatch = document.createElement('button')
        swatch.title = 'Edit '+name.toLowerCase()+' tones'
        swatch.setAttribute('aria-label',swatch.title)
        swatch.style.backgroundColor=color
        swatch.onclick=()=>{
          for (const child of swatches.children) child.setAttribute('aria-pressed',String(swatch===child))
          for (const [key] of mixerFields) sliders.get(key).row.hidden=!key.startsWith(name)
        }
        swatches.append(swatch)
      }
    }
    for (const [key,label,min=-100,max=100,step=1] of fields) {
      const row = document.createElement('div')
      row.className = 'control'
      row.innerHTML = `<div class="row"><label for="${key}">${label}</label>
        <input type="number" aria-label="${label} value"></div><input type="range" id="${key}">`
      const [number,range] = row.querySelectorAll('input')
      for (const field of [range,number]) {
        Object.assign(field, {min,max,step})
        field.oninput = () => {
          if (field.value !== '') edit({[key]:clamp(field.valueAsNumber,min,max)})
        }
        field.onchange = commit
      }
      number.onblur = () => {number.value = format(key,Number(range.value))}
      number.onkeydown = e => {if (e.key === 'Enter') number.blur()}
      range.style.setProperty('--base', 100*(defaults[key]-min)/(max-min)+'%')
      if (scales[key]) range.style.setProperty('--linecolor','linear-gradient(to right,'+scales[key]+')')
      range.ondblclick = () => {edit({[key]:defaults[key]});commit()}
      if (fields === mixerFields) {
        row.hidden=!key.startsWith('Red')
        number.setAttribute('aria-label',key+' value')
        range.setAttribute('aria-label',key)
        range.style.setProperty('--linecolor','linear-gradient(to right,#484953,'+bands[key.replace(label,'')]+')')
      }
      body.append(row)
      sliders.set(key,{row,range,number})
    }
    if (fields === mixerFields) body.querySelector('.swatches button').click()
  }
}
