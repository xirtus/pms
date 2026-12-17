// Independent local measurements of the actual listening buffers. The
// renderer has no access to these curves. See contour_audit.py for the
// offline check with a similar 40 ms normalized autocorrelation detector.
const hop = 240, fft = 1024
const clamp = (v, a, b) => Math.max(a, Math.min(b, v))
const tabulate = (n, fn) => Float64Array.from({length: n}, (_, i) => fn(i))
const hann = tabulate(960, i => .5 - .5 * Math.cos(2 * Math.PI * i / 960))
const cos = tabulate(fft / 2, i => Math.cos(2 * Math.PI * i / fft))
const sin = tabulate(fft / 2, i => -Math.sin(2 * Math.PI * i / fft))
const reversed = tabulate(fft, i => {
  let j = 0
  for (let bit = 1; bit < fft; bit *= 2) j = 2 * j + ((i & bit) !== 0)
  return j
})
// Low-pass before decimating to 24 kHz for pitch estimation only.
const kernel = tabulate(33, i => {
  const t = i - 16
  return (t ? Math.sin(.2 * Math.PI * t) / (t * Math.PI) : .2) *
    (.5 - .5 * Math.cos(Math.PI * i / 16))
})

function decimate(y) {
  const low = new Float32Array(Math.ceil(y.length / 2) + 960)
  for (let i = 0; i < y.length; i += 2) {
    let sum = 0
    for (let j = Math.max(0, 16 - i); j < Math.min(33, y.length + 16 - i); j++)
      sum += y[i + j - 16] * kernel[j]
    low[480 + i / 2] = sum
  }
  return low
}

function fundamental(x, offset, cc, power, frame) {
  let dc = 0
  for (let j = 0; j < 960; j++) dc += x[offset + j]
  for (let j = 0; j < 960; j++) {
    const v = x[offset + j] - dc / 960
    frame[j] = v
    power[j + 1] = power[j] + v * v
  }
  if (power[960] < 1e-8) return null
  for (let lag = 29; lag <= 343; lag++) {
    let sum = 0
    for (let j = lag; j < 960; j++) sum += frame[j] * frame[j - lag]
    const norm = power[960 - lag] * (power[960] - power[lag])
    cc[lag] = sum / Math.sqrt(Math.max(1e-16, norm))
  }
  // Compare interpolated peaks. A bright vowel can have a fractional
  // period but an almost integer double period, biasing a coarse ranking.
  let best = 0, merit = 0, quality = 0
  for (let j = 30; j <= 342; j++) {
    const a = cc[j - 1], b = cc[j], c = cc[j + 1]
    if (!(b > a && b >= c)) continue
    const shift = clamp(.5 * (c - a) / Math.max(1e-10, 2 * b - a - c), -.5, .5)
    const peak = b + .25 * (c - a) * shift
    const score = peak - .045 * Math.log2((j + shift) / 30)
    if (score > merit) {
      merit = score
      best = j + shift
      quality = peak
    }
  }
  return quality >= .68 ? 24000 / best : null
}

function bands(y, center, re, im) {
  re.fill(0)
  im.fill(0)
  let power = 0
  for (let i = 0; i < hann.length; i++) {
    const sample = y[center + i - 480] ?? 0
    re[reversed[i]] = sample * hann[i]
    power += sample * sample
  }
  for (let n = 2; n <= fft; n *= 2) {
    for (let b = 0; b < fft; b += n) {
      for (let j = 0; j < n / 2; j++) {
        const a = b + j, c = a + n / 2, k = j * fft / n
        const u = re[c] * cos[k] - im[c] * sin[k]
        const v = im[c] * cos[k] + re[c] * sin[k]
        re[c] = re[a] - u
        im[c] = im[a] - v
        re[a] += u
        im[a] += v
      }
    }
  }
  let low = 0, high = 0
  for (let k = 3; k < 214; k++) {
    const p = re[k] ** 2 + im[k] ** 2
    if (k < 43) low += p
    else high += p
  }
  return [power / 960, 10 * Math.log10((1e-10 + high) / (1e-10 + low))]
}

export function analyze(y) {
  const low = decimate(y)
  const cc = new Float64Array(344), power = new Float64Array(961)
  const frame = new Float64Array(960)
  const re = new Float64Array(fft), im = new Float64Array(fft)
  let sum = 0
  for (let i = 0; i < y.length; i++) sum += y[i] * y[i]
  const mean = Math.max(1e-14, sum / y.length)
  const traces = {pitch: [], level: [], colour: []}
  for (let i = 0; i < y.length; i += hop) {
    const [rms2, colour] = bands(y, i, re, im)
    const level = 10 * Math.log10(Math.max(1e-6, rms2 / mean))
    const hz = level > -40 ? fundamental(low, i / 2, cc, power, frame) : null
    traces.pitch.push(hz ? 69 + 12 * Math.log2(hz / 440) : null)
    traces.level.push(level)
    traces.colour.push(level > -40 ? colour : null)
  }
  return traces
}

