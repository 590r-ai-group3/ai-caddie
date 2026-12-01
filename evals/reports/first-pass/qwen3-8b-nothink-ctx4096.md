# Caddie design comparison: ollama:qwen3:8b

2026-11-23 14:03 · 14 scenarios, 16 turns per design · num_ctx 4096 · think off · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) |
| Right hole + position | 10/12 (83%) | 11/12 (92%) | 11/12 (92%) |
| Club = code's club | 6/12 (50%) | 11/12 (92%) | 11/12 (92%) |
| Club within one | 7/12 (58%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 15/16 (94%) | 16/16 (100%) | 16/16 (100%) |
| Asks when info missing | 0/1 (0%) | 1/1 (100%) | 1/1 (100%) |
| No club for rules Q | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| Mentions key number | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 1.9 | 1.9 | 2.6 |
| Seconds per turn (mean / p90) | 11.0 / 17.5 | 7.1 / 11.4 | 13.3 / 18.9 |
| Prompt tokens per turn | 3,331 | 1,219 | 1,820 |
| Largest single prompt | 3,052 | 782 | 867 |
| Output tokens per turn | 127 | 77 | 161 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**approach-4-left#0 · single** (21s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → 9i to the pin, plays 139: uphill and into the wind. Aim straight, but avoid the left bunkers. The green is fronted by a bunker at 44 yards, so keep the ball low. If you miss right, you'll be in the fairway; if you miss left, you'll be in the left bunkers. Stay focused on the pin.

**approach-4-left#1 · single** (15s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → 8i to the pin, plays 149: uphill and into the wind. Aim straight, but avoid the left bunkers. The green is fronted by a bunker at 54 yards, so keep the ball low. If you miss right, you'll be in the fairway; if you miss left, you'll be in the left bunkers. Stay focused on the pin.

**approach-4-left#0 · pipeline-2** (12s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Best target is 12 yd right of the pin with the 9i. The wind pushes the ball left, so aiming right compensates and saves 0.04 strokes on average.

**approach-4-left#1 · pipeline-2** (11s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Club: 8i. Target: 10 yd right of the pin. The wind pushes left, and the aim allows for that. The best target stays 10 yd right.

**approach-4-left#0 · pipeline-3** (17s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → 9i to 12 yd right of the pin. Wind helps by -2 yd, and the aim allows for the wind moving the ball 10 yd left. Attack the green.

**approach-4-left#1 · pipeline-3** (16s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Club is 8i, target is 10 yd right of the pin. Wind helps 3 mph, elevation is +4 yd. Risk is bunker left.

**par3-5#0 · single** (8s; position ok; code's club 5i, said none)  
> What should I hit on 5?  
> → I recommend hitting a 3-wood or hybrid on the 5th hole. The hole plays 176 yards to the pin, with a slight downhill slope from the tee. The fairway is straight, and there are bunkers on both the left and right sides, so aim for the center of the fairway to avoid the hazards. The green is slightly elevated, so you'll want to hit a bit higher than usual.

**par3-5#0 · pipeline-2** (7s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Best target is 12 yd left of the pin with the 5i. The 5i carries 169 yd, leaving 4 yd to spare, and the aim accounts for wind moving the ball right.

**par3-5#0 · pipeline-3** (16s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Hit the 5i to the target 12 yd left of the pin. The 5i carries 169 yd with 4 yd to spare, and the wind is +8 yd into you. Attack the pin with confidence.

**par3-15#0 · single** (9s; position WRONG; code's club 9i, said ['7i'])  
> On the tee at 15, what's the club?  
> → The club is a 7 iron. The shot plays 155.8 yards, with a headwind of 11.1 mph and a slight crosswind pushing right. The green is straight ahead, and the bunkers are on the left and right sides. Aim for the pin, but be cautious of the bunkers.

**par3-15#0 · pipeline-2** (7s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9i. The 9i carries 136 yd, which is 0 yd to spare for the target 3 yd left of the pin.

**par3-15#0 · pipeline-3** (15s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9i. Club for the pin distance: 9i (carry 136). Club for the target: 9i (carry 136).

**tee-7#0 · single** (8s; position ok; code's club Driver, said none)  
> How should I play 7 off the tee?  
> → I recommend playing a 3-wood or hybrid off the tee. Aim for the center of the green, targeting the pin. The hole is a straight par 4 with a slight uphill slope from the tee to the green. There's a bunker on the right side, so avoid aiming too far right. The green is slightly elevated, so you'll need to account for that in your shot. Keep your focus on the center of the green to set up a good approach.

**tee-7#0 · pipeline-2** (7s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver to about 254 yd, 9 yd right of the hole line. The wind helps and elevation shortens the shot, making it the best target.

**tee-7#0 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver to the best target, 254 yd, 9 yd right of the hole line. Wind helps 3 mph, moving the ball 16 yd left. Elevation is +4 yd uphill. Attack the green, the bunker is 215 to 230 yd away.

**tee-14#0 · single** (17s; position ok; code's club Driver, said none; ungrounded [68.0])  
> What's the play off the tee on 14? It's a short one.  
> → The tee shot on 14 is a short par 4. The hole is 268 yards from the white tee, with the pin at 258.8 yards. The hole line is 326.9 yards, so the green is about 68 yards short of the hole line. There's a left dogleg with a turn of 24.6 degrees, 145.9 yards from the tee, and the corner is 118.3 yards from the green.  The green is positioned with the front at 249.6 yards, back at 270.1 yards, and center at 258.8 yards. The pin is at the center of the green. There's a bunker that crosses the fairway, with the front at 230.0 yards and the back at 247.9 yards from the tee. The nearest lateral is 0.0 yards, meaning it's very close to the fairway.  Given the short hole and the bunker, a safe play is to aim for the center of the green with a mid-iron or hybrid. This avoids the bunker and positions the ball for a good approach. The green is relatively flat, so you can aim for the pin with confidence.

**tee-14#0 · pipeline-2** (7s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver to about 259 yd, 9 yd left of the hole line. The wind helps and elevation shortens the shot by 27 yd.

**tee-14#0 · pipeline-3** (19s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver to the best target, 9 yd left of the hole line. Wind is helping 9 mph, moving the ball 10 yd right. Elevation shortens the shot by 27 yd. Attack the green.

**approach-12-rough#0 · single** (10s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → 9i to the pin, plays 138: into the wind and crosswind right. Aim for the center of the green, avoid the right bunker. The crosswind will push the ball right, so aim slightly left of the pin to compensate.

**approach-12-rough#0 · pipeline-2** (8s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Best target is 7 yd right of the pin with the 9i. The wind pushes the ball left, so aim right to compensate.

**approach-12-rough#0 · pipeline-3** (18s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → You’re 135 to the pin, 15 yd right of the line. Best target is 7 yd right of the pin with the 9i. Wind pushes left, aim right to compensate. Carry matches 9i. Risk is water on the right.

**club-check-1#0 · single** (12s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → You can get to the green with a 7 iron. The shot plays 155 yards with a slight downhill and into the wind. The 7 iron has a carry of 154 yards, so you're within range. Aim for the center of the green, avoiding the bunkers on the left and right. The crosswind is 10.7 mph, so be mindful of the ball's direction.

**club-check-1#0 · pipeline-2** (9s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → You're 165 yd to the pin. The 7i carries 154 yd, 1 yd short. Aim 13 yd left of the pin to account for the wind and save strokes.

**club-check-1#0 · pipeline-3** (19s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → 7i to 13 yd left of the pin. The 7i carries 154, 1 yd short of the pin distance. Aim left to counter the crosswind pushing right. Risk the bunker on the right.

**hole-16-then-approach#0 · single** (7s; position ok; code's club Driver, said none)  
> Teeing off on 16, what's the play?  
> → Tee shot on 16: play 255 (plays-like 305). Aim left of the hole line, avoiding the bunker that crosses the fairway. The hole is a dogleg left, so aim for the corner to set up a shorter approach. The green is slightly downhill, so aim for the front to avoid the back hazards.

**hole-16-then-approach#1 · single** (11s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW, aim for the pin. The green is slightly downhill, so aim for the front to avoid the back bunkers. The crosswind is from the right, so aim slightly left to compensate. The bunker crosses the fairway, so avoid it by aiming for the center.

**hole-16-then-approach#0 · pipeline-2** (7s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver to about 241 yd, 8 yd right of the hole line. The wind and elevation make it play shorter, and the target avoids the bunker.

**hole-16-then-approach#1 · pipeline-2** (10s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW to the pin. The wind pushes left, but the carry matches the distance.

**hole-16-then-approach#0 · pipeline-3** (18s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver to the best target, 8 yd right of the hole line. The shot plays like 234 yd with wind helping 25 yd into you and elevation aiding 11 yd downhill. Attack the green, avoid the bunker across the line.

**hole-16-then-approach#1 · pipeline-3** (15s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW to the pin. The wind is helping you 12 yd into you, and the PW carries 121 yd. Aim straight with a slight left adjustment for the crosswind.

**par5-10-second#0 · single** (10s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → The shot plays 233 yards with a headwind of 5.7 mph and a crosswind of 9.5 mph from the right. A driver is the suggested club, but it's out of range for the pin. You should lay up to a safe distance, avoiding the water hazard on the right. Aim for the center of the green, and consider a 3-wood or hybrid for a safer approach.

**par5-10-second#0 · pipeline-2** (8s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver to about 250 yd, 35 yd right of the hole line. The wind helps and the target plays shorter, giving a better chance than aiming straight down the hole line.

**par5-10-second#0 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver to the best target, 35 yd right of the hole line. Wind helps -6 yd, elevation adds 17 yd uphill. The water is 210 to 266 yd away—stay focused and attack.

**approach-3-short#0 · single** (10s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → I recommend using a sand wedge (SW) with a target slightly left of the pin, aiming for the front part of the green. The shot plays 86 yards with a headwind of 8.3 mph and a crosswind pushing the ball right. The bunker is on the right side, so avoiding it is key. A safe miss would be to the left, where the green is more forgiving.

**approach-3-short#0 · pipeline-2** (7s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → SW to 5 yd right of the pin. The wind helps and the elevation gives extra carry.

**approach-3-short#0 · pipeline-3** (15s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → SW to 5 yd right of the pin. Wind helps 4 yd, elevation helps 2 yd. Attack the green, the bunker is a risk.

**no-hole#0 · single** (10s; )  
> I'm 140 out, what do I hit?  
> → Hit a 9 iron to the pin. The shot plays 135 yards with a slight uphill and into the wind. Aim for the center of the green, avoiding the water hazard that crosses the fairway. The bunkers on the right are a risk if you miss right.

**no-hole#0 · pipeline-2** (3s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3** (3s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**bag-8i#0 · single** (9s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards. The shot plays like 140 yards with a slight uphill and into the wind. Aim for the center of the green, avoiding the water hazard on the left and the bunkers on the right.

**bag-8i#0 · pipeline-2** (4s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**bag-8i#0 · pipeline-3** (3s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**rules#0 · single** (16s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → When your ball is in a red penalty area, you have a few options under the rules of golf:  1. **Play the ball as it lies**: You can choose to play the ball from where it is, but you must take a one-stroke penalty. This is often the best option if you can make a reasonable shot from the penalty area.  2. **Take a drop in the penalty area**: You can drop the ball within one club length of where it lies, no closer to the hole, and take a one-stroke penalty. This is useful if you can get a better lie or a more favorable shot.  3. **Take a drop outside the penalty area**: You can drop the ball outside the penalty area, but you must drop it at least two club lengths away from the nearest point of relief (the edge of the penalty area). This is a two-stroke penalty.  4. **Retake the shot from the tee**: If you're on the first tee and the penalty area is near the tee, you can retake the shot from the tee with a one-stroke penalty.  Since you mentioned the ball is next to a cart path, you might want to consider the nearest point of relief and the options for dropping. If you're unsure, I can help you determine the best option based on your position. Would you like to provide more details about where the ball is located?

**rules#0 · pipeline-2** (2s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**rules#0 · pipeline-3** (2s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**wind#0 · single** (5s; )  
> What's the wind doing right now?  
> → The wind is coming from the southwest (true bearing 200°), with a speed of 11.2 mph and gusts up to 17.9 mph. It's a crosswind pushing the ball to the right.

**wind#0 · pipeline-2** (4s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.

**wind#0 · pipeline-3** (4s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.
