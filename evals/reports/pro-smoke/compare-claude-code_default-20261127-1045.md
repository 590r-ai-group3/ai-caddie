# Caddie design comparison: claude-code:default

2026-11-27 10:45 · 3 scenarios, 4 turns per design · num_ctx 16384 · think model default · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) |
| Right hole + position | 1/4 (25%) | 4/4 (100%) | 4/4 (100%) |
| Club = code's club | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) |
| Club within one | 4/4 (100%) | 4/4 (100%) | 4/4 (100%) |
| All numbers grounded | 3/4 (75%) | 4/4 (100%) | 4/4 (100%) |
| Asks when info missing | – | – | – |
| No club for rules Q | – | – | – |
| Mentions key number | – | – | – |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 2.8 | 2.0 | 3.0 |
| Seconds per turn (mean / p90) | 22.8 / 30.9 | 9.8 / 12.5 | 17.7 / 21.7 |
| Prompt tokens per turn | 103,328 | 4,782 | 7,607 |
| Largest single prompt | 46,486 | 3,156 | 3,160 |
| Output tokens per turn | 31 | 466 | 958 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**approach-4-left#0 · single** (22s; position WRONG; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9-iron, aimed about 12 yards right of the pin.** The wind should carry it about 10 left, back toward the flag.  - **Plays about 139 instead of 150.** It's 11 ft uphill, but the thin air takes off about 11 yards and there's a little helping wind. A stock 9-iron carries 136. - **Why aim right:** there's a bunker just short and left of the green, about 5 yards off your line. The crosswind (around 11 mph, gusting to 18) pushes the ball left. Aiming right keeps that bunker mostly out of play. The right-side bunker is about 16 yards off the line, so the right-to-left wind leaves room on that side. - **The miss:** a little short is fine. The front of the green is at 133 and the pin is in the middle at 150.  There are two things to know about this advice. You have no dispersion numbers for your 9-iron in your profile, so the target is based on a typical amateur's misses. The weather data is from Nov 23 and didn't update when I refreshed it. If the wind you feel isn't coming from your right at around 10 mph, aim closer to the pin. If it's calm, take the 9-iron and swing a bit harder or hit a smooth 8.

**approach-4-left#1 · single** (12s; position ok; code's club 8i, said ['8i']; ungrounded [7.0])  
> Actually I'm 10 yards further back.  
> → **Take the 8-iron and aim about 10 yards right of the pin.** The wind should move it about 10 left, back to the flag.  - **Plays about 149 instead of 160.** It's 14 ft uphill, but the thin air takes off about 12 yards and there's a slight helping wind. A stock 8-iron carries 146, just short of the number. - **Same shape as before:** the bunker short-left of the green is 5 to 6 yards off your line. The crosswind (around 11 mph, gusting to 18) pushes the ball toward it, so start it right. The right bunker is about 16 yards off the line, so you have more room on that side. - **The miss:** a little short is still fine. The front of the green is at 143 and the pin is in the middle at 160. If you're between clubs, swing the 8 fully rather than taking a softer 7, because long leaves you a tougher chip.  The same caveats apply: the target is based on a typical amateur's misses, and the wind reading is from Nov 23. If the wind you feel is lighter, aim closer to the pin.

**approach-4-left#0 · pipeline-2** (8s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → 9-iron, aimed 12 yards right of the pin, and let the 10 mph crosswind bring it back left onto the green. It plays like 141, so you'll need a solid strike since the 9-iron is 5 yards short of that number, but aiming right keeps you clear of the left bunker short of the green.

**approach-4-left#1 · pipeline-2** (6s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → **8-iron, aimed 10 yards right of the pin**; the numbers already account for you being back there. It plays like 148 with the slight help and thin air, and the 10 mph crosswind will bring it back left toward the hole. Starting it right also keeps you away from the left bunker short of the green.

