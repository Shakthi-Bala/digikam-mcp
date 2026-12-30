const shapes = {
  folder: 'M3 18V5a1 1 0 0 1 1-1h6l2 3h8a1 1 0 0 1 1 1v2H6L3 19h15a2 2 0 0 0 2-1l2-8h-1',
  undo: 'M9 4 4 9l5 5M4 9h10a6 6 0 0 1 0 12h-3',
  redo: 'M15 4l5 5-5 5m5-5H10a6 6 0 0 0 0 12h3',
  reset: 'M4 10a8 8 0 1 1 .5 6M4 4v6h6',
  download: 'M12 3v12m-5-5 5 5 5-5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4',
  compare: 'M12 2v20M9 5H4v14h5M15 5h5v14h-5',
  expand: 'M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5',
  plus: 'M5 12h14M12 5v14',
  minus: 'M5 12h14',
  eye: 'M2 12Q12-3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  edit: 'M3 6h3m5 0h10M3 12h11m5 0h2M3 18h4m5 0h9M6 4h5v4H6zm8 6h5v4h-5zm-7 6h5v4H7z',
  looks: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  crop: 'M6 2v16h16M2 6h16v16',
  sparkle: 'M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9zM19 2v6m-3-3h6',
  copy: 'M4 15H2V2h13v3M7 8h14v14H7z',
  paste: 'M9 4H5v17h14V4h-4M9 2h6v4H9zm0 9h6m-6 4h4',
  left: 'M4 5v6h6M4 11a8 8 0 1 1 1 6',
  right: 'M20 5v6h-6m6 0a8 8 0 1 0-1 6',
  flip: 'M12 2v20M8 5v14H2zM16 5v14h6z',
  vertical: 'M2 12h20M5 8h14L5 2zM5 16h14L5 22z',
  check: 'm4 12 5 5L20 6',
  close: 'm6 6 12 12M6 18 18 6',
  down: 'm5 9 7 7 7-7',
  light: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
  color: 'M12 2C9 6 4.5 10 4.5 14A7.5 7.5 0 0 0 19.5 14C19.5 10 15 6 12 2ZM8 14q0 3 3 4',
  detail: 'M12 3 2 20h20L12 3Zm0 0v17',
  curve: 'M3 3v18h18M3 18C17 18 7 5 21 5',
  rgb: 'M12 8a5 5 0 1 1 0 .1M13 13a5 5 0 1 1-.1 0M11 13a5 5 0 1 0 0 .1',
  effects: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 3v18M15 7v10m3-8v6',
}

export function icon(key) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  for (const [name, value] of Object.entries({width:18, height:18, viewBox:'0 0 24 24',
    fill:'none', stroke:'currentColor', 'stroke-width':1.7, 'stroke-linecap':'round',
    'stroke-linejoin':'round', 'aria-hidden':true})) svg.setAttribute(name, value)
  const path = document.createElementNS(svg.namespaceURI, 'path')
  path.setAttribute('d', shapes[key])
  svg.append(path)
  return svg
}

for (const button of document.querySelectorAll('button[data-icon]')) {
  if (button.textContent) {
    const label = document.createElement('span')
    label.textContent = button.textContent
    button.replaceChildren(label)
  } else {
    button.setAttribute('aria-label', button.title)
  }
  button.prepend(icon(button.dataset.icon))
}
