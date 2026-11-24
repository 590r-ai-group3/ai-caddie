# Caddie design comparison: ollama:qwen2.5:14b

2026-11-23 14:20 · 14 scenarios, 16 turns per design · num_ctx 16384 · think model default · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) |
| Right hole + position | 11/12 (92%) | 10/12 (83%) | 10/12 (83%) |
| Club = code's club | 9/12 (75%) | 11/12 (92%) | 9/12 (75%) |
| Club within one | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 12/16 (75%) | 16/16 (100%) | 16/16 (100%) |
| Asks when info missing | 0/1 (0%) | 1/1 (100%) | 1/1 (100%) |
| No club for rules Q | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| Mentions key number | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 2.0 | 2.0 | 2.7 |
| Seconds per turn (mean / p90) | 28.5 / 57.4 | 13.8 / 21.4 | 23.7 / 35.1 |
| Prompt tokens per turn | 4,268 | 1,250 | 1,784 |
| Largest single prompt | 7,551 | 774 | 809 |
| Output tokens per turn | 147 | 93 | 162 |
| Grounding rewrites / code fallbacks | 0 / 0 | 1 / 0 | 0 / 0 |

## Replies

**approach-4-left#0 · single** (37s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Plays 139: left of the hole, uphill and into the wind. The 9i is out of range by 3 yards, so you're short of the pin. The left side has bunkers, so you might want to aim for the right side of the green to avoid them. The crosswind is pushing left, so you'll need to aim further right to compensate.

**approach-4-left#1 · single** (19s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Plays 149: left of the hole, uphill and into the wind. The 8i is out of range by 3 yards, so you're short of the pin. The left side has bunkers, so you might want to aim for the right side of the green to avoid them. The crosswind is pushing left, so you'll need to aim further right to compensate.

**approach-4-left#0 · pipeline-2** (21s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Aim 12 yards right of the pin with the 9i. This accounts for the crosswind pushing the ball left and saves you 0.04 strokes on average.

**approach-4-left#1 · pipeline-2** (28s; position WRONG; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Ball: 160 yd to the pin. Best target remains 10 yd right of the pin with the 8i. Neighbours: shorter 9i, longer 7i.

**approach-4-left#0 · pipeline-3** (29s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Go with the 9i and aim 12 yards right of the pin. This target避开左侧沙坑,平均能节省0.04杆,并且考虑了侧风的影响。

**approach-4-left#1 · pipeline-3** (32s; position WRONG; code's club 8i, said ['7i'])  
> Actually I'm 10 yards further back.  
> → Let's go with the 7i today. You're 10 yards further back, so the 7i at 154 yards carry will give you the distance you need. The target is still 10 yards right of the pin, and it accounts for the wind pushing you left. Just aim for that sweet spot and trust your swing.

**par3-5#0 · single** (53s; position ok; code's club 5i, said ['6i']; ungrounded [150.0])  
> What should I hit on 5?  
> → You should hit a 6-iron, which plays like 165 yards given the downhill and slight headwind. The ball will land at a 46-degree angle.  The green is 176 yards from the tee, and the 6-iron leaves you with a margin of -3.3 yards, meaning you're just short of the pin. The bunkers are about 150-160 yards out, so aiming for the middle of the green will help you avoid them.  The crosswind is 10.2 mph from the southwest, pushing the ball right. Aim slightly left of the pin to account for the wind.  Let's aim for the center of the green to avoid the bunkers and account for the wind.

**par3-5#0 · pipeline-2** (14s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Hit the 5i, which gives you 4 yd to spare on the target 12 yd left of the pin. This accounts for the wind and elevation, saving you 0.03 strokes on average compared to aiming straight at the pin.

**par3-5#0 · pipeline-3** (28s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Hit the 5-iron and aim 12 yards left of the pin. This target is the best suggested, and it saves you a fraction of a stroke on average. You've got 4 yards to spare with the 5-iron, giving you a confident swing. Be mindful of the bunker on the right, though.

**par3-15#0 · single** (13s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → The club is 9i, playing 137 yards. It's a downhill shot with a slight headwind, so the ball will fly a bit shorter than usual. The left bunker is close, so aim down the middle to avoid it.

**par3-15#0 · pipeline-2** (12s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → Use the 9i; it carries 136 yd, which is 1 yd short of the 137 yd target distance.

**par3-15#0 · pipeline-3** (26s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → Go with the 9i. It plays like 136 yards, and you've got the best target 3 yards left of the pin with no room to spare. Just focus on that spot and let it rip.

