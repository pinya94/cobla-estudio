"""Pieza de ejemplo original («Serenata de prueba») para la web pública: 6 voces de orquesta, MusicXML.
python3 make_example.py <salida.musicxml>"""
import random, sys

random.seed(7)
DIV = 4  # divisions per quarter
KEY = 1  # G major
# chords per bar (root, chord tones as pitch classes) — four 8-bar phrases
PROG = ["G", "Em", "C", "D", "G", "C", "D7", "G",
        "Em", "Am", "D", "G", "C", "Am", "D", "D7",
        "G", "Bm", "C", "G", "Am", "D", "Em", "D",
        "G", "Em", "C", "D", "G", "C", "D7", "G"]
CH = {"G": [7, 11, 2], "Em": [4, 7, 11], "C": [0, 4, 7], "D": [2, 6, 9], "D7": [2, 6, 9, 0], "Am": [9, 0, 4], "Bm": [11, 2, 6]}
SCALE = [7, 9, 11, 0, 2, 4, 6]  # G major pitch classes
STEP = {0: ("C", 0), 1: ("C", 1), 2: ("D", 0), 3: ("D", 1), 4: ("E", 0), 5: ("F", 0), 6: ("F", 1), 7: ("G", 0), 8: ("G", 1), 9: ("A", 0), 10: ("A", 1), 11: ("B", 0)}
TYPES = {16: ("whole", 0), 12: ("half", 1), 8: ("half", 0), 6: ("quarter", 1), 4: ("quarter", 0), 3: ("eighth", 1), 2: ("eighth", 0), 1: ("16th", 0)}


def nearest(pcs, around, lo, hi):
    cands = [m for m in range(lo, hi + 1) if m % 12 in pcs]
    return min(cands, key=lambda m: (abs(m - around), m))


def scale_notes(lo, hi):
    return [m for m in range(lo, hi + 1) if m % 12 in SCALE]


RHYTHMS = [[4, 4, 4, 4], [6, 2, 4, 4], [4, 2, 2, 8], [2, 2, 4, 4, 4], [8, 4, 4], [4, 4, 8], [6, 2, 6, 2], [2, 2, 2, 2, 8]]


def melody(lo, hi, start, bars):
    """stepwise melody on chord tones on strong beats"""
    out, cur = [], start
    sc = scale_notes(lo, hi)
    for b in bars:
        chord = CH[PROG[b]]
        rh = [16] if b % 8 == 7 else random.choice(RHYTHMS)
        bar, pos = [], 0
        for k, d in enumerate(rh):
            if pos % 8 == 0 or d >= 8:
                cur = nearest(chord, cur + random.choice([-2, 0, 2, 3, -3]), lo, hi)
            else:
                i = min(range(len(sc)), key=lambda j: abs(sc[j] - cur))
                i = max(0, min(len(sc) - 1, i + random.choice([-1, 1, 1, -1, 2])))
                cur = sc[i]
            bar.append((cur, d)); pos += d
        if b % 8 == 7:
            bar = [(nearest([7], cur, lo, hi), 16)]
        out.append(bar)
    return out


def chords_part(lo, hi, bars, pattern, which=1, start=None):
    out, cur = [], start or (lo + hi) // 2
    for b in bars:
        chord = CH[PROG[b]]
        bar = []
        for k, d in enumerate(pattern):
            if d < 0:
                bar.append((None, -d)); continue
            tone = chord[(which + k) % len(chord)] if len(pattern) > 2 else chord[which % len(chord)]
            cur = nearest([tone], cur, lo, hi)
            bar.append((cur, d))
        out.append(bar)
    return out


def bass(bars):
    out = []
    for b in bars:
        root = CH[PROG[b]][0]
        r = nearest([root], 43, 36, 50)
        fifth = nearest([CH[PROG[b]][2 if len(CH[PROG[b]]) > 2 else 1]], r + 7, 36, 55)
        out.append([(r, 4), (fifth, 4), (r, 4), (fifth, 4)] if b % 8 != 7 else [(r, 8), (r - 12 if r - 12 >= 36 else r, 8)])
    return out


def rests(bars):
    return [[(None, 16)] for _ in bars]


