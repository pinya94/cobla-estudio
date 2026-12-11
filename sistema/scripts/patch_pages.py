"""Patches the study engine in site_template.html and in already-built piece pages:
  - playhead: a line that moves note by note (plus the measure box) and auto-scrolls the page
  - opens on the first section where your voice plays
  - secure loader: piece data/images/downloads are AES-encrypted (see encrypt_site.py) and decrypted
    in the browser with the group password; the engine runs as window.runEngine()
python3 patch_pages.py <file.html> [...]   (idempotent)"""
import re, sys

MARK = "/*PATCH:playhead-v1*/"


def rep(t, a, b):
    assert a in t, "no encontrado: " + a[:70]
    return t.replace(a, b, 1)


def patch_engine(t):
    if MARK in t:
        return t
    # canvas: resize only when needed (draw() now runs every frame while playing)
    t = rep(t, '''  ov.width=Math.round(r.width*dpr); ov.height=Math.round(r.height*dpr);
  ctx2.clearRect(0,0,ov.width,ov.height);''', '''  const W_=Math.round(r.width*dpr), H_=Math.round(r.height*dpr);
  if(ov.width!==W_||ov.height!==H_){ ov.width=W_; ov.height=H_; }
  ctx2.clearRect(0,0,ov.width,ov.height);''')
    # cursor: soft box + moving line
    t = rep(t, '''  if(cursorM){ const R=boxRect(cursorM); if(R && R.page===S.page){ ctx2.strokeStyle="#b5462b"; ctx2.lineWidth=3*(window.devicePixelRatio||1); ctx2.strokeRect(R.x+1,R.y+1,R.w-2,R.h-2); } }
}''', '''  if(cursorM){ const R=boxRect(cursorM); if(R && R.page===S.page){ const d=(window.devicePixelRatio||1);
    ctx2.strokeStyle="rgba(181,70,43,.55)"; ctx2.lineWidth=2*d; ctx2.strokeRect(R.x+1,R.y+1,R.w-2,R.h-2);
    const x=playX(cursorM); if(x!=null){ const b=BOX[cursorM], sy=ov.height/PH, sx=ov.width/PW;
      ctx2.fillStyle="rgba(214,59,59,.18)"; ctx2.fillRect(x*sx-7*d,(b.top-14)*sy,14*d,(b.bot-b.top+28)*sy);
      ctx2.fillStyle="#d63b3b"; ctx2.fillRect(x*sx-1.5*d,(b.top-14)*sy,3*d,(b.bot-b.top+28)*sy); } } }
}
''' + MARK + '''
let playT=null;
function myNotesIn(n){ if(!myNotesIn.c){ myNotesIn.c={}; (PARTS[ME]?PARTS[ME].notes:[]).forEach(x=>{ (myNotesIn.c[x[3]]=myNotesIn.c[x[3]]||[]).push(x); }); } return myNotesIn.c[n]||[]; }
function playX(n){
  // x of the playhead in page units: snaps to the noteheads when we know them, else proportional to time
  if(playT==null || !S.st || S.st[n]==null) return null;
  const b=BOX[n]; if(!b) return null;
  const x0=(b.x0==null? b.x1-45 : b.x0)+4, x1=b.x1-3;
  const tIn=playT-S.st[n], len=M[n-1].cap*spq(n), q=M[n-1].q0;
  const nx=(DATA.noteX||{})[n], mine=myNotesIn(n);
  if(nx && nx.length===mine.length && mine.length){
    const ts=mine.map(x=>(x[0]-q)*spq(n));
    let k=-1; for(let i=0;i<ts.length;i++) if(ts[i]<=tIn+1e-3) k=i;
    if(k<0){ const f=Math.max(0,tIn/Math.max(1e-3,ts[0])); return x0+(nx[0]-x0)*f; }
    const tA=ts[k], tB=k+1<ts.length? ts[k+1] : len, xA=nx[k], xB=k+1<nx.length? nx[k+1] : x1;
    return xA+(xB-xA)*Math.min(1,Math.max(0,(tIn-tA)/Math.max(1e-3,tB-tA)));
  }
  return x0+(x1-x0)*Math.min(1,Math.max(0,tIn/Math.max(1e-3,len)));
}
function keepInView(n){
  const R=boxRect(n); if(!R) return;
  const r=img.getBoundingClientRect(), dpr=window.devicePixelRatio||1, y=r.top+R.y/dpr, h=R.h/dpr;
  if(y<90 || y+h>window.innerHeight-20) window.scrollBy({top:y-window.innerHeight*0.33, behavior:"smooth"});
}''')
    t = rep(t, '''  if(cur!==cursorM){ cursorM=cur; const bx=BOX[cur]; if(bx && bx.page!==S.page) showPage(bx.page); draw(); }''',
            '''  playT=t;
  if(cur!==cursorM){ cursorM=cur; const bx=BOX[cur]; if(bx && bx.page!==S.page) showPage(bx.page); keepInView(cur); }
  draw();''')
    t = rep(t, '''  cursorM=null; draw();''', '''  cursorM=null; playT=null; draw();''')
    # open on a section where my voice plays
    t = rep(t, '''function initUI(){''', '''function initUI(){
  { const has=i=>(PARTS[ME]?PARTS[ME].notes:[]).some(x=>x[3]>=SECTIONS[i].start && x[3]<=SECTIONS[i].end);
    if(!(S.sec<SECTIONS.length) || !has(S.sec)){ const f=SECTIONS.findIndex((s,i)=>has(i)); S.sec= f<0?0:f; } }''')
    return t


