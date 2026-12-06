# ROIT: eight versions, seven rounds of listening / 八个版本、七轮试听

Every round below has the same shape: the version the listener heard, each comment **in the listener's own words** (time stamps are in that version's timeline), what the agent concluded, and what changed in the next version. The arrangement of each version is in [`src/history/`](src/history/) (v1–v7) and [`src/setlist.py`](src/setlist.py) (v8). The paper discusses the patterns in §20; this file is the raw record.

下面每一轮的结构相同：听众听的是哪一版、每条意见的**原话**（时间是那一版里的时间）、智能体的诊断、下一版的改动。各版本的编排在 [`src/history/`](src/history/)（v1–v7）和 [`src/setlist.py`](src/setlist.py)（v8）。规律性的讨论见论文第 20 节，这里是原始记录。

Verdicts: ✗ criticised · ~ suggestion · ✓ praised. / 记号：✗ 批评 · ~ 建议 · ✓ 肯定。

---

## Round 1 · v1 (22:07) → v2

v1 opened with the 2026 Worlds theme (combo 2 at the first transition: RISE's chorus over the theme's drop at 2:1) and closed with Warriors out of a freeze. Every one of the 10 techniques was used at least once.

v1 以 2026 主题曲开场（第一个衔接就是组合连招 2），以 Warriors 收尾。10 项技巧每项至少用了一次。

| | Listener (original) | In English | Diagnosis → change in v2 |
|---|---|---|---|
| ✗ | 第一首和第二首、第二首和第三首衔接的不是很好 | The first→second and second→third transitions don't work well | Opening re-ordered: Warriors → RISE → Way Too Long; the theme moved to the finale |
| ✗ | ticking 和 die for you 切音拼贴有强烈的割裂感，因为 ticking 的中音高音为主，但 die for you 主要是鼓点为 drop 主特色 | The chop feels torn apart: Ticking is mostly mids/highs, Die For You's drop is mostly drums | Die For You's drums and bass now run through the whole chop; only mids/highs and vocals are chopped |
| ✗ | 在 "tonight" 上做循环倍减这个，我认为 loop 周期可以更长一些……你需要给听众反应的时间 | The loop roll halves too fast; give listeners time to react | Roll schedule 2 beats × 4 → 1 → ½ → ¼ → ⅛ (16 master beats, ~7 s) |
| ~ | 搓碟那部分我觉得可以搓完直接进 drop | After the scratch, go straight into the drop | Drop lands right after the tear scratch |
| ✗ | 其他的歌我觉得你可以重新设计一下，大多数风格不对的……把下一首歌的 drop 接在上一首歌的 build up 后，针对于没有人声的 drop | Redesign transitions between clashing styles: put the next song's vocal-free drop right after the previous song's build-up | New default transition: build → vocal-free drop (RISE → Way Too Long, Burn → Die For You, Ticking → If The Sun, finale) |
| ✗ | 最后唱 now you know my name 的时候 na 和 me 中间好像隔着一段静音 | In the final freeze there is a gap of silence between "na" and "me" | Freeze moved; the closing freeze was dropped when the theme became the finale |

## Round 2 · v2 (19:59) → v3