const labels = {
  pitch: 'Pitch in Hz, estimated by autocorrelation over 40 ms. Gaps indicate no reliable pitch.',
  level: 'Level in dB relative to the average of each phrase, measured over 20 ms.',
  colour: 'Brightness in dB. Energy from 2 to 10 kHz compared with 0.1 to 2 kHz.'
}

// Local preview only. The research reports separately run DIO/StoneMask
// and an offline autocorrelation track against the preserved float masters.
export function differences([a,b], [x,y], zero=0) {
  if(x.length!==y.length||a.pitch.length!==b.pitch.length)throw Error('Mismatched clocks')
  const lo=zero?Math.max(0,zero-30):0
  const hi=zero?Math.min(a.pitch.length,zero+31):a.pitch.length
  let wrong=0, common=0, relative=0, energy=0, delta=0
  for(let i=lo;i<hi;i++){
    const u=a.pitch[i], v=b.pitch[i]
    if(Number.isFinite(u)!==Number.isFinite(v))wrong++
    if(Number.isFinite(u)&&Number.isFinite(v)){
      common++
      relative+=Math.abs(2**((v-u)/12)-1)
    }
  }
  const end=zero?Math.min(x.length,(zero+30)*hop):x.length
  for(let i=lo*hop;i<end;i++){
    energy+=x[i]*x[i]
    delta+=(x[i]-y[i])**2
  }
  return {pitch:common?relative/common:null, voiced:hi>lo?wrong/(hi-lo):null,
          waveform:energy>0?Math.sqrt(delta/energy):null}
}

