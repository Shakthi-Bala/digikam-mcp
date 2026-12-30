import {clamp} from './adjust.js'

const el = id => document.getElementById(id)

export function size(photo) {
  const {rotation, crop:[x,y,r,b]} = photo.state
  const [width,height] = rotation % 180 ? [photo.height,photo.width] : [photo.width,photo.height]
  return [Math.round(width*r)-Math.round(width*x),Math.round(height*b)-Math.round(height*y)]
}

export function cropOverlay(photo) {
  const [x,y,r,b] = photo.state.crop
  Object.assign(el('cropbox').style, {left:x*100+'%',top:y*100+'%',width:(r-x)*100+'%',height:(b-y)*100+'%'})
  el('cropSize').textContent = size(photo).join(' × ')+' px'
}

export function original(canvas, image, state, cropping) {
  const {rotation,mirror} = state
  const swapped = rotation % 180
  const w = swapped ? image.height : image.width
  const h = swapped ? image.width : image.height
  const [x,y,r,b] = cropping ? [0,0,1,1] : state.crop
  canvas.width = Math.round(w*r)-Math.round(w*x)
  canvas.height = Math.round(h*b)-Math.round(h*y)
  const ctx = canvas.getContext('2d')
  ctx.translate(w/2-Math.round(w*x), h/2-Math.round(h*y))
  ctx.scale(mirror ? -1 : 1, 1)
  ctx.rotate(rotation*Math.PI/180)
  ctx.drawImage(image,-image.width/2,-image.height/2)
}

export function cropTools(current, change, commit) {
  const ratio = el('ratio')
  function aspect() {
    const {width,height,state} = current()
    const original = state.rotation % 180 ? height / width : width / height
    return ratio.value === 'original' ? 1 : Number(ratio.value) / original
  }

  ratio.onchange = () => {
    const a = aspect()
    if (!a) return
    const w = Math.min(1,a), h = Math.min(1,1/a)
    change({crop:[(1-w)/2,(1-h)/2,(1+w)/2,(1+h)/2]})
    commit()
  }
  function transform(rotation, mirror) {
    ratio.value = '0'
    change({rotation,mirror,crop:[0,0,1,1]})
    commit()
  }
  function rotate(deg) {
    const {rotation, mirror} = current().state
    transform((rotation + (mirror ? -deg : deg) + 360)%360,mirror)
  }
  el('left').onclick = () => rotate(-90)
  el('right').onclick = () => rotate(90)
  el('flip').onclick = () => transform(current().state.rotation,!current().state.mirror)
  el('vertical').onclick = () => transform((current().state.rotation+180)%360,!current().state.mirror)
  el('uncrop').onclick = () => transform(0,false)

  const box = el('cropbox')
  let drag
  box.onpointerdown = event => {
    box.setPointerCapture(event.pointerId)
    drag = {x:event.clientX,y:event.clientY, rect:el('picture').getBoundingClientRect(),
            start:current().state.crop, corner:event.target.dataset.handle}
  }
  box.onpointermove = event => {
    if (!drag) return
    const {x,y,rect,start,corner} = drag
    let [l,t,r,b] = start
    const dx = (event.clientX-x)/rect.width, dy=(event.clientY-y)/rect.height
    if (!corner) {
      const mx = clamp(dx,-l,1-r), my = clamp(dy,-t,1-b)
      change({crop:[l+mx,t+my,r+mx,b+my].map(v => clamp(v,0,1))})
      return
    }
    const west=corner.includes('w'), north=corner.includes('n')
    const maxW=west?r:1-l, maxH=north?b:1-t
    let w=clamp(r-l+(west?-dx:dx),.02,maxW)
    let h=clamp(b-t+(north?-dy:dy),.02,maxH)
    const a = aspect()
    if (a) {
      w = Math.min(maxW,maxH*a,Math.abs(dx)>Math.abs(dy)?w:h*a)
      if (w < .01 || w/a < .01) return
      h = w/a
    }
    change({crop:[west?r-w:l, north?b-h:t, west?r:l+w, north?b:t+h].map(v=>clamp(v,0,1))})
  }
  box.onlostpointercapture = () => {drag=null;commit()}
}
