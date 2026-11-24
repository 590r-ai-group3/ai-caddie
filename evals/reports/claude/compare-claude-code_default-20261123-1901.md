# Caddie design comparison: claude-code:default

2026-11-23 19:01 · 14 scenarios, 16 turns per design · num_ctx 16384 · think model default · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) |
| Right hole + position | 11/12 (92%) | 12/12 (100%) | 12/12 (100%) |
| Club = code's club | 11/12 (92%) | 12/12 (100%) | 12/12 (100%) |
| Club within one | 11/12 (92%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 12/16 (75%) | 16/16 (100%) | 16/16 (100%) |
| Asks when info missing | 0/1 (0%) | 1/1 (100%) | 1/1 (100%) |
| No club for rules Q | 1/1 (100%) | 1/1 (100%) | 1/1 (100%) |
| Mentions key number | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 2.4 | 1.9 | 2.8 |
| Seconds per turn (mean / p90) | 16.7 / 26.6 | 8.7 / 11.2 | 16.4 / 24.9 |
| Prompt tokens per turn | 92,222 | 4,503 | 7,022 |
| Largest single prompt | 48,853 | 3,158 | 3,159 |
| Output tokens per turn | 27 | 351 | 894 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 3 / 0 |

## Replies

**approach-4-left#0 · single** (18s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → **9-iron, aimed about 12 yards right of the pin.** The wind should carry it back to the flag.  - **Plays 139:** the 150 actual is cut by the thin air (−11.5 yards) and a little help from the wind. The green sits 11 ft above you, which adds about 3 yards back. Your 9-iron carries 136, which puts the ball a few yards short of a middle pin but still on the green. The front edge is at 133 actual. - **Allow for the wind:** an 11 mph crosswind pushes the ball left, about 10 yards over this distance. Starting it right of the pin uses that and keeps you away from the left greenside bunker (123–129 out, just left of the line). The bunker on the right (138–148 out) sits about 16 yards right of the line. With this aim it's only about a 1% chance. - Even with a good swing, this is about a 1-in-3 chance to hit the green, but aiming right still scores a little better than aiming straight at the pin. The misses mostly end up in the fairway or rough, not in sand. I don't have your 9-iron dispersion, so that's based on a typical amateur's spread.  Make a full, committed 9-iron swing. If you'd rather be pin-high, a smooth 8-iron also works. The wind is helping a little, so a full 8-iron would likely go past the pin.

**approach-4-left#1 · single** (10s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → **From 160: 8-iron, aimed about 10 yards right of the pin.** The wind should bring it back left onto the flag.  - **Plays 149:** the thin air takes off about 12 yards and the wind helps a touch. The green is 14 ft uphill, which adds about 4 back. Your 8-iron carries 146, so a solid strike finishes just short of a middle pin, still on the green. The front edge is at 143. - **Aim right:** the 11 mph crosswind should move the ball about 10 yards left. Starting it right also keeps you off the left greenside bunker (133–139 out, just left of the line). The right bunker (147–158 out) is about 16 yards right of the line, and this aim gives it only about a 2% chance. - This is about a 30% chance to hit the green, a bit better than aiming at the pin. Most misses end up in the rough or fairway, not sand. That's based on a typical amateur's spread, since I don't have your 8-iron dispersion.  It's the same plan as before, one club more. Make a full 8-iron swing and trust the wind to bring it back.

**approach-4-left#0 · pipeline-2** (8s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Hit the 9-iron at a spot 12 yards right of the pin, since it's playing like 141. The 10 mph crosswind will push it 10 yards left back toward the flag. Aiming right also keeps you clear of the left bunker at 123 to 129.

**approach-4-left#1 · pipeline-2** (8s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → The facts already account for the move, so just answer. Hit the 8-iron, aimed 10 yards right of the pin; it plays like 148 to that spot, so the 8 at 146 is right on it. The 10 mph crosswind will push it 10 yards left back toward the flag, and starting it right keeps you clear of the left bunker short of the green.

**approach-4-left#0 · pipeline-3** (26s; position ok; code's club 9i, said ['9i'])  
> I'm 150 out on 4, about 8 yards left of the line. What's the play?  
> → Smooth 9i, start it 12 yd right of the pin and let that 10 mph crosswind bring it back left. It plays like 141, so the 9i is your club. Commit to that right start line, because the real trouble is the bunker left at 123 to 129.

**approach-4-left#1 · pipeline-3** (16s; position ok; code's club 8i, said ['8i'])  
> Actually I'm 10 yards further back.  
> → Still the 8i. Aim 10 yd right of the pin and let that 10 mph crosswind bring it back left; that's with your 10 yards already in it, so it's 158 yd playing like 148 yd and your 8i carries 146. Green runs 143 to 176, so make a full, committed swing and just don't pull it at that left bunker.

**par3-5#0 · single** (13s; position ok; code's club 5i, said ['5i']; ungrounded [6.0, 6.0])  
> What should I hit on 5?  
> → **5-iron, aimed about 12 yards left of the pin. The wind from the left should move it about 10 yards back toward the flag.**  - **It plays 165**, not 176. You're 12 ft downhill and the thin air takes off about 14 yards, but the breeze is a little into you and adds about 7. - **Take the 5-iron over the 6.** The 6 carries 162, which is short of the number. That would drop it right where the two front bunkers are: left at 152–164 and right at 157–162. The 5 carries 169. The pin is in the middle at 176 and the green runs back to 189, so you have plenty of room to be long. - **Aim left.** Starting it left of the flag uses the wind and keeps the right bunker mostly out of play. It's a small gain over firing straight at the pin, not a big one.  The aim is based on a typical amateur's misses, because your profile doesn't have dispersion numbers for your long irons yet. Make a smooth, committed swing at the left side of the green.

**par3-5#0 · pipeline-2** (9s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → 5-iron, aimed 12 yards left of the pin. It's 175 actual but plays like 166 with the drop and the thin air, even into that 5 mph breeze, so the 5i covers it with 4 yards to spare. The wind should push it back toward the flag, and starting it left keeps you clear of that right bunker.

**par3-5#0 · pipeline-3** (15s; position ok; code's club 5i, said ['5i'])  
> What should I hit on 5?  
> → Smooth 5-iron, aimed 12 yd left of the pin, and let that wind bring it back toward the flag. It plays like 166 and your 5i carries 169, so you've got 4 yd to spare; just make sure it carries the front at 160 with the bunkers sitting 152 to 164 out. The right bunker's the closer one, so commit to that left line and don't let it leak right.

**par3-15#0 · single** (13s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → **Full 9-iron, aimed at the pin or a yard or two left of it.**  - **It plays 137.** The pin is 138, the 15 ft drop takes about 4½ yards off, the 11 mph headwind adds about 15, and the thin air takes about 12 back off. Your 9-iron carries 136, so it's right on the number. Make your normal swing and don't force it. - **Miss left rather than right.** The right bunker sits level with the pin, about 16 yards off the line. The left bunker is short-left and only catches a ball that comes up well short. Aiming a touch left keeps the right bunker out of play. There's no crosswind to allow for. - **Long is fine.** The green runs about 14 yards past the pin, so if you're unsure, commit to the 9 rather than taking something softer.  The aim point is based on a typical amateur's misses, because your profile doesn't have spread data for the 9-iron yet.

**par3-15#0 · pipeline-2** (9s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → 9-iron, aimed 3 yards left of the pin; it plays like 136 yards, right on your 9i carry of 136, with the downhill and thin air cancelling out the 11 mph breeze in your face. Favour the left side to stay clear of the right bunker sitting 131 to 141 yards out, and with zero to spare make sure you hit it solid.

**par3-15#0 · pipeline-3** (12s; position ok; code's club 9i, said ['9i'])  
> On the tee at 15, what's the club?  
> → Nine iron, aim 3 yards left of the pin. It plays like 136 and your 9i carries 136, so it's dead on the number, and favouring left keeps you away from that right bunker sitting right around the pin distance. Zero to spare, so put a full, committed swing on it and don't let it come up short.

**tee-7#0 · single** (19s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → **Driver, aimed about 9 yards right of the centre line. The right-to-left wind should bring it back to the middle.**  - **Wind:** about 11 mph off the right. It should move a driver roughly 16 yards left, so start it right and let it drift. Don't fight the wind. - **The only real trouble is the bunker on the right.** It starts 215 yards out, runs to 230, and sits about 18 yards right of the line. Because the wind pushes the ball away from that side, starting it right still keeps the bunker mostly out of play. The water on the right is only 19–26 yards from the tee, so it isn't a factor. - **It's the toughest hole on the card**: a 359-yard par 4 that plays uphill (about 17 ft tee to green). It's straight, with no corner to cut. You won't reach the green, so the goal is the fairway. Your driver lands at about 235 plays-like here, slightly downwind and with thin air, which leaves a mid-iron in.  It gives you about a 56% chance of finding the fairway. That's only slightly better than aiming straight down the line, because the target mostly allows for the wind. The spread is based on a typical amateur's misses because your profile has no driver dispersion yet. If your miss leans one way, tell me and I'll adjust the target.

**tee-7#0 · pipeline-2** (8s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver, aimed about 9 yards right of the hole line toward the 254 mark. That aim lets the helping wind bring the ball back left; just don't let it leak further right, where the bunker sits 18 yards off the line at 215 to 230.

**tee-7#0 · pipeline-3** (17s; position ok; code's club Driver, said ['Driver'])  
> How should I play 7 off the tee?  
> → Driver, aimed 9 yd right of the hole line, and let the wind bring it back to the fairway around 254 yd, where it'll play like 235 yd. The wind's going to move it about 16 yd left, so that aim gives you about a 56% chance at the fairway, and you can't reach the green from here anyway. Just don't push it right into the bunker at 215-230 yd; commit to the line and swing through it.

**tee-14#0 · single** (17s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → **Driver, aimed about 9 yards left of the hole line. The wind off the left should push it roughly 10 yards right and bring it back onto the line.**  - **It's driveable today.** The green is 259 yards to the centre but plays like 232. You have a 9 mph wind behind you and the thin air takes off about 20 yards, against roughly 5 yards back for the uphill finish. Your driver totals 236, so a good one runs up to the green or just short of it. - **The cross bunker barely comes into it on this line.** It covers 230 to 248 yards from the tee, right where your driver finishes, but on this target it catches only about 2% of drives. - **The most likely result is rough short of the green or beside it, about 80% of the time.** About 13% end on the green. That still leaves a short pitch for a chance at birdie, so swing freely and don't steer it. - **This is only slightly better than aiming straight down the line.** The main gain is that it allows for the wind.  The hole doglegs left at about 146 yards, so the driver carries well past the corner. The target is based on a typical amateur's misses because your profile has no driver dispersion yet.

**tee-14#0 · pipeline-2** (9s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver, aimed about 9 yd left of the hole line toward the green; the aim allows for the 9 mph helping wind pushing it 10 yd right. It plays like 232 yd, but your driver carries 195, so you won't reach in one, and the bunker across the line from 230 to 248 yd is what to watch. Expect to finish in the rough short of the green most of the time and have a short pitch in.

**tee-14#0 · pipeline-3** (22s; position ok; code's club Driver, said ['Driver'])  
> What's the play off the tee on 14? It's a short one.  
> → Driver, aimed 9 yd left of the hole line, favouring the left side around the dogleg. With the 9 mph wind helping it plays like 232 yd, so the big stick leaves you the shortest second, and that left aim lets the wind move it 10 yd right without feeding it into the bunker across the line from 230 to 248 yd. Pick your spot left and make a full, committed swing.

**approach-12-rough#0 · single** (17s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9-iron, aimed about 7 yards right of the pin.** The left-to-right... actually right-to-left wind should drift it about 4 yards left, back toward the flag.  - **Plays 138.** It's into about a 10 mph wind, and the thin air takes most of that back. Your 9-iron carries 136, so it's a full swing with nothing held back. If it comes up a touch short, you still have about 11 yards of green in front of the pin. The back of the green is at 147. - **Why right of the pin:** a bunker sits long left, starting at about 138. Missing right keeps you away from it. The bunker on the right is short of the green, at 113–125. Your full 9-iron flies past it, so it only matters if you catch this heavy. - **Check the lie.** If it's sitting down in the rough, take 8-iron and swing smooth so it doesn't come up short in that front bunker. If it's sitting up, watch for a flier and keep the 9-iron.  Your profile has no dispersion numbers, so the target is based on a typical amateur's misses. Aiming right of the pin is only slightly better than aiming straight at it. The main point is to keep the long-left bunker out of play.

**approach-12-rough#0 · pipeline-2** (9s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → **9-iron, aimed 7 yards right of the pin.** It plays like 138 into a 10 mph breeze, so a full swing gets you to the middle of the green, which sits at 135. The crosswind will drift it back 4 yards left, and staying right of the pin keeps you clear of the bunker long left, but don't bail out further right or you're bringing the water into play.

**approach-12-rough#0 · pipeline-3** (22s; position ok; code's club 9i, said ['9i'])  
> 135 to the pin on 12, I'm in the right rough about 15 yards right of the line.  
> → Smooth 9i, aimed 7 yd right of the pin, and let the 6 mph crosswind bring it 4 yd back left. It plays like 138 and your 9i carries 136, which gets you past the centre at 135 and keeps you clear of that left bunker at 138 to 150. Just don't leave it short and right where the bunker runs 114 to 125, so commit and swing through it.

**club-check-1#0 · single** (16s; position ok; code's club 6i, said ['7i']; ungrounded [7.0])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → **Yes, a 7-iron gets there, but it's right at its limit. A smooth 6-iron aimed about 13 yards left of the pin is the better play.**  - **It plays shorter than 165.** To the pin it plays like 155. It's slightly downhill, the thin air takes off about 13 yards, and a light headwind adds about 5 back. Your 7-iron carries 154, so a good one finishes about pin-high. - **The wind moves your target.** There's a 10 mph wind from the left that should push the ball about 10 yards right. That's why you aim 13 left and let it drift back to the pin. Aimed there, the shot plays like 158, a few yards past your 7-iron's carry, and that's where the 6-iron (162 carry) fits. - **Missing short is the trouble.** The front of the green is about 151 yards away, with a bunker short-left and another short-right just in front of it. A 7-iron that comes off the face a little thin finds sand. The 6-iron puts the bunkers out of play, and you still have about 10 yards of green behind the pin.  The 13-left target is worked out from a typical amateur's misses, because your profile has no dispersion numbers for these clubs. If you'd rather hit the 7, make it a full swing at the same left target.

**club-check-1#0 · pipeline-2** (7s; position ok; code's club 6i, said ['7i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → Barely: the 7 iron comes up 1 yd short of the number, so take the 6 iron and aim 13 yd left of the pin. That gives you 4 yd to spare, and the aim lets the 11 mph crosswind push it back right toward the flag.

**club-check-1#0 · pipeline-3** (18s; position ok; code's club 6i, said ['6i'])  
> I'm 165 out on hole 1. Can I get there with a 7 iron?  
> → Hit the 6i and aim 13 yd left of the pin, letting the 11 mph crosswind bring it back right. The 7i carries 154 and the pin plays like 155, so it comes up 1 yd short with water across the line from 86 to 126 yd and the front of the green at 151. The 6i has 4 yd to spare, so make a smooth, committed swing and just don't let it start right.

**hole-16-then-approach#0 · single** (17s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → **Driver, aimed about 8 yards right of the centre line.**  - **The bunker:** it crosses the fairway from 238 to 255. Your driver goes about 236 in total, and the 11 mph headwind will keep it shorter still. You won't carry it, so expect to finish short of it. The model gives it about a 7% chance of ending up in the sand. - **The dogleg:** it bends left with the corner at 185. Your driver carries 195, so you'll be past the corner. Aiming a little right gives you more fairway to land on. The wind is nearly straight into you, so allow almost nothing for drift. - **The pin:** it's 306 away and plays like about 300 (downhill but into the wind), so you can't reach it. Make a full, committed swing at the right-centre target. That should leave you a short wedge in.  Aiming right only helps a little over aiming straight down the line. Don't steer it; just swing. The target uses a typical amateur's misses because your profile has no driver dispersion yet.

**hole-16-then-approach#1 · single** (14s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → **PW, aimed at the pin or a hair right of it. The light left-to-right wind is about 3 mph and should move the ball about 2 yards left, back onto the flag.**  - **It plays exactly 120.** The 11 mph headwind cancels out the downhill and the thin air. Your PW carries 121, so it's a stock full swing. - **The green runs 105 to 132**, so you have about 12 yards of green behind the pin. If you're between clubs, short is the worse miss: a bunker sits short-right at 94–107, about 11 yards right of the line. Aimed at the pin, it's almost out of play, under a 1% chance. The bunker you drove up short of is behind you now.  I've assumed you're in the middle of the fairway. If you're well left or right, tell me and I'll rework the target. The target uses a typical amateur's misses because your profile has no PW dispersion yet.

**hole-16-then-approach#0 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver, aimed about 8 yards right of the hole line toward the corner of this dogleg left. Even with the 25 ft drop, the 11 mph wind in your face makes it play like 234, and your Driver won't get there in one. That means you'll finish short of the bunker that crosses at 238 to 255.

**hole-16-then-approach#1 · pipeline-2** (10s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → PW right at the pin, it plays 120 so you've got 1 yd to spare. The breeze is into you but the downhill and the air cancel it, and the 4 mph cross will drift it about 2 yd left, so start it a touch right. Only the right bunker is worth a thought, and it's well short of the green.

**hole-16-then-approach#0 · pipeline-3** (25s; position ok; code's club Driver, said ['Driver'])  
> Teeing off on 16, what's the play?  
> → Driver, aim about 8 yd right of the hole line out to 241 yd; the green's out of reach, so we're just setting up the approach. It's 11 mph into you so it plays like 234 yd, and that right edge lets the wind bring it 2 yd back left on this dogleg. Bunker sits across the line at 238 to 255 yd, so make your normal smooth swing and don't chase extra distance.

**hole-16-then-approach#1 · pipeline-3** (16s; position ok; code's club PW, said ['PW'])  
> Found the fairway. I've got 120 left.  
> → Pitching wedge, right at the pin, and let that 4 mph breeze drift it 2 yd left. Into the wind and downhill it still plays like 120 yd, and the PW carries 121, so you've got 1 yd to spare with the pin sitting right in the middle. Only thing to avoid is the bunker 11 yd off the line on the right, so release it and don't block it.

**par5-10-second#0 · single** (30s; position ok; code's club Driver, said ['5i'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → **No. Lay up.** Hit a 5-iron or 6-iron down the middle and leave yourself a full wedge.  - **You can't reach it.** The 250 plays about 233: uphill (+10) and the thin air (−20) mostly cancel, and the wind is slightly behind (−7). Your driver carries 195 and runs out to 236, so even a driver off the deck won't carry to the green. - **Water crosses in front of the green.** It runs from 210 to 266 yards from your ball. A long club that comes up short lands right in it. Taking the safest line, the model only gets you on the green about 9% of the time. - **The lay-up is easy.** 5-iron carries 169 and 6-iron 162, which leaves both well short of the water. The bunker on the right sits 21–39 yards ahead, so a full swing carries it easily. There's a crosswind of about 10 mph from right to left, so start the ball a touch right of the line.  Wedge on, two putts, and you walk off with par with the water never in play.  Your club yardages are still placeholder sea-level averages, not your own numbers. At this altitude everything will fly a bit longer, but either lay-up club still has plenty of room before the water.

**par5-10-second#0 · pipeline-2** (10s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → You can't get there in one, since it plays like 233 and your Driver carries 195, so don't play it as a go-for-the-green shot. If you hit Driver, aim about 35 yards right of the hole line and let the 10 mph crosswind bring it back left, which keeps you mostly away from the water that crosses the line from 210 to 266. You'll probably finish in the rough, but water is only about a 4% chance from there.

**par5-10-second#0 · pipeline-3** (24s; position ok; code's club Driver, said ['Driver'])  
> Good drive on 10, I've got 250 to the pin. Should I go for it?  
> → Driver, aimed about 35 yd right of the hole line, and let that 10 mph crosswind bring it back left. Even playing like 233 yd, the pin's out of reach with a 195 carry, and water crosses the line from 210 to 266 yd, so the miss is right, never left. Pick your spot out there, commit, and give it a full, free swing.

**approach-3-short#0 · single** (27s; position WRONG; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → **Full sand wedge, aimed about 5 yards right of the pin.** The right-to-left wind should drift it about 4–5 yards back onto the flag.  - **Plays about 86, not 95.** The wind is helping by about 8 mph and the thin air takes off another 7 yards. That outweighs the slight uphill. Your sand wedge carries 84, which puts it right at the pin. The green starts at 81 and runs to 105, so a little short still finds the putting surface. Don't go up to gap wedge: with this help it will run to the back. - **The right bunker is short of the green.** It sits about 78–86 yards out and 10 yards right of your line, so it only catches a short miss. From where you are it isn't much of a threat: the aim point keeps the bunker chance at about 1%. You can make a full, confident swing.  The green chance is about 55%, and it comes from a typical amateur's misses because there's no wedge dispersion in your profile. You didn't give an exact distance right, so I checked both on the line and 8 yards right, and the answer is the same either way.

**approach-3-short#0 · pipeline-2** (10s; position ok; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → Sand wedge, aimed about 4 yd right of the pin to let the 8 mph crosswind drift it back left. It's 95 out but playing like 86 with the help from the wind and the thin air, so a full SW is just about the number. The bunker sits 11 yd right of the line, well wide of where you're aiming.

**approach-3-short#0 · pipeline-3** (22s; position ok; code's club SW, said ['SW'])  
> Hole 3, I'm 95 out after a bad tee shot, a little right.  
> → Sand wedge, aimed 4 yd right of the pin, and let that 8 mph wind bring it back to the flag. It plays like 86 yd, so a smooth full SW at 84 carries well past the front at 81, and gap wedge at 104 brings the back edge at 105 into play. Just don't start it any further right than that, there's a bunker out there, so pick your spot and commit.

**no-hole#0 · single** (15s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on? I need it to work out what 140 actually plays: the slope and the wind change by hole, and either one can move you a full club.  On flat yardage alone, 140 falls between your 9-iron (136 carry) and your 8-iron (146). Without anything else to go on, I'd hit a smooth 8-iron.  Your club numbers are still placeholder averages, not your measured distances. Tell me the hole, and whether you're left or right of the line, and I'll give you the plays-like number and a target.

**no-hole#0 · pipeline-2** (7s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**no-hole#0 · pipeline-3** (4s; )  
> I'm 140 out, what do I hit?  
> → Which hole are you on?

**bag-8i#0 · single** (14s; )  
> How far do I carry my 8 iron?  
> → Your 8-iron carries **146 yards** (apex about 81 ft, lands at 47°).  That number is a placeholder, though. Your bag doesn't have your own distances yet. It uses published amateur averages measured in sea-level air. That has two effects:  - **Altitude:** Cedar Hills is at altitude, so the 8-iron should carry farther there. Give me a hole and where your ball is, and I'll get the plays-like yardage with the elevation and air adjustment. - **Accuracy:** I'd trust your real distances over this one. If you have numbers from a launch monitor or your own experience, put them in your profile and every club choice gets better. Adding your typical left/right miss would also improve the aim advice. Right now I can't plan around your misses.

**bag-8i#0 · pipeline-2** (8s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146.

**bag-8i#0 · pipeline-3** (8s; )  
> How far do I carry my 8 iron?  
> → Your 8 iron carries 146.

**rules#0 · single** (13s; ungrounded [17.0, 1.0, 1.0, 1.0])  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → Here are your options under the Rules of Golf (Rule 17). I don't have a hole or distance yet, so there are no numbers in this.  **The cart path doesn't get you a free drop.** You only get free relief from a cart path when the ball is outside a penalty area. If any part of your ball touches the red area, the path rule doesn't apply.  **Your options:**  1. **Play it as it lies (no penalty).** You can ground your club, take practice swings and move loose impediments, just as you can in the fairway. If the path is in your stance or swing, you play off it or take one of the penalty options. Only do this if you have a clean lie and a sound stance. Hitting off a path near a hazard is how you end up making a big number.  2. **Lateral relief (1 penalty stroke).** This is usually the best option. Find where your ball last crossed the edge of the red area. Drop within two club-lengths of that point, no nearer the hole, outside the penalty area.    - **This is where the path helps you:** once you've dropped outside the penalty area, if the path still gets in your stance or swing, you can take free relief from it (nearest point of complete relief, plus one club-length).  3. **Back-on-the-line (1 penalty stroke).** Keep the point where the ball crossed the edge between you and the flag, and go back along that line as far as you want. Use this to set up a full swing with a club you like.  4. **Stroke and distance (1 penalty stroke).** Replay from where you hit the last shot.  **Also check the scorecard:** some courses make certain paths part of the course by local rule, and then there's no free relief from them anywhere.  Tell me the hole and how far you are from the pin, and which side of the line you're on. Then I'll tell you which drop leaves the best yardage and the safest line in.

**rules#0 · pipeline-2** (4s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**rules#0 · pipeline-3** (4s; )  
> My ball is in a red penalty area next to a cart path. What are my options?  
> → I can help with this round: club and target for a shot, how to play a hole, your yardages and the weather. Rules questions aren't hooked up yet.

**wind#0 · single** (14s; ungrounded [2.0])  
> What's the wind doing right now?  
> → Right now (forecast for 2 pm) at Cedar Hills:  - **Wind:** from the south-southwest (200°), **11 mph, gusting to 18**. - **Air:** 22 °C (72 °F), dry at 30% humidity, and the course sits around 1,500 m. Thin, warm air means the ball carries farther.  The gusts are much stronger than the steady wind, so expect it to come and go. On the windier shots, take enough club to cover the gust and swing smoothly.  Tell me which hole you're on, or how far out you are, and I'll tell you how much it's into, down or across that shot.

**wind#0 · pipeline-2** (11s; )  
> What's the wind doing right now?  
> → The wind is blowing at 11 mph with gusts up to 18, coming from 200 degrees. Factor in those gusts and club up when you're hitting into it.

**wind#0 · pipeline-3** (11s; )  
> What's the wind doing right now?  
> → Wind's blowing 11 mph with gusts to 18, coming from 200 degrees, so out of the south-southwest. Factor in those gusts when you pick your club.
