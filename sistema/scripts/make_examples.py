"""Tres piezas de ejemplo originales para la web pública (MusicXML, muchas voces, con percusión).
python3 make_examples.py <carpeta_salida>
Genera: ejemplo_orquesta.musicxml, ejemplo_banda.musicxml, ejemplo_grupo.musicxml"""
import os, random, sys

DIV = 12  # divisiones por negra (permite corcheas, semicorcheas y tresillos)
TYPES = {48: ("whole", 0), 36: ("half", 1), 24: ("half", 0), 18: ("quarter", 1), 12: ("quarter", 0), 9: ("eighth", 1), 6: ("eighth", 0), 3: ("16th", 0)}
SHARP = {0: ("C", 0), 1: ("C", 1), 2: ("D", 0), 3: ("E", -1), 4: ("E", 0), 5: ("F", 0), 6: ("F", 1), 7: ("G", 0), 8: ("A", -1), 9: ("A", 0), 10: ("B", -1), 11: ("B", 0)}
# percusión (GM): posición en el pentagrama y cabeza de nota
DRUM = {36: ("F", 4, None, "Bombo"), 38: ("C", 5, None, "Caja"), 42: ("G", 5, "x", "Charles"), 46: ("G", 5, "circle-x", "Charles abierto"),
        49: ("A", 5, "x", "Platos"), 51: ("F", 5, "x", "Ride"), 45: ("A", 4, None, "Tom grave"), 48: ("E", 5, None, "Tom agudo"), 43: ("G", 4, None, "Tom base")}


def split(d):
    out = []
    for k in sorted(TYPES, reverse=True):
        while d >= k:
            out.append(k); d -= k
    assert d == 0
    return out