**approach-4-left#0 · pipeline-3** (15s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Smooth 9-iron, aim 12 yards right of the pin and let that 10 mph crosswind bring it back left. It plays like 141, your 9i carries 136, so it'll get past the front at 133 without running long. Just don't pull it, that left bunker at 123 to 129 is only 6 yards off the line and the wind's already heading that way, so commit to the right side and swing.

**approach-4-left#1 · pipeline-3** (18s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → 8 iron, aim 10 yards right of the pin and let that 10 mph crosswind bring it back left. It plays like 148 and your 8 carries 146, so a solid swing gets it home. Just don't pull it, because left brings in the bunker 6 yards off the line.

**par3-5#0 · single** (26s; position WRONG; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → **5-iron, aimed about 12 yards left of the pin. The wind should bring it back to the flag.**  - **It plays 165, not 176.** The tee is 13 ft above the green, there's a light headwind, and the thin air adds carry. Your 6i carries 162 and your 5i carries 169. - **Take the 5i.** There are bunkers short left and short right, ending at 161–164. A 6i that comes up a bit short lands in them. The green runs back to 189, so you have room behind the pin. - **Aim left for the wind.** About 10 mph is blowing left to right and should push the ball roughly 10 yards right. Start it at the left half of the green.  Two caveats: - The target comes from a typical amateur's misses, because your profile has no dispersion data for these clubs. - The weather reading is from the 23rd. If the wind feels different on the tee, tell me and I'll refresh it.

**par3-5#0 · pipeline-2** (12s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Hit the 5-iron at a spot 12 yards left of the pin. It plays like 166 with the slight drop and thin air, even into a 5 mph breeze, so the 5-iron gives you 4 yards to spare. Aiming left lets the wind push it back toward the flag, and both bunkers are short of the middle of the green.

**par3-5#0 · pipeline-3** (16s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Smooth 5-iron, aim 12 yards left of the pin and let that 5 mph breeze push it back right. It's playing like 166 to that spot and the 5i carries 169, so you've got 4 yards to spare and plenty to clear those front bunkers. Don't talk yourself down to the 6i, just commit and make a full swing.

**tee-7#0 · single** (31s; position WRONG; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → **Driver, aimed about 9 yards right of the centre line. The left-to-right… correction: the wind blows right to left, so it should carry the ball about 16 yards left, back into the fairway.**  - **Wind:** about 11 mph across from the right. Starting it right means the wind brings it back to the middle instead of pushing it into the left rough. - **Bunker:** there's a fairway bunker on the right, 215 to 230 yards out, about 18 yards off the line. Your driver goes 195 in the air and about 236 with roll, so it's in range. With the wind moving the ball left, the aim keeps that bunker out of play. - **No forced carry:** there's no dogleg, and the water on the right is only 19 to 26 yards from the tee, so it shouldn't come into it. The hole plays a little shorter than the card because the air is thin, even though the green sits 17 feet above the tee.  This is the hardest hole on the card, so keep it simple. Hitting the fairway matters more than distance, and you'll still have a long approach either way. Expect to find the fairway about half the time. Starting it right is only slightly better than aiming straight down the middle; the main thing is to keep it away from the right side.  The target is based on a typical amateur's misses, because your profile has no driver dispersion yet.

**tee-7#0 · pipeline-2** (13s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver, aimed about 9 yards right of the hole line, since the wind will move the ball about 16 yards left and bring it back toward the middle. Even your best drive won't get all the way to that spot, so it's a full swing down there to set up the approach on the hardest hole on the course. The right-side bunker sits 18 yards off the line, so don't start it any further right than that.

**tee-7#0 · pipeline-3** (22s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver, start it 9 yd right of the hole line and let the wind bring it back left to the centre of the fairway. The aim allows for the wind moving it 16 yd left, and with the green out of reach from 350 yd this one's all about position. Just don't bail right where the bunker sits 18 yd off the line at 215 to 230 yd, so if you miss, miss left and make a committed swing.
