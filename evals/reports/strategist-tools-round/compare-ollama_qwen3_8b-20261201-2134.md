# Caddie design comparison: ollama:qwen3:8b

2026-12-01 21:34 · 1 scenarios, 12 turns per design · num_ctx 4096 · think off · frozen weather

| | pipeline-2 | pipeline-2+tools | pipeline-3 | pipeline-3+tools |
|---|---|---|---|---|
| Answered | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Right hole + position | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Club = code's club | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Club within one | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Asks when info missing | – | – | – | – |
| No club for rules Q | – | – | – | – |
| Mentions key number | – | – | – | – |
| Errors | 0 | 0 | 0 | 0 |
| Model calls per turn | 2.0 | 3.8 | 3.0 | 4.8 |
| Seconds per turn (mean / p90) | 20.2 / 22.0 | 20.4 / 27.6 | 18.6 / 21.5 | 24.5 / 26.5 |
| Prompt tokens per turn | 2,179 | 4,333 | 3,003 | 5,188 |
| Largest single prompt | 1,272 | 1,283 | 1,272 | 1,272 |
| Output tokens per turn | 199 | 283 | 233 | 291 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Consult tool calls (turns using them) | 0 (0) | 18 (10) | 0 (0) | 20 (10) |

## Replies

**front-six#0 · pipeline-2** (27s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → **Driver** · 31 yd left of the hole line · attack Driver to 31 yd left of the hole line. Keep in mind: - Wind moves ball 14 yd right. - Safe miss is right of fairway. - Landing spot 231 yd. Why: - 300 yd actual. - 231 yd plays. - elevation -54 yd. Avoid: bunker right 264-266 yd.

**front-six#1 · pipeline-2** (21s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → **9i** · 13 yd left of the pin · attack Hit 9i to 13 yd left of the pin. Keep in mind: - Wind pushes ball right 12 yd. - Safe miss is left of green. - Downhill 4 ft to target. Why: - 145 yd to pin. - 12 yd shorter than actual. - wind +3 yd into you. Avoid: water 66 yd away.

**front-six#2 · pipeline-2** (22s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → **Driver** · about 256 yd, 18 yd right of the hole line · attack Driver to about 256 yd, 18 yd right of the hole line. Keep in mind: - Wind moves ball 12 yd right. - Safe miss is left of fairway. - Ball flight will carry 220 yd. Why: - 256 yd actual. - 22 yd shorter than card. - elevation -6 yd. Avoid: water 4% within 266 yd.

**front-six#3 · pipeline-2** (19s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → **PW** · 7 yd left of the pin · attack PW to 7 yd left of the pin. Keep in mind: - launch slightly left of target. - wind pushes ball right. - safe miss is left of green. Why: - PW carry 115. - wind +4 yd. - air/altitude -11 yd. Avoid: miss right into wind.

**front-six#4 · pipeline-2** (22s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → **GW** · 7 yd right of the pin · attack Use GW to 7 yd right of the pin. Keep in mind: - Wind pushes ball left, aim right. - Safe miss is bunker 10 yd off line. - Maintain tempo for GW shot. Why: - Saves 0.03 strokes on average. - Wind helps 8 yd left. - Carry 104 yd. Avoid: Bunker 10 yd off the line.

**front-six#5 · pipeline-2** (20s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → **Driver** · about 247 yd, 17 yd right of the hole line · attack Driver to about 247 yd, 17 yd right of the hole line. Keep in mind: - Wind moves ball 12 yd left. - Elevation +5 yd (8 ft uphill). - Safe miss is left of the target. Why: - 247 yd actual. - 233 yd plays. - 14 yd shorter. Avoid: water left 23 yd off the line.

**front-six#6 · pipeline-2** (19s; position ok; code's club 3w, said ['3w'])  
> Nice drive. 260 to the pin.  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line Keep in mind: - Wind pushes 10 yd left. - Safe miss is left bunker. - Elevation +10 yd uphill. Why: - Saves 0.04 strokes. - 218 yd actual. - 213 yd plays. Avoid: Water 38 yd off line.

**front-six#7 · pipeline-2** (19s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → **SW** · 6 yd right of the pin · attack SW to 6 yd right of the pin. Keep in mind: - Wind pushes ball 7 yd left. - Safe miss is left bunker. - Ball flight is SW launch and spin. Why: - Elevation saves 4 yd. - Wind helps -1 yd. - Best target saves 0.04 strokes. Avoid: Bunker left 6 yd off the line.

