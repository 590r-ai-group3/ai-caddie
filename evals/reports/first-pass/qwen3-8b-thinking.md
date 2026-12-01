# Caddie design comparison: ollama:qwen3:8b

2026-11-23 15:50 · 14 scenarios, 16 turns per design · num_ctx 16384 · think model default · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 16/16 (100%) | 13/16 (81%) | 14/16 (88%) |
| Right hole + position | 9/12 (75%) | 10/12 (83%) | 10/12 (83%) |
| Club = code's club | 7/12 (58%) | 7/12 (58%) | 7/12 (58%) |
| Club within one | 8/12 (67%) | 7/12 (58%) | 8/12 (67%) |
| All numbers grounded | 15/16 (94%) | 13/13 (100%) | 15/15 (100%) |
| Asks when info missing | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| No club for rules Q | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| Mentions key number | 1/2 (50%) | 2/2 (100%) | 2/2 (100%) |
| Errors | 0 | 0 | 1 |
| Model calls per turn | 1.8 | 1.8 | 2.6 |
| Seconds per turn (mean / p90) | 79.3 / 230.2 | 81.8 / 253.9 | 173.2 / 481.7 |
| Prompt tokens per turn | 2,973 | 1,141 | 1,763 |
| Largest single prompt | 3,123 | 776 | 814 |
| Output tokens per turn | 1,377 | 1,470 | 3,102 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**approach-4-left#0 · single** (64s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9i** to the center of the green.    **Why**:   - **Plays 139 yd**: Uphill (11 ft) and into a **3.7 mph headwind**, reducing distance.   - **Crosswind**: **10.5 mph from the right** (pushes ball left), so aim **right of the pin** to counteract.   - **Hazards**: Left-side bunkers (nearest at 5 yd) demand a safer, more centered approach.   - **Green**: Pin is 150 yd, but the front edge is 133 yd—aim for the center to avoid front/back hazards.    Avoid the left bunkers by staying right of the hole line.

**approach-4-left#1 · single** (57s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → **8i** to the center of the green.    **Why**:   - **Plays 149 yd**: Steeper uphill (13.7 ft) and into a **3.7 mph headwind**, reducing distance.   - **Crosswind**: **10.5 mph from the right** (pushes ball left), so aim **right of the pin** to counteract.   - **Hazards**: Left-side bunkers (nearest at 5.5 yd) demand a safer, more centered approach.   - **Green**: Pin is 160 yd, but the front edge is 143 yd—aim for the center to avoid front/back hazards.    Avoid the left bunkers by staying right of the hole line.

**approach-4-left#0 · pipeline-2** (72s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Hit the 9i to the best target, 12 yd right of the pin. The wind pushes left, so aiming right compensates, and the 9i saves 0.04 strokes on average.

**approach-4-left#1 · pipeline-2** (254s; position ok; code's club 8i, said none)  
> Actually I'm 10 yards further back.  
> → (no reply)

**approach-4-left#0 · pipeline-3** (132s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → 9i to 12 yd right of the pin. Best target saves 0.04 strokes, aim right counters 10 mph crosswind, avoids left hazards. Risk is crosswind.

**approach-4-left#1 · pipeline-3** (670s; position ok; code's club 8i, said none)  
> Actually I'm 10 yards further back.  
> → (no reply)

**par3-5#0 · single** (19s; position WRONG; code's club 5i, said none)  
> What should I hit on 5?  
> → To determine the best club for hole 5, I need to know where the ball is. Are you on the tee, or have you hit your first shot yet? If you're on the tee, I'll need the hole's yardage and hazards to suggest the right club.

**par3-5#0 · pipeline-2** (19s; position WRONG; code's club 5i, said none)  
> What should I hit on 5?  
> → Where's the ball on 5: on the tee, or how far from the pin?

**par3-5#0 · pipeline-3** (19s; position WRONG; code's club 5i, said none)  
> What should I hit on 5?  
> → Where's the ball on 5: on the tee, or how far from the pin?

**par3-15#0 · single** (156s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → **9i**   Aim for the center of the green (137.4 yards). The headwind (11.1 mph) and slight downhill slope will reduce carry, so the 9i’s 136-yard carry is safe. Bunkers lurk left (103.8 yards) and right (129.4 yards), so avoid the edges. The pin is slightly back, so a centered approach will give you the best chance.

