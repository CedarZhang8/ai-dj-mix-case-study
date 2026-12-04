"""The set: track order, home tempos, transitions and FX. All bar numbers are in each
track's own bar grid (bar 0 = first detected downbeat)."""

# (id, name-substring, home_bpm)
ORDER = [
    ("weekend", "Weekend - Louis", 85.0),
    ("warmup", "Warm up", 90.0),
    ("mequedo", "Me Quedo", 96.0),
    ("rainpain", "Rain and Pain", 98.59),
    ("weall", "We All", 98.0),
    ("leanon", "Lean On", 100.0),
    ("painkiller", "Pain Killer", 100.0),
    ("muddy", "muddy", 104.0),
    ("tangerine", "Tangerine Rays", 110.0),
    ("coldsignal", "Cold Signal", 112.0),
    ("takemylove", "TAKE MY LOVE", 122.0),
    ("mhm", "Mhm Mhm", 120.0),
    ("likethat", "Like That", 127.0),
    ("unz", "Unz Unz", 126.0),
    ("ratata", "Ratata", 127.0),
    ("cockblocker", "Cockblocker", 126.5),
    ("replica", "Replica", 128.0),
    ("manila", "Manila", 128.0),
    ("sayyes", "Say Yes To Heaven", 127.5),
    ("dnyl", "Don't Need You Love", 130.0),
    ("hero", "Hero Pt. II", 128.0),
    ("inmyarms", "In My Arms", 129.0),
    ("sorcerer", "Sorcerer", 127.0),
    ("biff", "BIFFGUYZ", 128.0),
    ("scream", "Scream & Shout", 130.0),
    ("knowing", "Knowing My Place", 128.5),
    ("openwide", "Open Wide", 128.5),
    ("weekendmode", "Week-end Mode", 129.0),
    ("wtf", "WTF - SCRIPT", 130.0),
    ("tapbye", "TAP and BYE", 130.0),
    ("pullme", "Pull Me Through", 130.0),
    ("beautiful", "Beautiful Crime", 132.0),
    ("raindrop", "Raindrop", 132.0),
    ("shutgates", "Shut The Gates", 132.0),
    ("billy", "Where's Billy", 133.0),
    ("babamama", "爸爸妈妈", 172.0),
]

FIRST_START = 0  # weekend starts at its bar 0

