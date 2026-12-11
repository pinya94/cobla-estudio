/* Acceso a las piezas de la cobla: los archivos están cifrados (AES-GCM) con una clave que sale
   de la contraseña del grupo (PBKDF2). Sin la contraseña no se pueden leer, ni desde la web ni desde GitHub. */
"use strict";
window.CPM = (() => {
  const ROOT = (document.currentScript && document.currentScript.src) ? document.currentScript.src.replace(/cpm\.js(\?.*)?$/, "") : "./";
  const b64d = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const b64e = u => { let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  const imp = bits => crypto.subtle.importKey("raw", bits, "AES-GCM", false, ["decrypt"]);
  const dec = (key, u8) => crypto.subtle.decrypt({ name: "AES-GCM", iv: u8.slice(0, 12) }, key, u8.slice(12));
  let cached = null;
  async function auth() { const r = await fetch(ROOT + "auth.json", { cache: "no-store" }); return r.json(); }
  async function key() {
    if (cached) return cached;
    let k = null; try { k = localStorage.getItem("cpm_key"); } catch (e) {}
    if (!k) return null;
    cached = await imp(b64d(k)); return cached;
  }
  async function login(pw) {
    const a = await auth();
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
    const bits = new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", salt: b64d(a.salt), iterations: a.iter, hash: "SHA-256" }, base, 256));
    const k = await imp(bits);
    try { await dec(k, b64d(a.check)); } catch (e) { return false; }
    try { localStorage.setItem("cpm_key", b64e(bits)); localStorage.removeItem("cpm_ok"); localStorage.removeItem("cpm_h"); } catch (e) {}
    cached = k; return true;
  }
  function forget() { cached = null; try { localStorage.removeItem("cpm_key"); } catch (e) {} }
  async function fetchDec(url) {
    const k = await key(); if (!k) throw new Error("sin clave");
    const r = await fetch(url); if (!r.ok) throw new Error("no encontrado: " + url);
    return dec(k, new Uint8Array(await r.arrayBuffer()));
  }
  const MIME = { pdf: "application/pdf", mid: "audio/midi", musicxml: "application/vnd.recordare.musicxml+xml", jpg: "image/jpeg" };
  async function download(path) {
    const buf = await fetchDec(path + ".enc");
    const ext = path.split(".").pop().toLowerCase();
    const url = URL.createObjectURL(new Blob([buf], { type: MIME[ext] || "application/octet-stream" }));
    if (ext === "pdf") { window.open(url, "_blank"); return; }
    const a = document.createElement("a"); a.href = url; a.download = path.split("/").pop(); document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  return { key, login, forget, fetchDec, download, ROOT };
})();