**par3-15#0 · pipeline-2** (32s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9i. The 9i carries 136 yards, which is 0 yards to spare when targeting 3 yards left of the pin, accounting for elevation and wind.

**par3-15#0 · pipeline-3** (65s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9i. The 9i carries 136, 1 yard short of the 137-yard play, and the best target is 3 yards left.

**tee-7#0 · single** (86s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → The 7th is a par-4 with a 350-yard target (white tees). The green is 350 yards, but the hole line is 428 yards—so the fairway bends left. Aim for the center of the green, but avoid the right bunker (215 yards from the tee). The uphill slope (17 ft) and wind (unknown) will affect distance.   **Club**: Driver or 3-wood (depending on form).   **Target**: Left of the pin to stay clear of the right bunker.   **Why**: The bunker is 215 yards from the tee, so aiming right would risk it. The uphill slope adds 5-10 yards, so a 3-wood might be safer if the driver is too long.    Check wind conditions for precise adjustments.

**tee-7#0 · pipeline-2** (48s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver to 254 yd, 9 yd right of the hole line. Elevation and wind shorten the shot, and the target avoids the bunker while maximizing fairway chances.

**tee-7#0 · pipeline-3** (136s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver to 9 yd right of the hole line. Wind moves the ball 16 yd left, so aim right. Bunker is 215-230 yd away, target is beyond—attack the green.

**tee-14#0 · single** (61s; position ok; code's club Driver, said none)  
> What's the play off the tee on 14? It's a short one.  
> → The tee shot on 14 is a par 4 with a measured 258.8 yards to the pin (white tees). It plays slightly uphill (11.6 ft) with a left dogleg (24.6° turn at 145.9 yards from the tee). The key hazard is a cross-fairway bunker from 230–247 yards, so avoid hitting right of the hole line. Aim for the center of the green, but adjust left slightly to account for the dogleg. A 3-wood or hybrid is likely best, depending on your swing.

**tee-14#0 · pipeline-2** (80s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver to about 259 yd, 9 yd left of the hole line. Elevation and wind shorten the shot by 27 yd, making it playable with the driver.

**tee-14#0 · pipeline-3** (299s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver to just left of the pin. Wind helps 9 mph, and the best target is there. Risk the bunker if you miss.

**approach-12-rough#0 · single** (62s; position ok; code's club 9i, said ['9i']; ungrounded [3.0])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9i** to the center of the green, aiming **3 yards left** of the pin to counteract the crosswind.    **Why**:   - **Crosswind** (-5.5 mph) pushes the ball left, so aiming slightly left of the pin keeps it on the green.   - **Water hazard** (right side) is 11.0 yards lateral from the green’s edge—avoid it by staying left.   - **9i** carries 136 yards (1.8 yards short of the pin), but the crosswind reduces distance by 13.2 yards (plays ~137.8 yards). Aiming left ensures the ball lands near the center, avoiding bunkers and water.    If the wind shifts, adjust aim accordingly.

**approach-12-rough#0 · pipeline-2** (50s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → 9i to 7 yd right of the pin. Wind pushes left, so aim slightly right to compensate. The target’s distance (136 yd) matches the 9i’s carry, and the 15 yd right of the line gives room to work the ball left.

**approach-12-rough#0 · pipeline-3** (482s; position ok; code's club 9i, said none; error: LLMError: model returned invalid JSON: '')  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Sorry, I didn't catch that. Can you say it again with the hole and distance?

**club-check-1#0 · single** (51s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → **7 iron** to the center of the green. The plays-like distance is **155.4 yards** (uphill and into a **2.9 mph headwind**, with a **10.7 mph crosswind pushing right**). The 7 iron’s carry is **154 yards**, so you’ll need a precise swing to reach the pin—aim **left slightly** to counteract the crosswind. Avoid the left and right bunkers (fronts at 38.6/78.6 yards). If you’re short, you’ll still have a good chance to save par.

**club-check-1#0 · pipeline-2** (288s; position ok; code's club 6i, said none)  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → (no reply)

**club-check-1#0 · pipeline-3** (162s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → 7i to 13 yd left of the pin. Wind +5 yd and elevation -2 yd help carry the ball. Bunkers on the right demand a left aim.

