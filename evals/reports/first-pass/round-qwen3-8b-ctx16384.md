# Caddie design comparison: ollama:qwen3:8b

2026-11-23 16:09 · 1 scenarios, 12 turns per design · num_ctx 16384 · think off · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Right hole + position | 9/12 (75%) | 9/12 (75%) | 9/12 (75%) |
| Club = code's club | 8/12 (67%) | 9/12 (75%) | 9/12 (75%) |
| Club within one | 8/12 (67%) | 9/12 (75%) | 9/12 (75%) |
| All numbers grounded | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Asks when info missing | – | – | – |
| No club for rules Q | – | – | – |
| Mentions key number | – | – | – |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 2.0 | 2.0 | 3.0 |
| Seconds per turn (mean / p90) | 19.0 / 22.6 | 10.5 / 11.2 | 15.5 / 17.6 |
| Prompt tokens per turn | 11,044 | 1,288 | 2,028 |
| Largest single prompt | 11,204 | 787 | 787 |
| Output tokens per turn | 171 | 86 | 192 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**front-six#0 · single** (23s; position ok; code's club Driver, said none)  
> On the tee at 1, what's the play?  
> → The first hole is a par 4 with a card yardage of 353 yards from the white tees. The pin is 349.7 yards away, and the hole line is 378.3 yards. The green is slightly downhill, with the front of the green at 336 yards and the back at 360.2 yards.   There are several bunkers on the right and left sides, with the nearest ones at around 217 yards and 222 yards from the tee. The hazards are within reach of your longest club, so you'll need to be careful with your tee shot.  For the tee shot, aim for the center of the green, but be mindful of the bunkers on both sides. A mid-iron or hybrid would be a good choice, considering the distance and the slight downhill slope. Avoid the bunkers by aiming slightly left or right depending on your shot shape.

**front-six#1 · single** (17s; position WRONG; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → You're 145 yards left of the hole, on the left side of the fairway. The plays-like distance is 136 yards, with a slight downhill slope and a crosswind of 11 mph pushing the ball right.   The best club is a 9 iron, with a margin of about 0.3 yards. Aim for the center of the green, but be cautious of the bunkers on the left side, which are within reach. A 9 iron should get you close, but be ready to adjust for the crosswind.

**front-six#2 · single** (20s; position ok; code's club Driver, said none)  
> On to 2. What do you like off the tee?  
> → The second hole is a par 4 with a card yardage of 330 yards from the white tees. The pin is 315 yards away, and the hole line is 399.8 yards. The green is slightly downhill, with the front of the green at 302.8 yards and the back at 326.9 yards.   There is a left dogleg with a turn of 25.2 degrees, and the corner is 176.8 yards from the tee, with 147.1 yards to the green. The main hazard is a water hazard that crosses the fairway, with the nearest lateral relief at 0 yards.   For the tee shot, aim for the left side of the fairway to avoid the water hazard. A mid-iron or hybrid would be a good choice, considering the distance and the slight downhill slope. Avoid the water hazard by aiming slightly left.

**front-six#3 · single** (15s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → You're 120 yards out, 10 yards left of the hole line. The plays-like distance is 116.9 yards, with a slight downhill slope and a crosswind of 9.8 mph pushing the ball right.   The best club is a pitching wedge, with a margin of about 4.1 yards. Aim for the center of the green, but be cautious of the water hazard that crosses the fairway. A pitching wedge should get you close, but be ready to adjust for the crosswind.

**front-six#4 · single** (16s; position ok; code's club GW, said none)  
> Hole 3 now, what's the club?  
> → The third hole is a par 3 with a card yardage of 129 yards from the white tees. The pin is 122.1 yards away, and the hole line is 184.1 yards. The green is slightly uphill, with the front of the green at 108 yards and the back at 131.9 yards.   There is a bunker on the right side, with the nearest lateral relief at 10.5 yards.   For the tee shot, aim for the center of the green, but be mindful of the bunker on the right side. A mid-iron or hybrid would be a good choice, considering the distance and the slight uphill slope. Avoid the bunker by aiming slightly left.

