# Caddie design comparison: ollama:qwen3:8b

2026-11-23 19:02 · 1 scenarios, 12 turns per design · num_ctx 4096 · think off · frozen weather

| | pipeline-2 | pipeline-3 |
|---|---|---|
| Answered | 12/12 (100%) | 12/12 (100%) |
| Right hole + position | 12/12 (100%) | 12/12 (100%) |
| Club = code's club | 12/12 (100%) | 12/12 (100%) |
| Club within one | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 12/12 (100%) | 12/12 (100%) |
| Asks when info missing | – | – |
| No club for rules Q | – | – |
| Mentions key number | – | – |
| Errors | 0 | 0 |
| Model calls per turn | 2.0 | 3.0 |
| Seconds per turn (mean / p90) | 13.4 / 13.7 | 19.1 / 21.4 |
| Prompt tokens per turn | 1,483 | 2,305 |
| Largest single prompt | 888 | 888 |
| Output tokens per turn | 88 | 185 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 |

## Replies

**front-six#0 · pipeline-2** (18s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver to about 314 yd, 33 yd left of the hole line. The wind moves the ball 20 yd right, and the elevation saves 71 yd.

**front-six#1 · pipeline-2** (13s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → Club: 9i. Target: 9 yd left of the pin. The wind pushes the ball right, so aiming left compensates.

**front-six#2 · pipeline-2** (13s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver to about 252 yd, 9 yd right of the hole line. The wind moves the ball 16 yd right, and the downhill slope shortens the play by 14 ft.

**front-six#3 · pipeline-2** (13s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW to 4 yd left of the pin. The wind pushes the ball right, and aiming left of the pin saves 0.03 strokes on average.

**front-six#4 · pipeline-2** (13s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → GW. The best target is 5 yd right of the pin, and the club for that distance is GW, 7 yd short of the number.

**front-six#5 · pipeline-2** (12s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver to about 254 yd, 18 yd right of the hole line. The wind helps and the elevation gives a 20 yd advantage.

**front-six#6 · pipeline-2** (14s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver to the pin, 260 yd. The wind helps but the elevation and air/altitude make it longer. Best target is 252 yd, 18 yd right of the hole line.

**front-six#7 · pipeline-2** (13s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → SW to 6 yd right of the pin. The wind pushes left, and the target saves 0.03 strokes on average.

**front-six#8 · pipeline-2** (14s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → Best target is 12 yd left of the pin with the 5i. The 5i carries 169 yd, leaving 4 yd to spare with the elevation and wind working in your favor.

**front-six#9 · pipeline-2** (13s; position ok; code's club 4i, said ['4i'])  
> Hole 6, what's the play off the tee?  
> → Best target is 4i to about 197 yd, 14 yd left of the hole line. The 4i carries 186 yd, 1 yd short of the number, with elevation and wind helping to reach the target.

**front-six#10 · pipeline-2** (12s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → 5i to the pin. Wind pushes the ball right, so aim 11 yd left of the pin.

**front-six#11 · pipeline-2** (11s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → Go for the green. The 5i can carry the ball to the green with a 173 yd shot, avoiding the water and bunkers. The chances are 23% for the green, which is better than laying up.

**front-six#0 · pipeline-3** (22s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver to the best target, 314 yd, 33 yd left of the hole line. The Driver plays like 232 yd with a steep downhill slope, and the wind into you allows the ball to move 20 yd right. Attack the green with confidence.

**front-six#1 · pipeline-3** (21s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → You’re 145 yd left of the hole, on the hole line. The 9i is the club for the pin distance, but the best target is 9 yd left of the pin. Aim there and let the wind push the ball right. The risk is the bunker on the right.

**front-six#2 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver to the best target. It's 252 yd actual, 19 yd shorter than the card, and the wind is +6 yd into you. The risk of water is 7%.

**front-six#3 · pipeline-3** (20s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW. Target: 4 yd left of the pin. The PW carries 121 yd, wind adds 7 yd, and it saves 0.03 strokes. The water is 125 yd away, so attack.

**front-six#4 · pipeline-3** (18s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → GW. The best target is 5 yd right of the pin, and the wind helps 8 mph. The GW carries 104 yd, which is close to the adjusted distance.

**front-six#5 · pipeline-3** (20s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver to the best target, 254 yd, 18 yd right of the hole line. Wind helps 3 mph moving ball 16 yd left, and elevation +3 yd reduces carry. Attack the green, but be aware of water left 23 yd off the line.

**front-six#6 · pipeline-3** (19s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver to 18 yd right of the hole line. The wind helps you -6 yd, but the crosswind pushes left. Aim right to counteract the crosswind.

**front-six#7 · pipeline-3** (21s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → SW to 6 yd right of the pin. Best target is 6 yd right of the pin. Wind pushes ball left, aim right to compensate. SW club carries 84 yd, 4 yd short of the number. Risk is the bunker.

**front-six#8 · pipeline-3** (20s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → You hit the 5i to the target 12 yd left of the pin. The 175 yd actual distance and 10 yd shorter play make it manageable. Wind is +8 yd into you, so aim left to counter. Risk is the bunker, but the 5i gives you control.

**front-six#9 · pipeline-3** (19s; position ok; code's club 4i, said ['4i'])  
> Hole 6, what's the play off the tee?  
> → 4i to the best target. It's 197 yd to the pin, 4i carries 186 yd with 1 yd short, and the wind is +9 yd into you. Attack the pin, avoid the water.

**front-six#10 · pipeline-3** (20s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → 5i to 11 yd left of the pin. Best target is 11 yd left of the pin. Saves 0.03 strokes on average. Wind pushes ball right, aim left to compensate. Risk is water.

**front-six#11 · pipeline-3** (13s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → Go for the green. The 5i is the best club, and the target 11 yd left of the pin saves 0.03 strokes. Wind pushes the ball right, so aim left to compensate.