| | Line in v2 | Listener (original) | In English | Diagnosis → change in v3 |
|---|---|---|---|---|
| ✗ | 3:57 beat jump RISE 39→50 | 直接进 win or die 的时候有点快，像卡带了。可以做一些融合 | Jumping into "Win or die" is too fast, like a tape skip; blend it | Jump changed to 39→43 (chroma similarity 0.95, start of a lyric line) with echo and a low-pass fade-in |
| ~ | 4:03 RISE build → Way Too Long drop | 收住后可以有一次 loop 倍减，然后直接进 way too long 的 drop | After the build stops, add a loop roll, then straight into Way Too Long's drop | Loop roll added at the end of RISE's build (on the shout "RISE" — a mistake, see round 3) |
| ✗ ~ | 8:06 Burn → Die For You | burn 停的太突然，进 die for you 后听感速度明显变……die for you 的 drop 充当 burn 的底鼓，在 drop 部分 burn 可以渐弱然后找个时机完全切进 die for you | Burn stops too abruptly and the felt tempo changes. Separate Die For You's build vocals, crescendo, drop together with Burn with Die For You's drop as Burn's kick, then fade Burn | Implemented as suggested. The agent warned that 3:2 drums under Burn's vocal would be syncopated and offered "drums wait until Burn leaves" as an alternative |
| ✓ ~ | 8:56 chop | 这里不错，可以精进一下 | Good, could be refined | Pattern made progressively denser: ½ bar → 1 → ½ → ¼ → ⅛ beat; 4 ms gate ramps |
| ✗ | 9:52 Ticking → If The Sun | 前面还在唱歌，后面突然炸场电子音，非常不行，重新思考 | Still singing, then suddenly an electronic blast. Rethink it | Vocal into vocal: Ticking's line ends with echo, If The Sun enters through its own build with its synths fading in under a low-pass |
| ✗ | 10:30 combo 1 loop | 重选第一个 2 拍的位置，现在落在歌词中间 | The first 2-beat loop lands mid-lyric; move it | Vocal-stem onsets showed the loop began in the tail of "out"; start moved to the onset of "tonight". The loop was also changed to song-beat units — a regression, see round 3 |
| ✓ | 14:49 scratch | 这里不错 | Good | Locked |
| ✗ | 15:54 Fire Again → Last Shot | 这里不要硬切，让前面唱完，可以做个极速渐弱 | Don't hard-cut; let it finish singing; a very fast fade is OK | Fire Again finishes its line, 0.2 s fade + echo; Last Shot's vocal waits |
| ✗ | 18:10 finale | build up 之后，听众的期望是一段 drop……从 EDM 突然变成交响乐穿上燕尾服了 | After a build-up listeners expect a drop; let it ring out and give a calm moment; try the theme with vocals. It feels like EDM suddenly put on a tuxedo | Build dissolves into a reverb wash; the theme's a cappella choir rises out of it; RISE's chorus sung over the heavy section (combo 2 moved here) |
| ✗ | 17:57 megamix (sent mid-turn) | 唱完 know my name 在最后有音量陡增 | After "know my name" the volume jumps | Bug: `stems={"vocals": MUTE}` muted the whole bed (unlisted stems are muted). Fixed by listing all stems |

## Round 3 · v3 (20:22) → v4 · "the worst listen so far"

| | Line in v3 | Listener (original) | In English | Diagnosis → change in v4 |
|---|---|---|---|---|
| ✗ | 3:57 jump 39→43 | 前面的歌突然没了，然后就是下一首的淡入，这个不行，要重混 | The previous song just disappears, then the next fades in; remix it | Jump check: air −16.7 dB, sub −11.2 dB. The beat jump was removed: RISE plays through its bridge |
| ✗ | 4:21 loop on "RISE" | 这里完全怪异，对"RISE"循环本身就很怪异 | Completely weird; looping "RISE" is weird in itself | Not measurable. Loop now on RISE's own drum fill (50:3) in 1-beat slices, +9 dB, vocal not looped |
| ✗ | 4:57 Way Too Long → Legends | 滤波器滤上去了突然又调回来，感觉非常跳跃 | The filter sweeps up and suddenly snaps back; very jumpy | Jump check: sub +64.5 dB. The high-pass now returns over 8 bars; all sweeps interpolate in log frequency |
| ✗ ~ | 8:31 Burn + Die For You drop | 进 drop 前后底鼓音量骤增，这最好是线性的……选一段没有人声的 die for you 的 drop 提前垫上 | The kick jumps at the drop; it should be linear. Pre-lay a vocal-free Die For You drop | Jump check: sub +45.3 dB. A vocal-free Die For You drop rises linearly from −26 dB under Burn |
| ✗ | 10:12 If The Sun synths | 感觉不像淡入，这也太突然了吧 | Doesn't feel like a fade-in; far too sudden | Jump check: air +36.2 dB at 10:17.8. Vocal into vocal: If The Sun's drums now fade in over 3 bars from −24 dB and its bass over 2 bars (replaced again after round 4) |
| ✗ | 11:06 combo 1 | 这里后面不是应该来一个很炸的 drop 吗？之前那个就挺好的呀 | Shouldn't an explosive drop come here? The previous one was good | Regression from v3's song-beat loop (97 BPM pulse). Back to v2's master-beat loop with the new start point. Led to the drop-impact measure |
| | (overall) | 这一次听感是最差的一次……你应该渲染完成后重新分析一遍整个曲子的谱，看看在衔接处是否有这样的跳跃 | The worst listen so far: re-analyse the whole spectrum after each render and look for jumps at transitions | Built `seamcheck.py`. Calibrated on v3: it reproduces 4 of these 6 comments, and found more (Know My Name jump −62 dB, linear-Hz sweeps, 30 ms freeze attack) |

