# Caddie design comparison: ollama:qwen3:8b

2026-12-01 21:18 · 14 scenarios, 16 turns per design · num_ctx 16384 · think off · frozen weather

| | pipeline-2 | pipeline-2+tools | pipeline-3 | pipeline-3+tools |
|---|---|---|---|---|
| Answered | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) |
| Right hole + position | 11/12 (92%) | 11/12 (92%) | 11/12 (92%) | 11/12 (92%) |
| Club = code's club | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Club within one | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) |
| Asks when info missing | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| No club for rules Q | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| Mentions key number | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| Errors | 0 | 0 | 0 | 0 |
| Model calls per turn | 1.9 | 3.3 | 2.6 | 4.1 |
| Seconds per turn (mean / p90) | 10.5 / 14.4 | 16.1 / 24.9 | 13.2 / 19.6 | 16.8 / 25.2 |
| Prompt tokens per turn | 1,988 | 3,747 | 2,627 | 4,398 |
| Largest single prompt | 1,265 | 1,376 | 1,265 | 1,330 |
| Output tokens per turn | 163 | 249 | 192 | 241 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Consult tool calls (turns using them) | 0 (0) | 18 (11) | 0 (0) | 20 (11) |

## Replies

**approach-4-left#0 · pipeline-2** (13s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9i** · 15 yards right of the pin · attack Hit 9i to 15 yards right of the pin. Keep in mind: - Wind pushes ball left 14 yd. - Safe miss is left bunker. - Maintain tempo for 9i carry. Why: - Saves 0.06 strokes. - Wind helps 3 mph. - Carry 136. Avoid: Bunker left 44-61 yd away.

**approach-4-left#1 · pipeline-2** (12s; position ok; code's club 7i, said ['7i'])  
> Actually I'm 10 yards further back.  
> → **7i** · 13 yd right of the pin · attack 7i to 13 yd right of the pin. Keep in mind: - Wind pushes ball left 13 yd. - Safe miss is left bunker. - Maintain tempo and ball position. Why: - Saves 0.06 strokes. - Wind pushes left. - Carry 154 yd. Avoid: Bunker left 1 yd off the line.

**approach-4-left#0 · pipeline-2+tools** (17s; position ok; code's club 9i, said ['9i']; consulted try_club({"club": "8i"}), safer_target({}))  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9i** · 15 yards right of the pin · attack Hit 9i to 15 yards right of the pin. Keep in mind: - Wind pushes ball left 14 yd. - Safe miss is left bunker. - Maintain tempo for 9i carry. Why: - Saves 0.06 strokes. - Wind helps 3 mph. - Carry 136. Avoid: Bunker left 44-61 yd away.

**approach-4-left#1 · pipeline-2+tools** (22s; position ok; code's club 7i, said ['7i']; consulted try_club({"club": "7i"}))  
> Actually I'm 10 yards further back.  
> → **7i** · 13 yd right of the pin · attack 7i to 13 yd right of the pin. Keep in mind: - wind pushes ball left 13 yd. - safe miss is left of the green. - elevation +6 yd uphill. Why: - 160 yd to the pin. - 13 yd left of the hole line. - 10 yd further back. Avoid: bunker left 1 yd off the line.

**approach-4-left#0 · pipeline-3** (14s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9i** · 15 yd right of the pin · attack 9i to 15 yd right of the pin, confident swing with wind help. Keep in mind: - 9i tempo, focus on ball position slightly left of center. - Safe miss is left, wind pushes ball left 14 yd. - Bunker left 44-61 yd away, avoid crossing the line. Why: - Best target is 15 yd right of the pin. - Wind helps 3 mph. - Saves 0.06 strokes on average. Avoid: Bunker left, 44 to 61 yd away.

**approach-4-left#1 · pipeline-3** (15s; position ok; code's club 7i, said ['7i'])  
> Actually I'm 10 yards further back.  
> → **7i** · 13 yd right of the pin · attack 7i to 13 yd right of the pin, attack with confidence. Keep in mind: - 7i tempo: smooth, controlled, focus on strike. - Wind pushes left 13 yd, aim 13 yd right of pin. - Safe miss is left, avoid bunker left 1 yd off line. Why: - Best target is 13 yd right of the pin with the 7i. - The 7i carries 154 yd, 3 yd to spare. - Wind helps 3 mph, pushing the ball left. Avoid: bunker left.

