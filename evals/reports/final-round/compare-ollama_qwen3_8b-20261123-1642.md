# Caddie design comparison: ollama:qwen3:8b

2026-11-23 16:42 · 1 scenarios, 12 turns per design · num_ctx 4096 · think off · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Right hole + position | 11/12 (92%) | 12/12 (100%) | 12/12 (100%) |
| Club = code's club | 9/12 (75%) | 12/12 (100%) | 12/12 (100%) |
| Club within one | 9/12 (75%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Asks when info missing | – | – | – |
| No club for rules Q | – | – | – |
| Mentions key number | – | – | – |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 2.0 | 2.0 | 3.0 |
| Seconds per turn (mean / p90) | 25.9 / 36.6 | 11.5 / 12.2 | 15.9 / 17.8 |
| Prompt tokens per turn | 7,086 | 1,437 | 2,216 |
| Largest single prompt | 4,090 | 888 | 888 |
| Output tokens per turn | 159 | 84 | 190 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**front-six#0 · single** (22s; position ok; code's club Driver, said none)  
> On the tee at 1, what's the play?  
> → The first hole is a par 4 with a card yardage of 353 yards from the white tees. The pin is 349.7 yards away, and the hole line is 378.3 yards. The green is slightly downhill, with the front of the green at 336 yards and the back at 360.2 yards.   There are several bunkers on the right and left sides, with the nearest ones at around 217 yards and 222 yards from the tee. The hazards are within reach of your longest club, so you'll need to be careful with your tee shot.  For the tee shot, aim for the center of the green, but be mindful of the bunkers on both sides. A mid-iron or hybrid would be a good choice, considering the distance and the slight downhill slope. Avoid the bunkers by aiming slightly left or right depending on your shot shape.

**front-six#1 · single** (17s; position WRONG; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → You're 145 yards left of the hole, on the left side of the fairway. The plays-like distance is 136 yards, with a slight downhill slope and a crosswind of 11 mph pushing the ball right.   The best club is a 9 iron, with a margin of about 0.3 yards. Aim for the center of the green, but be cautious of the bunkers on the left side, which are within reach. A 9 iron should get you close, but be ready to adjust for the crosswind.

**front-six#2 · single** (19s; position ok; code's club Driver, said none)  
> On to 2. What do you like off the tee?  
> → The second hole is a par 4 with a card yardage of 330 yards from the white tees. The pin is 315 yards away, and the hole line is 399.8 yards. The green is slightly downhill, with the front of the green at 302.8 yards and the back at 326.9 yards.   There is a left dogleg with a turn of 25.2 degrees, and the corner is 176.8 yards from the tee, with 147.1 yards to the green. The main hazard is a water hazard that crosses the fairway, with the nearest lateral relief at 0 yards.   For the tee shot, aim for the left side of the fairway to avoid the water hazard. A mid-iron or hybrid would be a good choice, considering the distance and the slight downhill slope. Avoid the water hazard by aiming slightly left.

**front-six#3 · single** (24s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → You're 120 yards out, 10 yards left of the hole line. The plays-like distance is 116.9 yards, with a slight downhill slope and a crosswind of 9.8 mph pushing the ball right.   The best club is a pitching wedge, with a margin of about 4.1 yards. Aim for the center of the green, but be cautious of the water hazard that crosses the fairway. A pitching wedge should get you close, but be ready to adjust for the crosswind.

**front-six#4 · single** (28s; position ok; code's club GW, said ['7i'])  
> Hole 3 now, what's the club?  
> → The third hole is a par 3 with a card yardage of 129 yards from the white tees. The pin is 122.1 yards away, and the hole line is 184.1 yards. The green is slightly uphill, with the front of the green at 108.0 yards and the back at 131.9 yards.   There is a bunker on the right side of the fairway, with the nearest lateral relief at 10.5 yards. For the tee shot, a 7 iron or 6 iron would be a good choice, considering the distance and the slight uphill slope. Aim for the center of the green, but be cautious of the bunker on the right side.

**front-six#5 · single** (25s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → The fourth hole is a par 5 with a card yardage of 500 yards from the white tees. The pin is 499.7 yards away, and the hole line is 554.8 yards. The green is uphill, with the front of the green at 482.1 yards and the back at 515.2 yards.   There is a bunker on the left side of the fairway, with the nearest lateral relief at 2.5 yards. For the tee shot, aim for the center of the fairway to avoid the bunker. A driver or a long iron would be a good choice, considering the distance and the uphill slope. On the second shot, aim for the center of the green, and be ready to adjust for the elevation.

**front-six#6 · single** (24s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → You're 260 yards to the pin, on the hole line. The plays-like distance is 243.3 yards, with a significant uphill slope and a crosswind of 10.2 mph pushing the ball left.   The best club is a driver, but it's out of range for the pin. Aim for the landing area to set up for the next shot. Avoid the left bunkers by aiming slightly right. A driver should get you close, but be ready to adjust for the crosswind and elevation.

**front-six#7 · single** (27s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → You're 95 yards to the pin, on the hole line. The plays-like distance is 88.3 yards, with a slight uphill slope and a crosswind of 10.3 mph pushing the ball left.   The best club is a sand wedge (SW), with a margin of about 4.3 yards. Aim for the center of the green, but be cautious of the left bunkers. A sand wedge should get you close, but be ready to adjust for the crosswind and elevation.

**front-six#8 · single** (38s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → The fifth hole is a par 3 with a card yardage of 175 yards from the white tees. The pin is 176.0 yards away, and the hole line is 217.8 yards. The green is slightly downhill, with a front yard of 160.2 and a back yard of 188.7.  The best club is a 5-iron or 6-iron, depending on your comfort and the wind conditions. Aim for the center of the green, avoiding the left and right bunkers. A 5-iron should get you close, but be ready to adjust for the slight downhill slope.

**front-six#9 · single** (37s; position ok; code's club Driver, said ['Driver'])  
> Hole 6, what's the play off the tee?  
> → The sixth hole is a par 5 with a card yardage of 421 yards from the white tees. The pin is 414.6 yards away, and the hole line is 469.5 yards. The green is slightly downhill.  The best play off the tee is to hit a driver or a long iron to set up for the second shot. Aim for the center of the fairway to avoid any hazards. A driver should get you close, but be ready to adjust for the slight downhill slope.

**front-six#10 · single** (23s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → You're 180 yards to the pin, on the hole line. The plays-like distance is 171.3 yards, with a slight downhill slope and a crosswind of 10.4 mph pushing the ball right.   The best club is a 5-iron, with a margin of about 2.3 yards. Aim for the center of the green, but be cautious of the right bunkers. A 5-iron should get you close, but be ready to adjust for the crosswind and elevation.

**front-six#11 · single** (26s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → The best play is to go for the green with a 5-iron. Aim for the center of the green, slightly left of the pin to account for the crosswind pushing the ball right. The expected cost is 0.386, which is slightly better than aiming straight at the pin (0.419). Be cautious of the right bunkers, as the ball may drift there with the crosswind.

**front-six#0 · pipeline-2** (14s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver to about 314 yd, 22 yd left of the hole line. The wind moves the ball 20 yd right, and the elevation saves 83 yd.

**front-six#1 · pipeline-2** (11s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → 9i to the pin. Wind pushes right, so aim 9 yd left.

**front-six#2 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver to about 252 yd, 9 yd right of the hole line. The wind moves the ball 16 yd right, and the downhill slope shortens the play by 19 yd.

**front-six#3 · pipeline-2** (12s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW to 4 yd left of the pin. The wind pushes the ball right, and aiming left of the pin saves 0.03 strokes on average.

**front-six#4 · pipeline-2** (12s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → GW. The best target is 5 yd right of the pin, and the club for that distance is GW, 7 yd short of the carry.

**front-six#5 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver to about 254 yd, 18 yd right of the hole line. The wind helps and the elevation saves yardage, making it the best target.

**front-six#6 · pipeline-2** (12s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver to the pin. The wind helps slightly, but the elevation and air/altitude make it longer than it plays. Best target is 252 yd right of the hole line.

**front-six#7 · pipeline-2** (12s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → SW to 6 yd right of the pin. The wind pushes left, and the target saves 0.03 strokes on average.

**front-six#8 · pipeline-2** (12s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → Best target is 12 yd left of the pin with the 5i. The 5i carries 169 yd, leaving 4 yd to spare, accounting for elevation and wind.

**front-six#9 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> Hole 6, what's the play off the tee?  
> → Driver to about 250 yd, 18 yd left of the hole line. The wind moves the ball 15 yd right, and the elevation saves 12 ft downhill.

**front-six#10 · pipeline-2** (11s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → 5i to the pin. Wind pushes right, and the best target is 11 yd left of the pin.

**front-six#11 · pipeline-2** (9s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → Go for the green. The best target is 11 yd left of the pin with the 5i, which saves 0.03 strokes on average and accounts for the wind pushing the ball right.

**front-six#0 · pipeline-3** (19s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver to the best target, 314 yd, 22 yd left of the hole line. The driver plays like 231 yd with a steep downhill to the green. The wind into you adds 7 yd, letting you aim 20 yd right for extra margin.

**front-six#1 · pipeline-3** (17s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → You're 145 yd left of the hole, on the hole line. The 9i is the club for the pin, but the best target is 9 yd left of the pin. Aim there and let the wind push the ball right.

**front-six#2 · pipeline-3** (16s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver to the best target, 9 yd right of the hole line. It plays like 232 yd with a 2 mph wind into you and 14 ft downhill. The risk of water is 7%.

**front-six#3 · pipeline-3** (17s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW to 4 yd left of the pin. The PW carries 121 yd to the target, wind +7 yd helps carry, and it saves 0.03 strokes on average. Water is across the line, but the aim allows for the wind moving the ball 7 yd right.

**front-six#4 · pipeline-3** (15s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → GW. It carries 104 yd, and the 122 yd plays like 111 yd with the wind helping 8 mph.

**front-six#5 · pipeline-3** (18s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver to the best target, 254 yd, 18 yd right of the hole line. The wind is helping 3 mph, moving the ball 16 yd left, and the green is 26 ft above the tee. Attack the green, but be ready for the bunker if you miss left.

**front-six#6 · pipeline-3** (15s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver to the best target. The wind is helping and the elevation is uphill, both working with the shot. The risk is the left bunker, but the play is to attack the pin.

**front-six#7 · pipeline-3** (17s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → SW to 6 yd right of the pin. Best target is 6 yd right of the pin. Wind pushes ball left, aim right to compensate. SW carries 84 yd, 4 yd short of the number. Risk is the bunker.

**front-six#8 · pipeline-3** (16s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → You hit the 5i to the target 12 yd left of the pin. The 5i gives you 4 yd to spare with 175 yd actual, plus 10 yd shorter from elevation. Wind is +8 yd into you, so aim left to compensate. The bunker is the risk if you go too right.

**front-six#9 · pipeline-3** (14s; position ok; code's club Driver, said ['Driver'])  
> Hole 6, what's the play off the tee?  
> → Driver to the best target. The best target saves 0.01 strokes, the wind is +11 yd into you, and the elevation is -5 yd downhill. Attack the green with confidence.

**front-six#10 · pipeline-3** (16s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → 5i to 11 yd left of the pin. The best target is there, the 5i carries 169 yd, and the wind pushes the ball 11 yd right. Stay on the line.

**front-six#11 · pipeline-3** (11s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → Go for the green with the 5i to the target 11 yd left of the pin. The best target is there, the wind pushes the ball right 11 yd, and it saves 0.03 strokes on average. The risk is the bunker right 39 yd off the line.
