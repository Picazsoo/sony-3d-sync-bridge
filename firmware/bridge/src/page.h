// SPDX-License-Identifier: GPL-2.0-or-later
// The tuning page, served by the ESP32 itself.
#pragma once
static const char PAGE[] PROGMEM = R"HTML(<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>3D glasses tuning</title><style>
:root{color-scheme:dark}body{font:17px system-ui,sans-serif;background:#111;color:#ddd;margin:0 auto;padding:16px;max-width:480px}
h1{font-size:20px;margin:0 0 12px}section{background:#1d1d1d;border-radius:10px;padding:14px;margin:0 0 14px}
label{display:flex;justify-content:space-between;margin-bottom:8px}input[type=range]{width:100%;height:36px;margin:0}
.row{display:flex;gap:8px;margin-top:8px}button{flex:1;min-height:48px;font:inherit;color:#eee;background:#333;border:0;border-radius:8px}
button:active{background:#555}small{color:#999;display:block;margin-top:8px}#st{font-weight:600}
</style></head><body><h1>3D glasses tuning</h1>
<section><div id="st" role="status">Connecting…</div><small id="more"></small></section>
<section><label for="shift">Delay after sync <output id="shiftv"></output></label>
<input type="range" id="shift" min="0" max="16600" step="50">
<div class="row"><button data-k="shift" data-d="-500">−0.5</button><button data-k="shift" data-d="-50">−0.05</button><button data-k="shift" data-d="50">+0.05</button><button data-k="shift" data-d="500">+0.5</button></div>
<small>When the lenses open. Move it until there is no double image.</small></section>
<section><label for="width">Open time per eye <output id="widthv"></output></label>
<input type="range" id="width" min="500" max="7900" step="50">
<div class="row"><button data-k="width" data-d="-250">−0.25</button><button data-k="width" data-d="250">+0.25</button></div>
<small id="wnote"></small>
<button id="follow" style="width:100%;margin-top:8px"></button></section>
<section><button id="swap" style="width:100%">Swap eyes</button><small>Use it if depth looks inside out.</small></section>
<section><button id="flat" style="width:100%"></button><small>2D shows both eyes the same picture. It ends when the ESP32 restarts or sleeps.</small></section>
<section><button id="off" style="width:100%">Done: turn Wi-Fi off</button>
<small>Settings are saved by themselves.</small></section>
<script>
const $=i=>document.getElementById(i);let hold=0,busy=false,next=null,done=false;
function show(s){$('st').textContent=!s.bt?'Bluetooth failed to start':s.locked?'Locked to the projector, '+(1e6/s.period).toFixed(3)+' Hz':'No 3D signal (lenses stay open)';
$('more').textContent='Eyes '+(s.swap?'swapped':'normal')+', jitter '+s.jitter.toFixed(0)+' µs, errors '+s.errors;
$('flat').textContent=s.flat?'Back to 3D':'Watch in 2D';$('swap').textContent=s.flat?'Use the other eye\'s picture':'Swap eyes';$('width').disabled=s.following;$('follow').textContent=s.follow?'Use a fixed open time':'Follow the projector\'s Bri\'ness menu';
$('wnote').textContent=s.following?'Set by 3D Glasses Bri\'ness in the projector\'s menu.':(s.follow&&s.locked?'The projector\'s setting cannot be read, so this fixed time is used. ':'')+'Longer is brighter, shorter has less ghosting.';
for(const b of document.querySelectorAll('[data-k=width]'))b.disabled=s.following;
if(Date.now()>hold)for(const k of['shift','width']){if(k=='shift'&&s.period)$(k).max=Math.floor(s.period/50)*50;$(k).value=s[k];label(k)}}
function label(k){$(k+'v').textContent=($(k).value/1000).toFixed(2)+' ms'}
async function send(q){if(busy){next=q||next;return}busy=true;try{const r=await fetch('/api'+(q?'?'+q:''),{method:q?'POST':'GET',signal:AbortSignal.timeout(3000)});show(await r.json())}catch(e){if(!done)$('st').textContent='No answer from the ESP32'}busy=false;if(next){const n=next;next=null;send(n)}}
function set(k){hold=Date.now()+1500;label(k);send(k+'='+$(k).value)}
for(const k of['shift','width'])$(k).oninput=()=>set(k);
for(const b of document.querySelectorAll('[data-k]'))b.onclick=()=>{const r=$(b.dataset.k);r.value=+r.value+ +b.dataset.d;set(b.dataset.k)};
$('swap').onclick=()=>send('swap=1');$('flat').onclick=()=>send('flat=1');$('follow').onclick=()=>send('follow=1');
$('off').onclick=()=>{done=true;send('off=1');clearInterval(t);$('st').textContent='Wi-Fi is off.'};
const t=setInterval(()=>send(''),1000);send('');
</script></body></html>)HTML";