**approach-4-left#0 · pipeline-3+tools** (20s; position ok; code's club 9i, said ['9i']; consulted safer_target({}), try_club({"club": "8i"}))  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9i** · 15 yards right of the pin · attack 9i to 15 yards right of the pin with confidence. Keep in mind: - Swing tempo: smooth and controlled for 9i carry. - Wind pushes left, aim 15 yards right of pin. - Safe miss is left bunker, avoid crossing the line. Why: - Best target is 15 yards right of the pin. - Wind helps 3 mph. - Carry 136 yards with 9i. Avoid: bunker left 1 yard off the line.

**approach-4-left#1 · pipeline-3+tools** (21s; position ok; code's club 7i, said ['7i']; consulted try_club({"club": "7i"}), safer_target({}))  
> Actually I'm 10 yards further back.  
> → **7i** · 13 yd right of the pin · attack 7i to 13 yd right of the pin, confident swing with the wind helping. Keep in mind: - 7i tempo, keep hands ahead, aim 13 yd right of the pin. - Wind pushes left, aim 13 yd right to counteract. - Safe miss is left, avoid bunkers left with 7i. Why: - Best target is 13 yd right of the pin. - 7i carries 154 yd. - 13 yd right of the pin is 151 yd. Avoid: bunker left.

**par3-5#0 · pipeline-2** (12s; position ok; code's club 6i, said ['6i'])  
> What should I hit on 5?  
> → **6i** · 12 yd left of the pin · attack Hit 6i to 12 yd left of the pin. Keep in mind: - Wind pushes ball right 11 yd. - Safe miss is left of green. - Ball flight will be slightly lower. Why: - 16 yd shorter than actual. - wind +3 yd into you. - elevation -4 yd downhill. Avoid: right of the green.

**par3-5#0 · pipeline-2+tools** (25s; position ok; code's club 6i, said ['6i']; consulted try_club({"club": "7i"}), safer_target({}))  
> What should I hit on 5?  
> → **6i** · 12 yd left of the pin · attack Hit 6i to 12 yd left of the pin. Keep in mind: - Wind pushes ball right 11 yd. - Safe miss is left of the green. - Use 6i with 2 yd to spare. Why: - 16 yd shorter than actual. - 5 mph wind into you. - 11 yd right wind push. Avoid: bunker on the right.

**par3-5#0 · pipeline-3** (16s; position ok; code's club 6i, said ['6i'])  
> What should I hit on 5?  
> → **6i** · 12 yd left of the pin · attack 6i to 12 yd left of the pin, aiming left to counteract the crosswind. Keep in mind: - 6i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes right, aim 12 yd left of the pin to compensate. - Safe miss is left of the green, avoid bunker on the right. Why: - Best target is 12 yd left of the pin. - 6i carries 162 yd with 2 yd to spare. - Wind pushes ball right, aim left to compensate. Avoid: bunker.

**par3-5#0 · pipeline-3+tools** (25s; position ok; code's club 6i, said ['6i']; consulted try_club({"club": "5i"}), safer_target({}))  
> What should I hit on 5?  
> → **6i** · 12 yd left of the pin · attack 6i to 12 yd left of the pin for confidence. Keep in mind: - 6i tempo, focus on smooth swing with slight left aim. - Wind pushes right, aim left to counteract 11 yd drift. - Safe miss is right of target, avoid bunker on the right. Why: - Best target is 12 yd left of the pin. - Saves 0.03 strokes on average. - Wind pushes ball right, aim left to compensate. Avoid: bunker.

**par3-15#0 · pipeline-2** (13s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → **9i** · at the pin · attack Hit 9i to the pin. Keep in mind: - Wind pushes ball right 1 yd. - Elevation helps carry. - Safe miss is left of green. Why: - 138 yd actual. - 133 yd plays. - 9i carry 136. Avoid: right of the green.

**par3-15#0 · pipeline-2+tools** (13s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → **9i** · at the pin · attack Hit 9i to the pin. Keep in mind: - Wind pushes ball right 1 yd. - Elevation helps carry. - Safe miss is left of green. Why: - 138 yd actual. - 133 yd plays. - 9i carry 136. Avoid: right of the green.

**par3-15#0 · pipeline-3** (18s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → **9i** · at the pin · attack 9i to the pin with confidence, aiming straight with a 1 yd right wind adjustment. Keep in mind: - 9i tempo: smooth, controlled swing with a slight upper body tilt. - wind pushes ball right, aim 1 yd left of pin to compensate. - safe miss is left, avoid bunker on right with 131-141 yd line. Why: - 138 yd actual. - 133 yd plays like. - 9i carry 136. Avoid: bunker.