**front-six#5 · single** (15s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → The fourth hole is a par 5 with a card yardage of 500 yards from the white tees. The pin is 499.7 yards away, and the hole line is 554.8 yards. The green is slightly uphill, with the front of the green at 482.1 yards and the back at 515.2 yards.   There is a bunker on the left side, with the nearest lateral relief at 2.5 yards.   For the tee shot, aim for the center of the fairway to set up for a good second shot. A driver or long iron would be a good choice, considering the distance and the slight uphill slope. Avoid the bunker by aiming slightly right.

**front-six#6 · single** (15s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → You're 260 yards to the pin, on the hole line. The plays-like distance is 243.3 yards, with a significant uphill slope and a crosswind of 10.2 mph pushing the ball left.   The best club is a driver, but it's out of range for the pin. Aim for a landing area that sets up a good second shot, avoiding the bunkers on the left side. A driver should get you close, but be ready to adjust for the crosswind.

**front-six#7 · single** (18s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → You're 95 yards to the pin, on the hole line. The plays-like distance is 88.3 yards, with a slight uphill slope and a crosswind of 10.3 mph pushing the ball left.   The best club is a sand wedge, with a margin of about 4.3 yards. Aim for the center of the green, but be cautious of the bunkers on the left side, which are within reach. A sand wedge should get you close, but be ready to adjust for the crosswind.

**front-six#8 · single** (20s; position ok; code's club 5i, said none)  
> On the 5th tee, what do I hit?  
> → The fifth hole is a par 3 with a card yardage of 175 yards from the white tees. The pin is 176 yards away, and the hole line is 217.8 yards. The green is slightly downhill, with the front of the green at 160.2 yards and the back at 188.7 yards.   There are bunkers on both the left and right sides, with the nearest lateral relief at 9.2 yards on the right.   For the tee shot, aim for the center of the green, but be mindful of the bunkers on both sides. A mid-iron or hybrid would be a good choice, considering the distance and the slight downhill slope. Avoid the bunkers by aiming slightly left or right depending on your shot shape.

**front-six#9 · single** (17s; position ok; code's club Driver, said ['Driver'])  
> Hole 6, what's the play off the tee?  
> → The sixth hole is a par 5 with a card yardage of 421 yards from the white tees. The pin is 414.6 yards away, and the hole line is 469.5 yards. The green is slightly downhill, with the front of the green at 404.4 yards and the back at 429.8 yards.   There are no hazards within reach from the tee, so you can focus on setting up a good position for your second shot. A driver or long iron would be a good choice, considering the distance and the slight downhill slope. Aim for the center of the fairway to set up for a good second shot.

**front-six#10 · single** (18s; position WRONG; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → You're 180 yards left of the hole, on the left side of the fairway. The plays-like distance is 169.6 yards, with a slight downhill slope and a crosswind of 10.7 mph pushing the ball right.   The best club is a 5 iron, with a margin of about 0.6 yards. Aim for the center of the green, but be cautious of the bunker that crosses the fairway, which is within reach. A 5 iron should get you close, but be ready to adjust for the crosswind.

**front-six#11 · single** (36s; position WRONG; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → Go for the green with a 5 iron. The aim point is 11 yards left of the pin, with a plays-like distance of 170.9 yards. The expected stroke cost is 0.387, which is slightly better than aiming straight at the pin (0.424).   The crosswind of 10.5 mph will push the ball right, so aim left to compensate. The best club is a 5 iron, with a margin of about 1.9 yards. Aim for the center of the green, but be cautious of the bunker that crosses the fairway, which is within reach. A 5 iron should get you close, but be ready to adjust for the crosswind.

**front-six#0 · pipeline-2** (13s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver to about 314 yd, 22 yd left of the hole line. The elevation and wind save 83 yd, making it play like 231 yd, and the aim allows for wind movement.

**front-six#1 · pipeline-2** (11s; position WRONG; code's club 9i, said ['4i'])  
> Found the fairway, 145 left.  
> → Take the 4i to the best target, 11 yd left of the pin. The wind helps carry the ball 5 yd, and the elevation saves 2 yd.

**front-six#2 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver to about 252 yd, 9 yd right of the hole line. The wind moves the ball 16 yd right, and the downhill slope shortens the shot by 14 ft.

**front-six#3 · pipeline-2** (10s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW to 4 yd left of the pin. Wind and elevation adjust the shot to play 118 yd, giving 4 yd to spare.

**front-six#4 · pipeline-2** (10s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → GW. The best target is 5 yd right of the pin, and the club for that distance is GW, 7 yd short of the carry.

