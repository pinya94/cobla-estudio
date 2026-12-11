"""Build the public «Probar con tu partitura» page from the same study engine as the cobla pieces.
python3 build_probar.py <site_dir>   (copies sistema/probar/* into <site_dir>/probar/)"""
import os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
site = sys.argv[1]
src_dir = os.path.join(HERE, "..", "probar")
out_dir = os.path.join(site, "probar")
os.makedirs(os.path.join(out_dir, "lib"), exist_ok=True)

t = open(os.path.join(HERE, "site_template.html"), encoding="utf-8").read()


def rep(a, b, s):
    assert a in s, "no encontrado: " + a[:80]
    return s.replace(a, b, 1)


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
window.__test = { S, PHASES, setRange(a,b){ S.from=a; S.to=b; refresh(); }, A4: () => A4,
  perfectPlayer(){ startMic = async ()=>{ ensureAudio(); if(micOn) return true; analyser=AC.createAnalyser(); analyser.fftSize=4096; master.connect(analyser); micBuf=new Float32Array(4096); micOn=true; return true; }; PHASES[1].mix={[ME]:1}; S.latency=0; } };
};
</script>''', t)

# 3) voice change rebuilds in place; no downloads card for uploaded scores
t = rep('$("vozSel").onchange=e=>{ location.search="?v="+e.target.value; };', '$("vozSel").onchange=e=>{ window.switchVoice(e.target.value); };', t)
t = rep('''  $("dl").innerHTML=`<button data-f="pdf/${ME}.pdf">PDF anotado</button> <button data-f="${DATA.files.xml}">MusicXML</button> <button data-f="${DATA.files.mid}">MIDI</button>`;
  $("dl").querySelectorAll("button").forEach(bt=>bt.onclick=()=>CPM.download(bt.dataset.f));''',
        '''  $("dl").closest(".card").style.display="none";''', t)
t = rep('Empieza por la fase 1 de la Introducció.', 'Empieza por la fase 1 de la primera sección.', t)
t = rep('<button id="setBtn">Ajustes</button>', '<button id="setBtn">Ajustes</button>\n    <button onclick="openUpload()" title="Subir otra partitura">Otra partitura</button>', t)

# 4) app wrapper + upload screen
t = rep('<body>\n<header class="hdr">', '''<body>
<div id="upload">
  <header class="hdr"><div class="hrow">
    <a class="back" href="../index.html" title="Inicio">←</a>
    <div class="ttlwrap"><h1>Estudia tu voz</h1><small>con tu propia partitura · gratis · sin registro</small></div>
  </div></header>
  <div class="upwrap">
    <h2 class="uph1">Sube tu partitura y practica <span class="mark">por fases</span></h2>
    <p class="upsub">Escucha tu voz, tócala mientras el micro te corrige y después súmate a la base, a tus compañeros y a todo el grupo. Todo pasa en tu navegador: el archivo no sale de tu ordenador.</p>
    <label id="drop" class="drop"><input id="upFile" type="file" accept=".mid,.midi,.kar,.xml,.musicxml,.mxl" hidden>
      <b>Arrastra aquí tu partitura</b><span>o toca para elegir el archivo · MIDI (.mid) o MusicXML (.musicxml, .xml, .mxl)</span></label>
    <div id="upPick" style="display:none" class="upcard">
      <div id="upTitle" class="uptitle"></div>
      <div class="uprow"><select id="upVoice"></select><button id="upGo" class="primary">Empezar a estudiar ▶</button></div>
    </div>
    <p id="upStatus" class="upstatus"></p>
    <h3 class="uph3">¿No tienes una a mano? Prueba una de estas</h3>
    <div class="demos">
      <button class="demo" data-demo="ejemplo_orquesta.musicxml" data-voice="violin_i"><b>Serenata de prueba</b><span>Orquesta · 11 voces</span><small>Flauta, oboe, clarinete, fagot, trompa, timbales, violines, viola, violonchelo y contrabajo</small></button>
      <button class="demo" data-demo="ejemplo_banda.musicxml" data-voice="clarinete"><b>Marcha de prueba</b><span>Banda · 10 voces</span><small>Flauta, clarinete, saxos, trompeta, trombón, bombardino, tuba, caja y bombo con platos</small></button>
      <button class="demo" data-demo="ejemplo_grupo.musicxml" data-voice="voz"><b>Groove de prueba</b><span>Grupo moderno · 6 voces</span><small>Voz, saxo, piano, guitarra eléctrica, bajo eléctrico y batería</small></button>
    </div>
    <div class="facts">
      <div><b>5 fases</b><span>escuchar · tú solo · con la base · con compañeros · con todo el grupo</span></div>
      <div><b>Micro</b><span>te dice qué nota fallas y si vas pronto o tarde (en percusión, solo el ritmo)</span></div>
      <div><b>Afinación</b><span>elige La = 415, 440, 442… o deja que la app detecte la de tu instrumento</span></div>
    </div>
    <p class="hint">¿Solo tienes la partitura en PDF o en papel? Esta versión no lee PDF: expórtala desde tu programa de notación (MuseScore, Finale, Sibelius, Dorico…) o pide el MIDI. Usa Chrome y auriculares cuando la app te escuche.</p>
  </div>
