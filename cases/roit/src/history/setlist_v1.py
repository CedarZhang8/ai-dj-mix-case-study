"""ROIT MIX - the set as data. Master beats (mb) are 'fast-frame' beats: fast tracks (133-146 BPM) play at r=1,
slow tracks (88-100 BPM) at r=1.5 (3:2 metric modulation), the 175-BPM Worlds theme at r=0.75.
Bar numbers are each track's own bars from work/grid/<id>.json (bar 0 = first detected downbeat).

Order and transitions (technique numbers refer to the user's checklist):
  1 worlds2026 -> rise        combo 2: RISE acapella+bass+synths over Worlds drums at 2:1, instant bass swap (#3 #4)
  2 rise -> waytoolong        3:2 metric modulation under RISE's last shout, echo out (#3 #8)
  3 waytoolong -> legends     pitch play of the word "Legends" leading a +1 key shift, WTL drums under Legends intro (#5 #4)
  4 legends -> burn           beat jump inside Legends, double drop (#9 #1)
  5 burn -> ticking           same key, 3:2, Ticking pads under Burn's bass-less bridge, echo out (#4 #8)
  6 ticking -> dieforyou      fader chop at 1/4 and 1/8 beat, Die For You -1 semitone (#7)
  7 dieforyou -> ifthesun     beat-jump quick mix straight into If The Sun's pre-chorus (#9)
  8 ifthesun -> gods          combo 1: loop roll halving + HPF sweep + echo out -> GODS drop (#2 #8)
  9 gods -> knowmyname        slip vinyl brake on "Baby we're", Know My Name pickup over the stop (#6)
 10 knowmyname -> fireagain   baby + tear scratch on Fire Again's first downbeat (#10)
 11 fireagain -> lastshot     Last Shot intro beat under Fire Again's acapella breakdown, 3:2 (#4 #3)
 12 lastshot megamix          beat jump, hooks of 8 earlier songs over Last Shot's instrumental (#9 #4 #5)
 13 -> warriors               spiral freeze + echo out into Warriors' finale (#8)
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # src/
import numpy as np
import config, mix
from mix import Clip, FreeClip, Scratch, Roll, PitchPlay, Freeze, Noise

LOUD = json.load(open(config.data_or_work("loudness.json")))
TRIM = {t: float(np.clip(-12.5 - v["loud"], -9, 6)) for t, v in LOUD.items()}
TRIM["waytoolong"] += 4.7   # sub-heavy master: low band -3 dB, gentle crest limit, then level-matched on the render
MUTE = -120.0


class H:
    """Placement of a track: source bar `bar` lands on master beat `mb`, r master beats per source beat."""

    def __init__(self, tid, r, bar, mb):
        self.tid, self.r, self.s_ref, self.at = tid, r, bar * 4.0, mb

    def mb(self, bar):
        return self.at + (bar * 4.0 - self.s_ref) * self.r

    def c(self, b0, b1, **kw):
        return Clip(self.tid, b0 * 4.0, b1 * 4.0, self.mb(b0), self.r, **kw)


def step(m, v_from, v_to, w=0.05):
    return [(m - w, v_from), (m, v_to)]


ITEMS = []      # (label, obj)
TEMPO = []
SECTIONS = []   # (mb, text) for the tracklist


def add(label, obj):
    ITEMS.append((label, obj))
    return obj


# =====================================================================================  1 WORLDS 2026 (opener)
W = H("worlds2026", 0.75, 0, 2.0)
SECTIONS.append((W.mb(-0.5), "2026 World Championship Theme - League of Legends / Pentakill"))
add("worlds: choir intro -> riffs (bars -0.5..48)",
    W.c(-0.5, 48, vol=[(W.mb(-0.5), -30), (W.mb(1), 0)], fade_ms=(30, 6)))
W2 = H("worlds2026", 0.75, 72, W.mb(48))                       # beat jump 48 -> 72 (#9)
X = W2.mb(104)                                                  # the drop: RISE chorus lands here
add("worlds: beat-jumped to 72, calm 86-100, build 101-103, drums-only 104-120",
    W2.c(72, 120, stems={"drums": 0,
                         "bass": [(X - 3.05, 0), (X - 3, -8), (X - 0.05, -10), (X, MUTE)],
                         "other": [(X - 9, 0), (X - 0.05, -9), (X, MUTE)],
                         "vocals": [(X - 3, 0), (X, MUTE)]},
          hp=[(W2.mb(101), 20), (X - 3, 20), (X - 0.05, 350), (X, 20)],
          low=[(X - 0.05, 0), (X, -4), (W2.mb(118), -4), (W2.mb(119.9), -30)],
          vol=[(W2.mb(118), 0), (W2.mb(120), -18)], fade_ms=(6, 40)))
TEMPO += [(0, 131.25), (W2.mb(86), 131.25), (W2.mb(100), 132.75)]

# =====================================================================================  2 RISE
R = H("rise", 1.5, 15, X)
SECTIONS.append((R.mb(14.5), "RISE - League of Legends / Mako, The Word Alive, The Glitch Mob"))
add("rise: acapella pickup, chorus over Worlds drums (2:1), own drums from 22",
    R.c(14.5, 39, stems={"vocals": 0, "bass": step(X, MUTE, 0), "other": step(X, MUTE, 0),
                         "drums": step(R.mb(22), MUTE, 0)},
        send_verb=[(R.mb(14.5), 0.25), (X, 0.0)]))
R2 = H("rise", 1.5, 50, R.mb(39))                               # beat jump 39 -> 50 (#9)
E2 = R2.mb(68)
add("rise: beat-jumped to the pre-drop break 50, final chorus 52-67, drums out 66-67, final hit 68",
    R2.c(50, 68.5, stems={"vocals": 0, "bass": 0, "other": 0,
                          "drums": step(R2.mb(66), 0, MUTE) + step(E2, MUTE, 0)},
         send_echo=[(E2 - 1.6, 0), (E2 - 1.5, 0.9), (E2 + 3, 0.9)], echo=(0.75, 0.55),
         vol=[(E2 + 1.5, 0), (E2 + 3, -40)], fade_ms=(6, 30)))

# =====================================================================================  3 WAY TOO LONG
T = H("waytoolong", 1.0, 7, E2)
SECTIONS.append((E2, "Way Too Long - Pudding_PD"))
add("waytoolong: drums only under RISE 66-67 (3:2), full from bar 7, main 7-22",
    T.c(4, 23, stems={"drums": 0, "bass": step(E2, MUTE, 0), "other": step(E2, MUTE, 0), "vocals": step(E2, MUTE, 0)},
        low=[(T.mb(4), -18), (E2 - 0.05, -8), (E2, -3)], vol=[(T.mb(4), -10), (E2 - 0.5, -3), (E2, 0)], crest=5.5))
BRK = T.mb(23)
add("waytoolong: break 23-30, HPF build",
    T.c(23, 31, hp=[(T.mb(27), 20), (T.mb(30.9), 900)], vol=[(T.mb(29), 0), (T.mb(30.9), -4)], fade_ms=(4, 8), low=[(0, -3)], crest=5.5))
TEMPO += [(BRK + 4, 132.75), (BRK + 28, 140.0)]
# pitch play (#5): the word "Legends" (Legends bar 6.69, sung ~C4) as a hot-cue melody in G#m that climbs to A
NOTES = [(0, -1, 1.0), (1.5, -1, 0.5), (2, 1, 1.0), (3, -1, 0.75),
         (4, -4, 1.0), (5.5, -2, 0.5), (6, -1, 1.0), (7, 3, 0.75),
         (8, -1, 1.0), (9.5, -1, 0.5), (10, 1, 1.0), (11, -1, 0.75),
         (12, -4, 1.0), (13.5, -2, 0.5), (14, -1, 0.5), (14.5, 1, 0.5), (15, 3, 1.0),
         (16, -4, 0.5), (16.5, -1, 0.5), (17, 3, 0.5), (17.5, 6, 0.5), (18, -4, 0.5), (18.5, -1, 0.5), (19, 3, 0.5), (19.5, 6, 0.5),
         (20, -2, 0.5), (20.5, 1, 0.5), (21, 4, 0.5), (21.5, 8, 0.5), (22, -2, 0.5), (22.5, 1, 0.5), (23, 4, 0.5), (23.5, 8, 0.5),
         (24, 3, 0.5), (24.5, 4, 0.5), (25, 3, 0.5), (25.5, 4, 0.5), (26, 6, 0.5), (26.5, 7, 0.5), (27, 6, 0.5), (27.5, 7, 0.5),
         (28, 8, 0.25), (28.25, 8, 0.25), (28.5, 9, 0.25), (28.75, 9, 0.25), (29, 10, 0.25), (29.25, 10, 0.25), (29.5, 11, 0.25),
         (29.75, 11, 0.25), (30, 12, 2.0)]
add("pitch play: 'Legends' hot-cue melody G#m -> A", PitchPlay("legends", 26.75, 1.25, BRK, NOTES, r=1.0,
                                                              stems={"vocals": 0}, gain_db=TRIM["legends"] - 1, verb=0.35))
add("riser into key change", Noise(BRK + 16, 16, "riser", gain_db=-26))
KEY = T.mb(31)
add("waytoolong: back in A minor (+1 st) at 140, full 31-38, drums only 39-62 under Legends intro",
    T.c(31, 63, pitch=1.0, stems={"drums": 0, "bass": step(T.mb(39), 0, MUTE), "other": step(T.mb(39), 0, MUTE),
                                  "vocals": step(T.mb(39), 0, MUTE)},
        hp=[(T.mb(59), 20), (T.mb(62.9), 400)], vol=[(T.mb(60), 0), (T.mb(63), -12)], fade_ms=(4, 20), low=[(0, -3)], crest=5.5))

# =====================================================================================  4 LEGENDS NEVER DIE
L = H("legends", 1.0, 0, T.mb(39))
SECTIONS.append((L.mb(0), "Legends Never Die - League of Legends / Against the Current"))
add("legends: intro over WTL drums (remix), verse+drop 24-51",
    L.c(0, 51, fade_ms=(20, 6)))
L2 = H("legends", 1.0, 71, L.mb(51))                            # beat jump 51 -> 71 (#9): same 'never die' tail
DD = L2.mb(104)
add("legends: jumped to 71, drop 2, bridge, build; double drop 104-119 (Legends vocals+bass first 8 bars)",
    L2.c(71, 120, stems={"vocals": [(DD + 31, 0), (DD + 32.5, MUTE)], "bass": step(DD + 32, 0, MUTE),
                         "drums": [(DD + 32, 0), (DD + 60, -14), (DD + 63.9, MUTE)],
                         "other": [(DD + 32, -1), (DD + 56, -12), (DD + 63.9, MUTE)]},
         fade_ms=(6, 20)))
TEMPO += [(L2.mb(88), 140.0), (L2.mb(96), 142.5)]

# =====================================================================================  5 BURN IT ALL DOWN
B = H("burn", 1.0, 29, DD)
SECTIONS.append((DD, "Burn It All Down - League of Legends / PVRIS  (double drop with Legends Never Die)"))
add("burn: fill under Legends break, double drop 29-44 (Burn vocals+bass from 37), verse 2, chorus 2, bridge",
    B.c(28, 90, stems={"drums": 0, "other": [(DD + 32, -5), (DD + 33, 0)], "vocals": [(DD + 30.5, MUTE), (DD + 31.2, 0)],
                       "bass": step(DD + 32, MUTE, 0)},
        vol=[(B.mb(28), -4), (DD, 0)],
        send_echo=[(B.mb(89) + 3, 0), (B.mb(89) + 3.1, 0.8), (B.mb(90), 0.8)], echo=(0.75, 0.6), fade_ms=(6, 25)))

# =====================================================================================  6 TICKING AWAY
K = H("ticking", 1.5, 0, B.mb(87))
CH = K.mb(47)
SECTIONS.append((K.mb(0), "Ticking Away - VALORANT / Grabbitz, bbno$"))


def chop_pattern():
    """32nd-note steps (0.1875 mb) over 4 Ticking bars: A=Ticking, B=Die For You."""
    bars = ["AAAAAAAAAAAAAAAA" "AAAABBBBAAAABBBB",
            "AABBAABBAABBAABB" "AAAABBBBAABBAABB",
            "BBAABBAABBAABBAA" "BABABABABABABABA",
            "BBBBBBAABBBBBBAA" "BBBBBBBBBBBBBBBB"]
    pat = "".join(bars)
    a, b = [], []
    for i, ch in enumerate(pat):
        iv = (CH + i * 0.1875, CH + (i + 1) * 0.1875)
        (a if ch == "A" else b).append(iv)
    return a, b


GA, GB = chop_pattern()
add("ticking: pads under Burn bridge, beat from bar 2, through chorus; fader chop 47-50",
    K.c(0, 51, stems={"other": 0, "vocals": 0, "drums": step(K.mb(2), MUTE, 0), "bass": step(K.mb(2), MUTE, 0)},
        vol=[(K.mb(0), -14), (K.mb(2) - 0.05, -2), (K.mb(2), 0)], gate=[(0, CH)] + GA, fade_ms=(30, 6)))

# =====================================================================================  7 DIE FOR YOU (-1 st)
D = H("dieforyou", 1.5, 22, CH)
CUT = D.mb(52)
SECTIONS.append((CH, "Die For You - VALORANT / Grabbitz  (fader chop with Ticking Away, -1 semitone)"))
add("dieforyou: chopped in 22-25, break, drop, mid, drop 2 to 51 (pitched -1 to D minor)",
    D.c(22, 52, pitch=-1.0, gate=GB + [(D.mb(26), 1e9)],
        send_echo=[(CUT - 1.6, 0), (CUT - 1.5, 0.7), (CUT, 0.7)], echo=(0.5, 0.5), fade_ms=(4, 12)))
TEMPO += [(CUT - 0.05, 142.5), (CUT, 146.0)]

# =====================================================================================  8 IF THE SUN BURNS OUT TONIGHT
I = H("ifthesun", 1.5, 26, CUT)
RR = I.mb(59.5)
SECTIONS.append((CUT, "If The Sun Burns Out Tonight - VALORANT / Grabbitz, Oli Sykes, Courtney LaPlante"))
add("ifthesun: quick-mixed in at 26 (pre-chorus), chorus, drop, chorus to 'tonight' (59.5)",
    I.c(26, 59.5, fade_ms=(4, 6)))
add("loop roll halving from 'tonight' + HPF sweep + echo (combo 1)",
    Roll("ifthesun", 59 * 4 + 2.5, RR, [(4, 1.0), (2, 0.5), (1, 0.25), (0.5, 0.125), (0.5, 0.0625)], r=1.5,
         hp=[(0, 30), (0.5, 250), (1, 3000)], pitch_rise=2.0, gain_db=TRIM["ifthesun"], vol=[(0, 0), (1, 2)], echo=(0.5, 0.55)))

# =====================================================================================  9 GODS
G = H("gods", 1.0, 32, RR + 12)
BR = G.mb(105) + 2
SECTIONS.append((G.mb(31), "GODS - League of Legends / NewJeans"))
add("gods: 'Baby we're' 31, drop 32, chorus 2, bridge, 'Once you play GOD', slip brake on 105",
    G.c(31, 106, brake=(BR, 1.6), fade_ms=(4, 6)))
TEMPO += [(BR - 0.05, 146.0), (BR, 138.0)]

# =====================================================================================  10 KNOW MY NAME
N = H("knowmyname", 1.0, 8, BR + 2)
SECTIONS.append((N.mb(7.5), "Know My Name - League of Legends / True Damage feat. Sofía Reyes, VIC MENSA, Coco Jones, SOYEON"))
add("knowmyname: acapella pickup over the brake, chorus, rap, chorus 8-47",
    N.c(7.5, 48, stems={"vocals": 0, "drums": step(N.mb(8), MUTE, 0), "bass": step(N.mb(8), MUTE, 0),
                        "other": step(N.mb(8), MUTE, 0)}, fade_ms=(4, 6)))
N2 = H("knowmyname", 1.0, 84, N.mb(48))                         # beat jump 48 -> 84 (#9)
SC = N2.mb(118.25)
add("knowmyname: jumped to 84, last chorus, outro to 'Now you know my...'",
    N2.c(84, 118.25, fade_ms=(6, 8)))
TEMPO += [(SC - 0.05, 138.0), (SC, 147.0)]

# =====================================================================================  11 FIRE AGAIN (scratch in)
F = H("fireagain", 1.5, 20, SC + 6)
SECTIONS.append((SC, "Fire Again - VALORANT / Ashnikko"))
add("scratch: baby", Scratch("fireagain", 80, 1.0, SC, "baby", r=1.5, gain_db=TRIM["fireagain"] + 1))
add("scratch: tear", Scratch("fireagain", 80, 1.0, SC + 2, "tear", r=1.5, gain_db=TRIM["fireagain"] + 1))
FE = F.mb(56)
add("fireagain: released at 19.75, chorus, drop, verse 2, chorus 2, breakdown to 55",
    F.c(19.75, 56, send_echo=[(FE - 3, 0), (FE - 2.9, 0.8), (FE, 0.8)], echo=(0.75, 0.55), fade_ms=(4, 20)))

# =====================================================================================  12 LAST SHOT + megamix
LS = H("lastshot", 1.0, 0, F.mb(50))
SECTIONS.append((LS.mb(0), "Last Shot - VALORANT / templuv, 347aidan"))
add("lastshot: intro beat under Fire Again breakdown (3:2), verse, chorus, verse 2, chorus 2 to 56",
    LS.c(0, 57, stems={"vocals": step(LS.mb(9) - 0.5, MUTE, 0), "drums": 0, "bass": 0, "other": 0},
         vol=[(LS.mb(0), -6), (LS.mb(8), 0)], fade_ms=(20, 6)))
LS2 = H("lastshot", 1.0, 89, LS.mb(57))                         # beat jump 57 -> 89 (#9)
MM = LS2.mb(91)

HOOKS = [  # tid, s_start, s_anchor (lands on an LS downbeat), s_end, r, pitch
    ("legends", 26.5, 28, 34.0, 1.0, 0.0),
    ("rise", 58.5, 60, 65.0, 1.5, 3.0),
    ("gods", 127.75, 128, 134.0, 1.0, -1.0),
    ("ticking", 81.0, 80, 86.0, 1.5, 2.0),
    ("burn", 116.5, 116, 125.0, 1.0, 2.0),
    ("dieforyou", 97.5, 96, 104.5, 1.5, 1.0),
    ("ifthesun", 121.25, 120, 128.0, 1.5, 2.0),
    ("knowmyname", 29.75, 32, 35.5, 1.0, -1.0),
]
cur = MM
HOOK_POS = []
for tid, s0, sa, s1, r, p in HOOKS:
    # earliest LS downbeat (multiple of 4 mb from MM) such that the hook starts after the previous one ended
    k = 0
    while MM + 4 * k + (s0 - sa) * r < cur - 0.75:
        k += 1
    anchor = MM + 4 * k
    at0 = anchor + (s0 - sa) * r
    end = anchor + (s1 - sa) * r
    HOOK_POS.append((tid, at0, end))
    add(f"megamix hook: {tid}", Clip(tid, s0, s1, at0, r, pitch=p, stems={"vocals": 0},
                                     send_verb=[(at0, 0.18)], send_echo=[(end - 1.0, 0), (end - 0.9, 0.5), (end, 0.5)],
                                     echo=(0.75, 0.45), vol=[(at0, 1.5)], fade_ms=(8, 25)))
    cur = end
MEND = int(np.ceil((cur - MM) / 16.0)) * 16 + MM               # bed length: whole 4-bar groups
bed_bars = (MEND - MM) / 4
add("lastshot: jumped to 89, 'Falling' pickup, instrumental chorus bed for the megamix",
    LS2.c(89, 91 + min(bed_bars, 16), stems={"vocals": step(MM + 1, 0, MUTE), "drums": 0, "bass": 0, "other": 0},
          fade_ms=(6, 6)))
if bed_bars > 16:                                               # beat jump back 16 bars to keep the bed going
    LS3 = H("lastshot", 1.0, 91, MM + 64)
    add("lastshot: bed continues (jump back to 91)", LS3.c(91, 91 + bed_bars - 16, stems={"vocals": MUTE}, fade_ms=(6, 6)))
add("lastshot: final hits", Clip("lastshot", 107 * 4, 108.5 * 4, MEND, 1.0, stems={"vocals": MUTE},
                                 send_echo=[(MEND + 4, 0), (MEND + 4.1, 0.8), (MEND + 6, 0.8)], echo=(0.75, 0.6),
                                 vol=[(MEND + 4, 0), (MEND + 6, -30)], fade_ms=(6, 40)))
FZ = MEND
last_tid, last_at, last_end = HOOK_POS[-1]
add("spiral freeze of the last hook", Freeze("knowmyname", 34.25, FZ, 12, grain_beats=0.75, r=1.0, stems={"vocals": 0},
                                             gain_db=TRIM["knowmyname"] - 4))
TEMPO += [(MM, 147.0)]

# =====================================================================================  13 WARRIORS (finale, free tempo)
WA = FZ + 4
SECTIONS.append((WA, "Warriors - League of Legends / 2WEI, Edda Hayes"))
add("warriors: quiet orchestral build 136 s -> final chorus -> 'From dust' -> end",
    FreeClip("warriors", 136.5, 201.0, WA, vol=[(WA, -24), (WA + 10, -6), (WA + 22, 0)], fade_ms=(40, 300)))

TEMPO = sorted(TEMPO)
CLOCK = mix.Clock(TEMPO, max_beats=int(WA + 400))


def tid_of(obj):
    return getattr(obj, "tid", None)


# per-track gain trim on every clip
for _, o in ITEMS:
    t = tid_of(o)
    if isinstance(o, Clip) and t:
        base = o.vol if o.vol is not None else [(0, 0.0)]
        o.vol = [(m, v + TRIM[t]) for m, v in base]