# Transition kinds:
#  blend : long EQ blend, bass swap at `swap` (B bar), A mids/highs fade out until a_end
#  swap  : B underneath (no lows) from b_start, hard switch at alignment (drop swap)
#  wash  : A thrown into reverb/echo at a_end, B fades in from b_start (no beat overlap needed)
#  echo  : A echo-out at a_end, B starts at b_start
#  jump  : tempo jump, B placed after A ends + gap (no alignment)
# Fields: a=A bar aligned with b=B bar. b_start = B bar where B begins. a_end = A bar where A ends.
T = [
    # 1 Weekend -> Warm up
    dict(a=44, b=0, b_start=0, a_end=48, kind="swap", swap=4, b_in=(-14, -4), a_hpf=(44, 48, 450),
         throw=("echo", 1, -6), ramp=(12, 12)),
    # 2 Warm up -> Me Quedo (drop swap into the reggaeton)
    dict(a=53, b=3, b_start=0, a_end=53, kind="swap", b_in=(-12, -4), a_hpf=(49, 53, 350),
         throw=("reverb", 2, -8), impact=-12, ramp=(9, 12)),
    # 3 Me Quedo -> Rain and Pain
    dict(a=28, b=12, b_start=4, a_end=28, kind="swap", b_in=(-12, -2), a_hpf=(25, 28, 250),
         throw=("echo", 1, -9), ramp=(4, 8)),
    # 4 Rain and Pain -> We All
    dict(a=38, b=8, b_start=0, a_end=38, kind="swap", b_in=(-14, -3), a_hpf=(34, 38, 300),
         throw=("echo", 1, -7)),
    # 5 We All -> Lean On (ambient intro under the drop)
    dict(a=41, b=23, b_start=7, a_end=41, kind="swap", b_in=(-22, -3), a_hpf=(33, 41, 700),
         throw=("reverb", 2, -6), b_lpf=(7, 19, 900), impact=-10, riser=(19, 23, -14), ramp=(8, 1)),
    # 6 Lean On -> Pain Killer
    dict(a=40, b=30, b_start=14, a_end=40, kind="swap", b_in=(-16, -4), a_hpf=(36, 40, 350),
         throw=("reverb", 2, -9), impact=-12, riser=(26, 30, -15)),
    # 7 Pain Killer -> muddy
    dict(a=48, b=2, b_start=0, a_end=48, kind="swap", b_in=(-10, -5), throw=("echo", 1, -6),
         ramp=(10, 12)),
    # 8 muddy -> Tangerine Rays (wash into the breather)
    dict(a=34, b=10, b_start=8, a_end=34, kind="wash", b_fade=(8, 10, -30), a_hpf=(30, 34, 900),
         throw=("both", 2, -4), ramp=(8, 16)),
    # 9 Tangerine Rays -> Cold Signal
    dict(a=43, b=3, b_start=0, a_end=43, kind="swap", b_in=(-12, -5), throw=("echo", 2, -6),
         riser=(-1, 3, -16), impact=-12),
    # 10 Cold Signal -> TAKE MY LOVE (big tempo ride 112 -> 122)
    dict(a=35, b=9, b_start=1, a_end=35, kind="swap", b_in=(-16, -4), a_hpf=(31, 35, 400),
         throw=("echo", 1, -7), ramp=(12, 16)),
    # 11 TAKE MY LOVE -> Mhm Mhm (roll + gap into the slap-house drop)
    dict(a=56, b=7, b_start=3, a_end=56, kind="swap", b_in=(-14, -6), a_hpf=(52, 56, 600),
         roll=2, throw=("reverb", 1, -8), riser=(-1, 7, -13), impact=-9),
    # 12 Mhm Mhm -> Like That (16-bar EQ blend, bass swap at LT 18)
    dict(a=62, b=26, b_start=10, a_end=62, kind="blend", swap=18, b_in=(-16, -3), a_hpf=(56, 62, 500),
         riser=(22, 26, -16), impact=-12, ramp=(8, 8)),
    # 13 Like That -> Unz Unz
    dict(a=50, b=8, b_start=0, a_end=50, kind="swap", b_in=(-12, -3), a_hpf=(46, 50, 300),
         throw=("echo", 1, -9)),
    # 14 Unz Unz -> Ratata (blend over Ratata's groove intro)
    dict(a=48, b=0, b_start=0, a_end=56, kind="blend", swap=4, b_in=(-12, -2), a_hpf=(52, 56, 400)),
    # 15 Ratata -> Cockblocker
    dict(a=46, b=4, b_start=0, a_end=46, kind="swap", b_in=(-10, -5), throw=("echo", 1, -7)),
    # 16 Cockblocker -> Replica (blend into the big-room intro)
    dict(a=30, b=8, b_start=8, a_end=46, kind="blend", swap=16, b_in=(-14, -3), a_hpf=(42, 46, 500)),
    # 17 Replica -> Manila (peak 1: roll + drop pause)
    dict(a=58, b=32, b_start=24, a_end=58, kind="swap", b_in=(-12, -3), a_hpf=(54, 58, 1000),
         roll=2, gap=1, riser=(26, 32, -12), impact=-7),
    # 18 Manila -> Say Yes To Heaven (reverb wash into the ethereal breakdown)
    dict(a=56, b=24, b_start=23, a_end=56, kind="wash", b_fade=(23, 24, -24), a_hpf=(52, 56, 700),
         throw=("both", 2, -3), b_lpf=(23, 27, 1200)),
    # 19 Say Yes -> Don't Need You Love
    dict(a=56, b=23, b_start=15, a_end=56, kind="swap", b_in=(-16, -4), a_hpf=(52, 56, 450),
         throw=("echo", 2, -7), ramp=(8, 8)),
    # 20 Don't Need You Love -> Hero Pt. II
    dict(a=63, b=33, b_start=24, a_end=62, kind="swap", b_in=(-12, -3), a_hpf=(57, 62, 500),
         throw=("echo", 1, -8), impact=-11),
    # 21 Hero -> In My Arms
    dict(a=70, b=8, b_start=0, a_end=70, kind="swap", b_in=(-14, -3), a_hpf=(66, 70, 500),
         throw=("reverb", 2, -7), impact=-10),
    # 22 In My Arms -> Sorcerer
    dict(a=70, b=24, b_start=16, a_end=70, kind="swap", b_in=(-12, -3), a_hpf=(66, 70, 500),
         gap=2, throw=("echo", 1, -8)),
    # 23 Sorcerer -> BIFFGUYZ
    dict(a=57, b=8, b_start=0, a_end=57, kind="swap", b_in=(-12, -3), a_hpf=(53, 57, 400),
         throw=("echo", 1, -8)),
    # 24 BIFFGUYZ -> Scream & Shout (echo out into the spoken intro, tempo rides in the intro)
    dict(a=24, b=0, b_start=0, a_end=24, kind="echo", throw=("echo", 1, -5), ramp=(8, 8)),
    # 25 Scream & Shout -> Knowing My Place
    dict(a=80, b=24, b_start=16, a_end=80, kind="swap", b_in=(-12, -3), a_hpf=(76, 80, 500),
         throw=("echo", 1, -8), impact=-10),
    # 26 Knowing My Place -> Open Wide
    dict(a=56, b=28, b_start=16, a_end=54, kind="swap", b_in=(-14, -3), a_hpf=(48, 54, 600),
         throw=("echo", 1, -7), riser=(24, 28, -15), impact=-10),
    # 27 Open Wide -> Week-end Mode
    dict(a=45, b=2, b_start=0, a_end=45, kind="swap", b_in=(-10, -5), throw=("echo", 1, -7)),
    # 28 Week-end Mode -> WTF
    dict(a=50, b=16, b_start=8, a_end=50, kind="swap", b_in=(-12, -2), a_hpf=(46, 50, 500),
         throw=("echo", 1, -8), riser=(12, 16, -14), impact=-9),
    # 29 WTF -> TAP and BYE
    dict(a=48, b=27, b_start=19, a_end=48, kind="swap", b_in=(-12, -3), a_hpf=(44, 48, 500),
         throw=("echo", 1, -8), impact=-9),
    # 30 TAP and BYE -> Pull Me Through The Fire (wash into the vocal breakdown)
    dict(a=51, b=29, b_start=27, a_end=51, kind="wash", b_fade=(27, 29, -18), a_hpf=(47, 51, 800),
         throw=("both", 2, -4)),
    # 31 Pull Me -> Beautiful Crime (long harmonic blend, both 3B)
    dict(a=50, b=3, b_start=3, a_end=66, kind="blend", swap=11, b_in=(-16, -3), a_hpf=(62, 66, 500)),
    # 32 Beautiful Crime -> Raindrop (roll into BC's silent bar, then Raindrop drops)
    dict(a=43, b=18, b_start=10, a_end=42, kind="swap", b_in=(-12, -4), a_hpf=(39, 42, 900),
         roll=2, riser=(14, 18, -12), impact=-8),
    # 33 Raindrop -> Shut The Gates
    dict(a=33, b=20, b_start=12, a_end=33, kind="swap", b_in=(-12, -3), a_hpf=(29, 33, 500),
         throw=("echo", 1, -8), impact=-10),
    # 34 Shut The Gates -> Where's Billy
    dict(a=72, b=24, b_start=8, a_end=72, kind="swap", b_in=(-18, -3), a_hpf=(68, 72, 600),
         gap=1, throw=("echo", 1, -8), riser=(20, 24, -12), impact=-8),
    # 35 Where's Billy -> 爸爸妈妈 (finale: riser, brake, silence, slam at 172)
    dict(a=76, b=0, b_start=0, a_end=76, kind="jump", brake=2, gap_sec=0.45, impact=-6),
]

# Extra per-track FX (track bars)
FX = {
    "weekend": [("fadein", 0, 4, -40), ("lpf", 0, 8, 220, 20000), ("riser", 4, 8, -14), ("impact", 8, -10)],
    "warmup": [],
    "tangerine": [("riser", 21, 25, -18)],
    "replica": [("riser", 25, 33, -12), ("impact", 33, -8)],
    "sayyes": [("riser", 36, 40, -16), ("impact", 40, -11)],
    "pullme": [("riser", 30, 34, -12), ("impact", 34, -8)],
    "scream": [("impact", 40, -11)],
    "beautiful": [("impact", 27, -11)],
    "billy": [("riser", 68, 76, -11)],
    "babamama": [("end_throw", 89, 2, -4)],
}
LAST_END = 89  # 爸爸妈妈 plays to its bar 89 (end of file)