</div>
<div id="vrvHost" style="position:absolute;left:-10000px;top:0;width:840px;visibility:hidden"></div>
<div id="app" style="display:none">
<header class="hdr">''', t)
t = rep('</dialog>\n', '</dialog>\n</div>\n', t)
t = rep('</style>', '''.upwrap{max-width:880px;margin:0 auto;padding:28px 18px 40px}
.uph1{font-size:30px;line-height:1.15;margin:0 0 10px;text-transform:uppercase;letter-spacing:.01em}
.mark{background:var(--acc);padding:0 6px;border:2px solid var(--ink);border-radius:6px;box-shadow:var(--sh);display:inline-block}
.upsub{color:var(--mute);margin:0 0 20px;max-width:680px}
.drop{display:flex;flex-direction:column;gap:6px;align-items:center;justify-content:center;text-align:center;padding:38px 18px;border:2px dashed var(--ink);border-radius:12px;background:var(--card);cursor:pointer}
.drop.over{background:var(--acc)}
.drop b{font-size:19px;text-transform:uppercase} .drop span{color:var(--mute);font-size:14px}
.uprow{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}
.upcard{background:var(--card);border:2px solid var(--ink);border-radius:var(--r);padding:14px 16px;margin-top:16px;box-shadow:4px 4px 0 var(--ink)}
.uptitle{font-weight:700}
.upstatus{min-height:22px;font-size:14px;margin:12px 0 6px}
#upVoice{min-width:240px;max-width:100%}
.uph3{font-size:13px;text-transform:uppercase;letter-spacing:.08em;margin:22px 0 10px}
.demos{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.demo{display:flex;flex-direction:column;align-items:flex-start;gap:3px;text-align:left;padding:14px 15px;background:var(--card)}
.demo b{font-size:16px;text-transform:uppercase}
.demo span{font-size:12px;font-weight:700;background:var(--acc);border:1.5px solid var(--ink);border-radius:5px;padding:0 6px}
.demo small{color:var(--mute);font-size:12.5px;margin-top:4px}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:26px 0 14px}
.facts div{border-top:2px solid var(--ink);padding-top:8px}
.facts b{display:block;text-transform:uppercase;font-size:13px}
.facts span{font-size:13px;color:var(--mute)}
</style>''', t)
t = rep('<title>Estudio de partitura</title>', '<title>Estudia tu voz con tu partitura · gratis</title>', t)

open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8").write(t)
for f in os.listdir(out_dir):
    if f.endswith(".musicxml"):
        os.remove(os.path.join(out_dir, f))
for f in os.listdir(src_dir):
    p = os.path.join(src_dir, f)
    if os.path.isfile(p):
        shutil.copy(p, os.path.join(out_dir, f))
    elif f == "lib":
        for g in os.listdir(p):
            shutil.copy(os.path.join(p, g), os.path.join(out_dir, "lib", g))
print("probar ok:", out_dir)