**front-six#8 · pipeline-2** (18s; position ok; code's club 6i, said ['6i'])  
> On the 5th tee, what do I hit?  
> → **6i** · 12 yd left of the pin · attack Hit 6i to 12 yd left of the pin. Keep in mind: - Wind moves ball 11 yd right. - Safe miss is bunker on right. - Ball flight 6i launch average. Why: - 16 yd shorter than centre. - 13 ft downhill. - 5 mph wind into you. Avoid: bunker on the right.

**front-six#9 · pipeline-2** (19s; position ok; code's club 3h, said ['3h'])  
> Hole 6, what's the play off the tee?  
> → **3h** · 15 yd left of the hole line · attack Hit 3h to 15 yd left of the hole line. Keep in mind: - Launch with 3h spin and carry. - Wind moves ball 12 yd right. - Elevation -4 yd, downhill. Why: - 194 yd effective. - 15 yd left of the hole line. - wind into you 5 mph. Avoid: water 235 to 266 yd away.

**front-six#10 · pipeline-2** (20s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → **5i** · 10 yd left of the pin · attack Hit 5i to 10 yd left of the pin. Keep in mind: - Wind pushes ball 10 yd right. - Safe miss is left of the fairway. - Downhill 4 ft, aim slightly left. Why: - 180 yd actual. - 166 yd plays. - 5i carry 169. Avoid: water 0 to 34 yd away.

**front-six#11 · pipeline-2** (17s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → **5i** · 10 yd left of the pin · attack Hit 5i to 10 yd left of the pin. Keep in mind: - Wind pushes ball right 10 yd. - Safe miss is left of the green. - Ball flight will be slightly lower. Why: - Saves 0.03 strokes. - Wind pushes right. - Carry 169 yd. Avoid: Water 0 to 34 yd away.

**front-six#0 · pipeline-2+tools** (22s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> On the tee at 1, what's the play?  
> → **Driver** · about 300 yd, 31 yd left of the hole line · attack Driver to about 300 yd, 31 yd left of the hole line. Keep in mind: - Wind moves ball 14 yd right. - Safe miss is fairway 236 yd. - Ball flight carries 220 yd. Why: - 350 yd to the pin. - 300 yd actual. - elevation -54 yd. Avoid: bunker right 264-266 yd away.

**front-six#1 · pipeline-2+tools** (21s; position ok; code's club 9i, said ['9i']; consulted try_club({"club": "8i"}))  
> Found the fairway, 145 left.  
> → **9i** · 13 yd left of the pin · attack Hit 9i to 13 yd left of the pin. Keep in mind: - Wind pushes ball right 12 yd. - Safe miss is left of the green. - Downhill 4 ft, aim slightly left. Why: - 145 yd to pin. - 12 yd shorter. - wind +3 yd. Avoid: water 66-106 yd away.

**front-six#2 · pipeline-2+tools** (29s; position ok; code's club Driver, said ['Driver']; consulted safer_target({}))  
> On to 2. What do you like off the tee?  
> → **Driver** · about 256 yd, 18 yd right of the hole line · attack Driver to about 256 yd, 18 yd right of the hole line. Keep in mind: - Wind moves ball 12 yd right. - Ball lands 22 yd shorter. - Elevation -6 yd, downhill. Why: - 256 yd actual. - 22 yd shorter. - 13 ft downhill. Avoid: water 4%.

**front-six#3 · pipeline-2+tools** (16s; position ok; code's club PW, said ['PW']; consulted try_club({"club": "3w"}), safer_target({}))  
> In the left rough, 120 out, about 10 left of the line.  
> → **PW** · 7 yd left of the pin · attack PW to 7 yd left of the pin. Keep in mind: - launch slightly left of target. - wind pushes ball right. - safe miss is left of green. Why: - PW carry 115. - wind +4 yd. - air/altitude -11 yd. Avoid: miss right into wind.

**front-six#4 · pipeline-2+tools** (16s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → **GW** · 7 yd right of the pin · attack Use GW to 7 yd right of the pin. Keep in mind: - Wind pushes ball left, aim right. - Safe miss is bunker 10 yd off line. - Maintain tempo for GW shot. Why: - Saves 0.03 strokes on average. - Wind helps 8 yd left. - Carry 104 yd. Avoid: Bunker 10 yd off the line.

