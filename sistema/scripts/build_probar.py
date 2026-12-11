"""Build the public «Probar con tu partitura» page from the same study engine as the cobla pieces.
python3 build_probar.py <site_dir>   (copies sistema/probar/* into <site_dir>/probar/)"""
import os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
site = sys.argv[1]
src_dir = os.path.join(HERE, "..", "probar")
out_dir = os.path.join(site, "probar")
os.makedirs(os.path.join(out_dir, "lib"), exist_ok=True)

t = open(os.path.join(HERE, "site_template.html"), encoding="utf-8").read()


def rep(a, b, s, count=1):
    assert a in s, a[:80]
    return s.replace(a, b, count)


# 1) data loading: no password — the page builds DATA from the uploaded file
start = t.index('<!--LOADER-->')
end = t.index('<!--/LOADER-->') + len('<!--/LOADER-->')
t = t[:start] + '''<script src="lib/verovio-toolkit-wasm.js"></script>
<script src="lib/Midi.js"></script>
<script src="lib/fflate.js"></script>
<script src="probar.js"></script>
''' + t[end:]

# 2) the engine is already wrapped as window.runEngine(); add stop + test hooks
t = rep('initUI();\n};\n</script>', '''initUI();
window.__stopEngine = () => { try{ if(S.playing) stop(true); }catch(e){} };
// test hooks (used by the automatic checks)
window.__test = { S, PHASES, setRange(a,b){ S.from=a; S.to=b; refresh(); },
  perfectPlayer(){ startMic = async ()=>{ ensureAudio(); if(micOn) return true; analyser=AC.createAnalyser(); analyser.fftSize=2048; master.connect(analyser); micBuf=new Float32Array(2048); micOn=true; return true; }; PHASES[1].mix={[ME]:1}; S.latency=0; } };
};
</script>''', t)

# 3) voice change rebuilds in place; no downloads card for uploaded scores
t = rep('$("vozSel").onchange=e=>{ location.search="?v="+e.target.value; };', '$("vozSel").onchange=e=>{ window.switchVoice(e.target.value); };', t)
t = rep('''  $("dl").innerHTML=`<button data-f="pdf/${ME}.pdf">📄 PDF anotado</button> <button data-f="${DATA.files.xml}">🎼 MusicXML</button> <button data-f="${DATA.files.mid}">🎹 MIDI</button>`;
  $("dl").querySelectorAll("button").forEach(bt=>bt.onclick=()=>CPM.download(bt.dataset.f));''',
        '''  $("dl").closest(".card").style.display="none";''', t)
t = rep('Empieza por la fase 1 de la Introducció.', 'Empieza por la fase 1 de la primera sección.', t)
t = rep('<a href="../index.html" style="text-decoration:none;font-size:20px" title="Todas las piezas">◀</a>',
        '<a href="../index.html" style="text-decoration:none;font-size:20px" title="Inicio">◀</a>', t)
t = rep('<button id="setBtn">⚙ Ajustes</button>', '<button id="setBtn">⚙ Ajustes</button>\n  <button onclick="openUpload()" title="Subir otra partitura">📂 Otra partitura</button>', t)

# 4) app wrapper + upload screen
t = rep('<body>\n<header>', '''<body>
<div id="upload" class="upwrap">
  <a href="../index.html" class="uphome">◀ Inicio</a>
  <h1 class="uph1">Estudia tu voz con tu propia partitura</h1>
  <p class="upsub">Sube un archivo <b>MIDI</b> o <b>MusicXML</b> (lo exportan MuseScore, Finale, Sibelius, Dorico…), elige tu voz y estudia por fases: escuchar, tocar solo con corrección por micro, con la base, con tus compañeros y con todo el grupo. Todo pasa en tu navegador: el archivo no se sube a ningún servidor.</p>
  <label id="drop" class="drop"><input id="upFile" type="file" accept=".mid,.midi,.kar,.xml,.musicxml,.mxl" hidden>
    <b>Arrastra aquí tu partitura</b><span>o toca para elegir el archivo · .mid · .musicxml · .xml · .mxl</span></label>
  <div class="uprow"><button id="demoBtn">🎻 Probar con la pieza de ejemplo (orquesta)</button></div>
  <div id="upPick" style="display:none" class="upcard">
    <div id="upTitle" class="uptitle"></div>
    <div class="uprow"><select id="upVoice"></select><button id="upGo" class="primary">Empezar a estudiar ▶</button></div>
  </div>
  <p id="upStatus" class="upstatus"></p>
  <p class="hint">¿Tienes la partitura solo en PDF o en papel? Esta versión no lee PDF: expórtala desde tu programa de notación o pide el MIDI a quien la escribió. Usa Chrome y auriculares cuando la app te escuche por el micro.</p>
</div>
<div id="vrvHost" style="position:absolute;left:-10000px;top:0;width:840px;visibility:hidden"></div>
<div id="app" style="display:none">
<header>''', t)
t = rep('</dialog>\n', '</dialog>\n</div>\n', t)
t = rep('</style>', '''.upwrap{max-width:760px;margin:0 auto;padding:26px 18px}
.uphome{color:var(--mute);text-decoration:none;font-size:14px}
.uph1{font-size:26px;margin:14px 0 6px}
.upsub{color:var(--mute);margin:0 0 18px}
.drop{display:flex;flex-direction:column;gap:4px;align-items:center;justify-content:center;text-align:center;padding:34px 16px;border:2px dashed #d6cbbb;border-radius:16px;background:var(--card);cursor:pointer}
.drop.over{border-color:var(--acc);background:#fff7f3}
.drop b{font-size:18px} .drop span{color:var(--mute);font-size:14px}
.uprow{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}
.upcard{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-top:16px}
.uptitle{font-weight:600}
.upstatus{min-height:22px;font-size:14px;margin:12px 0 6px}
#upVoice{min-width:240px;max-width:100%}
</style>''', t)
t = rep('<title>Estudio de partitura</title>', '<title>Probar con tu partitura · Estudio por fases</title>', t)

open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8").write(t)
for f in os.listdir(src_dir):
    p = os.path.join(src_dir, f)
    if os.path.isfile(p):
        shutil.copy(p, os.path.join(out_dir, f))
    elif f == "lib":
        for g in os.listdir(p):
            shutil.copy(os.path.join(p, g), os.path.join(out_dir, "lib", g))
print("probar ok:", out_dir)
