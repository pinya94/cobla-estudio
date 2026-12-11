/* Probar con tu partitura: lee MIDI o MusicXML en el navegador y prepara los datos
   para el motor de estudio (el mismo que usan las piezas de la cobla). */
"use strict";
(function(){
const $ = id => document.getElementById(id);
const STEPS = {C:0,D:2,E:4,F:5,G:7,A:9,B:11};
const KEYNAME_FIFTHS = {C:0,G:1,D:2,A:3,E:4,B:5,"F#":6,"C#":7,F:-1,Bb:-2,Eb:-3,Ab:-4,Db:-5,Gb:-6,Cb:-7};

// ---------------------------------------------------------------- libs
let vrvReady = null;
function verovioReady(){
  if(vrvReady) return vrvReady;
  vrvReady = new Promise((res, rej) => {
    if(!(window.verovio && verovio.module)){ rej(new Error("No se ha podido cargar el dibujante de partituras")); return; }
    let tries = 0;
    const attempt = () => { try{ res(new verovio.toolkit()); }
      catch(e){ if(++tries > 150) rej(new Error("El dibujante de partituras no arranca")); else setTimeout(attempt, 200); } };
    const prev = verovio.module.onRuntimeInitialized;
    verovio.module.onRuntimeInitialized = () => { try{ prev && prev(); }catch(e){} };
    attempt();
  });
  return vrvReady;
}

// ---------------------------------------------------------------- helpers
function guessTimbre(name, perc){
  if(perc) return "perc";
  const n = (name||"").toLowerCase();
  if(/timbal|timpan/.test(n)) return "timbal";
  if(/piano|teclad|keys|órgano|organo|celesta|vibr|marimba|xil/.test(n)) return "piano";
  if(/guitar|guitarra|banjo|ukelele|mandol/.test(n)) return "guitarra";
  if(/bajo el|bass guitar|electric bass|baix el/.test(n)) return "bajoe";
  if(/sax/.test(n)) return "saxo";
  if(/flaut|flute|flabiol|piccolo|flautin|recorder|whistle/.test(n)) return "flauta";
  if(/fagot|bassoon|baix|bajón|bajon/.test(n)) return "fagot";
  if(/tromb|trump|tromp|horn|trompa|tuba|cornet|fliscorn|fiscorn|bombard|brass/.test(n)) return "metal";
  if(/viol|cello|chelo|harp|arpa|string|cuerda/.test(n)) return "cuerda";
  if(/contrabaj|contrabaix|double bass|bass|bajo/.test(n)) return "bajo";
  if(/voice|voz|soprano|alto|contralto|bar[ií]ton|choir|coro|cant/.test(n)) return "voz";
  return "lengueta";
}
function slugId(name, used){
  let b = (name||"voz").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").replace(/[^\w]+/g,"_").replace(/^_|_$/g,"").toLowerCase() || "voz";
  let id = b, k = 2; while(used.has(id)) id = b+"_"+(k++); used.add(id); return id;
}
function shortName(name){ return (name||"").replace(/^(tarota|violín|violin)\s+/i, m=>m).trim(); }
const r12 = x => Math.round(x*12)/12;

// ---------------------------------------------------------------- MusicXML
async function readXmlText(file){
  const buf = new Uint8Array(await file.arrayBuffer());
  if(buf[0]===0x50 && buf[1]===0x4b){ // .mxl (zip)
    const files = fflate.unzipSync(buf);
    let path = null;
    const cont = files["META-INF/container.xml"];
    if(cont){ const m = new TextDecoder().decode(cont).match(/full-path="([^"]+)"/); if(m) path = m[1]; }
    if(!path) path = Object.keys(files).find(k => /\.(musicxml|xml)$/i.test(k) && !k.startsWith("META-INF"));
    if(!path) throw new Error("El .mxl no contiene ninguna partitura");
    return new TextDecoder().decode(files[path]);
  }
  return new TextDecoder().decode(buf);
}
function parseMusicXML(text){
  const doc = new DOMParser().parseFromString(text, "application/xml");
  if(doc.querySelector("parsererror")) throw new Error("El archivo no es un MusicXML válido");
  if(doc.documentElement.nodeName === "score-timewise") throw new Error("MusicXML «timewise» no soportado: expórtalo como partwise (lo normal)");
  const title = (doc.querySelector("work > work-title")?.textContent || doc.querySelector("movement-title")?.textContent || doc.querySelector("credit-words")?.textContent || "Mi partitura").trim();
  const names = {}, unp = {};
  doc.querySelectorAll("part-list > score-part").forEach(sp => { names[sp.getAttribute("id")] = (sp.querySelector("part-name")?.textContent || sp.getAttribute("id")).trim();
    sp.querySelectorAll("midi-instrument").forEach(mi => { const u = mi.querySelector("midi-unpitched"); if(u) unp[mi.getAttribute("id")] = +u.textContent - 1; }); });
  const DISP = {"F4":36,"E4":35,"C5":38,"G5":42,"A5":49,"F5":51,"A4":45,"E5":48,"G4":43,"D5":47,"B4":47};
  const partEls = [...doc.querySelectorAll("score-partwise > part")];
  if(!partEls.length) throw new Error("No hay voces en el archivo");
  const used = new Set();
  let measures = null;
  const parts = [];
  partEls.forEach((pe, pi) => {
    const mEls = [...pe.children].filter(e => e.nodeName === "measure");
    const perc = !!pe.querySelector("unpitched") || !!pe.querySelector('clef > sign') && [...pe.querySelectorAll("clef > sign")].some(x => x.textContent === "percussion");
    let div = 1, fifths = 0, beats = 4, btype = 4, tempo = null;
    const meas = [], notes = [];
    let q0 = 0, voice1 = null;
    const open = {}; // tie start by midi
    mEls.forEach((me, mi) => {
      let cursor = 0, maxPos = 0, lastOnset = 0, reh = null, tChange = null;
      const local = [];
      for(const el of me.children){
        const tag = el.nodeName;
        if(tag === "attributes"){
          const d = el.querySelector("divisions"); if(d) div = +d.textContent || 1;
          const k = el.querySelector("key > fifths"); if(k) fifths = +k.textContent;
          const t = el.querySelector("time"); if(t && t.querySelector("beats")){ beats = +t.querySelector("beats").textContent.split("+").reduce((a,b)=>a+ +b,0); btype = +t.querySelector("beat-type").textContent; }
        } else if(tag === "backup"){ cursor -= (+el.querySelector("duration").textContent)/div; }
        else if(tag === "forward"){ cursor += (+el.querySelector("duration").textContent)/div; maxPos = Math.max(maxPos, cursor); }
        else if(tag === "direction" || tag === "sound"){
          const snd = tag === "sound" ? el : el.querySelector("sound");
          if(snd && snd.getAttribute("tempo")) tChange = +snd.getAttribute("tempo");
          const rh = el.querySelector && el.querySelector("rehearsal"); if(rh && rh.textContent.trim()) reh = rh.textContent.trim();
        } else if(tag === "note"){
          if(el.querySelector("grace")) continue;
          const durEl = el.querySelector("duration"); if(!durEl) continue;
          const dur = (+durEl.textContent)/div;
          const isChord = !!el.querySelector("chord");
          const onset = isChord ? lastOnset : cursor;
          if(!isChord){ lastOnset = cursor; cursor += dur; maxPos = Math.max(maxPos, cursor); }
          const v = el.querySelector("voice")?.textContent || "1";
          const st = el.querySelector("staff")?.textContent || "1";
          if(voice1 === null && !el.querySelector("rest")) voice1 = st+"/"+v;
          if(el.querySelector("rest")) continue;
          if(perc){ const u = el.querySelector("unpitched"); if(!u) continue;
            const ins = el.querySelector("instrument")?.getAttribute("id");
            const midi = ins && unp[ins] !== undefined ? unp[ins] : (DISP[(u.querySelector("display-step")?.textContent||"C")+(u.querySelector("display-octave")?.textContent||"5")] || 38);
            local.push({onset, dur, midi, drum: true}); continue; }
          if(voice1 !== null && st+"/"+v !== voice1) continue;
          const p = el.querySelector("pitch"); if(!p) continue;
          const midi = 12*(+p.querySelector("octave").textContent+1) + STEPS[p.querySelector("step").textContent] + Math.round(+(p.querySelector("alter")?.textContent||0));
          const ties = [...el.querySelectorAll("tie")].map(t=>t.getAttribute("type"));
          local.push({onset, dur, midi, tieStart: ties.includes("start"), tieStop: ties.includes("stop")});
        }
      }
      const tcap = beats*4/btype;
      let cap = tcap;
      if((me.getAttribute("implicit") === "yes" || mi === 0) && maxPos > 0 && maxPos < tcap - 1e-6) cap = maxPos;
      if(tChange) tempo = tChange;
      meas.push({cap, key: fifths, beats, btype, tempo: tChange, reh});
      // chords: keep the highest note per onset
      local.sort((a,b)=>a.onset-b.onset || b.midi-a.midi);
      if(perc){ local.forEach(n => notes.push([q0 + n.onset, n.dur, n.midi, mi+1])); q0 += cap; return; }
      const mono = local.filter((n,i)=> i===0 || Math.abs(n.onset-local[i-1].onset) > 1e-6);
      mono.forEach(n => {
        const s = q0 + n.onset;
        const prev = open[n.midi];
        if(n.tieStop && prev && Math.abs(prev[0]+prev[1]-s) < 1e-6){ prev[1] += n.dur; if(!n.tieStart) delete open[n.midi]; return; }
        const rec = [s, n.dur, n.midi, mi+1];
        notes.push(rec);
        if(n.tieStart) open[n.midi] = rec; else delete open[n.midi];
      });
      q0 += cap;
    });
    if(!measures) measures = meas;
    parts.push({id: slugId(names[pe.getAttribute("id")] || ("Voz "+(pi+1)), used), name: names[pe.getAttribute("id")] || ("Voz "+(pi+1)), xmlId: pe.getAttribute("id"), notes, perc});
  });
  // re-time notes to the first part's measure grid (parts must share it)
  return {title, measures, parts: parts.filter(p => p.notes.length), source: "xml", doc};
}

// ---------------------------------------------------------------- MIDI
async function parseMIDI(file){
  const midi = new Midi(await file.arrayBuffer());
  const ppq = midi.header.ppq;
  const toQ = t => r12(t/ppq);
  const tracks = midi.tracks.filter(t => t.notes.length);
  if(!tracks.length) throw new Error("El MIDI no tiene notas");
  let end = 0; tracks.forEach(t => t.notes.forEach(n => end = Math.max(end, toQ(n.ticks + n.durationTicks))));
  const ts = (midi.header.timeSignatures.length ? midi.header.timeSignatures : [{ticks:0, timeSignature:[4,4]}]).map(x => ({q: toQ(x.ticks), n: x.timeSignature[0], d: x.timeSignature[1]})).sort((a,b)=>a.q-b.q);
  const tempos = (midi.header.tempos||[]).map(x => ({q: toQ(x.ticks), bpm: x.bpm})).sort((a,b)=>a.q-b.q);
  const ks = (midi.header.keySignatures||[]).map(x => ({q: toQ(x.ticks), f: (KEYNAME_FIFTHS[x.key] ?? 0) + (x.scale === "minor" ? -3 : 0)})).sort((a,b)=>a.q-b.q);
  const measures = []; let q = 0, ti = 0;
  let cur = ts[0];
  while(q < end - 1e-6 || measures.length === 0){
    while(ti+1 < ts.length && ts[ti+1].q <= q + 1e-6){ ti++; cur = ts[ti]; }
    const cap = cur.n*4/cur.d;
    const tp = tempos.filter(t => t.q >= q - 1e-6 && t.q < q + cap - 1e-6);
    const kk = ks.filter(k => k.q <= q + 1e-6).pop();
    measures.push({cap, key: kk ? kk.f : 0, beats: cur.n, btype: cur.d, tempo: tp.length ? Math.round(tp[0].bpm) : (q === 0 && tempos.length ? Math.round(tempos[0].bpm) : null), reh: null, q0: q});
    q += cap;
  }
  const mOf = s => { let lo = 0; for(let i=0;i<measures.length;i++){ if(measures[i].q0 <= s + 1e-6) lo = i; else break; } return lo+1; };
  const used = new Set();
  const parts = tracks.map((t, i) => {
    const perc = t.channel === 9 || (t.instrument && t.instrument.percussion);
    let name = (t.name && t.name.trim()) || (perc ? "Percusión" : (t.instrument && t.instrument.name)) || ("Pista "+(i+1));
    try{ if(/[\u00c0-\u00ff]/.test(name)) name = decodeURIComponent(escape(name)); }catch(e){} // UTF-8 names read as Latin-1
    const ns = t.notes.map(n => ({s: toQ(n.ticks), e: toQ(n.ticks+n.durationTicks), m: n.midi})).sort((a,b)=>a.s-b.s || b.m-a.m);
    if(perc){ return {id: slugId(name, used), name, perc: true, notes: ns.map(n => [n.s, Math.max(1/12, r12(n.e-n.s)), n.m, mOf(n.s)])}; }
    const mono = ns.filter((n,k)=> k===0 || Math.abs(n.s-ns[k-1].s) > 1e-6);
    const out = [];
    mono.forEach((n,k) => { const next = mono[k+1]; let e = Math.max(n.s + 1/12, n.e); if(next && e > next.s) e = next.s; if(e - n.s >= 1/12 - 1e-9) out.push([n.s, r12(e-n.s), n.m, mOf(n.s)]); });
    return {id: slugId(name, used), name, notes: out, program: t.instrument ? t.instrument.number : 0};
  });
  const title = (midi.header.name || file.name.replace(/\.[^.]+$/,"")).trim() || "Mi partitura";
  return {title, measures, parts: parts.filter(p=>p.notes.length), source: "midi"};
}

// ---------------------------------------------------------------- one-voice MusicXML for drawing
const DUR = [[48,"whole",0,0],[36,"half",1,0],[24,"half",0,0],[18,"quarter",1,0],[16,"half",0,1],[12,"quarter",0,0],[9,"eighth",1,0],[8,"quarter",0,1],[6,"eighth",0,0],[4,"eighth",0,1],[3,"16th",0,0],[2,"16th",0,1],[1,"32nd",0,1]];
function splitDur(t){ const out = []; t = Math.round(t); while(t > 0){ const d = DUR.find(x => x[0] <= t) || DUR[DUR.length-1]; out.push(d); t -= d[0]; } return out; }
function spell(midi, fifths){
  const pc = ((midi%12)+12)%12, oct = Math.floor(midi/12)-1;
  const sh = [["C",0],["C",1],["D",0],["D",1],["E",0],["F",0],["F",1],["G",0],["G",1],["A",0],["A",1],["B",0]];
  const fl = [["C",0],["D",-1],["D",0],["E",-1],["E",0],["F",0],["G",-1],["G",0],["A",-1],["A",0],["B",-1],["B",0]];
  const [st, al] = (fifths < 0 ? fl : sh)[pc];
  return {step: st, alter: al, octave: oct};
}
const DRUMPOS = {35:["F",4],36:["F",4],37:["C",5],38:["C",5],40:["C",5],41:["G",4],43:["G",4],45:["A",4],47:["D",5],48:["E",5],50:["F",5],42:["G",5,"x"],44:["D",4,"x"],46:["G",5,"circle-x"],49:["A",5,"x"],57:["A",5,"x"],51:["F",5,"x"],59:["F",5,"x"],53:["F",5,"x"],39:["D",5,"x"],54:["G",5,"x"],56:["G",5,"triangle"]};
function percXML(model, part){
  let q0 = 0, prevTs = null, body = "";
  model.measures.forEach((m, i) => {
    let x = `<measure number="${i+1}">`; const attrs = [];
    if(i === 0) attrs.push("<divisions>12</divisions><key><fifths>0</fifths></key>");
    const tsk = m.beats+"/"+m.btype;
    if(tsk !== prevTs){ attrs.push(`<time><beats>${m.beats}</beats><beat-type>${m.btype}</beat-type></time>`); prevTs = tsk; }
    if(i === 0) attrs.push("<clef><sign>percussion</sign></clef>");
    if(attrs.length) x += "<attributes>"+attrs.join("")+"</attributes>";
    const cap = Math.round(m.cap*12), start = Math.round(q0*12);
    const groups = {}; part.notes.forEach(n => { const s = Math.round(n[0]*12); if(s >= start && s < start+cap) (groups[s-start] = groups[s-start] || []).push(n[2]); });
    const ts = Object.keys(groups).map(Number).sort((a,b)=>a-b); let pos = 0;
    const rest = t => splitDur(t).forEach(d => { x += `<note><rest/><duration>${d[0]}</duration><type>${d[1]}</type>${d[2]?"<dot/>":""}${d[3]?"<time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification>":""}</note>`; });
    if(!ts.length){ x += `<note><rest measure="yes"/><duration>${cap}</duration></note>`; pos = cap; }
    ts.forEach((s, k) => { if(s > pos) rest(s - pos); const nxt = k+1 < ts.length ? ts[k+1] : cap; const d = splitDur(nxt - s)[0];
      [...new Set(groups[s])].forEach((mm, j) => { const dp = DRUMPOS[mm] || ["C",5];
        x += `<note>${j?"<chord/>":""}<unpitched><display-step>${dp[0]}</display-step><display-octave>${dp[1]}</display-octave></unpitched><duration>${d[0]}</duration><type>${d[1]}</type>${d[2]?"<dot/>":""}${d[3]?"<time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification>":""}<stem>up</stem>${dp[2]?`<notehead>${dp[2]}</notehead>`:""}</note>`; });
      pos = s + d[0]; });
    if(pos < cap) rest(cap - pos);
    body += x + "</measure>"; q0 += m.cap;
  });
  return `<?xml version="1.0" encoding="UTF-8"?><score-partwise version="3.1"><work><work-title>${model.title.replace(/[<&]/g,"")}</work-title></work><part-list><score-part id="P1"><part-name>${part.name.replace(/[<&]/g,"")}</part-name></score-part></part-list><part id="P1">${body}</part></score-partwise>`;
}
function voiceXML(model, part){
  if(part.perc) return percXML(model, part);
  const avg = part.notes.reduce((s,n)=>s+n[2],0)/Math.max(1,part.notes.length);
  const clef = avg < 57 ? '<clef><sign>F</sign><line>4</line></clef>' : '<clef><sign>G</sign><line>2</line></clef>';
  let q0 = 0, prevKey = null, prevTs = null, body = "";
  const notesBy = {}; part.notes.forEach(n => (notesBy[n[3]] = notesBy[n[3]] || []).push(n));
  model.measures.forEach((m, i) => {
    let x = `<measure number="${i+1}">`;
    const attrs = [];
    if(i === 0) attrs.push("<divisions>12</divisions>");
    if(m.key !== prevKey){ attrs.push(`<key><fifths>${m.key}</fifths></key>`); prevKey = m.key; }
    const tsk = m.beats+"/"+m.btype;
    if(tsk !== prevTs && Math.abs(m.cap - m.beats*4/m.btype) < 1e-6){ attrs.push(`<time><beats>${m.beats}</beats><beat-type>${m.btype}</beat-type></time>`); prevTs = tsk; }
    if(i === 0) attrs.push(clef);
    if(attrs.length) x += "<attributes>"+attrs.join("")+"</attributes>";
    if(m.reh) x += `<direction placement="above"><direction-type><rehearsal>${m.reh.replace(/[<&]/g,"")}</rehearsal></direction-type></direction>`;
    // events inside this measure: notes may start earlier and tie over the barline
    const cap = Math.round(m.cap*12), start = Math.round(q0*12);
    const evs = [];
    part.notes.forEach(n => { const s = Math.round(n[0]*12), e = Math.round((n[0]+n[1])*12);
      if(e <= start || s >= start+cap) return;
      evs.push({s: Math.max(s,start)-start, e: Math.min(e,start+cap)-start, midi: n[2], tieIn: s < start, tieOut: e > start+cap}); });
    evs.sort((a,b)=>a.s-b.s);
    let pos = 0;
    const rest = t => { if(t === cap && pos === 0){ x += `<note><rest measure="yes"/><duration>${t}</duration></note>`; return; }
      splitDur(t).forEach(d => { x += `<note><rest/><duration>${d[0]}</duration><type>${d[1]}</type>${d[2]?"<dot/>":""}${d[3]?"<time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification>":""}</note>`; }); };
    evs.forEach(ev => {
      if(ev.s > pos) rest(ev.s - pos);
      if(ev.s < pos) return;
      const sp = spell(ev.midi, m.key); const parts_ = splitDur(ev.e - ev.s);
      parts_.forEach((d, k) => {
        const tStart = (k < parts_.length-1) || ev.tieOut, tStop = (k > 0) || ev.tieIn;
        x += `<note><pitch><step>${sp.step}</step>${sp.alter?`<alter>${sp.alter}</alter>`:""}<octave>${sp.octave}</octave></pitch><duration>${d[0]}</duration>${tStop?'<tie type="stop"/>':""}${tStart?'<tie type="start"/>':""}<type>${d[1]}</type>${d[2]?"<dot/>":""}${d[3]?"<time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification>":""}${(tStart||tStop)?`<notations>${tStop?'<tied type="stop"/>':""}${tStart?'<tied type="start"/>':""}</notations>`:""}</note>`;
      });
      pos = ev.e;
    });
    if(pos < cap) rest(cap - pos);
    body += x + "</measure>";
    q0 += m.cap;
  });
  return `<?xml version="1.0" encoding="UTF-8"?><score-partwise version="3.1"><work><work-title>${model.title.replace(/[<&]/g,"")}</work-title></work><part-list><score-part id="P1"><part-name>${part.name.replace(/[<&]/g,"")}</part-name></score-part></part-list><part id="P1">${body}</part></score-partwise>`;
}
function extractXmlPart(model, part){
  // keep the original engraving (spelling, dynamics...) of the chosen part
  const doc = model.doc.cloneNode(true);
  doc.querySelectorAll("part-list > score-part").forEach(sp => { if(sp.getAttribute("id") !== part.xmlId) sp.remove(); });
  doc.querySelectorAll("part-list > part-group").forEach(g => g.remove());
  doc.querySelectorAll("score-partwise > part").forEach(p => { if(p.getAttribute("id") !== part.xmlId) p.remove(); });
  doc.querySelectorAll("credit").forEach(c => c.remove());
  return new XMLSerializer().serializeToString(doc);
}

// ---------------------------------------------------------------- drawing + measure boxes
async function renderVoice(model, part){
  const tk = await verovioReady();
  tk.setOptions({pageWidth: 2100, pageHeight: 2970, scale: 40, adjustPageHeight: false, breaks: "auto", footer: "none", header: "auto", pageMarginTop: 80, pageMarginBottom: 80, mnumInterval: 1, smuflTextFont: "embedded"});
  let xml = model.source === "xml" ? extractXmlPart(model, part) : voiceXML(model, part);
  if(!tk.loadData(xml)){ xml = voiceXML(model, part); if(!tk.loadData(xml)) throw new Error("No se ha podido dibujar la partitura"); }
  const n = tk.getPageCount();
  const host = $("vrvHost"); host.innerHTML = "";
  const pages = [], boxes = {}, noteX = {}; let PW = 612, PH = 792, mIdx = 0;
  for(let p = 1; p <= n; p++){
    const svg = tk.renderToSVG(p);
    host.innerHTML = svg;
    const outer = host.querySelector("svg"); const or = outer.getBoundingClientRect();
    PH = 612 * or.height / or.width;
    const sx = 612/or.width, sy = PH/or.height;
    host.querySelectorAll("g.measure").forEach(g => {
      mIdx++;
      const staff = g.querySelector("g.staff"); if(!staff) return;
      const lines = [...staff.children].filter(e => e.nodeName === "path");
      let rects = lines.map(l => l.getBoundingClientRect()).filter(r => r.width > 0);
      if(!rects.length) rects = [staff.getBoundingClientRect()];
      const x0 = Math.min(...rects.map(r=>r.left)), x1 = Math.max(...rects.map(r=>r.right));
      const y0 = Math.min(...rects.map(r=>r.top)), y1 = Math.max(...rects.map(r=>r.bottom));
      if(mIdx <= model.measures.length) boxes[mIdx] = {page: p, x0: (x0-or.left)*sx, x1: (x1-or.left)*sx, top: (y0-or.top)*sy, bot: (y1-or.top)*sy};
      // x of each notehead (left to right) so the playhead can jump from note to note
      const xs = [...g.querySelectorAll("g.note")].filter(nt => !nt.closest("g.grace") && !nt.closest(".graceGrp"))
        .map(nt => { const h = nt.querySelector(".notehead") || nt; const rr = h.getBoundingClientRect(); return (rr.left + rr.width/2 - or.left)*sx; })
        .sort((u,v)=>u-v).filter((x,k,arr)=> k===0 || x-arr[k-1] > 2);
      if(mIdx <= model.measures.length && xs.length) noteX[mIdx] = xs;
    });
    pages.push("data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg));
  }
  host.innerHTML = "";
  // measures the engraver merged or skipped: reuse the previous box
  for(let i = 1; i <= model.measures.length; i++) if(!boxes[i]) boxes[i] = Object.assign({}, boxes[i-1] || {page:1, x0:40, x1:80, top:100, bot:130});
  return {pages, boxes, noteX, pageW: 612, pageH: PH};
}

// ---------------------------------------------------------------- sections, roles, analysis
function makeSections(model){
  const M = model.measures, N = M.length;
  let starts = [];
  M.forEach((m,i) => { if(i === 0 || m.reh || (m.tempo && i > 0)) starts.push(i+1); });
  starts = [...new Set(starts)];
  if(starts.length < 2 && N > 24){ starts = []; for(let s = 1; s <= N; s += 16) starts.push(s); }
  // merge very short sections
  starts = starts.filter((s,k) => k === 0 || s - starts[k-1] >= 4);
  let tempo = M.find(m => m.tempo)?.tempo || 100;
  return starts.map((s,k) => {
    const end = k+1 < starts.length ? starts[k+1]-1 : N;
    for(let i = s-1; i < end; i++){ if(M[i].tempo){ tempo = M[i].tempo; break; } }
    const m = M[s-1]; const compound = m.btype === 8 && m.beats % 3 === 0;
    const beat = compound ? 1.5 : 4/m.btype >= 2 ? 2 : 1;
    return {start: s, end, name: m.reh ? "Letra "+m.reh : `c. ${s}–${end}`, bpm: Math.round(tempo/beat), beat};
  });
}
function onsetsByMeasure(part, N){
  const out = Array.from({length: N+1}, () => []);
  part.notes.forEach(n => { if(n[3] <= N) out[n[3]].push(n); });
  return out;
}
function relation(a, b){
  if(!a.length || !b.length) return [false, null];
  const ra = a.map(x=>x[0].toFixed(3)), rb = new Set(b.map(x=>x[0].toFixed(3)));
  const common = ra.filter(x => rb.has(x)).length;
  if(common < 0.8*Math.max(ra.length, rb.size)) return [false, null];
  const pb = {}; b.forEach(x => pb[x[0].toFixed(3)] = x[2]);
  const CAT = {0:0,3:3,4:3,8:8,9:8,5:5,7:5};
  const iv = a.filter(x => pb[x[0].toFixed(3)] !== undefined).map(x => CAT[Math.abs(x[2]-pb[x[0].toFixed(3)])%12] ?? 99);
  if(!iv.length) return [true, null];
  const cnt = {}; iv.forEach(v => cnt[v] = (cnt[v]||0)+1);
  const [best, k] = Object.entries(cnt).sort((x,y)=>y[1]-x[1])[0];
  return [true, k >= 0.6*iv.length ? +best : "mix"];
}
const REL = iv => iv === 0 ? "al unísono" : iv === 3 ? "en terceras" : iv === 8 ? "en sextas" : iv === 5 ? "en cuartas/quintas" : "con el mismo ritmo";
function analyze(model, me, cfgParts, sections){
  const N = model.measures.length;
  const short = {}; cfgParts.forEach(p => short[p.id] = p.short);
  const by = {}; model.parts.forEach(p => by[p.id] = onsetsByMeasure(p, N));
  const others = model.parts.map(p=>p.id).filter(id => id !== me);
  const secOf = n => sections.findIndex(s => n >= s.start && n <= s.end);
  const per = [];
  for(let i = 1; i <= N; i++){
    const a = by[me][i]; const partners = [];
    others.forEach(o => { const [same, iv] = relation(a, by[o][i]); if(same) partners.push([o, iv]); });
    const playing = others.filter(o => by[o][i].length);
    const dens = a.length / Math.max(1, model.measures[i-1].cap) + a.filter(x => x[1] <= 0.25+1e-6).length*0.5 + a.slice(1).filter((x,k) => Math.abs(x[2]-a[k][2]) > 5).length*0.7;
    per.push({n: i, play: a.length > 0, partners, playing, diff: dens});
  }
  const label = x => { if(!x.play) return "rest"; if(!x.partners.length) return x.playing.length <= 1 ? "solo" : "propia";
    const pr = [...x.partners].sort((p,q) => ((p[1]===0||p[1]===3||p[1]===8)?0:1) - ((q[1]===0||q[1]===3||q[1]===8)?0:1)); return pr[0][0]+":"+pr[0][1]; };
  const labels = per.map(label);
  for(let i = 1; i < N-1; i++) if(labels[i] !== labels[i-1] && labels[i-1] === labels[i+1] && labels[i] !== "rest") labels[i] = labels[i-1];
  const notes = [];
  let i = 0;
  while(i < N){
    let j = i; while(j+1 < N && labels[j+1] === labels[i] && secOf(j+2) === secOf(i+1)) j++;
    const lab = labels[i];
    if(lab === "solo") notes.push({start: i+1, end: j+1, kind: "solo", text: "¡Solo! Estás casi solo: cuidado con afinación y tempo"});
    else if(lab === "propia"){ const mel = others.reduce((b,o) => { const c = per.slice(i,j+1).reduce((s,x)=>s+by[o][x.n].length,0); return c > b[1] ? [o,c] : b; }, [null,-1])[0];
      notes.push({start: i+1, end: j+1, kind: "propia", text: "Línea propia: nadie hace tu mismo ritmo, aguanta tu parte"}); }
    else if(lab !== "rest"){ const [o, ivs] = lab.split(":"); const iv = (ivs === "null" || ivs === "mix") ? null : +ivs;
      notes.push({start: i+1, end: j+1, kind: "con", text: `Vas con ${short[o]} ${REL(iv)}`}); }
    i = j+1;
  }
  for(let k = 0; k < N; k++){
    if(per[k].play && (k === 0 || !per[k-1].play)){
      let r = k-1; while(r >= 0 && !per[r].play) r--;
      const restLen = k-1-r;
      if(restLen >= 2 || k === 0){
        const before = k > 0 ? per[k-1].playing : [];
        const cue = [...before].sort((x,y) => by[y][k].length - by[x][k].length).slice(0,2);
        let t = k ? `ENTRADA tras ${restLen} compases de silencio` : "Entrada inicial";
        if(cue.length) t += `. Escucha antes a ${cue.map(c=>short[c]).join(" y ")}`;
        const tog = per[k].partners.map(p=>p[0]); if(tog.length) t += `. Entras junto a ${tog.slice(0,3).map(c=>short[c]).join(", ")}`;
        notes.push({start: k+1, end: k+1, kind: "entrada", text: t});
      }
    }
  }
  const hard = per.filter(x => x.play).sort((a,b) => b.diff-a.diff).slice(0, Math.max(3, Math.round(N/25))).map(x => x.n).sort((a,b)=>a-b);
  const groups = []; hard.forEach(n => { if(groups.length && n - groups[groups.length-1].slice(-1)[0] <= 2) groups[groups.length-1].push(n); else groups.push([n]); });
  groups.forEach(g => notes.push({start: g[0], end: g[g.length-1], kind: "dificil", text: "Pasaje difícil: estúdialo lento y en bucle"}));
  return notes.sort((a,b) => a.start-b.start || (a.kind === "entrada" ? -1 : 1));
}
function buildConfig(model, me){
  const avg = p => p.notes.reduce((s,n)=>s+n[2],0)/Math.max(1,p.notes.length);
  const N = model.measures.length;
  const by = {}; model.parts.forEach(p => by[p.id] = onsetsByMeasure(p, N));
  const others = model.parts.filter(p => p.id !== me);
  const pitched = others.filter(p => !p.perc);
  const base = [...pitched].sort((a,b) => avg(a)-avg(b)).slice(0, Math.min(2, Math.max(1, pitched.length-1))).map(p=>p.id).concat(others.filter(p => p.perc).map(p=>p.id));
  const match = o => { let c = 0; for(let i = 1; i <= N; i++) if(relation(by[me][i], by[o][i])[0]) c++; return c; };
  const mates = others.filter(p => !base.includes(p.id)).map(p => [p.id, match(p.id)]).sort((a,b)=>b[1]-a[1]).slice(0,2).map(x=>x[0]);
  return model.parts.map(p => ({id: p.id, name: p.name, short: p.name.toLowerCase(), timbre: guessTimbre(p.name, p.perc), perc: !!p.perc,
    role: p.id === me ? "yo" : base.includes(p.id) ? "base" : mates.includes(p.id) ? "companeros" : "melodia"}));
}

// ---------------------------------------------------------------- UI
let MODEL = null, APP_HTML = null;
function status(t, err){ const s = $("upStatus"); s.textContent = t; s.style.color = err ? "#c33" : ""; }
async function loadFile(file){
  try{
    status("Leyendo «"+file.name+"»…");
    const ext = (file.name.split(".").pop()||"").toLowerCase();
    let model;
    if(["mid","midi","kar"].includes(ext)) model = await parseMIDI(file);
    else if(["xml","musicxml","mxl"].includes(ext)) model = parseMusicXML(await readXmlText(file));
    else throw new Error("Formato no soportado. Sube un .mid/.midi o un .musicxml/.xml/.mxl");
    if(!model.parts.length) throw new Error("No he encontrado notas en el archivo");
    if(model.parts.length > 16) model.parts = model.parts.slice(0, 16);
    MODEL = model;
    const sel = $("upVoice"); sel.innerHTML = "";
    model.parts.forEach(p => { const o = document.createElement("option"); o.value = p.id; o.textContent = `${p.name} (${p.notes.length} notas)`; sel.appendChild(o); });
    sel.value = [...model.parts].sort((x,y) => y.notes.length - x.notes.length)[0].id;
    $("upTitle").textContent = `«${model.title}» · ${model.measures.length} compases · ${model.parts.length} voces`;
    $("upPick").style.display = "";
    status(model.parts.length === 1 ? "Solo hay una voz: podrás estudiarla, pero las fases de grupo sonarán vacías." : "Elige tu voz y dale a «Empezar a estudiar».");
  }catch(e){ console.error(e); status(e.message || String(e), true); }
}
async function launch(me){
  try{
    $("upGo").disabled = true; status("Dibujando la partitura de tu voz… (la primera vez tarda unos segundos)");
    const part = MODEL.parts.find(p => p.id === me);
    const sections = makeSections(MODEL);
    const cfgParts = buildConfig(MODEL, me);
    const r = await renderVoice(MODEL, part);
    const notes = analyze(MODEL, me, cfgParts, sections);
    window.DATA = {
      config: {title: MODEL.title, me, parts: cfgParts, sections: sections.map(s => ({start: s.start, name: s.name, bpm: s.bpm, beat: s.beat}))},
      measures: MODEL.measures.map((m,i) => ({n: i+1, cap: m.cap, key: m.key})),
      parts: MODEL.parts.map(p => ({id: p.id, name: p.name, notes: p.notes, perc: !!p.perc})),
      analysis: {sections, notes}, boxes: r.boxes, noteX: r.noteX, pageW: r.pageW, pageH: r.pageH,
      voices: Object.fromEntries(MODEL.parts.map(p => [p.id, true])), files: {}
    };
    window.PAGES = r.pages;
    if(window.__stopEngine) window.__stopEngine();
    const app = $("app"); if(APP_HTML === null) APP_HTML = app.innerHTML; else app.innerHTML = APP_HTML;
    $("upload").style.display = "none"; app.style.display = "";
    window.runEngine();
    window.scrollTo(0,0);
  }catch(e){ console.error(e); $("upload").style.display = ""; status(e.message || String(e), true); }
  finally{ $("upGo").disabled = false; }
}
window.switchVoice = me => launch(me);
window.openUpload = () => { if(window.__stopEngine) window.__stopEngine(); $("app").style.display = "none"; $("upload").style.display = ""; };

document.addEventListener("DOMContentLoaded", () => {
  const inp = $("upFile"), dz = $("drop");
  inp.onchange = () => inp.files[0] && loadFile(inp.files[0]);
  dz.ondragover = e => { e.preventDefault(); dz.classList.add("over"); };
  dz.ondragleave = () => dz.classList.remove("over");
  dz.ondrop = e => { e.preventDefault(); dz.classList.remove("over"); const f = e.dataTransfer.files[0]; if(f) loadFile(f); };
  $("upGo").onclick = () => launch($("upVoice").value);
  document.querySelectorAll("[data-demo]").forEach(bt => bt.onclick = async () => {
    try{ status("Cargando la pieza de ejemplo…"); const f = bt.dataset.demo; const r = await fetch(f); const b = await r.blob();
      await loadFile(new File([b], f));
      const want = bt.dataset.voice && MODEL && MODEL.parts.find(p => p.id === bt.dataset.voice); if(want) $("upVoice").value = want.id;
      $("upPick").scrollIntoView({behavior: "smooth", block: "center"}); }catch(e){ status("No se ha podido cargar el ejemplo", true); }
  });
  verovioReady().catch(e => status(e.message, true));
});
})();