export function compareView(fetchPair, context) {
  const byId = id => document.getElementById(id)
  const panel = byId('analysis'), plot = byId('curves'), slider = byId('moment')
  const message = byId('studyStatus'), marker = byId('traceValue')
  const control = byId('traceMode')
  const axes = [...panel.querySelectorAll('[data-axis]')]
  let series, view, axis = 'pitch', ticket = 0, margin = 0
  const measured = new WeakMap()
  let cancel
  function inspect(buffers) {
    const missing = buffers.filter(y => !measured.has(y))
    if (!missing.length) return buffers.map(y => measured.get(y))
    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL('./analysis-worker.js', import.meta.url), {type: 'module'})
      const finish = error => {
        worker.terminate()
        cancel = null
        if (error) reject(Error(error))
        else resolve(buffers.map(y => measured.get(y)))
      }
      cancel = () => finish('Cancelled')
      worker.onerror = e => finish(e.message || 'Cannot load the analyzer.')
      worker.onmessage = ({data}) => {
        if (data.error) return finish(data.error)
        missing.forEach((buffer, i) => measured.set(buffer, data.series[i]))
        finish()
      }
      // Preserve ownership of the playback buffers.
      worker.postMessage(missing)
    })
  }

  function draw() {
    if (!series || !panel.open || panel.hidden) return
    const width = plot.clientWidth, height = plot.clientHeight
    if (width < 100) return
    const ratio = Math.min(3, devicePixelRatio || 1)
    plot.width = Math.ceil(width * ratio)
    plot.height = Math.ceil(height * ratio)
    const g = plot.getContext('2d')
    g.scale(ratio, ratio)
    const [a, b] = series.map(s => s[axis])
    const lo = +slider.min, hi = +slider.max, pos = +slider.value
    const tempo = axis === 'pitch'
    const points = a.slice(lo, hi + 1).concat(b.slice(lo, hi + 1)).filter(Number.isFinite)
    let min = axis === 'level' ? -24 : -18, max = axis === 'level' ? 6 : 0
    if (tempo) {
      min = points.length ? Math.floor(Math.min(...points)) - 1 : 48
      max = points.length ? Math.ceil(Math.max(...points)) + 1 : 72
      if (max - min < 4) { min--; max++ }
    } else {
      for (const v of points) {
        min = Math.min(min, Math.floor(v / 6) * 6)
        max = Math.max(max, Math.ceil(v / 6) * 6)
      }
    }
    margin = 46
    const x = j => margin + (width - margin - 12) * (j - lo) / (hi - lo)
    const y = v => height - 26 - (height - 42) * (v - min) / (max - min)
    const hz = v => 440 * 2 ** ((v - 69) / 12)
    g.font = '12px system-ui'
    g.fillStyle = '#a6c0bc'
    g.textAlign = 'right'
    for (let j = 0; j <= 4; j++) {
      const value = min + j / 4 * (max - min)
      g.fillText(Math.round(tempo ? hz(value) : value), margin - 9, y(value) + 4)
      g.fillRect(margin, y(value), width - margin - 12, .32)
    }
    for (const beat of view.beats) {
      if (beat >= lo && beat <= hi) g.fillRect(x(beat), 11, 1, height - 36)
    }
    const time = j => (j - view.zero) * 5
    const formatTime = j => time(j) === 0 && view.zero ? 'Join' : time(j) + ' ms'
    g.fillText(formatTime(hi), width - 9, height - 6)
    g.textAlign = 'left'
    g.fillText(formatTime(lo), margin, height - 6)
    if (view.zero) {
      g.textAlign = 'center'
      g.fillText('Join', x(view.zero), height - 6)
    }
    const colours = ['#f7d49a', '#8aefd6']
    for (const [index, data] of [a, b].entries()) {
      g.strokeStyle = colours[index]
      g.lineWidth = index ? 1.9 : 3
      g.setLineDash(index ? [] : [5, 3])
      g.beginPath()
      let pen = false
      for (let j = lo; j <= hi; j++) {
        const value = data[j]
        if (!Number.isFinite(value)) { pen = false; continue }
        if (pen) g.lineTo(x(j), y(value))
        else g.moveTo(x(j), y(value))
        pen = true
      }
      g.stroke()
    }
    g.fillStyle = '#ecf7f5'
    g.fillRect(x(pos) - .5, 9, 1, height - 28)
    for (const [index, data] of [a, b].entries()) {
      if (!Number.isFinite(data[pos])) continue
      g.fillStyle = colours[index]
      g.beginPath()
      g.arc(x(pos), y(data[pos]), index ? 3.3 : 5, 0, Math.PI * 2)
      g.fill()
    }
    const number = x => Number.isFinite(x) ? (tempo ? hz(x) : x).toFixed(1) + (tempo ? ' Hz' : ' dB') : '—'
    const sign = x => (x > 0 ? '+' : '') + x.toFixed(1)
    const delta = !Number.isFinite(a[pos]) || !Number.isFinite(b[pos]) ? '—'
      : tempo ? sign(100 * (b[pos] - a[pos])) + ' cents' : sign(b[pos] - a[pos]) + ' dB'
    byId('inspectTime').textContent = formatTime(pos)
    byId('sourceValue').textContent = 'Original  ' + number(a[pos])
    byId('renderValue').textContent = control.selectedOptions[0].text + '  ' + number(b[pos])
    byId('deltaValue').textContent = 'Difference  ' + delta
    slider.setAttribute('aria-valuetext', [...marker.children].map(e => e.textContent).join(', '))
  }

  function reset(hide) {
    ticket++
    cancel?.()
    series = null
    if (hide) panel.open = false
    panel.hidden = hide
    byId('traceBody').hidden = true
    message.textContent = ''
    if (panel.open && !hide) refresh()
  }
  async function refresh(keepPosition = false) {
    const token = ++ticket
    cancel?.()
    const selected = keepPosition === true ? +slider.value : null
    series = null
    byId('traceBody').hidden = true
    if (!panel.open || panel.hidden) return
    message.textContent = 'Comparing the original and the selected render…'
    const snapshot = context()
    try {
      const buffers = await fetchPair(+control.value)
      if (ticket !== token || panel.hidden || !panel.open) return
      const [source, rendered] = buffers
      if (source.length !== rendered.length) throw Error('The two performances have different lengths.')
      const results = await inspect(buffers)
      if (ticket !== token || panel.hidden || !panel.open) return
      view = snapshot
      series = results
      const stats=differences(results,buffers,view.zero)
      const entries=[['Pitch error',stats.pitch],['Voicing mismatch',stats.voiced]]
      if(+control.value===11&&!view.edited)entries.push(['Waveform error',stats.waveform])
      byId('errors').replaceChildren(...entries.map(([name,v])=>{
        const group=document.createElement('span')
        const value=document.createElement('b')
        value.textContent=v===null?'—':(100*v).toLocaleString('en-US',{maximumFractionDigits:6})+'%'
        if(v!==null&&!view.edited)value.dataset.pass=String(v<.0002)
        group.append(name,value)
        return group
      }))
      byId('metricNote').textContent=(view.zero?'Join ±150 ms':'Full phrase')+
        ' · Browser pitch estimate · '+(view.edited?'Includes your pitch edits.':
          'Target <0.02% per measure. ' + (+control.value===11?
          'Encoded recording. Waveform error is the relative RMS difference.':
          'Score only. These measurements do not rate naturalness.'))
      const end = series[0].pitch.length - 1
      slider.min = view.zero ? Math.max(0, view.zero - 66) : 0
      slider.max = view.zero ? Math.min(end, view.zero + 54) : end
      slider.value = selected ?? (view.zero || Math.round(end / 2))
      message.textContent = ''
      byId('traceBody').hidden = false
      draw()
    } catch (e) {
      if (ticket === token) message.textContent = e.message
    }
  }

  panel.ontoggle = refresh
  control.onchange = () => refresh(true)
  for (const button of axes) button.onclick = () => {
    axis = button.dataset.axis
    for (const b of axes) b.setAttribute('aria-pressed', String(button === b))
    byId('traceLabel').textContent = labels[axis]
    draw()
  }
  byId('traceLabel').textContent = labels[axis]
  slider.oninput = draw
  function pointer(e) {
    const f = (e.clientX - plot.getBoundingClientRect().left - margin) / (plot.clientWidth - margin - 12)
    slider.value = Math.round(+slider.min + clamp(f, 0, 1) * (slider.max - slider.min))
    draw()
  }
  plot.onpointerdown = e => { plot.setPointerCapture(e.pointerId); pointer(e) }
  plot.onpointermove = e => { if (e.buttons || e.pointerType === 'mouse') pointer(e) }
  new ResizeObserver(draw).observe(plot)
  return {reset}
}