**par3-15#0 · pipeline-3+tools** (15s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → **9i** · at the pin · attack 9i to the pin with confidence, aiming straight with a 1 yd right wind adjustment. Keep in mind: - 9i tempo: smooth, controlled swing with a slight upper body tilt. - wind pushes ball right, aim 1 yd left of pin to compensate. - safe miss is left, avoid bunker on right with 131-141 yd line. Why: - 138 yd actual. - 133 yd plays like. - 9i carry 136. Avoid: bunker.

**tee-7#0 · pipeline-2** (13s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → **Driver** · straight down the hole line · attack Driver straight down the hole line. Keep in mind: - wind moves ball 12 yd left. - safe miss is right of fairway. - elevation adds 4 yd to carry. Why: - 248 yd actual. - 15 yd shorter than card. - wind helps 3 mph. Avoid: water 33 yd off the line.

**tee-7#0 · pipeline-2+tools** (21s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "3w"}), safer_target({}))  
> How should I play 7 off the tee?  
> → **Driver** · straight down the hole line · attack Driver straight down the hole line. Keep in mind: - Wind moves ball 12 yd left. - Elevation +4 yd uphill. - Safe miss is right of fairway. Why: - 248 yd actual. - 233 yd plays. - 15 yd shorter. Avoid: water 33 yd off the line.

**tee-7#0 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → **Driver** · straight down the hole line · attack Driver straight down the hole line, confident swing with wind helping. Keep in mind: - Tempo: smooth, controlled swing for accuracy. - Wind: 3 mph helping, aim 12 yd left for ball flight. - Safe miss: right side of fairway, avoid water 33 yd off the line. Why: - Best target is straight down the hole line. - Wind helps 3 mph. - Elevation is +4 yd (7 ft uphill). Avoid: water right, 33 yd off the line.

**tee-7#0 · pipeline-3+tools** (18s; position ok; code's club Driver, said ['Driver']; consulted safer_target({}), try_club({"club": "Driver"}))  
> How should I play 7 off the tee?  
> → **Driver** · straight down the hole line · attack Driver straight down the hole line, attack with wind helping 3 mph and 7 ft uphill. Keep in mind: - Tempo: smooth, controlled swing to handle elevation and wind. - Safe miss: keep ball left of the line to avoid water right. - Wind: 3 mph helping, aim 12 yd left to counteract movement. Why: - Best target is straight down the hole line. - Wind helps 3 mph. - Elevation plays 7 ft uphill. Avoid: water right.

**tee-14#0 · pipeline-2** (13s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → **Driver** · about 250 yd, 9 yd left of the hole line · attack Driver to about 250 yd, 9 yd left of the hole line. Keep in mind: - wind moves ball 7 yd right. - safe miss is bunker across the line. - elevation +7 yd uphill. Why: - 250 yd actual. - 15 yd shorter. - wind -3 yd. Avoid: bunker across the line.

**tee-14#0 · pipeline-2+tools** (16s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> What's the play off the tee on 14? It's a short one.  
> → **Driver** · about 250 yd, 9 yd left of the hole line · attack Driver to about 250 yd, 9 yd left of the hole line. Keep in mind: - wind moves ball 7 yd right. - safe miss is fairway. - elevation helps carry. Why: - 250 yd actual. - 15 yd shorter. - elevation +7 yd. Avoid: bunker across the line.

**tee-14#0 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → **Driver** · Best target: 9 yd left of the hole line · attack Driver to 9 yd left of the hole line, attack the green with wind helping. Keep in mind: - Driver tempo: smooth, controlled, with a slight upper body tilt. - Wind helps 9 mph, ball will drift 7 yd right. - Safe miss is bunker across the line at 230-248 yd. Why: - 250 yd actual. - 15 yd shorter than the card. - wind -3 yd helping. Avoid: bunker across the line.

**tee-14#0 · pipeline-3+tools** (18s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> What's the play off the tee on 14? It's a short one.  
> → **Driver** · Best target: 9 yd left of the hole line · attack Driver to 9 yd left of the hole line, attack the pin with confidence. Keep in mind: - Driver tempo: smooth and controlled, focus on a slightly left-to-right ball flight. - Wind helps 9 mph, aim 7 yd right to counteract. - Safe miss is bunker across the line at 230-248 yd. Why: - 250 yd actual. - 15 yd shorter than the card. - wind -3 yd helping. Avoid: bunker across the line.