## Round 4 · v4 (20:14) → v5

| | Line in v4 | Listener (original) | In English | Diagnosis → change in v5 |
|---|---|---|---|---|
| ~ | 4:29 RISE roll → Way Too Long | way too long 的 drop 里有一个尖锐声做主旋律……把第一个 3213 切出来，提前铺在军鼓密集 build up 上 | Way Too Long's drop has a sharp lead; cut the first "3213" and lay it over the snare build | pyin on the "other" stem found E D♯ C♯ D♯ (bar 31:2.75); laid two bars before the drop, HPF 900→500 Hz. The RISE roll moved to master beats so both share a grid |
| ✓ | 5:03 Way Too Long drums + Legends intro | 这里不错 | Good | Locked |
| ~ | 7:27 double drop tail | 这里的尾音可以短暂切回上一首 never die 的"die"进行回味 | Briefly cut back to Legends' "die" in the tail | Implemented (dropped again in round 5) |
| ✗ ~ | 8:27 pre-laid Die For You drop | 这个 die for you 的 drop 不适合提前铺进来，因为跟人声不太衬，感觉作为 ticking away 的 drop 时的底鼓会不错 | The Die For You drop doesn't suit being pre-laid; it doesn't sit with the vocal. It would make a good kick under Ticking | Die For You's drums removed from under Burn's vocal; Burn sings to "It starts right now", then Die For You drops |
| ✓ ~ | 9:18 chop | 但这个切音拼贴不能删，die for you 的底鼓可以直接铺进 ticking 的人声部分，然后完全切进 ticking away 再放 ticking 自己的 drop 鼓点 | Don't delete the chop. Run Die For You's kick under Ticking's vocal part, then cut fully to Ticking and its own drop drums | Die For You's kick carries Ticking's chopped vocal part and stops one beat before Ticking's own drop |
| ~ | 10:13 Ticking → If The Sun | 可以让 ticking 的 build up 唱完后直接接 if the sun 的 drop | Let Ticking's build-up finish singing, then go straight into If The Sun's drop | Misread: the agent used Ticking's drumless a cappella (bars 53–56) as "the build-up" (see round 5) |

## Round 5 · v5 (20:45) → v6

