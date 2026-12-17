// Surface controls are performance gestures. They never modify the selected body's patch.
function mountSurfaces({state, synth, selectKitSlot, switchView, clamp}) {
  const el = id => document.getElementById(id);
  const labels = ['Hide','Bronze','Hybrid'];
  const slots = [0,1,6,7];
  const crops = ['196 717 155 146','402 738 164 115','622 729 110 130','789 731 164 135'];
  const map = el('spaceMap');
  const sprite = box => `<svg viewBox="${box}" aria-hidden="true"><image href="klank-surfaces.webp" width="1672" height="941"/></svg>`;
  const tiles = [], pads = [];
  const dial = (id, label, start) => `<label class="materialDial"><span style="--angle:${start*2.7-135}deg">
    <input type="range" aria-label="${label}" id="${id}" value="${start}" min="0" max="100"></span>${label}</label>`;
  el('tabSurfaces').onclick = () => switchView('surfaces');
  el('moreBodies').onclick = el('openSpace').onclick = () => switchView('room');
  slots.forEach((slot,i) => {
    const tile = document.createElement('button');
    tile.innerHTML = sprite(crops[i])+'<span></span>';
    tile.onclick = () => { if (slot !== state.activeSlot) selectKitSlot(slot); };
    el('bodies').append(tile);
    tiles.push(tile);
  });
  const corners = [[9,9],[91,9],[91,91],[9,91]];
  const membrane = `<svg id="skin" viewBox="0 0 100 100" preserveAspectRatio="none">
    <defs>
      <clipPath id="skinMask"><path id="outline"/></clipPath>
      <linearGradient id="fibres"><stop stop-color="#fff4d5" stop-opacity=".52"/><stop offset=".56" stop-color="#183934" stop-opacity=".75"/><stop offset="1" stop-color="#e69249" stop-opacity=".4"/></linearGradient>
    </defs>
    <g clip-path="url(#skinMask)">
      <svg width="100" height="100" viewBox="134 177 286 228" preserveAspectRatio="none"><image href="klank-surfaces.webp" width="1672" height="941"/></svg>
      <svg id="metalLayer" width="100" height="100" viewBox="642 159 330 264" preserveAspectRatio="none"><image href="klank-surfaces.webp" width="1672" height="941"/></svg>
      <rect width="100" height="100" fill="url(#fibres)"/>
      <g id="contours" fill="none" stroke="#c3fff0" stroke-width=".22" opacity=".65"></g>
    </g>
    <use href="#outline" stroke="#ffe2aa" stroke-width=".45" fill="none"/>
  </svg>`;
  labels.forEach((label,i) => {
    const cell = document.createElement('div');
    const controls = i === 2 ?
      '<label class="mix">Hide<input aria-label="Hybrid bronze mix" type="range" id="blend" value="55">Bronze</label><button id="resetStretch" title="Reset stretch"></button>' :
      dial('tone'+i, i?'Brightness':'Tone',i?88:15)+dial('tail'+i,'Decay',i?78:28);
    cell.innerHTML = `<div class="padZone">
      <button class="material" aria-label="Strike ${label}" aria-keyshortcuts="${i+1}">${i===2?membrane:sprite(i?'559 84 496 420':'38 84 492 420')}</button>
      <div class="wand"></div></div>
      <h2><small>0${i+1}</small> ${label}</h2><div class="surfaceSettings">${controls}</div>`;
    el('materials').append(cell);
    const pad = cell.querySelector('.material');
    const wand = cell.querySelector('.wand');
    pads.push(pad);
    const aim = e => {
      const r = pad.getBoundingClientRect();
      const u = clamp((e.clientX-r.left)/r.width,0,1), v = clamp((e.clientY-r.top)/r.height,0,1);
      wand.style.left = u*100+'%';
      wand.style.top = v*100+'%';
      return [u,v];
    };
    pad.onpointermove = aim;
    pad.onpointerdown = e => {
      if (e.button !== 0) return;
      const [u,v] = aim(e);
      strike(i,u,v,e.pressure);
    };
    pad.onclick = e => { if (!e.detail) strike(i); };
  });

  let pitch = 0, last = 2;
  function readout() {
    el('contactReadout').textContent = state.patch.name+'  ×  '+labels[last];
  }
  function strike(i,u=.5,v=.5,pressure=0) {
    const amount = i===2 ? Number(el('blend').value)/100 : i;
    const mix = name => ((1-amount)*Number(el(name+'0').value)+amount*Number(el(name+'1').value))/100;
    const contact = {color:mix('tone'),length:mix('tail'),pitch:i===2?pitch:0};
    const slot = state.activeSlot;
    const velocity = pressure && pressure!==.5 ? pressure : 1-.48*v;
    const position = Math.min(.96,2*Math.hypot(u-.5,v-.5));
    synth.triggerStrike(state.kitMode?state.kitSlots[slot].midiNote:state.octaveBase+12,velocity,position,0,slot,contact);
    last = i;
    readout();
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const ring = document.createElement('i');
    ring.style.cssText = `left:${u*100}%;top:${v*100}%`;
    pads[i].append(ring);
    ring.animate([{transform:'scale(.1)',opacity:1},{transform:'scale(3)',opacity:0}],420).onfinish = () => ring.remove();
  }

  // Quadratic edges bow in towards the center. Nested paths show strain as pins move.
  const handles = corners.map(([x,y],i) => {
    const pin = document.createElement('button');
    pin.className = 'brassPin';
    pin.setAttribute('aria-label','Stretch corner '+(i+1)+' with arrow keys');
    el('skin').parentElement.parentElement.append(pin);
    const set = (a,b) => {
      corners[i] = [x<50?clamp(a,3,35):clamp(a,65,97),y<50?clamp(b,3,35):clamp(b,65,97)];
      stretch();
    };
    pin.onpointerdown = e => pin.setPointerCapture(e.pointerId);
    pin.onpointermove = e => {
      if (!pin.hasPointerCapture(e.pointerId)) return;
      const r = el('skin').getBoundingClientRect();
      set(100*(e.clientX-r.left)/r.width,100*(e.clientY-r.top)/r.height);
    };
    pin.onpointerup = () => strike(2);
    pin.onkeydown = e => {
      if (!e.key.startsWith('Arrow')) return;
      e.preventDefault();
      const [a,b] = corners[i];
      const d = /Up|Left/.test(e.key)?-2:2;
      if (/Up|Down/.test(e.key)) set(a,b+d); else set(a+d,b);
    };
    pin.onclick = e => { if (!e.detail) strike(2); };
    return pin;
  });
  function stretch() {
    let area = 0;
    corners.forEach(([x,y],i) => {
      handles[i].style.left=x+'%';
      handles[i].style.top=y+'%';
      const [a,b] = corners[(i+1)%4];
      area += x*b-y*a;
    });
    pitch = clamp(24*Math.log2(area/(2*82*82)),-12,12);
    el('resetStretch').textContent = (pitch>0?'+':'')+pitch.toFixed(1)+' st ↺';
    const contour = t => {
      const radius = t*(.63+.37*t);
      const points = corners.map(([x,y]) => [50+(x-50)*radius,50+(y-50)*radius]);
      let path = 'M'+points[0];
      points.forEach(([x,y],i) => {
        const [a,b] = points[(i+1)%4];
        const k = .59 + (1-t)*.93;
        path += 'Q'+(50+((x+a)/2-50)*k)+' '+(50+((y+b)/2-50)*k)+' '+a+' '+b;
      });
      return path+'Z';
    };
    el('outline').setAttribute('d',contour(1));
    el('contours').innerHTML = Array.from({length:21},(_,j)=>`<path d="${contour((j+1)/22)}"/>`).join('');
  }
  el('resetStretch').onclick = () => {
    corners.splice(0,4,[9,9],[91,9],[91,91],[9,91]);
    stretch();
  };
  el('blend').oninput = () => el('metalLayer').setAttribute('opacity',el('blend').value/100);
  el('blend').oninput();
  stretch();
  document.querySelectorAll('.materialDial input').forEach(input => {
    let start, initial;
    input.oninput = () => {
      input.parentElement.style.setProperty('--angle',(input.value*2.7-135)+'deg');
      input.title = input.value+'%';
    };
    input.onpointerdown = e => {
      e.preventDefault();
      input.focus();
      input.setPointerCapture(e.pointerId);
      start = e.clientY;
      initial = input.valueAsNumber;
    };
    input.onpointermove = e => {
      if (!input.hasPointerCapture(e.pointerId)) return;
      input.value = initial+start-e.clientY;
      input.oninput();
    };
  });
  // Project the selected shell as a light wireframe so the contact point stays visible.
  function bodyWireframe(index) {
    const profile = [
      [36,36,38], [39,38,24], [40,40,5], [41,41,2],
      [23,14,46], [29,23,30], [15,34,39], [39,15,36]
    ][index];
    const [top,bottom,height] = profile;
    const cy = 38-height/2;
    const ring = (y,r) => `<ellipse cx="50" cy="${y}" rx="${r}" ry="${r*.33}"/>`;
    let lines = '';
    for (let i=0; i<12; i++) {
      const angle = i*Math.PI/6, x = Math.cos(angle), y = .33*Math.sin(angle);
      lines += `<path d="M${50+top*x} ${cy+top*y}L${50+bottom*x} ${cy+height+bottom*y}"/>`;
    }
    return `<svg viewBox="0 0 100 78" fill="#133f3a66" stroke="#acffec" stroke-width="1.3">
      <g transform="rotate(-12 50 39)">
        ${ring(cy+height,bottom)}${ring(cy+height-3,bottom)}${lines}
        ${ring(cy+3,top)}${ring(cy,top)}${ring(cy,top*.9)}
        <path d="M${50-top} ${cy}h${top*2}M50 ${cy-top*.33}v${top*.66}" opacity=".6"/>
      </g></svg>`;
  }
  function refresh() {
    if (state.view === 'surfaces' && map.parentNode !== el('miniSpace')) el('miniSpace').prepend(map);
    if (state.view === 'room' && map.parentNode === el('miniSpace')) el('spaceType').after(map);
    tiles.forEach((tile,i) => {
      tile.setAttribute('aria-pressed',slots[i]===state.activeSlot);
      tile.lastElementChild.textContent = state.kitSlots[slots[i]].patch.name;
    });
    const wireframe = bodyWireframe(state.activeSlot);
    document.querySelectorAll('.wand').forEach(w => {
      if (w.dataset.body !== String(state.activeSlot)) {
        w.innerHTML = wireframe;
        w.dataset.body = state.activeSlot;
      }
    });
    readout();
  }
  return {refresh,strike};
}