class Piece:
    def __init__(self, title, fifths, scale, chords, prog, beats, btype, tempo, tempo_word, sections, seed):
        self.title, self.fifths, self.scale, self.chords, self.prog = title, fifths, scale, chords, prog
        self.beats, self.btype, self.tempo, self.word, self.sections = beats, btype, tempo, tempo_word, sections
        self.L = beats * 4 * DIV // btype
        self.parts = []
        random.seed(seed)

    # ---------- generators (each returns one list per bar of (pitch|None|[drums], dur)) ----------
    def near(self, pcs, around, lo, hi):
        c = [m for m in range(lo, hi + 1) if m % 12 in pcs]
        return min(c, key=lambda m: (abs(m - around), m))

    def rhythms(self):
        L = self.L
        if L == 48: return [[12, 12, 12, 12], [18, 6, 12, 12], [12, 6, 6, 24], [6, 6, 12, 12, 12], [24, 12, 12], [12, 12, 24], [18, 6, 18, 6], [6, 6, 6, 6, 24]]
        if L == 36: return [[12, 12, 12], [24, 12], [18, 6, 12], [12, 6, 6, 12], [36], [6, 6, 12, 12]]
        if L == 24: return [[12, 12], [6, 6, 12], [9, 3, 12], [6, 6, 6, 6], [12, 6, 6], [18, 6]]
        raise ValueError(L)

    def melody(self, bars, lo, hi, start=None):
        sc = [m for m in range(lo, hi + 1) if m % 12 in self.scale]
        cur, out = start or (lo + hi) // 2, []
        for b in bars:
            ch = self.chords[self.prog[b]]
            last = (b + 1) % 8 == 0
            rh = [self.L] if last else random.choice(self.rhythms())
            bar, pos = [], 0
            for d in rh:
                if pos % (self.L // self.beats * (2 if self.beats % 2 == 0 else 1)) == 0 or d >= 12:
                    cur = self.near(ch, cur + random.choice([-2, 0, 2, 3, -3]), lo, hi)
                else:
                    i = min(range(len(sc)), key=lambda j: abs(sc[j] - cur))
                    cur = sc[max(0, min(len(sc) - 1, i + random.choice([-1, 1, 1, -1, 2])))]
                bar.append((cur, d)); pos += d
            if last:
                bar = [(self.near([ch[0]], cur, lo, hi), self.L)]
            out.append(bar)
        return out

    def below(self, mel, steps, lo, hi):
        """second voice: the melody a third (or sixth) lower inside the scale"""
        sc = [m for m in range(lo - 12, hi + 13) if m % 12 in self.scale]
        out = []
        for bar in mel:
            nb = []
            for p, d in bar:
                i = min(range(len(sc)), key=lambda j: abs(sc[j] - p))
                q = sc[max(0, i - steps)]
                while q < lo: q += 12
                while q > hi: q -= 12
                nb.append((q, d))
            out.append(nb)
        return out

    def chordal(self, bars, lo, hi, pattern, tone=1):
        out, cur = [], (lo + hi) // 2
        for b in bars:
            ch = self.chords[self.prog[b]]
            bar = []
            for k, d in enumerate(pattern):
                if d < 0: bar.append((None, -d)); continue
                t = ch[(tone + k) % len(ch)] if len(pattern) > 2 else ch[tone % len(ch)]
                cur = self.near([t], cur, lo, hi); bar.append((cur, d))
            out.append(bar)
        return out

    def bass(self, bars, lo, hi, style="root5"):
        out = []
        for b in bars:
            ch = self.chords[self.prog[b]]
            r = self.near([ch[0]], (lo + hi) // 2 - 4, lo, hi)
            f = self.near([ch[2] if len(ch) > 2 else ch[1]], r + 7, lo, hi)
            q = self.L // self.beats
            if (b + 1) % 8 == 0: out.append([(r, self.L)]); continue
            if style == "root": out.append([(r, self.L)])
            elif style == "half": out.append([(r, self.L // 2), (f, self.L // 2)] if self.L % 24 == 0 else [(r, self.L)])
            elif style == "oom": out.append([(r, q), (f, q)] * (self.beats // 2) if self.beats % 2 == 0 else [(r, q), (f, q), (f, q)])
            elif style == "funk": out.append([(r, 9), (r, 3), (None, 6), (r + 12 if r + 12 <= hi else r, 6), (None, 6), (f, 6), (r, 6), (None, 6)][:8])
            else: out.append(([(r, q), (f, q)] * self.beats)[:self.beats])
        return out

    def rests(self, bars):
        return [[(None, self.L)] for _ in bars]

    def timp(self, bars, lo, hi):
        out = []
        for b in bars:
            ch = self.chords[self.prog[b]]
            r = self.near([ch[0]], 45, lo, hi)
            if (b + 1) % 8 == 0: out.append([(r, 3)] * 8 + [(r, 24)])
            elif b % 2 == 0: out.append([(r, 12), (None, 12), (self.near([ch[2] if len(ch) > 2 else ch[0]], r, lo, hi), 12), (None, 12)])
            else: out.append([(None, self.L)])
        return out

    def drums(self, bars, style):
        out = []
        for b in bars:
            hits = {}
            def add(t, *d): hits.setdefault(t, []).extend(d)
            fill, start = (b + 1) % 8 == 0, b % 8 == 0
            if style == "groove":
                for t in range(0, 48, 6): add(t, 42)
                add(0, 36); add(18, 36); add(24, 36); add(12, 38); add(36, 38)
                if start: hits[0] = [36, 49]
                if fill:
                    for t in range(24, 48, 3): hits[t] = [38] if t < 36 else [45 if t < 42 else 43]
            elif style == "caja":
                for t in (0, 6, 12, 15, 18): add(t, 38)
                if fill:
                    hits = {t: [38] for t in range(0, 24, 3)}
            elif style == "bombo":
                add(0, 36); add(12, 36)
                if start or fill: add(0, 49)
            out.append(sorted(hits.items()))
        return out

    # ---------- MusicXML ----------
    def add(self, name, bars, clef=("G", 2), perc=False, program=1):
        self.parts.append(dict(name=name, bars=bars, clef=clef, perc=perc, program=program))

    def note(self, p, d, chord=False, perc_id=None):
        t, dot = TYPES[d]
        if p is None:
            return f'<note><rest{" measure=\"yes\"" if d == self.L else ""}/><duration>{d}</duration>{"" if d == self.L else f"<type>{t}</type>"}{"<dot/>" if dot and d != self.L else ""}</note>'
        if perc_id:
            st, oc, head, _ = DRUM[p]
            return (f'<note>{"<chord/>" if chord else ""}<unpitched><display-step>{st}</display-step><display-octave>{oc}</display-octave></unpitched>'
                    f'<duration>{d}</duration><instrument id="{perc_id}-I{p}"/><type>{t}</type>{"<dot/>" if dot else ""}<stem>up</stem>{f"<notehead>{head}</notehead>" if head else ""}</note>')
        st, al = SHARP[p % 12]
        if self.fifths < 0 and al == 1: st, al = {"C": ("D", -1), "F": ("G", -1), "G": ("A", -1)}.get(st, (st, al))
        if self.fifths >= 0 and al == -1: st, al = {"E": ("D", 1), "A": ("G", 1), "B": ("A", 1)}[st]
        return (f'<note><pitch><step>{st}</step>{f"<alter>{al}</alter>" if al else ""}<octave>{p // 12 - 1}</octave></pitch>'
                f'<duration>{d}</duration><type>{t}</type>{"<dot/>" if dot else ""}</note>')

    def part_xml(self, i, part):
        pid = f"P{i + 1}"
        s = f'<part id="{pid}">'
        for b, bar in enumerate(part["bars"]):
            s += f'<measure number="{b + 1}">'
            if b == 0:
                cl = '<clef><sign>percussion</sign></clef>' if part["perc"] else f'<clef><sign>{part["clef"][0]}</sign><line>{part["clef"][1]}</line></clef>'
                s += f'<attributes><divisions>{DIV}</divisions><key><fifths>{0 if part["perc"] else self.fifths}</fifths></key><time><beats>{self.beats}</beats><beat-type>{self.btype}</beat-type></time>{cl}</attributes>'
                s += f'<direction placement="above"><direction-type><words font-weight="bold">{self.word}</words></direction-type><sound tempo="{self.tempo}"/></direction>'
            if b + 1 in self.sections:
                s += f'<direction placement="above"><direction-type><rehearsal>{self.sections[b + 1]}</rehearsal></direction-type></direction>'
            if part["perc"]:
                pos = 0
                ev = list(bar)
                for k, (t, drums) in enumerate(ev):
                    if t > pos:
                        for d in split(t - pos): s += self.note(None, d)
                    nxt = ev[k + 1][0] if k + 1 < len(ev) else self.L
                    dur = split(nxt - t)[0]
                    for j, dr in enumerate(sorted(set(drums))):
                        s += self.note(dr, dur, chord=j > 0, perc_id=pid)
                    pos = t + dur
                if pos < self.L:
                    for d in split(self.L - pos): s += self.note(None, d)
                if not ev:
                    pass
            else:
                assert sum(d for _, d in bar) == self.L, (part["name"], b, bar)
                for p, d in bar:
                    if p is not None and d not in TYPES:
                        pieces = split(d)
                        for k, dd in enumerate(pieces):
                            n = self.note(p, dd)
                            tie = ('<tie type="stop"/>' if k else "") + ('<tie type="start"/>' if k < len(pieces) - 1 else "")
                            s += n.replace("<duration>", tie + "<duration>", 1) if False else n
                    else:
                        s += self.note(p, d)
            if b == len(part["bars"]) - 1:
                s += '<barline location="right"><bar-style>light-heavy</bar-style></barline>'
            s += "</measure>"
        return s + "</part>"

    def xml(self):
        pl = ""
        for i, p in enumerate(self.parts):
            pid = f"P{i + 1}"
            pl += f'<score-part id="{pid}"><part-name>{p["name"]}</part-name>'
            if p["perc"]:
                used = sorted({d for bar in p["bars"] for _, ds in bar for d in ds})
                pl += "".join(f'<score-instrument id="{pid}-I{d}"><instrument-name>{DRUM[d][3]}</instrument-name></score-instrument>' for d in used)
                pl += "".join(f'<midi-instrument id="{pid}-I{d}"><midi-channel>10</midi-channel><midi-unpitched>{d + 1}</midi-unpitched></midi-instrument>' for d in used)
            else:
                pl += f'<midi-instrument id="{pid}-I1"><midi-program>{p["program"]}</midi-program></midi-instrument>'
            pl += "</score-part>"
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n'
                f'<score-partwise version="3.1"><work><work-title>{self.title}</work-title></work>'
                '<identification><creator type="composer">Pieza de ejemplo</creator></identification>'
                f'<part-list>{pl}</part-list>' + "".join(self.part_xml(i, p) for i, p in enumerate(self.parts)) + "</score-partwise>")


A, B, C, D = range(0, 8), range(8, 16), range(16, 24), range(24, 32)


def orquesta():
    ch = {"G": [7, 11, 2], "Em": [4, 7, 11], "C": [0, 4, 7], "D": [2, 6, 9], "D7": [2, 6, 9, 0], "Am": [9, 0, 4], "Bm": [11, 2, 6]}
    prog = ["G", "Em", "C", "D", "G", "C", "D7", "G", "Em", "Am", "D", "G", "C", "Am", "D", "D7",
            "G", "Bm", "C", "G", "Am", "D", "Em", "D", "G", "Em", "C", "D", "G", "C", "D7", "G"]
    P = Piece("Serenata de prueba", 1, [7, 9, 11, 0, 2, 4, 6], ch, prog, 4, 4, 92, "Allegretto", {1: "A", 9: "B", 17: "C", 25: "D"}, 11)
    mA = P.melody(A, 67, 84, 74); mB = P.melody(B, 67, 86, 76); mC = P.melody(C, 48, 64, 55)
    mD = [list(x) for x in mA]
    up = lambda m: [[(p + 12, d) for p, d in bar] for bar in m]
    P.add("Flauta", P.rests(A) + mB + P.chordal(C, 74, 88, [24, 24], 2) + up(mD), program=74)
    P.add("Oboe", P.chordal(A, 64, 79, [-24, 24], 2) + P.below(mB, 2, 62, 81) + P.rests(C) + P.below(up(mD), 5, 65, 84), program=69)
    P.add("Clarinete", P.chordal(A, 57, 74, [-12, 12, -12, 12], 1) + P.chordal(B, 60, 76, [24, 24], 1) + P.below(mC, -2, 55, 76) + P.chordal(D, 60, 77, [12, 12, 12, 12], 2), program=72)
    P.add("Fagot", P.bass(A, 41, 60, "half") + P.rests(B) + P.below(mC, 2, 40, 62) + P.bass(D, 41, 60, "half"), clef=("F", 4), program=71)
    P.add("Trompa", P.rests(A) + P.chordal(B, 55, 72, [48], 0) + P.chordal(C, 55, 70, [24, 24], 1) + P.chordal(D, 55, 72, [24, 24], 0), program=61)
    P.add("Timbales", P.rests(A) + P.rests(B) + P.rests(C) + P.timp(D, 40, 55), clef=("F", 4), program=48)
    P.add("Violín I", mA + P.chordal(B, 67, 84, [-12, 12, 12, 12], 2) + P.chordal(C, 67, 84, [12, 12, 12, 12], 2) + mD, program=41)
    P.add("Violín II", P.chordal(A, 62, 76, [6] * 8, 0) + P.below(mB, 2, 60, 79) + P.chordal(C, 60, 74, [24, 24], 1) + P.chordal(D, 64, 79, [6] * 8, 1), program=41)
    P.add("Viola", P.chordal(A, 55, 69, [24, 24], 1) + P.chordal(B, 55, 69, [12, 12, 12, 12], 2) + P.chordal(C, 55, 67, [-12, 12, -12, 12], 2) + P.chordal(D, 55, 69, [24, 24], 0), clef=("C", 3), program=42)
    P.add("Violonchelo", P.bass(A, 36, 55) + P.bass(B, 36, 55) + mC + P.bass(D, 36, 55), clef=("F", 4), program=43)
    P.add("Contrabajo", P.bass(A, 28, 48, "root") + P.bass(B, 28, 48, "half") + P.bass(C, 28, 48, "root") + P.bass(D, 28, 48, "half"), clef=("F", 4), program=44)
    return P


def banda():
    ch = {"Bb": [10, 2, 5], "F7": [5, 9, 0, 3], "Eb": [3, 7, 10], "Gm": [7, 10, 2], "Cm": [0, 3, 7], "F": [5, 9, 0], "Dm": [2, 5, 9]}
    prog = ["Bb", "Bb", "F7", "F7", "F7", "F7", "Bb", "Bb", "Eb", "Eb", "Bb", "Gm", "Cm", "F7", "F7", "Bb",
            "Eb", "Eb", "Bb", "Bb", "Cm", "F7", "Bb", "Bb", "Bb", "Gm", "Eb", "F7", "Bb", "Eb", "F7", "Bb"]
    P = Piece("Marcha de prueba", -2, [10, 0, 2, 3, 5, 7, 9], ch, prog, 2, 4, 112, "Tempo di marcia", {1: "A", 9: "B", 17: "Trío", 25: "Final"}, 23)
    mA = P.melody(A, 65, 82, 70); mB = P.melody(B, 65, 84, 72); mC = P.melody(C, 51, 67, 58); mD = P.melody(D, 65, 84, 74)
    P.add("Flauta", P.below(mA, -2, 74, 91) + P.rests(B) + P.chordal(C, 77, 91, [6, 6, 6, 6], 0) + [[(p + 12, d) for p, d in bar] for bar in mD], program=74)
    P.add("Clarinete", mA + P.below(mB, 2, 58, 79) + P.below(mC, -5, 62, 79) + mD, program=72)
    P.add("Saxo alto", P.below(mA, 2, 58, 76) + P.chordal(B, 58, 74, [-6, 6, -6, 6], 1) + P.chordal(C, 58, 74, [24], 1) + P.below(mD, 2, 58, 76), program=66)
    P.add("Saxo tenor", P.chordal(A, 50, 67, [-6, 6, -6, 6], 0) + P.chordal(B, 50, 67, [-6, 6, -6, 6], 2) + P.below(mC, 2, 46, 65) + P.chordal(D, 50, 67, [-6, 6, -6, 6], 0), program=67)
    P.add("Trompeta", P.rests(A) + mB + P.rests(C) + P.below(mD, -2, 60, 79), program=57)
    P.add("Trombón", P.chordal(A, 46, 62, [12, 12], 1) + P.chordal(B, 46, 62, [24], 2) + mC + P.chordal(D, 46, 62, [12, 12], 1), clef=("F", 4), program=58)
    P.add("Bombardino", P.below(mA, 7, 46, 65) + P.below(mB, 7, 46, 65) + P.below(mC, 2, 43, 62) + P.below(mD, 7, 46, 65), clef=("F", 4), program=59)
    P.add("Tuba", P.bass(A, 29, 48, "oom") + P.bass(B, 29, 48, "oom") + P.bass(C, 29, 48, "oom") + P.bass(D, 29, 48, "oom"), clef=("F", 4), program=59)
    P.add("Caja", P.drums(range(32), "caja"), perc=True)
    P.add("Bombo y platos", P.drums(range(32), "bombo"), perc=True)
    return P


def grupo():
    ch = {"Am": [9, 0, 4], "F": [5, 9, 0], "C": [0, 4, 7], "G": [7, 11, 2], "Dm": [2, 5, 9], "E": [4, 8, 11], "Em": [4, 7, 11]}
    prog = (["Am", "F", "C", "G"] * 2 + ["F", "G", "C", "Am", "F", "G", "E", "E"] + ["Dm", "Am", "Dm", "E", "F", "C", "Dm", "E"]
            + ["F", "G", "C", "Am", "F", "G", "Am", "Am"])
    P = Piece("Groove de prueba", 0, [9, 11, 0, 2, 4, 5, 7], ch, prog, 4, 4, 100, "Groove", {1: "Verso", 9: "Estribillo", 17: "Puente", 25: "Estribillo final"}, 31)
    vA = P.melody(A, 60, 74, 64); vB = P.melody(B, 62, 77, 69); sC = P.melody(C, 55, 72, 62); vD = [list(x) for x in vB]
    P.add("Voz", vA + vB + P.rests(C) + vD, program=53)
    P.add("Saxo tenor", P.rests(A) + P.below(vB, 2, 50, 67) + sC + P.below(vD, 2, 50, 67), program=67)
    P.add("Piano", P.chordal(A, 60, 76, [-6, 6, -6, 6, -6, 6, -6, 6], 1) + P.chordal(B, 60, 76, [12, 12, 12, 12], 1) + P.chordal(C, 57, 72, [24, 24], 1) + P.chordal(D, 60, 76, [6] * 8, 1), program=1)
    P.add("Guitarra eléctrica", P.chordal(A, 52, 69, [6] * 8, 0) + P.chordal(B, 52, 69, [-12, 12, -12, 12], 2) + P.chordal(C, 52, 69, [6] * 8, 2) + P.chordal(D, 52, 69, [-12, 12, -12, 12], 2), program=28)
    P.add("Bajo eléctrico", P.bass(A, 28, 48, "funk") + P.bass(B, 28, 48, "funk") + P.bass(C, 28, 48, "half") + P.bass(D, 28, 48, "funk"), clef=("F", 4), program=34)
    P.add("Batería", P.drums(range(32), "groove"), perc=True)
    return P


if __name__ == "__main__":
    out = sys.argv[1]
    for fn, name in [(orquesta, "ejemplo_orquesta"), (banda, "ejemplo_banda"), (grupo, "ejemplo_grupo")]:
        P = fn()
        open(os.path.join(out, name + ".musicxml"), "w", encoding="utf-8").write(P.xml())
        print(name, len(P.parts), "voces:", ", ".join(p["name"] for p in P.parts))