**hole-16-then-approach#0 · single** (79s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Tee shot on 16: **Driver or 3-wood**. Aim **left of the hole line** (toward the dogleg corner) to avoid the crossing bunker (238–255 yd) and set up for the green. The green is **downhill** (26 ft drop), so a lower trajectory will help. The pin is near the front of the green (291 yd), but the hazard search yardage (266 yd) suggests the bunker is within reach of longer hitters. Avoid the bunker—aim for the fairway’s left side to stay safe.   **Why**: The dogleg left and bunker force a safer line, while the downhill slope aids roll. A driver offers more distance to bypass the hazard, but a 3-wood provides better control if the fairway is tight.

**hole-16-then-approach#1 · single** (236s; position WRONG; code's club PW, said none)  
> Found the fairway. I've got 120 left.  
> →  [cut off: reply hit the length limit]

**hole-16-then-approach#0 · pipeline-2** (45s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver to about 241 yd, 8 yd right of the hole line. Elevation and wind shorten the distance, making the target reachable. Avoid the bunker by aiming right, saving strokes on average.

**hole-16-then-approach#1 · pipeline-2** (34s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW to the pin. Wind pushes left, but the PW’s 121-yard carry gives 1 yard of margin.

**hole-16-then-approach#0 · pipeline-3** (369s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver to 241 yd, 8 yd right of the hole line. Wind +25 yd into you shortens the shot, and the bunker’s within 238-255 yd demands precision. Attack the target with confidence.

**hole-16-then-approach#1 · pipeline-3** (65s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW to the pin. Wind adds 12 yd into you, and the right bunker is 11 yd off the line. Attack the pin with confidence.

**par5-10-second#0 · single** (60s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver plays 233 yards (uphill, into wind). The pin is out of reach — aim for the green’s center (249.6 yards), avoiding the crossing water hazard. Lay up with a 3-wood or 5-iron to the green’s front (234.6 yards). Wind pushes right, so aim left of the hole line.

**par5-10-second#0 · pipeline-2** (244s; position ok; code's club Driver, said none)  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → (no reply)

**par5-10-second#0 · pipeline-3** (234s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver to 35 yd right of the hole line. Crosswind pushes left, so aim right to compensate. Water is 210-266 yd away—stay clear.

**approach-3-short#0 · single** (230s; position WRONG; code's club SW, said none)  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> →  [cut off: reply hit the length limit]

**approach-3-short#0 · pipeline-2** (66s; position WRONG; code's club SW, said none)  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**approach-3-short#0 · pipeline-3** (65s; position WRONG; code's club SW, said none)  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**no-hole#0 · single** (15s; )  
> I'm 140 out, what do I hit?  
> → To determine the best club, I need the hole number. Could you please specify which hole you're on?

**no-hole#0 · pipeline-2** (12s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3** (13s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**bag-8i#0 · single** (24s; )  
> How far do I carry my 8 iron?  
> → I need to know where the ball is to check your 8 iron carry. Are you on the tee, or do you have a yardage to the pin (and left/right offset)? GPS coordinates would also work.

**bag-8i#0 · pipeline-2** (21s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**bag-8i#0 · pipeline-3** (21s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**rules#0 · single** (27s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → The ball is in a red penalty area (marked by red stakes or lines). Your options are:  1. **Play the ball as it lies** (no penalty, but risk of hitting into the cart path).   2. **Take a one-stroke penalty** and drop within two club-lengths of the nearest point of relief (not in the penalty area).   3. **Take a two-stroke penalty** and drop behind the penalty area (away from the cart path).    The best choice depends on your comfort with the lie and the risk of hitting into the cart path. If the cart path is a hazard, dropping behind might be safer. Let me know if you need help visualizing the drop zones.

**rules#0 · pipeline-2** (12s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**rules#0 · pipeline-3** (11s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**wind#0 · single** (41s; )  
> What's the wind doing right now?  
> → The wind is coming from true bearing 200° (southeast) at 11.2 mph with gusts up to 17.9 mph. For shots facing the hole, this is a crosswind from the right (pushing the ball left) with increasing strength. The shot tool will calculate exact headwind/crosswind for specific positions.

**wind#0 · pipeline-2** (31s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from 200 degrees true.

**wind#0 · pipeline-3** (30s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from 200 degrees true.
