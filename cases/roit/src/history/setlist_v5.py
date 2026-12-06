"""ROIT MIX v5 - the set as data. Master beats (mb) are 'fast-frame' beats: fast tracks (133-146 BPM) play at r=1,
slow tracks (88-100 BPM) at r=1.5 (3:2), the 175-BPM Worlds theme at r=0.75. Bar numbers are each track's own bars.
Checked with seamcheck.py after every render.

v5 (fourth listen): Way Too Long's lead phrase is laid on the RISE snare roll (now in master beats) two bars before the
drop; Legends' 'die~' returns in the double drop's tail; Die For You's drums no longer sit under Burn's voice - Burn
sings its chorus to 'It starts right now' and Die For You drops after 'now'; Die For You's kick carries Ticking's
chopped vocal part and stops one beat before Ticking's own drop; Ticking's sung build goes straight into If The Sun's drop.

  1 warriors -> rise          same key C#m: spiral freeze of Warriors' last chord, RISE intro rises out of it (#8)
  3 rise -> waytoolong        RISE drum-fill roll 1 -> 1/8 beat + Way Too Long's lead phrase pre-laid -> its drop (#2)
  4 waytoolong -> legends     pitch play "Legends" G#m -> A, WTL drums under Legends intro (#5 #4)
  5 legends -> burn           beat jump inside Legends, double drop, Legends' 'die~' callback in the tail (#9 #1 #4)
  6 burn -> dieforyou         Burn's 'It starts right now' over DFY's rising build synths -> DFY drop
  7 dieforyou -> ticking      accelerating chop over DFY's kick, one beat of Ticking alone, Ticking's drop (#7 #4)
  8 ticking -> ifthesun       Ticking's sung build to the end -> If The Sun's drop
  9 ifthesun -> gods          combo 1: loop roll on 'tonight' 2 -> 1 -> 1/2 -> 1/4 -> 1/8 beat + HPF + echo (#2 #8)
 10 gods -> knowmyname        slip brake on "Baby we're", Know My Name acapella pickup (#6)
 11 knowmyname -> fireagain   scratch on Fire Again's drop hit, straight into the drop (#10)
 12 fireagain -> lastshot     Fire Again finishes its line, very fast fade; Last Shot intro underneath (#3)
 13 lastshot megamix          beat jump, hooks of 8 earlier songs over Last Shot's instrumental (#9 #4)
 14 -> worlds2026             loop-roll build -> reverb wash -> Worlds chant -> heavy section + RISE vocals (combo 2)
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
# v4: no beat jump inside RISE any more (v2's 39->50 sounded like a tape skip, v3's 39->43 left a hole) - the song plays
# its own bridge and build.  The roll is on the build's drums/synths (not on a vocal): from 50:2 the band loops
# 2 beats x2 -> 1 x2 -> 1/2 x4 -> 1/4 x4 -> 1/8 x8 (RISE beats) while the vocals keep singing unlooped
# 'Win or die you'll / Prove yourself and RISE RISE'; Way Too Long's drop lands where the next RISE bar would start.
RB = R.mb(50.75)
DROP1 = R.mb(52.75)
add("rise: intro (out of the freeze), verse, chorus, verse 2, chorus 2, bridge, build to 50:3",
    R.c(-0.75, 50.75, vol=[(RS, -14), (R.mb(0), -2), (R.mb(2), 0)], fade_ms=(300, 4)))
add("rise: vocals over the roll ('Win or die you'll / Prove yourself and RISE RISE'), echo out",
    R.c(50.75, 52.75, stems={"vocals": 0}, send_echo=[(R.mb(52.3), 0), (R.mb(52.4), 0.4), (R.mb(52.75), 0.4)], echo=(1.5, 0.35),
        fade_ms=(4, 120)))
# v5: the roll loops in master beats (1 -> 1/2 -> 1/4 -> 1/8), so the snare already runs in Way Too Long's tempo, and
# Way Too Long's lead phrase (E D# C# | D#~, its first '3213') is laid on the dense part of the roll, 2 bars before the
# drop where the drop itself repeats it - the drop lands on a melody the ear already has.  The phrase is in C# minor,
# like RISE (consonance best unshifted), and happens to sit exactly under the 'RISE RISE' shouts.
ROLL_R = [(4, 1.0), (4, 0.5), (2, 0.25), (2, 0.125)]            # 12 mb: 1 beat x4, 1/2 x8, 1/4 x8, 1/8 x16 (master beats)
add("loop roll on RISE's drum fill (50:3) in master beats, vocals not looped",
    Roll("rise", 50 * 4 + 3, RB, ROLL_R, r=1.5, stems={"drums": 0, "other": 0, "bass": -4}, hp=[(0, 25), (0.7, 70), (1, 220)],
         gain_db=TRIM["rise"] + 9, vol=[(0, 0), (0.6, 1), (1, 1)]))   # RISE's drum stem is quiet: +9 dB to sit at the mix level
add("riser on RISE roll", Noise(RB, 12, "riser", gain_db=-23, seed=3))
ev(RB, "循环倍减：RISE build 末尾的鼓加花按主拍循环 1 拍 → 1/2 → 1/4 → 1/8，越切越密成军鼓滚奏，速度已经是 Way Too Long 的；人声不循环，照常唱完 \"Prove yourself and RISE RISE\"")
WM = DROP1 - 8 + 2.75                                           # same bar position as in the drop (31:2.75), two bars earlier
add("Way Too Long lead phrase E D# C# | D# (31:2.75-32:3.25) laid on the dense roll",
    Clip("waytoolong", 31 * 4 + 2.75, 32 * 4 + 3.25, WM, 1.0, stems={"other": 0}, hp=[(WM, 900), (DROP1 - 1, 500)],
         vol=[(WM, -7), (DROP1 - 2, -1)], low=[(0, -3)], send_echo=[(DROP1 - 3, 0), (DROP1 - 2.9, 0.5), (DROP1 - 0.75, 0.5)],
         echo=(0.75, 0.45), fade_ms=(6, 80)))
ev(WM, "Way Too Long 的主旋律第一句（E D# C# | D#，你说的 3213）提前铺在军鼓最密的地方，drop 落下时它在同一位置再出现")

# =====================================================================================  3 WAY TOO LONG
T = H("waytoolong", 1.0, 31, DROP1)
SECTIONS.append((DROP1, "Way Too Long - Pudding_PD"))
ev(DROP1, "Way Too Long 的无人声 drop 落下")
add("waytoolong: drop 31-46 (pitch play over 39-46), drums only 47-70 under Legends intro, final hit 71",
    T.c(31, 71.5, stems={"drums": 0, "bass": step(T.mb(47), 0, MUTE), "other": step(T.mb(47), 0, MUTE),
                         "vocals": step(T.mb(47), 0, MUTE)},
        hp=[(T.mb(43), 20), (T.mb(47), 700), (T.mb(55), 20), (T.mb(66), 20), (T.mb(70.9), 380), (T.mb(71), 20)],  # v4: no snap at 47, the drums open back up over 8 bars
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
ev(L.mb(0), "Remix：Way Too Long 的鼓 + Legends 前奏（人声/钢琴）24 小节；鼓上的高通在 8 小节里慢慢放回，不再一下弹回")
add("legends: intro over WTL drums (remix), verse+drop 24-51",
    L.c(0, 51, stems={"bass": [(L.mb(0), -20), (L.mb(1.5), -3), (L.mb(2), 0)], "drums": 0, "other": 0, "vocals": 0}, fade_ms=(20, 6)))
L2 = H("legends", 1.0, 71, L.mb(51))                            # beat jump 51 -> 71 (#9)
ev(L.mb(51), "跳拍 51→71（两处 \"never die\" 尾音完全一致）")
DD = L2.mb(104)
add("legends: drop 2, bridge, build; double drop 104-119",
    L2.c(71, 120, stems={"vocals": [(DD + 31, 0), (DD + 32.5, MUTE)], "bass": step(DD + 32, 0, MUTE),
                         "drums": [(DD + 32, 0), (DD + 60, -14), (DD + 63.9, MUTE)],
                         "other": [(DD + 32, -1), (DD + 56, -12), (DD + 63.9, MUTE)]}, fade_ms=(6, 20)))
add("legends: bar 51's pads fade under bar 71 (bar 71 has none; the jump no longer drops them at once)",
    L.c(51, 52, stems={"other": [(L.mb(51), 0), (L.mb(51.4), -8), (L.mb(52), -40)],
                       "drums": [(L.mb(51), 0), (L.mb(51.25), 0), (L.mb(51.5), -40)]}, fade_ms=(4, 30)))
TEMPO += [(L2.mb(88), 140.0), (L2.mb(96), 142.5)]

# =====================================================================================  5 BURN IT ALL DOWN
B = H("burn", 1.0, 29, DD)
SECTIONS.append((DD, "Burn It All Down - League of Legends / PVRIS  (double drop with Legends Never Die)"))
ev(DD, "双重高潮：Legends 最后一段 drop + Burn 副歌，只留一条贝斯；后 8 小节交给 Burn")
# v5: Burn keeps its own drums under all of its vocals (Die For You's drums under Burn's voice did not fit).  After the
# double drop the tail 'Down, down' (bar 45, no drums) is replaced by Legends' final 'die~' as a callback.  Burn then
# plays its second chorus to 'It starts right now' (87-88, Burn's drums thin out and its bass stops), Die For You's
# vocal-free build synths rise under that line and Die For You's drop lands on the downbeat after 'now'.
D0 = B.mb(89)                                                   # Die For You drop
BD = B.mb(45)                                                   # double-drop tail: no drums, Burn's 'Down, down' ad-libs
add("burn: double drop, break (Legends 'die' callback), verse 2, pre-chorus, chorus to 'It starts right now'",
    B.c(28, 89.6, stems={"drums": [(B.mb(87), 0), (B.mb(88), -3), (D0 - 0.05, -8), (D0, MUTE)],
                         "other": [(DD + 32, -5), (DD + 33, 0), (B.mb(88), 0), (D0, -8), (D0 + 2, MUTE)],
                         "vocals": [(DD + 30.5, MUTE), (DD + 31.2, 0), (BD + 0.2, 0), (BD + 0.45, MUTE),
                                    (B.mb(47) + 1.2, MUTE), (B.mb(47) + 1.4, 0), (D0 + 0.6, 0), (D0 + 1.6, MUTE)],
                         "bass": step(DD + 32, MUTE, 0) + [(B.mb(87.5), 0), (D0 - 0.05, -20), (D0, MUTE)]},
        vol=[(B.mb(28), -4), (DD, 0)],
        send_echo=[(D0 - 1.2, 0), (D0 - 1.0, 0.6), (D0 + 1.6, 0.6), (D0 + 1.7, 0)], echo=(0.75, 0.5), fade_ms=(6, 60)))
add("callback: Legends' final 'die~' (119:2.9 - 120:3.6) in the double drop's tail",
    Clip("legends", 119 * 4 + 2.85, 120 * 4 + 3.6, BD + 0.5, 1.0, stems={"vocals": 0}, vol=[(BD + 0.5, 2)],
         send_verb=[(BD + 0.5, 0.6)], send_echo=[(BD + 2.0, 0), (BD + 2.1, 0.6), (BD + 5.3, 0.6)], echo=(1.5, 0.6), fade_ms=(15, 250)))
ev(BD + 0.5, "回味：双重高潮的尾音（Burn 鼓全停的那一小节）短暂切回 Legends 最后一句 \"never die\" 的 \"die~\"，带混响和回声")

# =====================================================================================  6 DIE FOR YOU (-1 st)
D = H("dieforyou", 1.5, 28, D0)
SECTIONS.append((D0, "Die For You - VALORANT / Grabbitz  (-1 semitone, D minor)"))
ev(D.mb(26), "Die For You 的 build 合成器（去掉人声，不带鼓）在 Burn 的 \"It starts right now\" 下面从高通里升起，Burn 的鼓同时变薄")
ev(D0, "Burn 唱完 \"now\" 带回声退场，Die For You 的 drop 落下（它的鼓不再垫在 Burn 的人声下面）")
add("riser under 'It starts right now'", Noise(B.mb(87), 8, "riser", gain_db=-19, seed=8))
DV = D.mb(30) + 1.4 * 1.5                                       # DFY's own hook 'This could be the day' (30:1.73)
add("dieforyou: build synths 26-27 under Burn's last line (no drums, no vocals), drop 28, 'Everything I know' to the chop (48)",
    D.c(26, 48, pitch=-1.0,
        stems={"other": 0, "drums": step(D0, MUTE, 0), "bass": step(D0, MUTE, 0), "vocals": [(DV - 0.1, MUTE), (DV, 0)]},
        vol=[(D.mb(26), -6), (D.mb(27), 0), (D0 - 0.5, 3), (D0, 0)],
        hp=[(D.mb(26), 350), (D.mb(27.5), 140), (D0 - 0.05, 90), (D0, 20)], fade_ms=(60, 4)))
CH = D.mb(48)
K = H("ticking", 1.5, 39, D.mb(52))


def chop():
    """Accelerating chop (same halving idea as the loop roll, so the ear can follow it): bar 1 half-bar swaps, bar 2 one-beat
    swaps, bar 3 8ths, bar 4 16ths then 32nds, last beat all Ticking for the 'Why' pickup.  Units = Ticking beats (1.5 mb).
    T = Ticking mids/vocals, D = Die For You mids/vocals (DFY drums+bass never stop)."""
    B = 1.5
    steps = [("D", 2 * B), ("T", 2 * B),
             ("D", B), ("T", B), ("D", B), ("T", B),
             *[(c, B / 2) for c in "DTDTDTDT"],
             *[(c, B / 4) for c in "DTDTDTDT"], *[(c, B / 8) for c in "DTDTDTDT"], ("T", B)]
    t_iv, d_iv, m = [], [], CH
    for c, w in steps:
        (t_iv if c == "T" else d_iv).append((m, m + w)); m += w
    assert abs(m - (CH + 24)) < 1e-6
    return t_iv, d_iv


GT, GD = chop()
# v5: Die For You's kick carries Ticking's sung part (the chop) and stops one beat before Ticking's drop: the last beat is
# Ticking alone (its own fill and the 'Why' pickup), then Ticking's own drop drums
add("dieforyou: drums+bass under the chop, out one beat before Ticking's drop",
    D.c(48, 51.75, pitch=-1.0, stems={"drums": 0, "bass": 0}, send_echo=[(D.mb(51.5), 0), (D.mb(51.55), 0.5), (D.mb(51.75), 0.5)],
        echo=(0.75, 0.4), fade_ms=(4, 25)))
add("dieforyou: mids/vocals in the chop (gated, last slice echoes into Ticking's chorus)",
    D.c(48, 52, pitch=-1.0, stems={"other": 0, "vocals": 0}, gate=GD, gate_ms=4.0,
        send_echo=[(GD[-1][0] - 0.01, 0), (GD[-1][0], 0.6), (GD[-1][1], 0.6), (GD[-1][1] + 0.01, 0)], echo=(0.75, 0.45),
        fade_ms=(4, 10)))
ev(CH, "切音拼贴：Die For You 的底鼓和贝斯铺在 Ticking 的人声段下面；Ticking 的中高频和人声按 半小节 → 1 拍 → 1/2 → 1/4 → 1/8 拍 逐步加密切进来")
ev(D.mb(51.75), "Die For You 的鼓退出，最后一拍只剩 Ticking（它自己的加花和 \"Why\"），完全切进 Ticking")

# =====================================================================================  7 TICKING AWAY
SECTIONS.append((CH, "Ticking Away - VALORANT / Grabbitz, bbno$"))
IT = K.mb(57)
TE = K.mb(56) + 3.3 * 1.5                                       # end of 'every time' (next word 'I' at 56:3.4)
add("ticking: mids/vocals chopped in 35-38, its own drums from the fill before 39, chorus, breakdown sung to 'every time'",
    K.c(35, 57.05, stems={"other": [(TE, 0), (IT - 0.2, -3), (IT, -40)], "vocals": [(TE - 0.2, 0), (TE + 0.6, -30), (TE + 0.7, MUTE)],
                          "drums": step(K.mb(38.75), MUTE, 0) + step(IT, 0, MUTE),
                          "bass": step(K.mb(39), MUTE, 0) + step(IT, 0, MUTE)},
        gate=GT + [(K.mb(39), 1e9)], gate_ms=4.0,
        send_echo=[(TE - 1.6, 0), (TE - 1.5, 0.7), (TE, 0.7), (TE + 0.1, 0)], echo=(0.75, 0.5), fade_ms=(4, 20)))
ev(K.mb(39), "Ticking 自己的 drop 鼓点和贝斯进来")

# =====================================================================================  8 IF THE SUN BURNS OUT TONIGHT
# v5: Ticking's breakdown is its build-up; it is sung to the end ('...every time', echo), then If The Sun's drop lands
# on the next downbeat (v2 cut Ticking mid-word, which was the problem then).  Tempo creeps 142.5 -> 146 while Ticking
# has no drums; a riser carries the last two bars.
I = H("ifthesun", 1.5, 44, IT)
SECTIONS.append((IT, "If The Sun Burns Out Tonight - VALORANT / Grabbitz, Oli Sykes, Courtney LaPlante"))
ev(IT, "Ticking 的 build（清唱段）唱完 \"every time\" 带回声，下一拍 If The Sun 的 drop 直接落下")
TEMPO += [(K.mb(53), 142.5), (K.mb(56), 146.0)]
add("riser into If The Sun's drop", Noise(K.mb(55), 12, "riser", gain_db=-24, seed=6))
RL = 59 * 4 + 2.83                                              # onset of 'to-night' (59:2.87); 'out' ends before it
RR = I.at + (RL - 44 * 4) * 1.5
add("ifthesun: drop 44-51 (the 'tonight' tail of bar 43 muted), chorus 52-59 to 'tonight'",
    Clip("ifthesun", 44 * 4, RL, IT, 1.5, stems={"drums": 0, "bass": 0, "other": 0,
                                                 "vocals": [(IT, MUTE), (I.mb(44.25), -30), (I.mb(44.75), -6), (I.mb(45), 0)]},
         fade_ms=(3, 4)))
# v4: back to v2's roll (master-beat loops 2 -> 1 -> 1/2 -> 1/4 -> 1/8, 16 mb): it sets up GODS' pulse, so the GODS drop
# hits; only the start moved onto the onset of 'tonight' (v2 started on the tail of 'out')
add("loop roll on 'tonight' 2 -> 1 -> 1/2 -> 1/4 -> 1/8 beat + HPF + echo (combo 1)",
    Roll("ifthesun", RL, RR, ROLL, r=1.5, hp=[(0, 30), (0.5, 200), (0.85, 900), (1, 3500)], pitch_rise=2.0,
         gain_db=TRIM["ifthesun"], vol=[(0, 0), (1, 2)], echo=(0.5, 0.55)))
add("riser under roll", Noise(RR, 16, "riser", gain_db=-26, seed=5))
ev(RR, "组合连招 1：循环从 \"tonight\" 这个词的开头起，2 拍 → 1 → 1/2 → 1/4 → 1/8 拍（与 v2 相同的主拍循环）+ 高通扫频 + 回声清场")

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
ev(N.mb(48), "跳拍 48→84：原第 48 小节的贝斯在第 84 小节清唱下面一小节内衰减（两小节和声相似度 0.96）")
SC = N2.mb(118.25)
add("knowmyname: last chorus, outro to 'Now you know my...'", N2.c(84, 118.25, fade_ms=(6, 8)))
add("knowmyname: bar 48's bass decays under the a cappella bar 84 (no sudden loss of the low end at the jump)",
    N.c(48, 49.5, stems={"bass": [(N.mb(48), 0), (N.mb(49), -14), (N.mb(49.5), -40)],
                         "drums": [(N.mb(48), 0), (N.mb(48.25), 0), (N.mb(48.5), -40)]}, fade_ms=(4, 30)))
TEMPO += [(SC - 0.05, 138.0), (SC, 147.0)]

# =====================================================================================  11 FIRE AGAIN (scratch -> drop)
F = H("fireagain", 1.5, 24, SC + 4)
SECTIONS.append((SC, "Fire Again - VALORANT / Ashnikko"))
ev(SC, "搓碟：Fire Again 的 drop 第一下重拍 baby + tear scratch，搓完直接进 drop")
add("scratch: baby", Scratch("fireagain", 96, 1.0, SC, "baby", r=1.5, gain_db=TRIM["fireagain"] + 1))
add("scratch: tear", Scratch("fireagain", 96, 1.0, SC + 2, "tear", r=1.5, gain_db=TRIM["fireagain"] + 1))
FE = F.mb(56) + 3.3 * 1.5                                      # the breakdown line ends at 56:3.4 (next line at 56:3.96)
add("fireagain: drop 24-31, verse 2, chorus 2, breakdown sung to the end of its line, then a very fast fade",
    F.c(24, 56.95, vol=[(FE - 0.2, 0), (FE + 0.35, -60)], send_echo=[(FE - 1.6, 0), (FE - 1.5, 0.6), (FE + 0.2, 0.6), (FE + 0.3, 0)],
        echo=(0.75, 0.5), fade_ms=(4, 20)))
ev(FE, "Fire Again 把 \"I'm caught inside of the fire again\" 唱完，极速渐弱（约 0.2 秒）+ 回声尾巴")

# =====================================================================================  12 LAST SHOT + megamix
LS = H("lastshot", 1.0, 9, F.mb(57))                            # Last Shot's first vocal bar right after Fire Again's line
SECTIONS.append((LS.mb(0), "Last Shot - VALORANT / templuv, 347aidan"))
ev(LS.mb(0), "Last Shot 的前奏轻轻垫在 Fire Again 清唱段下面（从 -9 dB 渐强），人声等 Fire Again 唱完才进")
add("lastshot: intro under Fire Again's breakdown, verse, chorus, verse 2, chorus 2 to 56",
    LS.c(0, 57, stems={"vocals": step(LS.mb(9) - 0.5, MUTE, 0), "drums": 0, "bass": 0, "other": 0},
         vol=[(LS.mb(0), -9), (LS.mb(8), -3), (LS.mb(9), 0)], fade_ms=(20, 6)))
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
    LS2.c(89, 91 + min(bed_bars, 16), stems={"vocals": [(MM + 0.5, 0), (MM + 1.5, -30), (MM + 1.6, MUTE)], "drums": 0, "bass": 0, "other": 0}, fade_ms=(6, 6)))
if bed_bars > 16:
    LS3 = H("lastshot", 1.0, 91, MM + 64)
    # v2 bug: stems={"vocals": MUTE} alone muted the whole bed (missing stems are muted), so the Know My Name hook was
    # nearly a cappella and the build came back ~11 dB louder
    add("lastshot: bed continues (jump back to 91)",
        LS3.c(91, 91 + bed_bars - 16, stems={"vocals": MUTE, "drums": 0, "bass": 0, "other": 0}, fade_ms=(6, 6)))
add("final build: loop roll of the Last Shot bed (no pitch rise: the wash after it stays in the chant's key)",
    Roll("lastshot", 103 * 4, MEND, ROLL, r=1.0, stems={"drums": 0, "bass": 0, "other": 0}, hp=[(0, 30), (0.5, 200), (0.85, 600), (1, 1400)],
         gain_db=TRIM["lastshot"], vol=[(0, 0), (0.5, 2), (0.85, 5), (1, 7)], echo=(0.5, 0.6)))
add("riser into the wash", Noise(MEND, 16, "riser", gain_db=-25, seed=9))
ev(MEND, "最后的 build：Last Shot 伴奏循环倍减 + 扫频（音量从伴奏原有电平起步）")

# =====================================================================================  13 WORLDS 2026 (finale)
# After the build the ear expects a drop; instead the build dissolves into a reverb wash, the Worlds theme's own
# a cappella chant rises out of it, its band enters, and its heavy section lands with RISE's chorus sung on top
# (RISE 88.5 BPM = half of Worlds' 175: combo 2, stems vocals + 2:1 tempo).  Then the theme's calm and final sections.
WD = MEND + 16
SECTIONS.append((WD, "2026 World Championship Theme - League of Legends / Pentakill"))
TEMPO += [(MM, 147.0), (WD - 0.05, 147.0), (WD, 131.25)]
add("wash: Last Shot chord frozen into a big reverb", Freeze("lastshot", 103 * 4, WD, 14, grain_beats=1.0, r=1.0,
                                                             stems={"other": 0}, gain_db=TRIM["lastshot"] + 2, lp=5000, hp=300, attack_s=1.0))
add("downlifter into the wash", Noise(WD, 10, "down", gain_db=-24, seed=11))
ev(WD, "build 之后不砸 drop：build 化成一团混响，接下来约 14 秒（混响 → 合唱 → 弦乐）都是平缓段，给耳朵一个喘息")
W = H("worlds2026", 0.75, 11, WD + 4)
ev(W.mb(11), "Worlds 主题曲自己的无伴奏合唱从混响里升起来（同调）")
WR = W.mb(28)
add("worlds: a cappella chant 11-17, band enters 18-27, heavy 28-45 (vocals/mids made room for RISE)",
    W.c(11, 46, stems={"vocals": [(WR - 1.5, 0), (WR, -5), (W.mb(45.5), -5), (W.mb(46), 0)], "drums": 0, "bass": 0, "other": 0},
        vol=[(W.mb(11), -12), (W.mb(12), -4), (W.mb(14), -4), (W.mb(15), 0), (W.mb(16), 3), (W.mb(17.5), 5), (W.mb(19.95), 5), (W.mb(20), 0)], mid=[(WR - 1.5, 0), (WR, -2.5), (W.mb(45.5), -2.5), (W.mb(46), 0)],
        send_verb=[(W.mb(11), 0.35), (W.mb(16), 0.12), (W.mb(18), 0)], fade_ms=(60, 6)))
ev(W.mb(18), "Worlds 的乐队进场")
RV = H("rise", 1.5, 31, WR)                                     # RISE bar = 6 mb = 2 Worlds bars (2:1)
add("RISE chorus a cappella (+1 st) over the Worlds heavy section (combo 2)",
    RV.c(30.6, 39, pitch=1.0, stems={"vocals": 0}, vol=[(RV.mb(30.6), 1.5)], send_verb=[(RV.mb(30.6), 0.12)],
         send_echo=[(RV.mb(38.3), 0), (RV.mb(38.4), 0.6), (RV.mb(39), 0.6)], echo=(0.75, 0.5), fade_ms=(25, 60)))
ev(RV.mb(30.6), "组合连招 2：RISE 副歌人声（+1 半音）唱在 Worlds 重型段上，88.5 BPM 对 175 BPM 正好 1:2；\"Prove yourself and RISE RISE\"")
W2 = H("worlds2026", 0.75, 154, W.mb(46))                       # jump 46 -> 154: chroma(45,153)=0.97, chroma(46,154)=0.95
ev(W.mb(46), "跳拍 46→154：Worlds 的抒情段（和声与原第 46 小节一致）")
add("worlds: calm 154-163, final 164-175, outro to the end",
    W2.c(154, 183.5, stems={"bass": [(W2.at, -14), (W2.mb(156), 0)], "drums": 0, "other": 0, "vocals": 0}, fade_ms=(6, 400)))
ev(W2.mb(164), "Worlds 终段（终曲）")

DROPS = [(DROP1, "Way Too Long drop"), (DD, "Legends + Burn double drop"), (D0, "Die For You drop after Burn"),
         (IT, "If The Sun drop"), (G.mb(32), "GODS drop"), (F.mb(24), "Fire Again drop (after scratch)"),
         (W.mb(28), "Worlds heavy + RISE vocals")]
TEMPO = sorted(TEMPO)
CLOCK = mix.Clock(TEMPO, max_beats=int(W2.mb(184) + 50))

for _, o in ITEMS:
    t = getattr(o, "tid", None)
    if isinstance(o, Clip) and t:
        base = o.vol if o.vol is not None else [(0, 0.0)]
        o.vol = [(m, v + TRIM[t]) for m, v in base]