**approach-12-rough#0 · pipeline-2** (12s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9i** · 4 yd right of the pin · attack 9i to 4 yd right of the pin. Keep in mind: - wind pushes ball left 5 yd. - safe miss is left bunker. - aim 4 yd right of pin. Why: - 136 yd to the pin. - wind +8 yd. - crosswind pushes left. Avoid: water 11 yd off the line.

**approach-12-rough#0 · pipeline-2+tools** (17s; position ok; code's club 9i, said ['9i']; consulted try_club({"club": "8i"}), safer_target({}))  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9i** · 4 yd right of the pin · attack Hit 9i to 4 yd right of the pin. Keep in mind: - Wind pushes ball left, aim 5 yd right. - Safe miss is left bunker. - Ball flight will carry 129 yd. Why: - 136 yd to the pin. - wind +8 yd. - crosswind pushes left. Avoid: water 11 yd right.

**approach-12-rough#0 · pipeline-3** (16s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9i** · 4 yd right of the pin · attack 9i to 4 yd right of the pin, attack the green with confidence. Keep in mind: - 9i tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes ball left, aim 5 yd right of target to compensate. - Safe miss is left of green, avoid water right 11 yd off line. Why: - Best target is 4 yd right of the pin with the 9i. - Wind +8 yd into you. - Carry 129 yd with 9i. Avoid: water (yellow penalty area) right, 11 yd off the line.

**approach-12-rough#0 · pipeline-3+tools** (20s; position ok; code's club 9i, said ['9i']; consulted safer_target({}), try_club({"club": "8i"}))  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9i** · 4 yd right of the pin · attack 9i to 4 yd right of the pin, confident swing with the wind helping. Keep in mind: - 9i tempo: smooth, controlled, focus on ball position slightly forward. - Wind pushes ball left, aim 5 yd right of target to compensate. - Safe miss is left into bunker, avoid crossing into yellow penalty area. Why: - Best target is 4 yd right of the pin with the 9i. - Wind +8 yd into you. - Carry 129 yd with 9i. Avoid: bunker.

**club-check-1#0 · pipeline-2** (12s; position ok; code's club 7i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → **7i** · 12 yd left of the pin · attack 7i to 12 yd left of the pin. Keep in mind: - Wind pushes 12 yd right. - Safe miss is left of green. - Ball flight shaped slightly left. Why: - 165 yd to pin. - 151 yd effective. - 7i carries 154 yd. Avoid: water 86 yd away.

**club-check-1#0 · pipeline-2+tools** (23s; position ok; code's club 7i, said ['7i']; consulted try_club({"club": "7i"}))  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → **7i** · 12 yd left of the pin · attack 7i to 12 yd left of the pin. Keep in mind: - wind pushes 12 yd right. - safe miss is left of green. - aim 12 yd left of pin. Why: - 165 yd to pin. - 151 yd effective. - 7i carry 154. Avoid: water 86-126 yd away.

**club-check-1#0 · pipeline-3** (14s; position ok; code's club 7i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → **7i** · 12 yd left of the pin · attack 7i to 12 yd left of the pin, attack with confidence. Keep in mind: - 7i tempo: smooth, controlled swing for accuracy. - wind pushes right 12 yd, aim left to compensate. - safe miss is left of the target, avoid bunker right. Why: - 7i carries 154 yd. - 150 yd play distance. - saves 0.04 strokes on average. Avoid: bunker right 29 yd off the line.

**club-check-1#0 · pipeline-3+tools** (25s; position ok; code's club 7i, said ['7i']; consulted try_club({"club": "7i"}))  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → **7i** · 12 yd left of the pin · attack 7i to 12 yd left of the pin with confidence. 7i carries 154 yd with 3 yd to spare. Keep in mind: - 7i tempo: smooth, controlled swing with a slight upper body tilt. - wind pushes ball right 12 yd, aim 12 yd left of pin to compensate. - safe miss is left of green, avoid bunker right 29 yd off the line. Why: - 7i carries 154 yd with 3 yd to spare. - 165 yd plays like 151 yd. - best target is 12 yd left of the pin. Avoid: bunker right 29 yd off the line.

**hole-16-then-approach#0 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → **Driver** · 9 yd right of the hole line · attack Driver to 9 yd right of the hole line. Keep in mind: - Wind moves ball 1 yd left. - Safe miss is fairway left. - Elevation helps carry distance. Why: - 253 yd actual. - 17 yd shorter due to elevation. - 11 mph wind into you. Avoid: bunker across the line at 238-255 yd.

