"""Cifra las piezas de la cobla de la web con la contraseña del grupo (AES-256-GCM, clave por PBKDF2-SHA256).
Uso: python3 encrypt_site.py <carpeta_web> <contraseña>
- Cifra en cada pieza (carpetas con data.js): data.js, img/*.jpg, pdf/*.pdf, *.mid, *.musicxml -> <archivo>.enc,
  y borra el original. meta.json se borra.
- Pasa las tarjetas de la portada (index.html) a pieces.enc, cifrado, y deja la portada sin títulos.
- Reutiliza la sal de auth.json si existe (la contraseña debe ser la misma); así se pueden añadir piezas nuevas.
Necesita: pip install cryptography"""
import base64, glob, json, os, re, shutil, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

site, pw = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
ITER = 250000
auth_p = os.path.join(site, "auth.json")
if os.path.exists(auth_p):
    auth = json.load(open(auth_p))
    salt = base64.b64decode(auth["salt"])
else:
    auth, salt = None, os.urandom(16)
key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())
aes = AESGCM(key)


def enc(data: bytes) -> bytes:
    iv = os.urandom(12)
    return iv + aes.encrypt(iv, data, None)


def dec(blob: bytes) -> bytes:
    return aes.decrypt(blob[:12], blob[12:], None)


if auth:
    try:
        assert dec(base64.b64decode(auth["check"])) == b"cobla-ok"
    except Exception:
        sys.exit("La contraseña no coincide con la de auth.json: usa la misma o borra auth.json y vuelve a cifrar todo desde cero.")
else:
    auth = {"salt": base64.b64encode(salt).decode(), "iter": ITER, "check": base64.b64encode(enc(b"cobla-ok")).decode()}
    json.dump(auth, open(auth_p, "w"))

n = 0
for piece in sorted(d for d in glob.glob(os.path.join(site, "*")) if os.path.isdir(d) and os.path.basename(d) not in ("probar", "sistema", ".git")):
    files = [os.path.join(piece, "data.js")] + glob.glob(os.path.join(piece, "img", "*.jpg")) + glob.glob(os.path.join(piece, "pdf", "*.pdf")) \
        + glob.glob(os.path.join(piece, "*.mid")) + glob.glob(os.path.join(piece, "*.musicxml"))
    for f in files:
        if os.path.exists(f):
            open(f + ".enc", "wb").write(enc(open(f, "rb").read()))
            os.remove(f); n += 1
    m = os.path.join(piece, "meta.json")
    if os.path.exists(m):
        os.remove(m)
print("archivos cifrados:", n)

# portada: tarjetas -> pieces.enc
idx_p = os.path.join(site, "index.html")
idx = open(idx_p, encoding="utf-8").read()
cards = re.findall(r'<a class="piece" href="[^"]+">.*?</a>', idx, flags=re.S)
man_p = os.path.join(site, "pieces.enc")
old = json.loads(dec(open(man_p, "rb").read())) if os.path.exists(man_p) else []
by = {re.search(r'href="([^"]+)"', c).group(1): c for c in old}
for c in cards:
    by[re.search(r'href="([^"]+)"', c).group(1)] = c
manifest = [by[k] for k in sorted(by, key=lambda h: re.sub(r"<[^>]+>", "", by[h]).strip().lower())]
open(man_p, "wb").write(enc(json.dumps(manifest, ensure_ascii=False).encode()))
print("piezas en la portada:", len(manifest))

# portada sin títulos en claro + login por descifrado
idx = re.sub(r'<div class="grid">.*?</div>(\s*<p style="margin-top:16px">)', r'<div class="grid" id="grid"></div>\1', idx, count=1, flags=re.S)
if 'id="logout"' not in idx:
    idx = idx.replace('<div class="help">', '<p><a href="#" id="logout" onclick="CPM.forget();location.reload();return false">Salir (olvidar la contraseña en este dispositivo)</a></p>\n  <div class="help">', 1)
start = idx.rfind("<script>")
idx = idx[:start] + '''<script src="cpm.js"></script>
<script>
const gate=document.getElementById("gate"), home=document.getElementById("home");
async function show(){
  let ok=false;
  if(await CPM.key()){
    try{ const list=JSON.parse(new TextDecoder().decode(await CPM.fetchDec("pieces.enc"))); document.getElementById("grid").innerHTML=list.join("\\n"); ok=true; }
    catch(e){ CPM.forget(); }
  }
  gate.style.display=ok?"none":""; home.style.display=ok?"":"none";
}
document.getElementById("f").onsubmit=async e=>{ e.preventDefault(); const v=document.getElementById("pw").value.trim(); const err=document.getElementById("err");
  err.textContent="Comprobando…"; if(await CPM.login(v)){ err.textContent=""; show(); } else err.textContent="Contraseña incorrecta"; };
show();
</script>
</body></html>
'''
open(idx_p, "w", encoding="utf-8").write(idx)
shutil.copy(os.path.join(HERE, "..", "web", "cpm.js"), os.path.join(site, "cpm.js"))
print("ok")
