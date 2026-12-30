import {clamp} from './adjust.js'

// Only the drag preview runs in the browser. The final preview and export use the renderer.
function channelTables(edits) {
  const {basic, curve, tint, shadows, highlights, blacks, whites} = edits
  const t = basic.temperature / 100
  const gains = [
    t <= 66 ? 1 : 255 / (329.7 * (t-60)**-.1332),
    255 / Math.min(255, t <= 66 ? 99.47*Math.log(t)-161.12 : 288.12*(t-60)**-.0755),
    t >= 66 ? 1 : 255 / (138.52*Math.log(t-10)-305.04)
  ]
  const whiteBalance = basic.exposure || basic.temperature !== 6500 || basic.saturation !== 1
  const mean = (gains[0]+gains[1]+gains[2])/3 - .01
  const scale = whiteBalance ? 255 / Math.floor(256 / 2**basic.exposure) : 1

  return [basic.red, basic.green, basic.blue].map((gamma, channel) => {
    const gain = whiteBalance ? gains[channel] / mean : 1
    const table = new Uint8ClampedArray(256)
    for (let n=0; n<256; n++) {
      const exposed = Math.min(255, Math.floor(n * gain) * scale)
      const level = (exposed + Math.round(basic.brightness*255) - 127) * basic.contrast + 127
      const x = clamp(level/255,0,1)**(1/gamma)
      const i = Math.min(3, Math.floor(x*4))
      let value = (curve[i] + (curve[i+1]-curve[i])*(x*4-i)) / 100
      value += (shadows*x*(1-x)**3 + highlights*(1-x)*x**3) / 60
      value += (blacks*(1-x)**5 + whites*x**5) / 550
      value += (channel===1 ? -tint : tint)*x*(1-x)/300
      table[n] = 255*value
    }
    return table
  })
}

function colorBands(edits) {
  const positions = [0,30,60,120,180,240,280,320,360]
  const bands = [...edits.mixer, edits.mixer[0]]
  return Array.from({length:360}, (_,h) => {
    const i = positions.findIndex(p=>p>h)-1
    const mix = (h-positions[i])/(positions[i+1]-positions[i])
    return bands[i].map((v,k)=>(v+(bands[i+1][k]-v)*mix)/100)
  })
}

function color(pixels, edits, tables) {
  const [red,green,blue] = tables
  const {hue,vibrance,basic} = edits
  if (!hue && !vibrance && basic.saturation===1 && !edits.mixer.some(band => band.some(Boolean))) {
    for (let i=0; i<pixels.length; i+=4) {
      pixels[i] = red[pixels[i]]
      pixels[i+1] = green[pixels[i+1]]
      pixels[i+2] = blue[pixels[i+2]]
    }
    return
  }
  const mixer = colorBands(edits)
  for (let i=0; i<pixels.length; i+=4) {
    const r = red[pixels[i]], g = green[pixels[i+1]], b = blue[pixels[i+2]]
    const high = Math.max(r,g,b), delta = high - Math.min(r,g,b)
    if (!delta) {
      pixels[i]=pixels[i+1]=pixels[i+2]=high
      continue
    }
    const h = high===r ? (g-b)/delta : high===g ? 2+(b-r)/delta : 4+(r-g)/delta
    const angle = (h*60+360)%360
    const [shift,sat,light] = mixer[Math.floor(angle)]
    const saturation = delta/high
    const s = clamp(saturation*(1+vibrance*(1-saturation)/100)*(1+sat)*basic.saturation,0,1)
    const v = Math.min(255,high*(1+light*saturation*.6))
    const sector = (angle + shift*30 + hue*1.8 + 360)%360 / 60
    const chroma = v*s
    const middle = chroma*(1-Math.abs(sector%2-1))
    const floor = v-chroma
    pixels[i]   = floor + (sector<1 || sector>=5 ? chroma : sector<2 || sector>=4 ? middle : 0)
    pixels[i+1] = floor + (sector>=1 && sector<3 ? chroma : sector<4 ? middle : 0)
    pixels[i+2] = floor + (sector>=3 && sector<5 ? chroma : sector>=2 ? middle : 0)
  }
}

function detail(canvas, frame, edits) {
  const ctx = canvas.getContext('2d')
  const {width, height, data} = frame
  function blur(radius, amount) {
    if (!amount) return
    ctx.putImageData(frame,0,0)
    ctx.filter = 'blur('+radius+'px)'
    ctx.drawImage(canvas,0,0)
    ctx.filter = 'none'
    const blurred = ctx.getImageData(0,0,width,height).data
    for (let i=0; i<data.length; i++) data[i] += (data[i]-blurred[i])*amount
  }
  blur(1,-edits.denoise/100)
  blur(Math.max(width,height)/80,edits.clarity/(edits.clarity<0 ? 250 : 100))
  blur(1.3,edits.sharpen/50)
  if (!edits.grain && !edits.vignette) return
  let seed = 42
  for (let i=0; i<data.length; i+=4) {
    const index = i/4
    const x = index%width/width*2-1
    const y = Math.floor(index/width)/height*2-1
    const gain = 1 - (edits.vignette/100)*((x*x+y*y)/2)**1.5
    seed = (Math.imul(seed,1664525)+1013904223)>>>0
    const noise = ((seed>>>24)/255-.5)*edits.grain*.86
    for (let c=i; c<i+3; c++) data[c] = data[c]*gain + noise
  }
}

export function createDraft(source) {
  const scale = Math.min(1, 720/Math.max(source.width,source.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1,Math.round(source.width*scale))
  canvas.height = Math.max(1,Math.round(source.height*scale))
  const context = canvas.getContext('2d',{willReadFrequently:true})
  context.drawImage(source,0,0,canvas.width,canvas.height)
  const frame = context.getImageData(0,0,canvas.width,canvas.height)
  const original = frame.data.slice()
  return edits => {
    frame.data.set(original)
    color(frame.data,edits,channelTables(edits))
    detail(canvas,frame,edits)
    context.putImageData(frame,0,0)
    return canvas
  }
}