**front-six#5 · pipeline-2** (10s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver to about 254 yd, 18 yd right of the hole line. The wind helps and the elevation saves yardage, making it the best target.

**front-six#6 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver to the pin, 260 yd. The wind helps but the elevation and air/altitude make it longer. Best target is 252 yd right of the hole line.

**front-six#7 · pipeline-2** (10s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → SW to 6 yd right of the pin. The wind pushes left, and the target saves 0.03 strokes on average.

**front-six#8 · pipeline-2** (11s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → Best target is 12 yd left of the pin with the 5i. The 5i carries 169 yd, leaving 4 yd to spare, and accounts for the wind and elevation.

**front-six#9 · pipeline-2** (10s; position ok; code's club Driver, said ['Driver'])  
> Hole 6, what's the play off the tee?  
> → Driver to about 250 yd, 18 yd left of the hole line. The wind and elevation make it play shorter, and the aim allows for a rightward drift.

**front-six#10 · pipeline-2** (11s; position WRONG; code's club 5i, said ['Driver'])  
> Middle of the fairway, 180 left.  
> → Driver to about 255 yd, 9 yd left of the hole line. The wind helps and the elevation gives extra distance, making it the best target.

**front-six#11 · pipeline-2** (8s; position WRONG; code's club 5i, said ['Driver'])  
> Go for the green or lay up?  
> → Go for the green with the driver. The best target saves 0.01 strokes on average and plays 14 yd shorter with a downhill lie.

**front-six#0 · pipeline-3** (18s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver to the best target, 22 yd left of the hole line. The wind is +7 yd into you, and the elevation is -71 yd downhill. Attack the green with a straight shot. Risk the bunker on the right at 264-266 yd.

**front-six#1 · pipeline-3** (17s; position WRONG; code's club 9i, said ['4i'])  
> Found the fairway, 145 left.  
> → You're 145 yd left of the hole line. Take the 4i to the 11 yd left of the pin. Wind helps 5 mph, and you carry 186 yd with the 4i. Stay left to avoid the bunker right 39 yd off the line.

**front-six#2 · pipeline-3** (14s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver to the best target, 9 yd right of the hole line. It's 252 yd actual, plays 19 yd shorter than the card, and the wind is +6 yd into you. The risk of water is 7%.

**front-six#3 · pipeline-3** (15s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW to 4 yd left of the pin. Wind +7 yd into you helps carry the ball. That’s the best target with the PW. Water is the main risk if you go too far right.

**front-six#4 · pipeline-3** (14s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → GW. The best target is 5 yd right of the pin, and the GW carries 104 yd. Wind helps 8 mph.

**front-six#5 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver to the best target: 254 yd, 18 yd right of the hole line. Wind is helping 3 mph, moving ball 16 yd left. Elevation is +3 yd (6 ft uphill). Attack the flag.

**front-six#6 · pipeline-3** (15s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver to the best target. The pin plays like 243 yd with a 4 mph wind helping. Aim 18 yd right of the hole line.

**front-six#7 · pipeline-3** (15s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → SW to 6 yd right of the pin. Wind pushes left, so aim right to compensate. Carry is 84 yd with SW. Risk is the bunker left.

**front-six#8 · pipeline-3** (17s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → Hit the 5i to the target 12 yd left of the pin. The 5i carries 169 yd with 10 yd to spare. The aim allows for wind moving the ball 10 yd right.

**front-six#9 · pipeline-3** (18s; position ok; code's club Driver, said ['Driver'])  
> Hole 6, what's the play off the tee?  
> → Driver to the best target, 250 yd actual, plays like 237 yd. Wind into you adds 11 yd, letting the ball move 15 yd right. Green is 16 ft below, so aim left to account for the downhill.

**front-six#10 · pipeline-3** (14s; position WRONG; code's club 5i, said ['Driver'])  
> Middle of the fairway, 180 left.  
> → Driver to the best target. Wind helps -6 yd, elevation +3 yd uphill. Risk the bunker right.

**front-six#11 · pipeline-3** (12s; position WRONG; code's club 5i, said ['Driver'])  
> Go for the green or lay up?  
> → Driver to the best target, 250 yd actual, plays like 237 yd. Wind is +11 yd into you, and it's 12 ft downhill. Go for it with the driver.