**front-six#5 · pipeline-2+tools** (19s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> Number 4 tee, par 5. How should I play it?  
> → **Driver** · about 247 yd, 17 yd right of the hole line · attack Driver to about 247 yd, 17 yd right of the hole line. Keep in mind: - wind moves ball 12 yd left. - safe miss is left of the target. - elevation adds 8 ft uphill. Why: - 233 yd plays like 247 yd. - 14 yd shorter than green. - wind helps 3 mph. Avoid: water left 23 yd off the line.

**front-six#6 · pipeline-2+tools** (18s; position ok; code's club 3w, said ['3w']; consulted try_club({"club": "3w"}), safer_target({}))  
> Nice drive. 260 to the pin.  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line Keep in mind: - wind pushes 10 yd left. - safe miss is left bunker. - aim 15 yd right of pin. Why: - 260 yd to pin. - 256 yd plays. - elevation +14 yd. Avoid: water 38 yd off line.

**front-six#7 · pipeline-2+tools** (19s; position ok; code's club SW, said ['SW']; consulted try_club({"club": "SW"}), safer_target({}))  
> Laid up, now 95 out.  
> → **SW** · 6 yd right of the pin · attack SW to 6 yd right of the pin. Keep in mind: - wind pushes ball 7 yd left. - safe miss is left of the green. - aim 6 yd right of the pin. Why: - 95 yd to the pin. - elevation +4 yd. - wind -1 yd. Avoid: bunker left 6 yd off the line.

**front-six#8 · pipeline-2+tools** (19s; position ok; code's club 6i, said ['6i']; consulted try_club({"club": "7i"}), safer_target({}))  
> On the 5th tee, what do I hit?  
> → **6i** · 12 yd left of the pin · attack Hit 6i to 12 yd left of the pin. Keep in mind: - Wind moves ball 11 yd right. - Safe miss is right of the green. - Ball flight 6i launch average. Why: - 16 yd shorter than green. - 13 ft downhill. - 5 mph wind into you. Avoid: bunker on the right.

**front-six#9 · pipeline-2+tools** (28s; position ok; code's club 3h, said ['3h']; consulted try_club({"club": "3w"}), safer_target({}))  
> Hole 6, what's the play off the tee?  
> → **3h** · 15 yd left of the hole line · attack 3h to 15 yd left of the hole line. Keep in mind: - Launch with 3h spin and loft. - Wind moves ball 12 yd right. - Safe miss is right of the fairway. Why: - 194 yd effective. - 12 ft downhill. - 5 mph wind into you. Avoid: water 235-266 yd away.

**front-six#10 · pipeline-2+tools** (17s; position ok; code's club 5i, said ['5i']; consulted try_club({"club": "4i"}), safer_target({}))  
> Middle of the fairway, 180 left.  
> → **5i** · 10 yd left of the pin · attack Hit 5i to 10 yd left of the pin. Keep in mind: - Wind pushes ball 10 yd right. - Safe miss is left of the fairway. - Downhill 4 ft, aim slightly left. Why: - 180 yd actual. - 166 yd plays. - 5i carry 169. Avoid: water 0 to 34 yd away.

**front-six#11 · pipeline-2+tools** (22s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → **5i** · 10 yd left of the pin · attack Hit 5i to 10 yd left of the pin. Keep in mind: - Wind pushes ball right 10 yd. - Safe miss is left of the green. - Ball flight will be slightly lower. Why: - Saves 0.03 strokes. - Wind pushes right. - Carry 169 yd. Avoid: Water 0 to 34 yd away.

**front-six#0 · pipeline-3** (25s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → **Driver** · Best target: 300 yd, 31 yd left of the hole line · attack Driver to Best target: 300 yd, 31 yd left of the hole line. Attack the pin. Keep in mind: - Driver tempo: smooth, steady, with a slight upper body tilt. - Wind into you 3 mph, ball will drift 14 yd right. - Safe miss is right bunker 217 to 232 yd away. Why: - 300 yd actual, plays like 231 yd (69 yd shorter). - elevation -54 yd (154 ft downhill). - wind +2 yd (3 mph into you). Avoid: bunker: right, 35 yd off the line, 217 to 232 yd away.