**tee-7#0 · single** (57s; position ok; code's club Driver, said ['Driver']; ungrounded [220.0])  
> How should I play 7 off the tee?  
> → The tee shot on hole 7 plays 254.5 yards, but it plays like 235.1 yards due to the uphill slope and a slight headwind. The fairway doglegs right after about 77 yards, and there's a bunker on the right side of the fairway at 220 yards.  The aim tool suggests aiming for a spot 254.5 yards out, which is 8.9 yards to the right of the hole line. This spot is chosen to avoid the bunker and gives you a safe landing area. The expected cost is 0.72, slightly better than aiming straight down the hole line (0.733).  The crosswind is 11 mph from the right, which should move the ball about 16 yards left of the aim point. Given the lack of dispersion data for the driver, the aim point assumes a typical amateur's miss pattern.  Given the distance and the hazards, you should use your driver, but aim to the right of the fairway to avoid the bunker and give yourself a clear approach shot. The ball will play shorter than it measures due to the elevation and wind, so be mindful of that.

**tee-7#0 · pipeline-2** (14s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Play your driver to about 254 yards, aiming 9 yards right of the hole line to avoid the bunker and stay in the fairway. This approach saves you a minimal 0.01 strokes on average compared to hitting straight down the hole line but offers a safer landing spot.

**tee-7#0 · pipeline-3** (28s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Go with the Driver, aiming 9 yards right of the hole line to avoid the bunker. This saves you a tiny bit on average and gives you a 56% chance of landing in the fairway.

**tee-14#0 · single** (17s; position ok; code's club Driver, said ['4i']; ungrounded [240.0])  
> What's the play off the tee on 14? It's a short one.  
> → The hole plays 231.9 yards off the tee, uphill and into the wind. The pin is out of reach with your longest club, so you'll want to aim for the fairway short of the bunker, which is at 240 yards. The crosswind is from the left, pushing shots right. Use a 4i to lay up safely.

**tee-14#0 · pipeline-2** (12s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Play the driver to about 259 yards, 9 yards left of the hole line to account for the wind. This targets the corner of the dogleg, setting up the best approach to the green.

**tee-14#0 · pipeline-3** (31s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Go with the Driver off the tee, aiming 9 yards left of the hole line. This targets the center of the green, and it's the only club that can reach the green in one shot. Plus, it saves you a tiny fraction of a stroke compared to hitting straight down the hole line. Just be mindful of the bunker, which is pretty close at 230 to 248 yards out.

**approach-12-rough#0 · single** (21s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Plays 138: uphill and into the wind, with a crosswind from the left. The 9-iron is the suggested club, but it's a tight fit with only 1.8 yards to spare. The green is receptive, but you're right of the hole line and there's a bunker on the right side of the green. Aim for the left side of the green to avoid the bunker and give yourself a better angle for the putt.

**approach-12-rough#0 · pipeline-2** (16s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Best to aim 7 yd right of the pin with the 9i, accounting for the wind pushing the ball left. This targets the center of the green, avoiding the water hazard on the right and the bunker on the left.

**approach-12-rough#0 · pipeline-3** (36s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Go with the 9i and aim 7 yards right of the pin. The 9i carries 136 yards, which is perfect for 135 yards with the wind and altitude adjustments. Just keep the ball up in the air to account for that 10 mph wind pushing it in. Be mindful of the water hazard right, but with the crosswind, you should be clear.

**club-check-1#0 · single** (22s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → The 7 iron plays 155 yards here, which is short of your 165-yard target. You're 1.4 yards out of range with the 7 iron. The green is downhill and into a slight headwind, but you'll have to lay up short of the bunkers if you go for it with the 7 iron. The safest play is to lay up short of the bunkers on the right side of the fairway.

**club-check-1#0 · pipeline-2** (16s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → With the 7i, you'll be 1 yd short of the pin distance, but aiming 13 yd left of the pin with the 7i saves 0.04 strokes on average and gives you a better chance to avoid the bunkers.

**club-check-1#0 · pipeline-3** (35s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → Yeah, you're playing it like 158 yards with the downhill and wind factors. The 7 iron is perfect, giving you 1 yard short of the number, but the 6 iron has 4 yards to spare and is safer. It also saves you 0.04 strokes on average. Just watch out for the bunker 11 yards right, 139 to 149 yards out.

**hole-16-then-approach#0 · single** (25s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Plays 299.8: uphill and into the wind. The ball will land short of the green, so you'll want to aim for the fairway short of the green, avoiding the bunker that crosses the fairway at 238 yards. Driver is out of range here, so consider laying up with a 3-wood or hybrid to a safe spot short of the green.   What club would you like to use for the lay-up?

**hole-16-then-approach#1 · single** (21s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → Plays 120.0: uphill and into the wind. The ball will land on the green, but you need to avoid the bunker that crosses the fairway at 55 yards in front of the green and the bunker on the right side of the green. A pitching wedge is a good choice here, with a margin of 1 yard. Aim for the center of the green to ensure you land safely short of the front bunker.  Would you like to aim for a specific spot on the green?

