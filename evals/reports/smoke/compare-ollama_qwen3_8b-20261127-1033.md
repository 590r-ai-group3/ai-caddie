# Caddie design comparison: ollama:qwen3:8b

2026-11-27 10:33 · 2 scenarios, 3 turns per design · num_ctx 16384 · think model default · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) |
| Right hole + position | 2/3 (67%) | 3/3 (100%) | 3/3 (100%) |
| Club = code's club | 2/3 (67%) | 3/3 (100%) | 3/3 (100%) |
| Club within one | 2/3 (67%) | 3/3 (100%) | 3/3 (100%) |
| All numbers grounded | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) |
| Asks when info missing | – | – | – |
| No club for rules Q | – | – | – |
| Mentions key number | – | – | – |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 1.7 | 2.0 | 3.3 |
| Seconds per turn (mean / p90) | 47.3 / 64.6 | 50.7 / 83.7 | 201.1 / 471.2 |
| Prompt tokens per turn | 3,414 | 1,544 | 2,707 |
| Largest single prompt | 3,123 | 880 | 880 |
| Output tokens per turn | 714 | 811 | 3,550 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**approach-4-left#0 · single** (65s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9i** to the center of the green.    **Why**:   - **Plays 139 yd**: Uphill (11 ft) and into a **3.7 mph headwind**, reducing distance.   - **Crosswind**: **10.5 mph from the right** (pushes ball left), so aim **right of the pin** to counteract.   - **Hazards**: Left-side bunkers (nearest at 5 yd) demand a safer, more centered approach.   - **Green**: Pin is 150 yd, but the front edge is 133 yd—aim for the center to avoid front/back hazards.    Avoid the left bunkers by staying right of the hole line.

**approach-4-left#1 · single** (58s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → **8i** to the center of the green.    **Why**:   - **Plays 149 yd**: Steeper uphill (13.7 ft) and into a **3.7 mph headwind**, reducing distance.   - **Crosswind**: **10.5 mph from the right** (pushes ball left), so aim **right of the pin** to counteract.   - **Hazards**: Left-side bunkers (nearest at 5.5 yd) demand a safer, more centered approach.   - **Green**: Pin is 160 yd, but the front edge is 143 yd—aim for the center to avoid front/back hazards.    Avoid the left bunkers by staying right of the hole line.

**approach-4-left#0 · pipeline-2** (42s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Best target: 12 yd right of the pin with the 9i. The wind pushes left, so aim right to compensate, and the target plays 10 yd shorter than the pin.

**approach-4-left#1 · pipeline-2** (84s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Best target: 10 yd right of the pin with the 8i. The wind pushes left, so aiming right compensates, and the 8i carries 146 yd, matching the adjusted distance.

**approach-4-left#0 · pipeline-3** (61s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → 9i to 12 yd right of the pin. Best target accounts for the crosswind pushing left. Avoids left bunkers.

**approach-4-left#1 · pipeline-3** (471s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → 8i to 10 yards right of the pin. Wind -2 yd (3 mph helping), elevation +4 yd (14 ft uphill), crosswind 10 mph pushes left. Risk bunker left.

**par3-5#0 · single** (19s; position WRONG; code's club 5i, said none)  
> What should I hit on 5?  
> → To determine the best club for hole 5, I need to know where the ball is. Are you on the tee, or have you hit your first shot yet? If you're on the tee, I'll need the hole's yardage and hazards to suggest the right club.

**par3-5#0 · pipeline-2** (27s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Hit the 5i to the best target, 12 yd left of the pin. The 5i carries 169 yd, 4 yd to spare, and the wind helps hold the ball left.

**par3-5#0 · pipeline-3** (71s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → 5i to 12 yd left of the pin. The 5i gives 4 yd to spare on the target, wind is into you, and the pin distance plays 10 yd shorter. Attack the green with confidence.