**front-six#1 · pipeline-3** (21s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → **9i** · 13 yd left of the pin · attack 9i to 13 yd left of the pin, aiming left to counter wind. Keep in mind: - 9i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes right, aim 13 yd left of pin to compensate. - Safe miss is left of green, avoid right bunkers. Why: - Best target is 13 yd left of the pin. - 9i carries 136 yd with 3 yd to spare. - Wind pushes ball right, aim left to compensate. Avoid: bunker on the right.

**front-six#2 · pipeline-3** (18s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → **Driver** · Best target: 18 yd right of the hole line · attack Driver to 18 yd right of the hole line, attack the green with confidence. Keep in mind: - Tempo: smooth and steady, focus on a slight draw to counter wind. - Wind: 2 mph into you, ball will drift 12 yd right. - Lie: tee, keep ball position centered for maximum carry. Why: - 256 yd actual. - 22 yd shorter. - 13 ft downhill. Avoid: water 4%.

**front-six#3 · pipeline-3** (18s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → **PW** · 7 yd left of the pin · attack PW to 7 yd left of the pin, attack the green with confidence. Keep in mind: - PW tempo: smooth, controlled, focus on launch angle. - Wind pushes right, aim 9 yd left of target. - Safe miss is left, avoid water on the right. Why: - PW carries 115. - wind +4 yd. - 7 yd shorter. Avoid: water (yellow penalty area).

**front-six#4 · pipeline-3** (18s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → **GW** · 7 yd right of the pin · attack GW to 7 yd right of the pin for a confident attack with wind help. Keep in mind: - Swing tempo: smooth and controlled for GW distance. - Wind pushes ball left, aim 8 yd right of pin. - Safe miss is bunker 10 yd off the line, avoid right. Why: - GW carries 104 yd. - 122 yd actual plays like 112 yd. - wind helps 8 mph. Avoid: bunker 10 yd off the line.

**front-six#5 · pipeline-3** (18s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → **Driver** · Best target: 17 yd right of the hole line · attack Driver to best target 17 yd right of the hole line, attack with wind helping and elevation uphill. Keep in mind: - Driver tempo: smooth and controlled, focus on ball position slightly forward in stance. - Safe miss is left, but wind moves ball 12 yd left, aim 17 yd right of hole line. - Elevation +8 ft uphill, ball will roll more, aim for 247 yd actual. Why: - Best target is 247 yd actual. - Wind helps 3 mph. - Elevation +8 ft uphill. Avoid: Water left 23 yd off the line.

**front-six#6 · pipeline-3** (19s; position ok; code's club 3w, said ['3w'])  
> Nice drive. 260 to the pin.  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line, attack with wind and elevation helping. Keep in mind: - 3w tempo: smooth, controlled swing with slight draw shape. - wind pushes left, aim 10 yd right of target to compensate. - safe miss is left of target, avoid water 38 yd off the line. Why: - 218 yd actual to the target. - wind helps 3 mph. - elevation helps 10 yd. Avoid: water 38 yd off the line.

**front-six#7 · pipeline-3** (18s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → **SW** · 6 yd right of the pin · attack SW to 6 yd right of the pin, aiming right to counteract wind. Keep in mind: - SW tempo: steady, focus on solid contact. - Wind pushes left, aim 6 yd right of pin. - Safe miss is left, avoid bunker left 6 yd off line. Why: - Best target is 6 yd right of the pin. - Wind pushes ball left, aim right to compensate. - SW club carries 84 yd, 9 yd short of the target. Avoid: bunker.

**front-six#8 · pipeline-3** (17s; position ok; code's club 6i, said ['6i'])  
> On the 5th tee, what do I hit?  
> → **6i** · 12 yd left of the pin · attack 6i to 12 yd left of the pin, attack the green with confidence. Keep in mind: - 6i tempo, focus on a slightly left-to-right ball flight. - wind into you adds 3 yd, aim 12 yd left of the pin. - safe miss is right of the green, avoid the bunker. Why: - 176 yd actual. - 16 yd shorter. - wind +3 yd. Avoid: bunker.

