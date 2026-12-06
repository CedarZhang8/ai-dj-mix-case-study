"""ROIT MIX v2 - the set as data. Master beats (mb) are 'fast-frame' beats: fast tracks (133-146 BPM) play at r=1,
slow tracks (88-100 BPM) at r=1.5 (3:2), the 175-BPM Worlds theme at r=0.75. Bar numbers are each track's own bars.

v2 changes after the first listen: new opening order (Warriors -> RISE -> Way Too Long); where styles clash, the
next song's vocal-less drop lands right after the previous song's build-up; the chop keeps Die For You's drums+bass
running and only chops Ticking's mids/vocals in; longer loop-roll stages; scratch goes straight into the drop;
the 'name' freeze gap is gone (the megamix ends with a build into the Worlds theme as the finale).

  1 warriors -> rise          same key C#m: spiral freeze of Warriors' last chord, RISE intro rises out of it (#8)
  2 rise -> waytoolong        RISE pre-drop build -> Way Too Long's (instrumental) drop, 3:2 pulse (#3, build->drop)
  3 waytoolong -> legends     pitch play "Legends" G#m -> A, WTL drums under Legends intro (#5 #4)
  4 legends -> burn           beat jump inside Legends, double drop (#9 #1)
  5 burn -> dieforyou         Burn pre-chorus stop "Cause if I gotta" -> Die For You instrumental drop (-1 st, Dm)
  6 dieforyou -> ticking      DFY drums+bass keep running; Ticking's mids/vocals chopped in at 1/4, 1/8 beat, bass swap (#7 #4)
  7 ticking -> ifthesun       Ticking breakdown -> If The Sun drop
  8 ifthesun -> gods          combo 1: loop roll 2 -> 1 -> 1/2 -> 1/4 -> 1/8 beat + HPF + echo -> GODS drop (#2 #8)
  9 gods -> knowmyname        slip brake on "Baby we're", Know My Name acapella pickup (#6)
 10 knowmyname -> fireagain   scratch on Fire Again's drop hit, straight into the drop (#10)
 11 fireagain -> lastshot     Last Shot intro beat under Fire Again's acapella breakdown (#4 #3)
 12 lastshot megamix          beat jump, hooks of 8 earlier songs over Last Shot's instrumental (#9 #4)
 13 -> worlds2026             loop-roll build on the bed -> Worlds theme heavy drop -> finale
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # src/
import numpy as np
import config, mix
from mix import Clip, FreeClip, Scratch, Roll, PitchPlay, Freeze, Noise

LOUD = json.load(open(config.data_or_work("loudness.json")))
TRIM = {t: float(np.clip(-12.5 - v["loud"], -9, 6)) for t, v in LOUD.items()}
TRIM["waytoolong"] += 4.7   # sub-heavy master: low band -3 dB, crest-limited, then level-matched on the render
MUTE = -120.0
BASE_BPM = 132.75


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


ITEMS, TEMPO, SECTIONS, EVENTS = [], [], [], []


def add(label, obj):
    ITEMS.append((label, obj))
    return obj


def ev(mb, text):
    EVENTS.append((mb, text))


def sec2mb(t):  # only valid while the master runs at BASE_BPM (the opening)
    return t * BASE_BPM / 60.0


ROLL = [(8, 2.0), (4, 1.0), (2, 0.5), (1, 0.25), (1, 0.125)]   # 16 mb, each stage gets time to land

# =====================================================================================  1 WARRIORS (opener, free tempo)
WA0, WA1 = 6.0, 136.6                                           # source seconds
SECTIONS.append((0.0, "Warriors - League of Legends / 2WEI, Edda Hayes"))
add("warriors: intro, verses, chorus, instrumental (free tempo)",
    FreeClip("warriors", WA0, WA1, 0.0, vol=[(0, -18), (sec2mb(6), 0), (sec2mb(WA1 - WA0 - 1.2), 0), (sec2mb(WA1 - WA0), -30)],
             fade_ms=(200, 60)))
FZ = sec2mb(134.4 - WA0)
gw = mix.grid("warriors")
add("spiral freeze of Warriors' last chord (C#m)",
    Freeze("warriors", (134.4 - gw["bar0"]) / gw["beat"], FZ, 26, grain_beats=1.0, r=gw["beat"] / (60 / BASE_BPM),
           stems={"other": 0, "vocals": -6}, gain_db=TRIM["warriors"] - 3, lp=7000, hp=120))
ev(FZ, "冻结回声：Warriors 最后一个和弦冻住（C#m），RISE 的前奏从里面升起来")

# =====================================================================================  2 RISE
RS = sec2mb(WA1 - WA0) - 1.0
R = H("rise", 1.5, -0.75, RS)
SECTIONS.append((RS, "RISE - League of Legends / Mako, The Word Alive, The Glitch Mob"))
add("rise: intro (out of the freeze), verse, chorus, verse 2, chorus 2 (to 39)",
    R.c(-0.75, 39, vol=[(RS, -14), (R.mb(0), -2), (R.mb(2), 0)], fade_ms=(300, 6)))
R2 = H("rise", 1.5, 50, R.mb(39))                               # beat jump 39 -> 50 (#9)
DROP1 = R2.mb(52)
ev(R.mb(39), "跳拍 39→50：直接进 RISE 的 drop 前 build（\"Win or die… Prove yourself and RISE RISE\"）")
add("rise: build 50-51, the final 'RISE' shout rings over the next drop",
    R2.c(50, 52.75, stems={"vocals": 0, "drums": step(DROP1, 0, MUTE), "bass": step(DROP1, 0, MUTE), "other": step(DROP1, 0, MUTE)},
         send_echo=[(DROP1, 0), (DROP1 + 0.1, 0.8), (DROP1 + 4.5, 0.8)], echo=(0.75, 0.5), fade_ms=(6, 60)))
add("riser on RISE build", Noise(R2.mb(50), 12, "riser", gain_db=-28, seed=3))

# =====================================================================================  3 WAY TOO LONG
T = H("waytoolong", 1.0, 31, DROP1)
SECTIONS.append((DROP1, "Way Too Long - Pudding_PD"))
ev(DROP1, "build → 无人声 drop：RISE 的 build 收住，Way Too Long 的 drop 落下（RISE 一拍 = 1.5 拍，3:2 脉冲延续）")
add("waytoolong: drop 31-46 (pitch play over 39-46), drums only 47-70 under Legends intro, final hit 71",
    T.c(31, 71.5, stems={"drums": 0, "bass": step(T.mb(47), 0, MUTE), "other": step(T.mb(47), 0, MUTE),
                         "vocals": step(T.mb(47), 0, MUTE)},
        hp=[(T.mb(43), 20), (T.mb(46.95), 700), (T.mb(47), 20), (T.mb(66), 20), (T.mb(70.9), 380), (T.mb(71), 20)],
        low=[(0, -3)], vol=[(T.mb(70), 0), (T.mb(71.5), -14)], crest=5.5, fade_ms=(4, 30)))
TEMPO += [(0, BASE_BPM), (T.mb(35), BASE_BPM), (T.mb(46), 140.0)]
NOTES = [(0, -1, 1.0), (1.5, -1, 0.5), (2, 1, 1.0), (3, -1, 0.75),
         (4, -4, 1.0), (5.5, -2, 0.5), (6, -1, 1.0), (7, 3, 0.75),
         (8, -1, 1.0), (9.5, -1, 0.5), (10, 1, 1.0), (11, -1, 0.75),
         (12, -4, 1.0), (13.5, -2, 0.5), (14, -1, 0.5), (14.5, 1, 0.5), (15, 3, 1.0),
         (16, -4, 0.5), (16.5, -1, 0.5), (17, 3, 0.5), (17.5, 6, 0.5), (18, -4, 0.5), (18.5, -1, 0.5), (19, 3, 0.5), (19.5, 6, 0.5),
         (20, -2, 0.5), (20.5, 1, 0.5), (21, 4, 0.5), (21.5, 8, 0.5), (22, -2, 0.5), (22.5, 1, 0.5), (23, 4, 0.5), (23.5, 8, 0.5),
         (24, 3, 0.5), (24.5, 4, 0.5), (25, 3, 0.5), (25.5, 4, 0.5), (26, 6, 0.5), (26.5, 7, 0.5), (27, 6, 0.5), (27.5, 7, 0.5),
         (28, 8, 0.25), (28.25, 8, 0.25), (28.5, 9, 0.25), (28.75, 9, 0.25), (29, 10, 0.25), (29.25, 10, 0.25), (29.5, 11, 0.25),
         (29.75, 11, 0.25), (30, 12, 2.0)]
add("pitch play: 'Legends' hot-cue melody G#m -> A", PitchPlay("legends", 26.75, 1.25, T.mb(39), NOTES, r=1.0,
                                                              stems={"vocals": 0}, gain_db=TRIM["legends"] - 1, verb=0.35))
add("riser into Legends", Noise(T.mb(43), 16, "riser", gain_db=-27))
ev(T.mb(39), "音调弹奏：\"Legends\" 一个字在 G#m 里弹旋律、半音爬升到 A，同时提速 133→140")

# =====================================================================================  4 LEGENDS NEVER DIE
L = H("legends", 1.0, 0, T.mb(47))
SECTIONS.append((L.mb(0), "Legends Never Die - League of Legends / Against the Current"))
ev(L.mb(0), "Remix：Way Too Long 的鼓 + Legends 前奏（人声/钢琴）24 小节")
add("legends: intro over WTL drums (remix), verse+drop 24-51", L.c(0, 51, fade_ms=(20, 6)))
L2 = H("legends", 1.0, 71, L.mb(51))                            # beat jump 51 -> 71 (#9)
ev(L.mb(51), "跳拍 51→71（两处 \"never die\" 尾音完全一致）")
DD = L2.mb(104)
add("legends: drop 2, bridge, build; double drop 104-119",
    L2.c(71, 120, stems={"vocals": [(DD + 31, 0), (DD + 32.5, MUTE)], "bass": step(DD + 32, 0, MUTE),
                         "drums": [(DD + 32, 0), (DD + 60, -14), (DD + 63.9, MUTE)],
                         "other": [(DD + 32, -1), (DD + 56, -12), (DD + 63.9, MUTE)]}, fade_ms=(6, 20)))
TEMPO += [(L2.mb(88), 140.0), (L2.mb(96), 142.5)]

# =====================================================================================  5 BURN IT ALL DOWN
B = H("burn", 1.0, 29, DD)
SECTIONS.append((DD, "Burn It All Down - League of Legends / PVRIS  (double drop with Legends Never Die)"))
ev(DD, "双重高潮：Legends 最后一段 drop + Burn 副歌，只留一条贝斯；后 8 小节交给 Burn")
D0 = B.mb(71)
add("burn: double drop, break, verse 2, pre-chorus to the 'Cause if I gotta' stop (70)",
    B.c(28, 71.6, stems={"drums": step(D0, 0, MUTE), "other": [(DD + 32, -5), (DD + 33, 0), (D0 - 0.05, 0), (D0, MUTE)],
                         "vocals": [(DD + 30.5, MUTE), (DD + 31.2, 0)], "bass": step(DD + 32, MUTE, 0) + step(D0, 0, MUTE)},
        vol=[(B.mb(28), -4), (DD, 0)],
        send_echo=[(D0 - 0.5, 0), (D0 - 0.4, 0.8), (D0 + 2.4, 0.8)], echo=(0.75, 0.55), fade_ms=(6, 40)))

# =====================================================================================  6 DIE FOR YOU (-1 st)
D = H("dieforyou", 1.5, 28, D0)
SECTIONS.append((D0, "Die For You - VALORANT / Grabbitz  (-1 semitone, D minor)"))
ev(D0, "build → 无人声 drop：Burn 预副歌在 \"Cause if I gotta\" 停住，Die For You 的器乐 drop 落下（同为 D 小调）")
CH = D.mb(48)
K = H("ticking", 1.5, 39, D.mb(52))


def chop():
    """16th steps (0.375 mb = 1/4 Ticking beat) for 3 bars, then 32nds: T = Ticking mids/vocals, D = Die For You mids/vocals."""
    bars = ["DDDDTTDDDDDDTTDD", "TTTTDDDDTTTTDDDD", "TDTDTDTDTTDDTTDD"]
    steps = [(c, 0.375) for b in bars for c in b] + [(c, 0.1875) for c in "TDTDTDTDTDTDTDTD" + "T" * 16]
    t_iv, d_iv, m = [], [], CH
    for c, w in steps:
        (t_iv if c == "T" else d_iv).append((m, m + w)); m += w
    return t_iv, d_iv


GT, GD = chop()
add("dieforyou: drop, 'Everything I know', drop 2 to the chop (48)", D.c(28, 48, pitch=-1.0, fade_ms=(4, 4)))
add("dieforyou: drums+bass run through the chop", D.c(48, 52, pitch=-1.0, stems={"drums": 0, "bass": 0}, fade_ms=(4, 20)))
add("dieforyou: mids/vocals in the chop (gated)", D.c(48, 52, pitch=-1.0, stems={"other": 0, "vocals": 0}, gate=GD, fade_ms=(4, 10)))
ev(CH, "切音拼贴：Die For You 的鼓和贝斯不停，Ticking 的中高频和人声按 1/4 拍、1/8 拍切进来")

# =====================================================================================  7 TICKING AWAY
SECTIONS.append((CH, "Ticking Away - VALORANT / Grabbitz, bbno$"))
IT = K.mb(57)
add("ticking: mids/vocals chopped in 35-38, full from chorus 39 (bass swap), chorus, breakdown 51-56",
    K.c(35, 57.1, stems={"other": 0, "vocals": 0, "drums": step(K.mb(39), MUTE, 0), "bass": step(K.mb(39), MUTE, 0)},
        gate=GT + [(K.mb(39), 1e9)], send_echo=[(IT - 0.6, 0), (IT - 0.5, 0.7), (IT + 0.4, 0.7)], echo=(0.75, 0.5),
        fade_ms=(4, 12)))
ev(K.mb(39), "低频互换：Ticking 副歌整首接手")

# =====================================================================================  8 IF THE SUN BURNS OUT TONIGHT
I = H("ifthesun", 1.5, 44, IT)
RR = I.mb(59.5)
SECTIONS.append((IT, "If The Sun Burns Out Tonight - VALORANT / Grabbitz, Oli Sykes, Courtney LaPlante"))
ev(IT, "build → drop：Ticking 的 breakdown 收住，If The Sun 的 drop 落下")
TEMPO += [(IT - 0.05, 142.5), (IT, 146.0)]
add("ifthesun: drop 44-51, chorus 52-59 to 'tonight'", I.c(44, 59.5, fade_ms=(4, 6)))
add("loop roll 2 -> 1 -> 1/2 -> 1/4 -> 1/8 beat from 'tonight' + HPF + echo (combo 1)",
    Roll("ifthesun", 59 * 4 + 2.5, RR, ROLL, r=1.5, hp=[(0, 30), (0.5, 200), (0.85, 900), (1, 3500)], pitch_rise=2.0,
         gain_db=TRIM["ifthesun"], vol=[(0, 0), (1, 2)], echo=(0.5, 0.55)))
add("riser under roll", Noise(RR, 16, "riser", gain_db=-26, seed=5))
ev(RR, "组合连招 1：\"tonight\" 循环倍减（2 拍 → 1 → 1/2 → 1/4 → 1/8）+ 高通扫频 + 回声清场")

# =====================================================================================  9 GODS
G = H("gods", 1.0, 32, RR + 20)
BR = G.mb(105) + 2
SECTIONS.append((G.mb(31), "GODS - League of Legends / NewJeans"))
ev(G.mb(32), "GODS drop")
add("gods: 'Baby we're' 31, drop 32, chorus 2, bridge, 'Once you play GOD', slip brake on 105",
    G.c(31, 106, brake=(BR, 1.6), fade_ms=(4, 6)))
TEMPO += [(BR - 0.05, 146.0), (BR, 138.0)]
ev(BR, "滑音刹车：\"Baby we're\" 之后黑胶减速停下，Know My Name 清唱接上")

# =====================================================================================  10 KNOW MY NAME
N = H("knowmyname", 1.0, 8, BR + 2)
SECTIONS.append((N.mb(7.5), "Know My Name - League of Legends / True Damage feat. Sofía Reyes, VIC MENSA, Coco Jones, SOYEON"))
add("knowmyname: acapella pickup over the brake, chorus, rap, chorus 8-47",
    N.c(7.5, 48, stems={"vocals": 0, "drums": step(N.mb(8), MUTE, 0), "bass": step(N.mb(8), MUTE, 0),
                        "other": step(N.mb(8), MUTE, 0)}, fade_ms=(4, 6)))
N2 = H("knowmyname", 1.0, 84, N.mb(48))
ev(N.mb(48), "跳拍 48→84")
SC = N2.mb(118.25)
add("knowmyname: last chorus, outro to 'Now you know my...'", N2.c(84, 118.25, fade_ms=(6, 8)))
TEMPO += [(SC - 0.05, 138.0), (SC, 147.0)]

# =====================================================================================  11 FIRE AGAIN (scratch -> drop)
F = H("fireagain", 1.5, 24, SC + 4)
SECTIONS.append((SC, "Fire Again - VALORANT / Ashnikko"))
ev(SC, "搓碟：Fire Again 的 drop 第一下重拍 baby + tear scratch，搓完直接进 drop")
add("scratch: baby", Scratch("fireagain", 96, 1.0, SC, "baby", r=1.5, gain_db=TRIM["fireagain"] + 1))
add("scratch: tear", Scratch("fireagain", 96, 1.0, SC + 2, "tear", r=1.5, gain_db=TRIM["fireagain"] + 1))
FE = F.mb(56)
add("fireagain: drop 24-31, verse 2, chorus 2, acapella breakdown to 55",
    F.c(24, 56, send_echo=[(FE - 3, 0), (FE - 2.9, 0.8), (FE, 0.8)], echo=(0.75, 0.55), fade_ms=(4, 20)))

# =====================================================================================  12 LAST SHOT + megamix
LS = H("lastshot", 1.0, 0, F.mb(50))
SECTIONS.append((LS.mb(0), "Last Shot - VALORANT / templuv, 347aidan"))
ev(LS.mb(0), "Fire Again 的清唱段下面，Last Shot 的前奏鼓以 3:2 进来")
add("lastshot: intro beat under Fire Again breakdown (3:2), verse, chorus, verse 2, chorus 2 to 56",
    LS.c(0, 57, stems={"vocals": step(LS.mb(9) - 0.5, MUTE, 0), "drums": 0, "bass": 0, "other": 0},
         vol=[(LS.mb(0), -6), (LS.mb(8), 0)], fade_ms=(20, 6)))
LS2 = H("lastshot", 1.0, 89, LS.mb(57))
MM = LS2.mb(91)
ev(LS.mb(57), "跳拍 57→89，回顾 megamix 开始")
HOOKS = [  # tid, s_start, s_anchor (lands on an LS downbeat), s_end, r, pitch
    ("legends", 26.5, 28, 34.0, 1.0, 0.0),
    ("rise", 58.5, 60, 65.0, 1.5, 3.0),
    ("gods", 127.75, 128, 134.0, 1.0, -1.0),
    ("ticking", 81.0, 80, 86.0, 1.5, 2.0),
    ("burn", 116.5, 116, 125.0, 1.0, 2.0),
    ("dieforyou", 97.5, 96, 104.5, 1.5, 1.0),
    ("ifthesun", 121.25, 120, 128.0, 1.5, 2.0),
    ("knowmyname", 29.75, 32, 36.0, 1.0, -1.0),
]
cur, HOOK_POS = MM, []
for tid, s0, sa, s1, r, p in HOOKS:
    k = 0
    while MM + 4 * k + (s0 - sa) * r < cur - 0.75:
        k += 1
    anchor = MM + 4 * k
    at0, end = anchor + (s0 - sa) * r, anchor + (s1 - sa) * r
    HOOK_POS.append((tid, at0, end))
    add(f"megamix hook: {tid}", Clip(tid, s0, s1, at0, r, pitch=p, stems={"vocals": 0},
                                     send_verb=[(at0, 0.18)], send_echo=[(end - 1.0, 0), (end - 0.9, 0.5), (end, 0.5)],
                                     echo=(0.75, 0.45), vol=[(at0, 1.5)], fade_ms=(8, 40)))
    ev(at0, f"megamix：{tid}")
    cur = end
MEND = int(np.ceil((cur - MM) / 16.0)) * 16 + MM
bed_bars = (MEND - MM) / 4
add("lastshot: 'Falling' pickup, instrumental chorus bed for the megamix",
    LS2.c(89, 91 + min(bed_bars, 16), stems={"vocals": step(MM + 1, 0, MUTE), "drums": 0, "bass": 0, "other": 0}, fade_ms=(6, 6)))
if bed_bars > 16:
    LS3 = H("lastshot", 1.0, 91, MM + 64)
    add("lastshot: bed continues (jump back to 91)", LS3.c(91, 91 + bed_bars - 16, stems={"vocals": MUTE}, fade_ms=(6, 6)))
add("final build: loop roll of the Last Shot bed",
    Roll("lastshot", 103 * 4, MEND, ROLL, r=1.0, stems={"drums": 0, "bass": 0, "other": 0}, hp=[(0, 30), (0.5, 200), (0.85, 700), (1, 1800)],
         pitch_rise=2.0, gain_db=TRIM["lastshot"], vol=[(0, 0), (0.8, 2), (1, 5)], echo=(0.5, 0.5)))
add("riser into Worlds", Noise(MEND, 16, "riser", gain_db=-24, seed=9))
ev(MEND, "最后的 build：Last Shot 伴奏循环倍减 + 扫频")

# =====================================================================================  13 WORLDS 2026 (finale)
WD = MEND + 16
W = H("worlds2026", 0.75, 104, WD)
SECTIONS.append((WD, "2026 World Championship Theme - League of Legends / Pentakill"))
ev(WD, "build → 无人声 drop：Worlds 主题曲的重型段落下（终曲）")
TEMPO += [(MM, 147.0), (WD - 0.05, 147.0), (WD, 131.25)]
add("worlds: heavy 104-150, calm 151-163, final 164-175, outro to the end", W.c(104, 183.5, fade_ms=(4, 400)))

TEMPO = sorted(TEMPO)
CLOCK = mix.Clock(TEMPO, max_beats=int(W.mb(184) + 50))

for _, o in ITEMS:
    t = getattr(o, "tid", None)
    if isinstance(o, Clip) and t:
        base = o.vol if o.vol is not None else [(0, 0.0)]
        o.vol = [(m, v + TRIM[t]) for m, v in base]