**hole-16-then-approach#1 · pipeline-2** (11s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → **PW** · 4 yd right of the pin · attack PW to 4 yd right of the pin. Keep in mind: - wind pushes 3 yd left. - safe miss is bunker right. - elevation -1 yd downhill. Why: - 120 yd to the pin. - 117 yd plays. - PW carry 121. Avoid: bunker right 11 yd off the line.

**hole-16-then-approach#0 · pipeline-2+tools** (25s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "3w"}), safer_target({}))  
> Teeing off on 16, what's the play?  
> → **Driver** · about 253 yd, 9 yd right of the hole line · attack Driver to about 253 yd, 9 yd right of the hole line. Keep in mind: - Wind moves ball 1 yd left. - Safe miss is bunker across the line. - Ball flight will be slightly left. Why: - 253 yd actual. - 17 yd shorter. - 24 ft downhill. Avoid: bunker across the line.

**hole-16-then-approach#1 · pipeline-2+tools** (21s; position ok; code's club PW, said ['PW']; consulted try_club({"club": "PW"}))  
> Found the fairway. I've got 120 left.  
> → **PW** · 4 yd right of the pin · attack PW to 4 yd right of the pin. Keep in mind: - Wind pushes ball left, aim right. - Safe miss is bunker right. - Maintain tempo for carry. Why: - Saves 0.01 strokes on average. - Wind pushes ball left. - Carry 121 with 5 yd to spare. Avoid: Bunker 55-70 yd right.

**hole-16-then-approach#0 · pipeline-3** (14s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → **Driver** · 9 yd right of the hole line · attack Driver to 9 yd right of the hole line, attack the pin with confidence. Keep in mind: - Driver tempo: smooth and controlled, focus on ball position slightly forward. - Wind into you +9 yd, aim 1 yd left to compensate. - Safe miss is bunker across the line at 238-255 yd. Why: - Best target is 253 yd actual. - Wind +9 yd into you. - Elevation -9 yd (24 ft downhill). Avoid: bunker across the line.

**hole-16-then-approach#1 · pipeline-3** (17s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → **PW** · 4 yd right of the pin · attack PW to 4 yd right of the pin, confident swing with wind into you. Keep in mind: - PW tempo: smooth, controlled, focus on strike. - Wind pushes left, aim 3 yd right of pin. - Safe miss is right of green, avoid bunker right. Why: - PW carries 121 yd. - 120 yd to the pin. - wind +10 yd into you. Avoid: bunker right.

**hole-16-then-approach#0 · pipeline-3+tools** (25s; position ok; code's club Driver, said ['Driver']; consulted try_club({"club": "Driver"}), safer_target({}))  
> Teeing off on 16, what's the play?  
> → **Driver** · Best target: 9 yd right of the hole line · attack Driver to best target: 9 yd right of the hole line. Play is attack with confidence. Keep in mind: - Driver tempo: smooth and controlled, focus on ball position slightly forward. - Wind into you +9 yd, aim 1 yd left to counteract. - Safe miss is bunker at 238-255 yd, avoid crossing the line. Why: - Driver plays like 235 yd (17 yd shorter). - Wind +9 yd (11 mph into you). - Elevation -9 yd (24 ft downhill). Avoid: bunker.

**hole-16-then-approach#1 · pipeline-3+tools** (19s; position ok; code's club PW, said ['PW']; consulted try_club({"club": "9i"}), safer_target({}))  
> Found the fairway. I've got 120 left.  
> → **PW** · 4 yd right of the pin · attack PW to 4 yd right of the pin, confident swing with the wind helping. Keep in mind: - PW tempo: smooth, controlled, with a slight upper body tilt. - Wind pushes left, aim 3 yd right of pin to counter. - Safe miss is right of green, avoid bunker right. Why: - PW carries 121 yd. - 120 yd to the pin. - 117 yd actual. Avoid: bunker.

**par5-10-second#0 · pipeline-2** (14s; position ok; code's club 3w, said ['3w'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line. Keep in mind: - wind pushes ball 9 yd left. - safe miss is right of the green. - aim 15 yd right of the hole line. Why: - 250 yd actual. - elevation +17 yd. - wind -2 yd. Avoid: water 5%.

**par5-10-second#0 · pipeline-2+tools** (26s; position ok; code's club 3w, said ['3w']; consulted try_club({"club": "3w"}))  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line. Keep in mind: - wind pushes ball 9 yd left. - safe miss is right of the green. - aim 15 yd right of the hole line. Why: - 250 yd actual. - elevation +17 yd. - wind -2 yd. Avoid: water 5%.