**front-six#9 · pipeline-3** (20s; position ok; code's club 3h, said ['3h'])  
> Hole 6, what's the play off the tee?  
> → **3h** · 3h to about 213 yd, 15 yd left of the hole line · attack 3h to about 213 yd, 15 yd left of the hole line. Attack the target with confidence. Keep in mind: - 3h tempo, focus on a slightly left-to-right ball flight. - Wind +4 yd into you, aim 12 yd right to compensate. - Safe miss is fairway, water is 235 yd away. Why: - Best target is 3h to about 213 yd. - Carry 197 yd with 3h, 3 yd to spare. - Wind +4 yd into you. Avoid: water.

**front-six#10 · pipeline-3** (19s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → **5i** · 10 yd left of the pin · attack 5i to 10 yd left of the pin, aim left to counter wind. Keep in mind: - 5i tempo, smooth swing, focus on ball position. - Safe miss is right, wind pushes ball right. - Water across the line at 0-34 yd, avoid that. Why: - Best target with 5i. - Saves 0.03 strokes on average. - Wind pushes ball right, aim left to compensate. Avoid: water across the line.

**front-six#11 · pipeline-3** (13s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → **5i** · 10 yd left of the pin · attack 5i to 10 yd left of the pin, attack the green with confidence. Keep in mind: - 5i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes right, aim 10 yd left of pin to counteract. - Safe miss is left of green, avoid water across the line. Why: - Best target with 5i. - Saves 0.03 strokes on average. - Wind pushes ball right, aim left to compensate. Avoid: water across the line.

**front-six#0 · pipeline-3+tools** (26s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> On the tee at 1, what's the play?  
> → **Driver** · Best target: about 300 yd, 31 yd left of the hole line · attack Driver to best target: about 300 yd, 31 yd left of the hole line. Attack with confidence. Keep in mind: - Driver tempo: smooth and controlled, focus on ball position slightly forward. - Wind into you +2 yd, aim 14 yd right to counteract. - Safe miss is right side of fairway, avoid bunkers right. Why: - Driver plays like 231 yd (69 yd shorter). - Elevation -54 yd (154 ft downhill). - Wind +2 yd (3 mph into you). Avoid: bunker.

**front-six#1 · pipeline-3+tools** (21s; position ok; code's club 9i, said ['9i']; consulted safer_target({}))  
> Found the fairway, 145 left.  
> → **9i** · 13 yd left of the pin · attack 9i to 13 yd left of the pin, aiming left to counter wind. Keep in mind: - 9i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes right, aim 13 yd left of pin to compensate. - Safe miss is right, avoid bunkers and water by staying left. Why: - Best target is 13 yd left of the pin. - 9i carries 136 yd with 3 yd to spare. - Wind pushes ball right, aim left to compensate. Avoid: bunker.

**front-six#2 · pipeline-3+tools** (25s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> On to 2. What do you like off the tee?  
> → **Driver** · Best target: 256 yd, 18 yd right of the hole line · attack Driver to Best target: 256 yd, 18 yd right of the hole line. Keep in mind: - Tempo: smooth, controlled swing for 256 yd. - Wind: 2 mph into you, ball will drift 12 yd right. - Safe miss: keep it right of the green, avoid water 266 yd away. Why: - 256 yd actual. - 22 yd shorter. - 13 ft downhill. Avoid: water 4%.

**front-six#3 · pipeline-3+tools** (24s; position ok; code's club PW, said ['PW']; consulted try_club({"club": "3w"}), safer_target({}))  
> In the left rough, 120 out, about 10 left of the line.  
> → **PW** · 7 yd left of the pin · attack PW to 7 yd left of the pin, attack with confidence. Keep in mind: - PW tempo: smooth, controlled, focus on launch angle. - Crosswind pushes ball right, aim 9 yd left of target. - Safe miss is right, keep ball in fairway or green. Why: - PW carries 115 to the target. - wind +4 yd into you. - saves 0.04 strokes on average. Avoid: crosswind pushes ball right.

**front-six#4 · pipeline-3+tools** (24s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → **GW** · 7 yd right of the pin · attack GW to 7 yd right of the pin for a confident attack with wind help. Keep in mind: - Swing tempo: smooth and controlled for GW distance. - Wind pushes ball left, aim 8 yd right of pin. - Safe miss is bunker 10 yd off the line, avoid right. Why: - GW carries 104 yd. - 122 yd actual plays like 112 yd. - wind helps 8 mph. Avoid: bunker 10 yd off the line.