LOADER_START = '<script>try{ if(localStorage.getItem("cpm_ok")!=="1") location.replace("../index.html"); }catch(e){}</script>'


def patch_secure(t):
    if "<!--LOADER-->" in t:
        return t
    a = t.index(LOADER_START)
    b = t.index('<script>\n"use strict";')
    old = t[a:b]
    voice = old[old.index("(function(){") + len("(function(){"):old.index("})();")]
    voice = voice.replace("window.PAGES=[...Array(V.pages)].map((_,i)=>`img/${v}-${i+1}.jpg`);",
                          "window.PAGES=await Promise.all([...Array(V.pages)].map((_,i)=>CPM.fetchDec(`img/${v}-${i+1}.jpg.enc`).then(u=>URL.createObjectURL(new Blob([u],{type:\"image/jpeg\"})))));")
    new = '''<!--LOADER-->
<script src="../cpm.js"></script>
<script>
(async function(){
  try{
    if(!(await CPM.key())){ location.replace("../index.html"); return; }
    (0,eval)(new TextDecoder().decode(await CPM.fetchDec("data.js.enc")));
''' + voice + '''
  }catch(e){ console.error(e); CPM.forget(); location.replace("../index.html"); return; }
  window.runEngine();
})();
</script>
<!--/LOADER-->
'''
    t = t[:a] + new + t[b:]
    t = rep(t, '<script>\n"use strict";', '<script>\nwindow.runEngine = function(){\n"use strict";')
    t = rep(t, 'initUI();\n</script>', 'initUI();\n};\n</script>')
    t = rep(t, '''  $("dl").innerHTML=`<a href="pdf/${ME}.pdf" target="_blank"><button>📄 PDF anotado</button></a> <a href="${DATA.files.xml}" download><button>🎼 MusicXML</button></a> <a href="${DATA.files.mid}" download><button>🎹 MIDI</button></a>`;''',
            '''  $("dl").innerHTML=`<button data-f="pdf/${ME}.pdf">📄 PDF anotado</button> <button data-f="${DATA.files.xml}">🎼 MusicXML</button> <button data-f="${DATA.files.mid}">🎹 MIDI</button>`;
  $("dl").querySelectorAll("button").forEach(bt=>bt.onclick=()=>CPM.download(bt.dataset.f));''')
    return t


if __name__ == "__main__":
    for f in sys.argv[1:]:
        t = open(f, encoding="utf-8").read()
        t2 = patch_engine(t)
        if "probar" not in f and ("data.js" in t2 or "<!--LOADER-->" in t2):
            t2 = patch_secure(t2)
        if t2 != t:
            open(f, "w", encoding="utf-8").write(t2)
            print("patched", f)
