INDEX_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Case Studio</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root{--bg:#14171c;--panel:#1b1f26;--line:#2b313b;--txt:#d9dee7;--dim:#8b95a5;--acc:#e8873a;}
  *{box-sizing:border-box} html,body{height:100%;margin:0;background:var(--bg);color:var(--txt);font:13px/1.35 system-ui,sans-serif}
  #app{display:flex;height:100%}
  #side{width:400px;min-width:340px;background:var(--panel);border-right:1px solid var(--line);display:flex;flex-direction:column}
  #params{flex:1;overflow-y:auto;padding:6px 10px}
  #foot{border-top:1px solid var(--line);padding:10px;display:flex;flex-direction:column;gap:8px}
  details{border-bottom:1px solid var(--line);padding:4px 0}
  summary{cursor:pointer;font-weight:600;padding:5px 0;color:#fff}
  .row{display:grid;grid-template-columns:1fr 78px;gap:2px 8px;align-items:center;margin:5px 0}
  .row label{grid-column:1 / span 2;color:var(--dim);font-size:12px}
  .row input[type=range]{width:100%;accent-color:var(--acc)}
  input[type=number],input[type=text],select{background:#0f1216;color:var(--txt);border:1px solid var(--line);border-radius:4px;padding:3px 5px;width:100%}
  button{background:#2a313c;color:var(--txt);border:1px solid #3a4351;border-radius:5px;padding:6px 10px;cursor:pointer}
  button:hover{border-color:var(--acc)} button.primary{background:var(--acc);color:#111;border-color:var(--acc);font-weight:700}
  .line{display:flex;gap:6px;align-items:center} .line>*{flex:1} .line>label{flex:0 0 auto;color:var(--dim)}
  #view{flex:1;position:relative;min-width:0}
  canvas{width:100%;height:100%;display:block;touch-action:none}
  #bar{position:absolute;top:8px;left:8px;right:8px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;pointer-events:none}
  #bar>*{pointer-events:auto;background:rgba(27,31,38,.88);border:1px solid var(--line);border-radius:6px;padding:4px 8px}
  #bar label{display:flex;gap:5px;align-items:center;color:var(--txt)}
  #bar input[type=range]{width:90px;accent-color:var(--acc)}
  #status{position:absolute;left:10px;bottom:8px;right:110px;width:fit-content;white-space:pre-wrap;color:var(--dim);background:rgba(20,23,28,.8);padding:3px 8px;border-radius:5px}
  #spin{position:absolute;right:12px;bottom:10px;color:var(--acc);font-weight:700}
  #result,#changed{font-size:12px;color:var(--dim);white-space:pre-wrap;word-break:break-all;max-height:170px;overflow:auto}
  .sw{width:11px;height:11px;border-radius:2px;display:inline-block}
</style></head><body>
<div id="app">
  <div id="side">
    <div style="padding:10px;border-bottom:1px solid var(--line)"><b style="font-size:15px">Case Studio</b>
      <span style="color:var(--dim)"> &nbsp;drag to rotate &middot; right-drag or shift-drag to pan &middot; wheel to zoom</span></div>
    <div id="params"></div>
    <div id="foot">
      <div class="line"><label>Preview quality</label>
        <select id="pq"><option value="0.8">fast (0.8 mm)</option><option value="0.6" selected>0.6 mm</option><option value="0.5">0.5 mm</option></select></div>
      <div class="line"><label>Preset</label><select id="presetList"></select>
        <button id="loadPreset" style="flex:0 0 auto">Load</button></div>
      <div class="line"><input id="presetName" type="text" placeholder="preset name (e.g. blu_bold_n4)">
        <button id="savePreset" style="flex:0 0 auto">Save</button>
        <button id="resetBtn" style="flex:0 0 auto">Reset</button>
        <button id="changedBtn" style="flex:0 0 auto">Changed values</button></div>
      <pre id="changed" style="display:none;margin:0"></pre>
      <div class="line"><label>Export folder</label><input id="folder" type="text"></div>
      <div class="line"><button id="exportBtn" class="primary">Export STEP files</button></div>
      <div id="result"></div>
    </div>
  </div>
  <div id="view">
    <canvas id="gl"></canvas>
    <div id="bar">
      <label><span class="sw" style="background:#9ea8b8"></span><input type="checkbox" id="vShell" checked> Back shell</label>
      <label><span class="sw" style="background:#59667a"></span><input type="checkbox" id="vFrame" checked> Front frame</label>
      <label><span class="sw" style="background:#f2732a"></span><input type="checkbox" id="vSleeve" checked> Sleeve</label>
      <label>Sleeve opacity <input type="range" id="sleeveA" min="0.15" max="1" step="0.05" value="1"></label>
      <label>Exploded <input type="range" id="explode" min="0" max="40" step="1" value="0"></label>
      <label><input type="checkbox" id="cutOn"> Cutaway <input type="range" id="cutX" min="-45" max="45" step="0.5" value="0"></label>
      <button id="vFront">Front</button><button id="vBack">Back</button><button id="vTop">Top end</button><button id="vIso">Iso</button>
    </div>
    <div id="status">starting&hellip;</div><div id="spin"></div>
  </div>
</div>
<script>
(async function(){
"use strict";
const $ = s => document.querySelector(s);
const status = t => { $('#status').textContent = t; };

// ---------------------------------------------------------------- parameter panel
const specResp = await (await fetch('/api/spec')).json();
const DEFAULTS = specResp.defaults;
let params = Object.assign({}, DEFAULTS);
const rowEls = {};
let tm = null;
function schedule(){ clearTimeout(tm); tm = setTimeout(preview, 120); }
function decimals(step){ const s = String(step); return s.indexOf('.') >= 0 ? s.split('.')[1].length : 0; }

let curGroup = null, curBody = null, groupIdx = 0;
specResp.spec.forEach(([group, key, label, def, min, max, step]) => {
  if (group !== curGroup){
    const d = document.createElement('details'); d.open = (groupIdx === 0);
    const s = document.createElement('summary'); s.textContent = group; d.appendChild(s);
    curBody = document.createElement('div'); d.appendChild(curBody); $('#params').appendChild(d);
    curGroup = group; groupIdx++;
  }
  const row = document.createElement('div'); row.className = 'row';
  const lab = document.createElement('label'); lab.textContent = label;
  const rng = document.createElement('input'); rng.type = 'range'; rng.min = min; rng.max = max; rng.step = step; rng.value = def;
  const num = document.createElement('input'); num.type = 'number'; num.min = min; num.max = max; num.step = step; num.value = def;
  rng.addEventListener('input', () => { num.value = (+rng.value).toFixed(decimals(step)); params[key] = +rng.value; schedule(); });
  num.addEventListener('input', () => { if (num.value === '' || isNaN(+num.value)) return; rng.value = num.value; params[key] = +num.value; schedule(); });
  row.append(lab, rng, num); curBody.appendChild(row);
  rowEls[key] = {rng, num, step};
});
function setParams(p){
  params = Object.assign({}, DEFAULTS, p);
  for (const k in rowEls){ rowEls[k].rng.value = params[k]; rowEls[k].num.value = (+params[k]).toFixed(decimals(rowEls[k].step)); }
  schedule();
}

// ---------------------------------------------------------------- WebGL viewer
const canvas = $('#gl');
const gl = canvas.getContext('webgl2', {antialias: true});
if (!gl){ status('This browser has no WebGL2 - try a recent Chrome, Chromium or Firefox.'); return; }

const VS = `#version 300 es
in vec3 aPos; in vec3 aNrm;
uniform mat4 uProj; uniform mat4 uView; uniform vec3 uOff;
out vec3 vN; out vec3 vW;
void main(){ vec3 w = aPos + uOff; vW = w; vec4 p = uView * vec4(w, 1.0); vN = mat3(uView) * aNrm; gl_Position = uProj * p; }`;
const FS = `#version 300 es
precision highp float;
in vec3 vN; in vec3 vW; uniform vec4 uColor; uniform float uClipX; out vec4 o;
void main(){
  if (vW.x > uClipX) discard;
  vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n;
  float d1 = max(dot(n, normalize(vec3(0.4, 0.6, 0.7))), 0.0);
  float d2 = max(dot(n, normalize(vec3(-0.6, -0.3, 0.4))), 0.0) * 0.35;
  float rim = pow(1.0 - max(n.z, 0.0), 2.0) * 0.12;
  o = vec4(uColor.rgb * (0.26 + 0.74 * d1 + d2) + rim, uColor.a);
}`;
function shader(type, src){ const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }
const prog = gl.createProgram();
gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS));
gl.bindAttribLocation(prog, 0, 'aPos'); gl.bindAttribLocation(prog, 1, 'aNrm'); gl.linkProgram(prog);
if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
const U = {}; ['uProj','uView','uOff','uColor','uClipX'].forEach(n => U[n] = gl.getUniformLocation(prog, n));

function persp(fovy, aspect, near, far){
  const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return new Float32Array([f/aspect,0,0,0, 0,f,0,0, 0,0,(far+near)*nf,-1, 0,0,2*far*near*nf,0]);
}
const sub = (a,b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]];
const cross = (a,b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
const dot = (a,b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const norm = a => { const l = Math.hypot(a[0],a[1],a[2]) || 1; return [a[0]/l, a[1]/l, a[2]/l]; };
function lookAt(eye, tgt, up){
  const z = norm(sub(eye, tgt)), x = norm(cross(up, z)), y = cross(z, x);
  return {m: new Float32Array([x[0],y[0],z[0],0, x[1],y[1],z[1],0, x[2],y[2],z[2],0, -dot(x,eye),-dot(y,eye),-dot(z,eye),1]), x, y};
}
const cam = {az: 0.55, el: 0.45, dist: 330, tgt: [0, 0, 6]};
const FOV = 35 * Math.PI / 180;
let needs = true; const redraw = () => { needs = true; };

const COLORS = {shell: [0.62,0.66,0.72], frame: [0.35,0.40,0.48], sleeve: [0.95,0.45,0.15]};
const meshes = {};
function b64buf(b64){ const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; }
function makeMesh(m){
  const pos = new Float32Array(b64buf(m.pos)), nrm = new Float32Array(b64buf(m.nrm)), idx = new Uint32Array(b64buf(m.idx));
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const pb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
  const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
  gl.bindVertexArray(null);
  return {vao, pb, nb, ib, n: idx.length};
}
function freeMesh(m){ gl.deleteVertexArray(m.vao); gl.deleteBuffer(m.pb); gl.deleteBuffer(m.nb); gl.deleteBuffer(m.ib); }

function resize(){
  const r = window.devicePixelRatio || 1, w = Math.max(1, Math.floor(canvas.clientWidth * r)), h = Math.max(1, Math.floor(canvas.clientHeight * r));
  if (canvas.width !== w || canvas.height !== h){ canvas.width = w; canvas.height = h; }
}
function draw(){
  needs = false; resize();
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(0.078, 0.09, 0.11, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  const eye = [cam.tgt[0] + cam.dist*Math.sin(cam.az)*Math.cos(cam.el), cam.tgt[1] + cam.dist*Math.sin(cam.el), cam.tgt[2] + cam.dist*Math.cos(cam.az)*Math.cos(cam.el)];
  const V = lookAt(eye, cam.tgt, [0,1,0]);
  const P = persp(FOV, canvas.width / canvas.height, 5, 2000);
  gl.useProgram(prog);
  gl.uniformMatrix4fv(U.uProj, false, P); gl.uniformMatrix4fv(U.uView, false, V.m);
  gl.uniform1f(U.uClipX, $('#cutOn').checked ? +$('#cutX').value : 1e6);
  const E = +$('#explode').value;
  const off = {shell: [0,0,-E], frame: [0,0,E], sleeve: [0,0,2.6*E]};
  const alpha = {shell: 1, frame: 1, sleeve: +$('#sleeveA').value};
  const vis = {shell: $('#vShell').checked, frame: $('#vFrame').checked, sleeve: $('#vSleeve').checked};
  for (const pass of [0, 1]){
    gl.depthMask(pass === 0); if (pass === 1) { gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); } else gl.disable(gl.BLEND);
    for (const name of ['shell', 'frame', 'sleeve']){
      const m = meshes[name]; if (!m || !vis[name]) continue;
      const translucent = alpha[name] < 0.99; if ((pass === 1) !== translucent) continue;
      const c = COLORS[name]; gl.uniform4f(U.uColor, c[0], c[1], c[2], alpha[name]);
      gl.uniform3f(U.uOff, off[name][0], off[name][1], off[name][2]);
      gl.bindVertexArray(m.vao); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0);
    }
  }
  gl.depthMask(true); gl.disable(gl.BLEND); gl.bindVertexArray(null);
}
(function loop(){ if (needs) draw(); requestAnimationFrame(loop); })();
new ResizeObserver(redraw).observe(canvas);
['vShell','vFrame','vSleeve','sleeveA','explode','cutOn','cutX'].forEach(id => $('#'+id).addEventListener('input', redraw));

// mouse
let drag = null;
canvas.addEventListener('contextmenu', e => e.preventDefault());
canvas.addEventListener('pointerdown', e => { canvas.setPointerCapture(e.pointerId); drag = {x: e.clientX, y: e.clientY, pan: e.button === 2 || e.shiftKey}; });
canvas.addEventListener('pointerup', e => { drag = null; });
canvas.addEventListener('pointermove', e => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY;
  if (drag.pan){
    const eye = [Math.sin(cam.az)*Math.cos(cam.el), Math.sin(cam.el), Math.cos(cam.az)*Math.cos(cam.el)];
    const V = lookAt(eye, [0,0,0], [0,1,0]); const k = cam.dist * Math.tan(FOV/2) * 2 / canvas.clientHeight;
    for (let i = 0; i < 3; i++) cam.tgt[i] += (-dx * V.x[i] + dy * V.y[i]) * k;
  } else {
    cam.az -= dx * 0.008; cam.el = Math.max(-1.52, Math.min(1.52, cam.el + dy * 0.008));
  }
  redraw();
});
canvas.addEventListener('wheel', e => { e.preventDefault(); cam.dist = Math.max(40, Math.min(1200, cam.dist * Math.exp(e.deltaY * 0.001))); redraw(); }, {passive: false});
const setView = (az, el) => () => { cam.az = az; cam.el = el; redraw(); };
$('#vFront').onclick = setView(0, 0); $('#vBack').onclick = setView(Math.PI, 0);
$('#vTop').onclick = setView(0, 1.5); $('#vIso').onclick = setView(0.55, 0.45);

// ---------------------------------------------------------------- live preview
let building = false, dirty = false, firstLoad = true;
async function preview(){
  if (building){ dirty = true; return; }
  building = true; dirty = false; $('#spin').textContent = 'building\u2026';
  const t0 = performance.now();
  try {
    const r = await fetch('/api/preview', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({params, res: +$('#pq').value})});
    const j = await r.json();
    if (j.error){ status('Error: ' + j.error); }
    else {
      for (const name of ['shell', 'frame', 'sleeve']){
        if (meshes[name]){ freeMesh(meshes[name]); delete meshes[name]; }
        if (j.parts[name]) meshes[name] = makeMesh(j.parts[name]);
      }
      const bb = j.bbox;
      if (firstLoad){ cam.tgt = [(bb[0]+bb[3])/2, (bb[1]+bb[4])/2, (bb[2]+bb[5])/2]; firstLoad = false; }
      const missing = ['shell','frame','sleeve'].filter(n => !j.parts[n]);
      status('built in ' + Math.round(performance.now() - t0) + ' ms \u00b7 overall ' + (bb[3]-bb[0]).toFixed(1) + ' \u00d7 ' + (bb[4]-bb[1]).toFixed(1) + ' \u00d7 ' + (bb[5]-bb[2]).toFixed(1) + ' mm' +
             (missing.length ? ' \u00b7 EMPTY: ' + missing.join(', ') : ''));
      redraw();
    }
  } catch (e){ status('Error: ' + e); }
  building = false; $('#spin').textContent = '';
  if (dirty) preview();
}
$('#pq').addEventListener('change', preview);

// ---------------------------------------------------------------- presets, changed values, export
async function refreshPresets(){
  const j = await (await fetch('/api/presets')).json();
  $('#presetList').innerHTML = j.names.map(n => '<option>' + n + '</option>').join('');
}
$('#savePreset').onclick = async () => {
  const name = $('#presetName').value.trim(); if (!name){ status('Type a preset name first.'); return; }
  const j = await (await fetch('/api/presets', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name, params})})).json();
  status(j.error ? 'Error: ' + j.error : 'Saved preset ' + j.name); refreshPresets();
};
$('#loadPreset').onclick = async () => {
  const n = $('#presetList').value; if (!n) return;
  const j = await (await fetch('/api/presets/' + encodeURIComponent(n))).json();
  if (j.error){ status('Error: ' + j.error); return; }
  setParams(j.params); $('#presetName').value = n;
};
$('#resetBtn').onclick = () => setParams({});
$('#changedBtn').onclick = () => {
  const el = $('#changed'); const lines = [];
  for (const k in params) if (Math.abs(params[k] - DEFAULTS[k]) > 1e-9) lines.push(k + ' = ' + params[k] + '   (default ' + DEFAULTS[k] + ')');
  el.textContent = lines.length ? lines.join('\n') : 'No changes from defaults.';
  el.style.display = el.style.display === 'none' ? 'block' : 'none';
};
$('#folder').value = specResp.default_folder;
$('#exportBtn').onclick = async () => {
  const btn = $('#exportBtn'); btn.disabled = true; $('#result').textContent = 'Exporting STEP files\u2026';
  try {
    const r = await fetch('/api/export', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({params, folder: $('#folder').value, name: $('#presetName').value})});
    const j = await r.json();
    if (j.error){ $('#result').textContent = 'Error: ' + j.error; }
    else {
      $('#result').innerHTML = '';
      const t = document.createElement('div');
      t.textContent = 'Done in ' + j.seconds + ' s \u2192 ' + j.folder + '\n' + j.files.map(f => f.name + '  (' + f.mb + ' MB' + (f.valid ? '' : ', WARNING: solid failed the validity check') + ')').join('\n');
      $('#result').appendChild(t);
      const ob = document.createElement('button'); ob.textContent = 'Open folder'; ob.style.marginTop = '6px';
      ob.onclick = () => fetch('/api/open_folder', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({folder: j.folder})});
      $('#result').appendChild(ob);
    }
  } catch (e){ $('#result').textContent = 'Error: ' + e; }
  btn.disabled = false;
};

refreshPresets(); preview();
})().catch(e => { document.getElementById('status').textContent = 'Startup error: ' + e; console.error(e); });
</script></body></html>
"""
