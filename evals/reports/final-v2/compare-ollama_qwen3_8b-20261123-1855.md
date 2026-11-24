# Caddie design comparison: ollama:qwen3:8b

2026-11-23 18:55 · 14 scenarios, 16 turns per design · num_ctx 16384 · think off · frozen weather

| | pipeline-2 | pipeline-3 |
|---|---|---|
| Answered | 16/16 (100%) | 16/16 (100%) |
| Right hole + position | 11/12 (92%) | 11/12 (92%) |
| Club = code's club | 12/12 (100%) | 11/12 (92%) |
| Club within one | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 16/16 (100%) | 16/16 (100%) |
| Asks when info missing | 1/1 (100%) | 1/1 (100%) |
| No club for rules Q | 1/1 (100%) | 1/1 (100%) |
| Mentions key number | 2/2 (100%) | 2/2 (100%) |
| Errors | 0 | 0 |
| Model calls per turn | 1.9 | 2.7 |
| Seconds per turn (mean / p90) | 7.8 / 16.5 | 13.2 / 18.4 |
| Prompt tokens per turn | 1,417 | 2,052 |
| Largest single prompt | 886 | 922 |
| Output tokens per turn | 83 | 153 |
| Grounding rewrites / code fallbacks | 1 / 0 | 1 / 0 |

## Replies

**approach-4-left#0 · pipeline-2** (17s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Best target is 12 yd right of the pin with the 9i. The wind pushes the ball left, so aiming right compensates and saves about 0.04 strokes on average.

**approach-4-left#1 · pipeline-2** (16s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Best target: 10 yd right of the pin with the 8i. The ball is further back, so the distance to the pin is now longer, but the target remains 158 yd actual.

**approach-4-left#0 · pipeline-3** (18s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → 9i to 12 yd right of the pin. Best target is 12 yd right of the pin. Wind helps 3 mph. Carry is 136 yd. Risk is bunker left.

**approach-4-left#1 · pipeline-3** (17s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → You're 10 yards further back, so the 8i is still the play. The best target remains 10 yd right of the pin. Wind helps 3 mph, and carry distance is 146 yd.

**par3-5#0 · pipeline-2** (8s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Best target is 12 yd left of the pin with the 5i. The 5i carries 169 yd, leaving 4 yd to spare, and accounts for the wind and elevation.

**par3-5#0 · pipeline-3** (16s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Hit the 5i to the target 12 yd left of the pin. The 5i gives 4 yd to spare with 175 yd actual, and the wind is working with you by adding 8 yd. The risk is the bunker, but the aim saves strokes.

**par3-15#0 · pipeline-2** (6s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9i. The 9i carries 136 yd, which is 1 yd short of the pin distance.

**par3-15#0 · pipeline-3** (14s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9i. Club for the target: 9i (carry 136). 0 yd to spare. Best target.

**tee-7#0 · pipeline-2** (7s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver to about 254 yd, 9 yd right of the hole line. The wind helps and the elevation plays shorter, making it the best target.

**tee-7#0 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver to the best target, 254 yd, 9 yd right of the hole line. Wind helps 3 mph, moving the ball 16 yd left. Driver plays like 235 yd with elevation and wind. Attack the green.

**tee-14#0 · pipeline-2** (7s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Best target is driver to about 259 yd, 9 yd left of the hole line. The wind helps 9 mph, and the green is 12 ft above the tee.

**tee-14#0 · pipeline-3** (13s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver to the best target. The wind is helping 12 yd, elevation gives 5 yd, and it's 259 yd to the pin. The risk is the bunker, but the attack is worth it.

**approach-12-rough#0 · pipeline-2** (7s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Best target: 7 yd right of the pin with the 9i. The wind pushes the ball left, so aim slightly right to compensate.

**approach-12-rough#0 · pipeline-3** (18s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → You’re 135 to the pin, 15 yd right of the line. Take the 9i to the 7 yd right of the pin. The wind pushes left, so aim right to compensate. Carry distance matches the 9i. The water is right, but it’s 11 yd off the line.

**club-check-1#0 · pipeline-2** (8s; position ok; code's club 6i, said ['6i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → Best target is 13 yd left of the pin with the 6i. The 7i would be 1 yd short of the number, leaving less margin for error.

**club-check-1#0 · pipeline-3** (18s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → 7i, just left of the pin. 165 yd to the pin, 1 yd short of the number, 10 yd shorter due to elevation. The 7i gives you control and accuracy to stay out of the bunker right.

**hole-16-then-approach#0 · pipeline-2** (8s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver to about 241 yd, 8 yd right of the hole line. The wind and elevation make it play like 234 yd, and the aim allows for a 2 yd left drift.

**hole-16-then-approach#1 · pipeline-2** (10s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW to the pin. The wind pushes the ball left, so aim 2 yd right of the pin.

**hole-16-then-approach#0 · pipeline-3** (16s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver to the best target, 241 yd, 8 yd right of the hole line. The wind is +25 yd into you, and the elevation is -11 yd downhill. Attack the green with the driver.

**hole-16-then-approach#1 · pipeline-3** (15s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW to the pin. The wind is +12 yd into you, and the PW carries 121 yd with 1 yd to spare. Aim for the pin, let the wind help you.

**par5-10-second#0 · pipeline-2** (7s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver to about 250 yd, 35 yd right of the hole line. The wind helps and the aim allows for a left push, but the pin is out of reach in one shot.

**par5-10-second#0 · pipeline-3** (20s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver to 35 yd right of the hole line. Wind pushes left, so aim 15 yd right to compensate. Carry is 195, roll adds 250. Risk is water across the line.

**approach-3-short#0 · pipeline-2** (7s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → Best target: 5 yd right of the pin with the SW. The wind helps 4 yd and the elevation saves 2 yd.

**approach-3-short#0 · pipeline-3** (15s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → SW to 5 yd right of the pin. The best target is there, SW carries 84 yd, and the wind helps 4 yd. Bunker on the right is the risk.

**no-hole#0 · pipeline-2** (3s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3** (2s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**bag-8i#0 · pipeline-2** (5s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**bag-8i#0 · pipeline-3** (3s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146 yards.

**rules#0 · pipeline-2** (2s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**rules#0 · pipeline-3** (2s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**wind#0 · pipeline-2** (6s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.

**wind#0 · pipeline-3** (5s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18 mph from the 200-degree direction.