A, B, C_, D = range(0, 8), range(8, 16), range(16, 24), range(24, 32)
random.seed(11); melA = melody(67, 84, 74, A)
random.seed(23); melB = melody(67, 86, 76, B)
random.seed(31); melC = melody(48, 64, 55, C_)
melD = [list(x) for x in melA]

parts = {
    "Flauta":        rests(A) + melB + chords_part(72, 88, C_, [8, 8], 2) + [[(p + 12 if p + 12 <= 93 else p, d) for p, d in bar] for bar in melD],
    "Clarinete":     chords_part(60, 76, A, [-4, 4, -4, 4], 1) + chords_part(62, 79, B, [8, 8], 1) + rests(C_) + chords_part(64, 79, D, [4, 4, 4, 4], 2),
    "Violín I":      melA + chords_part(67, 84, B, [-4, 4, 4, 4], 2) + chords_part(67, 84, C_, [4, 4, 4, 4], 2) + melD,
    "Violín II":     chords_part(62, 76, A, [2, 2, 2, 2, 2, 2, 2, 2], 0) + chords_part(62, 76, B, [-4, 4, -4, 4], 1) + chords_part(60, 74, C_, [8, 8], 1) + chords_part(64, 79, D, [2, 2, 2, 2, 2, 2, 2, 2], 1),
    "Viola":         chords_part(55, 69, A, [8, 8], 1) + chords_part(55, 69, B, [4, 4, 4, 4], 2) + chords_part(55, 67, C_, [-4, 4, -4, 4], 2) + chords_part(55, 69, D, [8, 8], 0),
    "Violonchelo":   bass(A) + bass(B) + melC + bass(D),
}
CLEF = {"Viola": ("C", 3), "Violonchelo": ("F", 4)}
TEMPO = 96
REH = {0: "A", 8: "B", 16: "C", 24: "D"}


def note_xml(p, d, tie_start=False, tie_stop=False):
    t, dot = TYPES[d]
    if p is None:
        return f'<note><rest/><duration>{d}</duration><type>{t}</type>{"<dot/>" if dot else ""}</note>' if d != 16 else '<note><rest measure="yes"/><duration>16</duration></note>'
    st, al = STEP[p % 12]
    return (f'<note><pitch><step>{st}</step>{f"<alter>{al}</alter>" if al else ""}<octave>{p // 12 - 1}</octave></pitch>'
            f'<duration>{d}</duration><type>{t}</type>{"<dot/>" if dot else ""}</note>')


def part_xml(pid, name, bars):
    s = f'<part id="{pid}">'
    for i, bar in enumerate(bars):
        assert sum(d for _, d in bar) == 16, (name, i, bar)
        s += f'<measure number="{i + 1}">'
        if i == 0:
            sign, line = CLEF.get(name, ("G", 2))
            s += f'<attributes><divisions>{DIV}</divisions><key><fifths>{KEY}</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>{sign}</sign><line>{line}</line></clef></attributes>'
            s += f'<direction placement="above"><direction-type><words>Allegretto</words></direction-type><sound tempo="{TEMPO}"/></direction>'
        if i in REH:
            s += f'<direction placement="above"><direction-type><rehearsal>{REH[i]}</rehearsal></direction-type></direction>'
        if i == len(bars) - 1:
            s += "".join(note_xml(p, d) for p, d in bar) + '<barline location="right"><bar-style>light-heavy</bar-style></barline>'
        else:
            s += "".join(note_xml(p, d) for p, d in bar)
        s += "</measure>"
    return s + "</part>"


names = list(parts)
xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n'
       '<score-partwise version="3.1"><work><work-title>Serenata de prueba</work-title></work>'
       '<identification><creator type="composer">Pieza de ejemplo</creator></identification><part-list>'
       + "".join(f'<score-part id="P{i + 1}"><part-name>{n}</part-name></score-part>' for i, n in enumerate(names))
       + "</part-list>" + "".join(part_xml(f"P{i + 1}", n, parts[n]) for i, n in enumerate(names)) + "</score-partwise>")
open(sys.argv[1], "w", encoding="utf-8").write(xml)
print("ok", len(xml))