**par5-10-second#0 · pipeline-3** (20s; position ok; code's club 3w, said ['3w'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → **3w** · 15 yd right of the hole line · attack 3w to 15 yd right of the hole line, with 2 yd to spare. Keep in mind: - 3w tempo: smooth, controlled, with a slight upper body tilt. - Wind pushes left 9 yd, aim 9 yd right of target. - Safe miss is right of bunker, avoid water left of line. Why: - Best target is 3w to about 216 yd. - Club for the target is 3w (carry 215). - 2 yd to spare. Avoid: water (yellow penalty area).

**par5-10-second#0 · pipeline-3+tools** (24s; position ok; code's club 3w, said ['3w']; consulted try_club({"club": "3w"}), safer_target({}))  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → **3w** · 3w to about 216 yd, 15 yd right of the hole line · attack 3w to about 216 yd, 15 yd right of the hole line. Club is best for distance and wind. Keep in mind: - Swing with a smooth tempo, focus on a slightly left-to-right ball flight. - Keep the ball position slightly forward in your stance for more carry. - Wind is helping slightly, but crosswind pushes left—aim right of the target. Why: - 250 yd actual, plays like 249 yd (1 yd shorter). - wind -1 yd (5 mph helping). Avoid: bunker: right, 17 yd off the line, 21 to 39 yd away.

**approach-3-short#0 · pipeline-2** (15s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → **SW** · 5 yd right of the pin · attack SW to 5 yd right of the pin. Keep in mind: - wind pushes left 5 yd. - safe miss is left of green. - aim 5 yd right of pin. Why: - 96 yd to pin. - wind helps 8 mph. - elevation uphill 3 yd. Avoid: bunker 10 yd right.

**approach-3-short#0 · pipeline-2+tools** (16s; position WRONG; code's club SW, said ['SW']; consulted try_club({"club": "SW"}), safer_target({}))  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → **SW** · 5 yd right of the pin · attack SW to 5 yd right of the pin. Keep in mind: - wind pushes ball left 5 yd. - safe miss is left of the green. - aim 5 yd right of the pin. Why: - 96 yd to the pin. - elevation +3 yd. - wind -1 yd. Avoid: bunker 10 yd right.

**approach-3-short#0 · pipeline-3** (20s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → **SW** · 5 yd right of the pin · attack SW to 5 yd right of the pin, attack the green with confidence. Keep in mind: - SW tempo: smooth, controlled swing with a slight upper body tilt. - Wind pushes left 5 yd, aim 5 yd right of pin to compensate. - Safe miss is left of green, avoid bunker right 78-86 yd away. Why: - Best target is 5 yd right of the pin. - SW club carries 84 yd. - Wind helps 8 mph. Avoid: bunker.

**approach-3-short#0 · pipeline-3+tools** (25s; position WRONG; code's club SW, said ['SW']; consulted safer_target({}))  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → **SW** · 5 yd right of the pin · attack SW to 5 yd right of the pin, confident swing with wind help. Keep in mind: - SW tempo: smooth, controlled, focus on ball position slightly right of center. - Wind pushes left, aim 5 yd right to counteract. - Safe miss is left, avoid bunker right 10 yd off the line. Why: - Best target is 5 yd right of the pin. - SW club carries 84 yd. - Wind helps 8 mph. Avoid: bunker.

**no-hole#0 · pipeline-2** (3s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-2+tools** (4s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3** (3s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3+tools** (3s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**bag-8i#0 · pipeline-2** (5s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**bag-8i#0 · pipeline-2+tools** (4s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**bag-8i#0 · pipeline-3** (4s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**bag-8i#0 · pipeline-3+tools** (4s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**rules#0 · pipeline-2** (3s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → The Rules official isn't available: the caddie was started without one (--rules-model none).

**rules#0 · pipeline-2+tools** (3s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → The Rules official isn't available: the caddie was started without one (--rules-model none).

**rules#0 · pipeline-3** (3s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → The Rules official isn't available: the caddie was started without one (--rules-model none).

**rules#0 · pipeline-3+tools** (3s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → The Rules official isn't available: the caddie was started without one (--rules-model none).

**wind#0 · pipeline-2** (5s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.

**wind#0 · pipeline-2+tools** (4s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.

**wind#0 · pipeline-3** (4s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.

**wind#0 · pipeline-3+tools** (4s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.