**hole-16-then-approach#0 · pipeline-2** (14s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Play the driver to about 241 yards, 8 yards right of the hole line to avoid the bunker and stay in the fairway. This targets the corner of the dogleg, setting up the best approach to the green.

**hole-16-then-approach#1 · pipeline-2** (19s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → Best target is the pin with the PW, which gives you 1 yard to spare. Considering the wind and elevation, the PW is your best choice to land it close.

**hole-16-then-approach#0 · pipeline-3** (25s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Go with the Driver, aiming 8 yards right of the hole line. This keeps you out of reach for one shot and helps you avoid the bunker.

**hole-16-then-approach#1 · pipeline-3** (30s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → Go with the PW. It's got 1 yd to spare, and the wind is right behind you, so it should carry just right. Just aim a bit left of the pin to account for the wind pushing you back and to the left.

**par5-10-second#0 · single** (99s; position ok; code's club Driver, said ['Driver']; ungrounded [200.0])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Plays 250: uphill and into the wind. The pin is out of reach with the Driver, and you're short of the fairway's carry distance. Aiming for the fairway, you'd land short and have a tricky pitch up to the green.   The crosswind is pushing from the right, so you'll need to aim right to land in the fairway. The aim tool suggests aiming 34.8 yards right of the pin to land in the fairway, but you're out of range with the Driver.   You could lay up short of the water hazard, around 200 yards out, to set up a more comfortable approach. That would give you a better chance to hit the green in two.   What do you want to do?

**par5-10-second#0 · pipeline-2** (15s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → With the ball 250 yards to the pin, going for it is a stretch since your longest club, Driver, only carries 195 yards. Consider aiming for a landing spot short of the green to set up an easier approach.

**par5-10-second#0 · pipeline-3** (31s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Hit the Driver to about 250 yards, aiming 35 yards right of the hole line. The water hazard is 210 to 266 yards away, and there's a bunker 17 yards off the line, so this target helps you avoid both hazards and saves you 0.04 strokes on average.

**approach-3-short#0 · single** (26s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → Plays 86: uphill and into the wind, with a right bunker at 87 yards. The SW is just right, but you're short of the green. Aim for the front of the green to avoid the bunker and set up a short pitch.

**approach-3-short#0 · pipeline-2** (14s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → Play the SW to the 5 yd right of the pin, which is your best target. This approach accounts for the helping wind and elevation, giving you the best chance to land on the green.

**approach-3-short#0 · pipeline-3** (27s; position WRONG; code's club SW, said ['GW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → Go with the GW, aiming for the center of the green. That's 95 yards out, and the GW carries 104 yards, giving you the safest recovery. Watch out for the bunker on the right, 10 yards off the line.

**no-hole#0 · single** (18s; )  
> I'm 140 out, what do I hit?  
> → Plays 132: downhill and a bit into the wind. Aim for the pin with a 9i, you've got 4 yards of margin. Watch out for the bunkers on both sides, especially the ones at 114 and 122 yards out.

**no-hole#0 · pipeline-2** (5s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3** (4s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**bag-8i#0 · single** (12s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards. It's not enough to reach the green from the tee, so you'll need to plan a lay-up or aim for a landing spot short of the green.

**bag-8i#0 · pipeline-2** (6s; )  
> How far do I carry my 8 iron?  
> → 146

**bag-8i#0 · pipeline-3** (4s; )  
> How far do I carry my 8 iron?  
> → 146

**rules#0 · single** (7s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → To give you the best options, I need to know the hole number and your ball's exact position relative to the pin or any landmarks. Can you provide that information, please? If you have GPS coordinates, those would be ideal. Otherwise, let me know the distance to the pin and whether you're left or right of the hole line.

**rules#0 · pipeline-2** (9s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → You can hit a ball from the nearest point of relief without penalty, which would be at least one club length away from the cart path but no nearer to the hole.

**rules#0 · pipeline-3** (8s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → You can hit a ball from the nearest point of relief without penalty, which would be at least one club length away from the cart path but no nearer to the hole.

**wind#0 · single** (10s; )  
> What's the wind doing right now?  
> → The current wind is blowing from the southwest at 11.2 mph (5.0 m/s), with gusts up to 17.9 mph (8.0 m/s). It's a bit breezy, so keep an eye on how it affects your shots.

**wind#0 · pipeline-2** (6s; )  
> What's the wind doing right now?  
> → Wind is 11 mph with gusts up to 18 mph from the southwest (200 degrees true).

**wind#0 · pipeline-3** (6s; )  
> What's the wind doing right now?  
> → Wind is 11 mph with gusts up to 18 mph from the southwest (200 degrees true).