**front-six#5 · pipeline-3+tools** (26s; position ok; code's club Driver, said ['Driver']; consulted safer_target({}), try_club({"club": "Driver"}))  
> Number 4 tee, par 5. How should I play it?  
> → **Driver** · Best target: 247 yd, 17 yd right of the hole line · attack Driver to 247 yd, 17 yd right of the hole line for a confident swing. Keep in mind: - Tempo: steady, focus on a smooth swing for the driver. - Wind helps 3 mph left, aim 12 yd right to counteract. - Safe miss is left, avoid water 23 yd off the line. Why: - Best target is 247 yd, 17 yd right of the hole line. - Driver plays like 233 yd (14 yd shorter) with elevation +5 yd (8 ft uphill). - Wind helps 3 mph (1 yd) to the left. Avoid: Water left, 23 yd off the line, 21 to 44 yd away.

**front-six#6 · pipeline-3+tools** (23s; position ok; code's club 3w, said ['3w']; consulted try_club({"club": "3w"}), safer_target({}))  
> Nice drive. 260 to the pin.  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line, confident swing with 2 yd to spare. Keep in mind: - 3w tempo: smooth, controlled, focus on strike. - wind pushes left 10 yd, aim 15 yd right of hole line. - safe miss is left, avoid water right 38 yd off line. Why: - 3w to about 218 yd. - 15 yd right of the hole line. - 2 yd to spare. Avoid: water right.

**front-six#7 · pipeline-3+tools** (23s; position ok; code's club SW, said ['SW']; consulted try_club({"club": "SW"}), safer_target({}))  
> Laid up, now 95 out.  
> → **SW** · 6 yd right of the pin · attack SW to 6 yd right of the pin, attack with confidence. Keep in mind: - SW tempo: steady, focus on ball position slightly forward. - Wind pushes left 7 yd, aim 6 yd right of pin. - Safe miss is left, avoid bunker left 6 yd off line. Why: - Best target is 6 yd right of the pin. - SW carries 84 yd. - Wind helps 4 mph. Avoid: bunker.

**front-six#8 · pipeline-3+tools** (30s; position ok; code's club 6i, said ['6i']; consulted try_club({"club": "7i"}), try_club({"club": "5i"}))  
> On the 5th tee, what do I hit?  
> → **6i** · 12 yd left of the pin · attack 6i to 12 yd left of the pin, attack with 2 yd to spare. Keep in mind: - 6i tempo, focus on a slightly left-to-right ball flight. - wind moves ball 11 yd right, aim 12 yd left of pin. - safe miss is bunker right, 157-162 yd away. Why: - 176 yd actual. - 16 yd shorter. - 2 yd to spare. Avoid: bunker.

**front-six#9 · pipeline-3+tools** (24s; position ok; code's club 3h, said ['3h']; consulted try_club({"club": "3h"}), try_club({"club": "4i"}), safer_target({}))  
> Hole 6, what's the play off the tee?  
> → **3h** · Best target · attack 3h to the best target, attack the pin with confidence. Keep in mind: - 3h tempo: smooth, controlled swing with a slight upper body tilt. - Wind moves ball 12 yd right, aim 15 yd left of hole line. - Safe miss is water 235 yd away, avoid crossing the line. Why: - 3h carries 197 yd. - 19 yd shorter than the pin. - 15 yd left of the hole line. Avoid: water.

**front-six#10 · pipeline-3+tools** (26s; position ok; code's club 5i, said ['5i']; consulted try_club({"club": "4i"}), safer_target({}))  
> Middle of the fairway, 180 left.  
> → **5i** · 10 yd left of the pin · attack 5i to 10 yd left of the pin, aiming left to counteract the crosswind. Keep in mind: - 5i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes ball right, aim 10 yd left of the pin to compensate. - Safe miss is right, avoid bunker 16 yd off the line. Why: - Best target is 10 yd left of the pin. - 5i carries 169 yd with 3 yd to spare. - Wind pushes ball right, aim left to compensate. Avoid: bunker right 16 yd off the line.

**front-six#11 · pipeline-3+tools** (19s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → **5i** · 10 yd left of the pin · attack 5i to 10 yd left of the pin, attack the green with confidence. Keep in mind: - 5i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes right, aim 10 yd left of pin to counteract. - Safe miss is left of green, avoid water across the line. Why: - Best target with 5i. - Saves 0.03 strokes on average. - Wind pushes ball right, aim left to compensate. Avoid: water across the line.