| | Line in v5 | Listener (original) | In English | Diagnosis → change in v6 |
|---|---|---|---|---|
| ~ ✓ | 4:29 RISE roll | rise rise 删掉吧，这里只唱到 yourself，然后是密集军鼓……现在的节奏是对的 | Delete "RISE RISE": sing only to "yourself", then dense snares, then the drop. The rhythm is right now | Vocal onsets: "and" at 51:2.58, so the vocal is cut at 51:2.45 with a short echo and reverb |
| ✗ | 7:54 "die" callback | 这个效果不好，不短暂切回了 | Not a good effect; drop it | Removed |
| ✗ ~ | 9:08 Burn → Die For You | 这里还是不和谐，问题原因可能在 build up 上面，die for you 的 drop 前的 build up 感觉可能需要密集的鼓 | Still not harmonious; the drop probably needs a dense-drum build. Otherwise use it only as Ticking's kick | Harmony checked first (Burn rests on A = V of D minor; Die For You −1 = D minor: a V→i cadence, fine). beatview found Die For You's own snare build in bars 40–43 → its drop at 44 |
| ✓ | 9:58 chop | 切音拼贴的后半段真心不错，结合上面的评论，你可能要做取舍 | The second half of the chop is genuinely good; you may need trade-offs | Kept; 160 Hz high-pass on Ticking's mids/highs after the spectral review |
| ✗ | 10:54 Ticking → If The Sun | 这里太快了，情绪变化太快了，非常怪异 | Too fast; the mood changes too fast; very weird | The real build-up is bars 57–61 (drums back, eighth notes, bass out). Ticking now sings through it; 25→450 Hz high-pass in the last bar and a half; drop impact −0.5 LU → +1.2 LU |
| ✗ | 17:13 Fire Again ending | 切的时候略微怪异，是硬切 | Slightly weird when it cuts; a hard cut | The 0.2 s fade landed on the bar's last kick (beat 3.5). Now a half-bar fade with echo and reverb |
| | (overall) | 做完之后记得看整首曲子的频谱找问题不止突兀点 | Look at the whole piece's spectrum for problems, not just abrupt points | Built `specreview.py`: double-drop kicks (Burn low −7 dB in turns), Warriors mono (side × 0.75), Fire Again presence (highs −1.5 dB), Last Shot bass held to bar 8.5 |

## Round 6 · v6 (20:28) → v7

| | Line in v6 | Listener (original) | In English | Diagnosis → change in v7 |
|---|---|---|---|---|
| ✗ | 9:08 Burn → Die For You | die 的 drop 他是有浑厚男声的，burn 是女声，然后还是各自唱词打断拼接，我感觉不能放在这里 | Die For You's drop has a thick male voice, Burn is a female voice, and their lines interrupt each other; it can't go here | Not measurable (vocal identity). Die For You removed as a standalone song; its drums and bass used only under Ticking's chopped vocal |
| ✓ | (overall) | 这个有问题，其他的我觉得不错 | This one is a problem; the rest I think is good | Everything else locked |

## Round 7 · v7 (20:17) → v8

| | Listener (original) | In English | Diagnosis → change in v8 |
|---|---|---|---|
| ✗ ~ | 还是不行，7:57 左右的 down、down、down 那里能不能想办法接 die for you？但是不要硬切，用一些效果和技巧 | Still not OK. Around 7:57, at "down, down, down", can you join Die For You? No hard cut; use effects and techniques | Burn bars 45–46 are drumless with sparse words, and the key matches. Dotted echo on the "down"s (delay 1.5 master beats = one Die For You beat), freeze of the last "down", Die For You's synths through a 400 → 1500 Hz → open low-pass, its drums from −16 dB when Burn finishes, its vocal ~5 s later, then its own snare build and drop |

## Round 8 · v8 (19:21)

> 可以了，做视频吧。
> OK, make the video.

---

## What the record shows / 这份记录说明了什么

- Criticism per round: 6, 9, 6, 1, 4, 1, 0 (Figure R1 in the paper). The drop after v3 coincides with the jump check.
- Comments a measurement could have caught: about 8 of about 40. Most later comments were about felt tempo, lyrics, vocal identity and mood.
- Burn → Die For You failed six rounds in a row for six different reasons; the final position (a drumless tail) came from the listener.
- Two of the agent's changes were regressions (the song-beat loop in v3, the "build-up" misreading in v5). Both broke something the listener had liked or asked for.

- 每轮批评数：6、9、6、1、4、1、0（论文图 R1）。v3 之后的下降与跳变检查同时出现。
- 测量本可以发现的意见约 8 条（共约 40 条）。后期意见大多关于速度感、歌词、人声身份和情绪。
- Burn → Die For You 连续 6 轮没有通过，原因各不相同；最终的位置（无鼓的尾音）是听众指出的。
- 智能体有两次改动是倒退（v3 的歌拍循环、v5 对 "build-up" 的误读），都破坏了听众喜欢或要求的东西。
