// The photograph and the hit areas share one coordinate system, including on touch screens.
function mountKlankRoom({state, synth, selectKitSlot, setKitMode, switchView, homeNote,
  setParamVal, pushHistory, clamp}) {
  const byId = id => document.getElementById(id);
  const surfaces = [
    // centre X/Y and width/height in percent, in MIDI slot order
    [49.7, 59, 22, 54], [30.7, 50, 13, 20], [68.7, 37, 12, 13], [29.3, 18.5, 17, 21],
    [8, 58, 12, 58], [18.4, 45, 8, 17], [76.4, 17, 9, 23], [87.9, 52, 21, 39]
  ];
  const pins = [], channels = [];
  const map = byId('spaceMap');
  const menu = byId('toolsMenu');
  document.addEventListener('pointerdown', e => {
    if (!menu.contains(e.target)) menu.open = false;
  });
  menu.onkeydown = e => { if (e.key === 'Escape') menu.open = false; };
  byId('tabRoom').onclick = () => switchView('room');
  byId('toDesign').onclick = () => switchView('design');
  byId('voiceName').onclick = () => byId('btnOpenPresets').click();
  byId('showPins').onclick = e => {
    const hidden = byId('instruments').classList.toggle('unmarked');
    e.currentTarget.setAttribute('aria-pressed', !hidden);
  };

  function play(i, velocity = .88, position = .32) {
    if (!state.kitMode) setKitMode(true);
    if (state.activeSlot !== i) selectKitSlot(i);
    synth.triggerStrike(homeNote(i), velocity, position, 0, i);
  }

  surfaces.forEach(([x,y,w,h], i) => {
    const pin = document.createElement('button');
    pin.style.cssText = `left:${x}%;top:${y}%;width:${w}%;height:${h}%`;
    pin.innerHTML = `<span>${i+1}</span>`;
    byId('instruments').append(pin);
    pins.push(pin);
    // Keep the struck slot fixed while another finger plays a different head.
    let drag;
    pin.onpointerdown = e => {
      if (e.button !== 0) return;
      if (e.shiftKey) { synth.chokeSlot(i); return; }
      pin.setPointerCapture(e.pointerId);
      const r = pin.getBoundingClientRect();
      const u = (e.clientX-r.left)/r.width, v = (e.clientY-r.top)/r.height;
      play(i, e.pressure && e.pressure !== .5 ? e.pressure : 1-.58*v,
        Math.min(1, Math.hypot(u-.5,v-.5)*2));
      drag = {y:e.clientY, tune:state.patch.params.m5Tune, started:false};
    };
    pin.onpointermove = e => {
      if (!drag || !pin.hasPointerCapture(e.pointerId) || state.activeSlot !== i) return;
      const delta = drag.y-e.clientY;
      if (!drag.started) {
        if (Math.abs(delta)<5) return;
        pushHistory();
        drag.started = true;
      }
      setParamVal('m5Tune', drag.tune + delta/6);
      pin.firstElementChild.textContent = state.patch.params.m5Tune.toFixed(1)+' st';
    };
    pin.onlostpointercapture = () => { drag = null; pin.firstElementChild.textContent = i+1; };
    pin.onclick = e => { if (!e.detail) play(i); };

    const strip = document.createElement('div');
    strip.innerHTML = `<button class="audition"><small>${i+1}　${state.kitSlots[i].noteLabel}</small><strong></strong></button>
      <div><input type="range" min="0" max="100" aria-label="Slot ${i+1} gain"><button title="Mute slot ${i+1}" aria-label="Mute slot ${i+1}">M</button></div>`;
    byId('channels').append(strip);
    channels.push(strip);
    strip.firstElementChild.onclick = () => play(i);
    const ks = state.kitSlots[i];
    strip.querySelector('input').oninput = e => {
      ks.level = e.target.valueAsNumber/100;
      synth.syncSlotMetaToWasm(i);
      refresh();
    };
    strip.lastElementChild.lastElementChild.onclick = () => {
      ks.muted = !ks.muted;
      if (ks.muted) synth.chokeSlot(i);
      synth.syncSlotMetaToWasm(i);
      refresh();
    };
  });

  // Project a unit stage in perspective. Use the same camera for picking and drawing.
  function project(x,z,height=0) {
    const scale = 1/(1+.85*z);
    return [150+(x-.5)*282*scale, 119-(154*z+height)*scale];
  }
  const point = (...args) => project(...args).join(',');
  const line = (a,b) => 'M'+point(...a)+'L'+point(...b);
  let grid = '';
  for (let i=0; i<=10; i++) {
    grid += line([i/10,0],[i/10,1])+line([0,i/10],[1,i/10]);
    grid += line([i/10,1],[i/10,1,54]);
    for (const side of [0,1]) grid += line([side,i/10],[side,i/10,54]);
  }
  byId('walls').innerHTML = `<path d="M9 119L${point(0,1)} ${point(1,1)} 291 119Z" fill="url(#floor)"/>
    <path d="${grid}" stroke="#859995" opacity=".32" fill="none" stroke-width=".8"/>
    <path d="M${point(0,0,54)}L${point(0,1,54)} ${point(1,1,54)} ${point(1,0,54)}" fill="none" stroke="#88b3ad"/>`;
  function position() {
    const {x,y,micPosition:m} = state.patch.room;
    const [sx,sy] = project(x,y);
    const my = 121-76*m;
    const mx = 195;
    byId('source').setAttribute('transform',`translate(${sx} ${sy}) scale(${1.12-.35*y})`);
    byId('pickupMic').setAttribute('transform',`translate(${mx} ${my})`);
    byId('pickup').setAttribute('d',`M${mx} ${my}L${sx-15} ${sy-10}h30Z`);
    byId('spacePan').textContent = 'Pan '+(Math.abs(x-.5)<.005?'C':Math.round(Math.abs(x-.5)*200)+(x<.5?'L':'R'));
    byId('spaceDepth').textContent = 'Depth '+Math.round(y*100)+'%';
    byId('spaceMic').textContent = 'Mic '+Math.round(m*100)+'%';
  }
  function updateSpace() {
    state.kitSlots[state.activeSlot].patch = state.patch;
    if (!synth.wasmActive) synth.updateMasterChain();
    else {
      // Only transmit the four continuous room parameters during a drag.
      const pairs = [36,37,38,88].map(i => [i,KlankTools.KLANK_CONTROLS[i].toNorm(state.patch)]);
      synth.postWasm({type:'setControlsBatch',slot:state.activeSlot,pairs});
    }
    position();
  }
  let mic;
  function move(e) {
    const p = new DOMPoint(e.clientX,e.clientY).matrixTransform(map.getScreenCTM().inverse());
    const rm = state.patch.room;
    if (mic) {
      rm.micPosition = state.patch.params.micPosition = clamp((121-p.y)/76,0,1);
    } else {
      const dy = 119-p.y;
      rm.y = clamp(dy/(154-.85*dy),0,1);
      rm.x = clamp(.5+(p.x-150)*(1+.85*rm.y)/282,0,1);
    }
    updateSpace();
  }
  map.onpointerdown = e => {
    mic = byId('pickupMic').contains(e.target);
    map.setPointerCapture(e.pointerId);
    pushHistory();
    move(e);
  };
  map.onpointermove = e => { if (map.hasPointerCapture(e.pointerId)) move(e); };
  map.onkeydown = e => {
    if (!e.key.startsWith('Arrow')) return;
    e.preventDefault();
    pushHistory();
    const rm = state.patch.room;
    const step = /Up|Right/.test(e.key) ? .025 : -.025;
    const key = e.target === byId('pickupMic') ? 'micPosition' : /Up|Down/.test(e.key) ? 'y' : 'x';
    rm[key] = clamp(rm[key]+step,0,1);
    state.patch.params.micPosition = rm.micPosition;
    updateSpace();
  };
  byId('spaceType').innerHTML = byId('selRoomType').innerHTML;
  byId('spaceType').onchange = e => {
    byId('selRoomType').value = e.target.value;
    byId('selRoomType').dispatchEvent(new Event('change'));
  };
  byId('spacePower').onclick = () => byId('chkRoomOn').click();
  byId('damping').onchange = e => document.querySelector(`[data-abs="${e.target.value}"]`).click();
  byId('spaceLevel').onpointerdown = () => pushHistory();
  byId('spaceLevel').oninput = e => {
    state.patch.room.level = e.target.valueAsNumber/100;
    byId('outputValue').textContent = e.target.value+'%';
    updateSpace();
  };
  const bench = mountSurfaces({state, synth, selectKitSlot, switchView, homeNote, clamp});
  function refresh() {
    bench.refresh();
    const {room,name} = state.patch;
    byId('channelNumber').textContent = '0'+(state.activeSlot+1);
    byId('voiceName').textContent = name;
    byId('spaceType').value = room.index;
    byId('spacePower').setAttribute('aria-pressed', room.on);
    byId('spacePower').textContent = room.on ? 'On' : 'Off';
    byId('damping').value = room.absorption;
    byId('spaceLevel').value = Math.round(room.level*100);
    byId('outputValue').textContent = byId('spaceLevel').value+'%';
    position();
    channels.forEach((strip,i) => {
      const ks = state.kitSlots[i], active = state.activeSlot === i;
      pins[i].setAttribute('aria-pressed',active);
      pins[i].setAttribute('aria-label',ks.patch.name);
      pins[i].title = ks.patch.name;
      strip.classList.toggle('selected',active);
      strip.querySelector('strong').textContent = ks.patch.name;
      strip.querySelector('input').value = Math.round(ks.level*100);
      strip.lastElementChild.lastElementChild.setAttribute('aria-pressed',ks.muted);
    });
  }
  function flash(i) {
    if (!pins[i] || state.view !== 'room' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    pins[i].firstElementChild.animate([{boxShadow:'0 0 0 2px #ffe4ac'}, {boxShadow:'0 0 0 24px #ffc08100'}],260);
  }
  return {refresh,flash,play,strike:bench.strike};
}
