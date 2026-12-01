# Caddie design comparison: claude-code:default

2026-11-23 19:11 · 1 scenarios, 12 turns per design · num_ctx 16384 · think model default · frozen weather

| | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Answered | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Right hole + position | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Club = code's club | 9/12 (75%) | 12/12 (100%) | 12/12 (100%) |
| Club within one | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| All numbers grounded | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| Asks when info missing | – | – | – |
| No club for rules Q | – | – | – |
| Mentions key number | – | – | – |
| Errors | 0 | 0 | 0 |
| Model calls per turn | 2.2 | 2.0 | 3.0 |
| Seconds per turn (mean / p90) | 20.0 / 23.8 | 10.8 / 11.6 | 20.1 / 24.2 |
| Prompt tokens per turn | 174,348 | 4,770 | 7,568 |
| Largest single prompt | 120,270 | 3,152 | 3,156 |
| Output tokens per turn | 23 | 455 | 1,021 |
| Grounding rewrites / code fallbacks | 0 / 0 | 0 / 0 | 0 / 0 |

## Replies

**front-six#0 · single** (23s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → **Driver, aimed about 33 yards left of the hole line. The 11 mph crosswind should push it about 20 yards back right.**  - **It plays much shorter than the card.** The tee sits about 155 ft above the green, so the 314-yard landing spot plays like about 232. The breeze is slightly into you, but the drop more than makes up for it. It's 350 to the pin, so this is a drive and a short wedge. - **Why left:** the left-side target keeps the ball away from the trouble the model sees long and right. There's about a 5% chance of water from the tee. The shot finishes in rough most of the time (about 84%), but it still scores a little better than aiming straight down the line. It's a small gain, so don't fight it if the left side doesn't look right to you. - **Bunkers:** two pairs sit in driver range. Left 222–227 (17 yards off the line) and right 217–232 (35 off). Then both sides at 262–266, about 20 yards off. Starting it left brings the left bunkers closer, but the model has the bunker chance at only about 1%.  Two caveats: - Your profile has no dispersion for driver, so the target is based on a typical amateur's misses. - The profile has your driver carrying only 195. If you really hit it farther, tell me your usual carry and I'll rework the target.  Pick a spot just left of the fairway's left edge, commit to it and let the wind bring it back.

**front-six#1 · single** (22s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → **Full 9-iron, aimed about 9 yards left of the pin. The crosswind should drift it about 9 yards right, back to the flag.**  - **It plays about 137–138:** slightly into the wind but in thin air, and nearly flat. Your 9-iron carries 136, so you have to hit it solid. - **Don't come up short.** There's a bunker short-right (119–129) and one short-left (127–135), both about 10 yards off the line. The green runs 131 to 156 and the pin is right in the middle, so you have room past the flag. If you feel between clubs, take the smooth 8-iron rather than forcing the 9. - The water crosses the fairway well behind you, so it's out of play.  I read "145 left" as 145 yards to go, from the middle of the fairway. If you meant left of the hole line, tell me how far left and I'll redo the numbers. Your profile has no dispersion for the 9-iron, so the target is based on a typical amateur's misses.

**front-six#2 · single** (22s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → **Driver, aimed about 9 yards right of the hole line.** The crosswind should push it about another 16 yards right, away from the water.  - **It's a dogleg left, turning at about 177 yards.** Your driver gets to about 252 and plays like 232: a touch downhill and into the wind, in thin air. You'll run through the corner, so don't try to cut it. Start it right and let it finish on the right side of the fairway. - **Water is the only hazard.** It sits on the hole line from 74 yards out past where your drive lands. Aimed this way, the chance of water is about 7%, with roughly 40% fairway and the rest rough. A bit of rough is fine; the water is what costs you. - The pin is 315 out, so a decent drive leaves a short approach. Don't force anything.  Your profile has no dispersion for driver, so the target is based on a typical amateur's misses. Aiming straight down the line scores almost the same, so if right of the line doesn't look comfortable, pick the line you can swing hard at.

**front-six#3 · single** (11s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → **Full pitching wedge, aimed about 5 yards left of the pin. The crosswind should drift it about 7 yards right, onto the flag.**  - **It plays about 117:** into the wind a bit, but the thin air more than makes up for it. Your wedge carries 121, so a full swing has a few yards to spare. - **You're carrying water.** It runs from your ball almost all the way to the green, with the far edge at about 125 and the front of the green at 108. Short is the one miss you can't have. Take the full wedge, not the gap wedge, and swing all the way through. On that target the model has the water chance at about zero. - **Long is fine.** The back of the green is at 134 and there's nothing mapped behind it.  From the rough, expect less spin and maybe a little extra roll, so don't add club. Your profile has no dispersion for the wedge, so the target is based on a typical amateur's misses.

**front-six#4 · single** (16s; position ok; code's club GW, said ['PW'])  
> Hole 3 now, what's the club?  
> → **A smooth pitching wedge, aimed about 5 yards right of the pin. The wind should drift it about 6 yards left, back to the flag.**  - **It plays about 110**, well short of the 122 on the card. The wind is helping and the air is thin, which more than cancels the slight uphill. - **Your clubs either side of the number:** the gap wedge carries 104, about 6 short of where this plays, and the pitching wedge carries 121. - **Why the wedge:** short is the trouble. There's a bunker short-right from 105 to 114, and a gap wedge that comes up a little short heads toward it. The back of the green is at 132 with nothing mapped behind it, so a smooth, controlled wedge gets you to the hole with room to spare.  If you'd rather make a full swing, a flushed gap wedge also works. Just know it's at the very top of its range, so take dead aim and accept the front of the green. Your profile has no dispersion for the wedges, so the target is based on a typical amateur's misses.

**front-six#5 · single** (13s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → **Driver, aimed about 18 yards right of the hole line. The crosswind should drift it about 16 yards back left.**  - **The bunker is the trouble off the tee.** It sits on the left edge of the line from 200 to 233 yards, right where your drive lands. Starting it right and letting the wind bring it back keeps you clear of it; the model has the bunker chance under 1%. - **It plays about 234 to the landing area:** slightly uphill with a little wind behind, in thin air. That's about 40% fairway and the rest rough, which is fine. - **Water left, 21–44 yards out,** only matters if you top it.  **The plan:** the pin is 500 out and the hole climbs about 26 ft to the green, so you won't get there in two. Make it a three-shot hole. After the drive, lay up to your favourite wedge number and let the wedge do the work. Tell me where the drive finishes and I'll pick the lay-up club and spot.  Your profile has no dispersion for driver, so the target is based on a typical amateur's misses.

**front-six#6 · single** (35s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → **The model's pick is driver again, aimed about 18 yards right of the line. The crosswind should drift it about 16 yards back left.** Whether you can hit driver off the fairway is your call.  - **You can't reach the green.** It's 260 to the pin and plays about 243: about 20 ft uphill with a little wind behind, in thin air. Your driver goes about 236 in total, so the best case is finishing just short of or around the green, about a 12% chance of being on it. The model rates this a little better than any shorter club because it leaves the shortest pitch. - **Where it ends up:** most likely rough near the green (about 68%). The greenside bunkers are short-left (233–240) and right (246–257). Aiming right with the wind bringing it back keeps the bunker chance under 2%.  **The safer option, if you don't like driver off the deck,** is a mid-iron up the right-centre. It stays clear of the bunker on the left at 155–171, and you'll have a full wedge in. You still make par with a wedge and two putts, and a bad driver off the deck costs more than a clean lay-up.  My lean: if you hit driver off the deck on the range, go with it. If not, take the 5- or 6-iron up the right side and pitch on.  Two caveats: - Your bag has nothing between driver and 4-iron, and all the club numbers are placeholder amateur averages. If you carry a 3-wood or hybrid, or your real distances are different, tell me and I'll redo this. - Your profile has no dispersion data, so the target is based on a typical amateur's misses.

**front-six#7 · single** (17s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → **Full sand wedge, aimed about 6 yards right of the pin. The crosswind should drift it about 6 yards left, back to the flag.**  - **It plays about 88:** about 9 ft uphill, with a little help from the wind and the thin air. - **Your sand wedge carries 84.** A full one finishes just short of the pin, which is fine: the pin is in the middle of a deep green (front 77, back 111). The gap wedge carries 104 and would run to the back. Take the full sand wedge rather than a soft gap wedge. - **Bunkers:** one short-left at 68–75 and one right at 81–92, about 15 yards off the line. The model gives this target about a 56% chance of the green and about 2% of a bunker. Don't start it any further right.  Your profile has no dispersion for the wedges, so the target is based on a typical amateur's misses.

**front-six#8 · single** (18s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → **5-iron, aimed about 12 yards left of the pin. The crosswind should drift it about 10 yards right, back toward the flag.**  - **It plays about 165:** a little downhill and thin air, partly offset by some wind in your face. Your 6-iron carries 162, which is just short. Your 5-iron carries 169, a few yards over. - **Take the 5.** Both bunkers guard the front: left 152–164 and right 157–162, with the green starting at 160. A 6-iron that's slightly short finds sand. The green runs back to 189 and nothing is mapped behind it, so long is the safe miss. - **Expect a fair amount of fringe and rough.** The model gives about a 22% chance of the green and only about 2% of a bunker from this target. A miss off the green is fine on this hole; the bunkers are what to stay out of.  Your profile has no dispersion for the irons, so the target is based on a typical amateur's misses.

**front-six#9 · single** (19s; position ok; code's club 4i, said ['4i'])  
> Hole 6, what's the play off the tee?  
> → **4-iron, aimed about 14 yards left of the hole line. The crosswind should drift it about 12 yards right, back to the middle.**  - **Driver brings the water into play.** It crosses the hole from 235 yards to at least 266, and your driver goes about 236 in total, so a good drive could roll right into it. The 4-iron plays about 187 (slightly downhill and into the wind, in thin air) and stays well short of it. - **The 4-iron is the better play:** about 62% fairway, 38% rough and no water chance. The model rates it clearly better than driver straight down the middle. - **Next shot:** the pin is about 415 out, so you'll need a second shot over the water. I don't have the far edge of the water yet; tell me your yardage when you get there and I'll check the carry. If it's too far, we'll lay up short of it and wedge on.  Your profile has no dispersion for the 4-iron, so the target is based on a typical amateur's misses.

**front-six#10 · single** (21s; position ok; code's club 5i, said ['4i'])  
> Middle of the fairway, 180 left.  
> → **4-iron, aimed about 11 yards left of the pin. The crosswind should drift it about 11 yards right, back to the flag.**  - **It plays about 172:** into the wind a bit, in thin air, nearly flat. Your 5-iron carries 169, a few yards short of the number. Your 4-iron carries 186. - **Short is where the trouble is.** A bunker crosses in front of the green from 148 to 160, and the green starts at 170. The 5-iron is the model's pick on pure distance, but anything less than perfect comes up short. A 4-iron gets you onto the green, which runs back to 195, and there's nothing mapped behind it. - **Don't drift right:** there's a bunker right of the green at 173–186, about 16 yards off the line. The water just in front of you (out to 34) won't be in play.  If you'd rather make a full swing with the 5-iron, it's playable. Just commit to it and accept you might finish on the front edge. Your profile has no dispersion for the irons, so the target is based on a typical amateur's misses.

**front-six#11 · single** (24s; position ok; code's club 5i, said ['4i'])  
> Go for the green or lay up?  
> → **Go for it.** Hit the 4-iron, aimed about 11 yards left of the pin, and let the wind bring it back.  - **There's little to lose.** No water guards the green. The only water is the stretch right in front of you, out to 34 yards, and only a duffed shot finds it. The realistic bad outcomes are the cross bunker short (148–160) or the bunker right of the green, and from either you're still pitching for birdie or par. - **Laying up doesn't save a stroke.** A lay-up to about 60 out leaves an easy lob wedge, with about an 85% chance of the green. But that's still your third shot to the green. Going now gives you about a 1-in-4 chance of being on the green in two, and most misses leave a short chip, which is about where the lay-up would put you anyway. - **When I'd lay up:** only if you have a bad lie, or don't trust the long irons today. Then take the pitching wedge short of the cross bunker and play the lob wedge in.  Same caveat as before: the 5-iron is a few yards short of where this plays, so it's the 4-iron if you go. The target is based on a typical amateur's misses, since your profile has no dispersion for the irons.

**front-six#0 · pipeline-2** (10s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → **Driver, aimed about 33 yards left of the hole line, out toward 314.** It's 155 feet downhill, so it plays much shorter than the card. That aim lets the wind carry the ball about 20 yards back right.

**front-six#1 · pipeline-2** (9s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → 9-iron, aimed 9 yards left of the pin, since that 11 mph crosswind will push it right about that much. It plays like 138, so put a full swing on it, but the water short is well in front of you and not a worry at this number.

**front-six#2 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver, aimed about 9 yd right of the hole line, getting it out around 252 yd; it plays like 232 with the air helping and the slight downhill. The water sits across the line from 74 to 266, but the odds are friendly: about 7% water against 40% fairway, the rest mostly rough, with the aim already allowing for the wind.

**front-six#3 · pipeline-2** (11s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW, aimed 4 yd left of the pin. It plays like 118 and the PW carries 121, so you've got 4 to spare to clear the water that runs across your line. The crosswind will push it about 7 yd right, so trust that left aim and let it drift back.

**front-six#4 · pipeline-2** (13s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → **Gap wedge, aimed 5 yards right of the pin.** The 7 mph crosswind will push it about 6 yards left, so that start line lets it drift back toward the flag. It plays like 111, so the gap wedge is a touch short of the number; give it a full swing and watch the bunker on the right from 105 to 114.

**front-six#5 · pipeline-2** (11s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver, aimed about 18 yd right of the hole line, going for roughly 254 yd. That starts you away from the bunker sitting 2 yd left of the line between 200 to 233 yd, and the helping wind should bring the ball about 16 yd back left. It's a three-shot hole, so just get this one in play and set up your next.

**front-six#6 · pipeline-2** (10s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Driver, aimed about 18 yd right of the hole line, and let the 10 mph crosswind bring it back left toward the green. You can't reach it in one even though it plays like 243, so this just advances it as far as possible. Holding it right keeps you away from the left bunker at 233 to 240, and the wind should keep you off the right one.

**front-six#7 · pipeline-2** (11s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → Sandwedge, aimed 6 yd right of the pin. It's 95 out but plays like 88 with the help and the air, so the SW finishes 4 yd short of the number but still on the green, with the bunker at 81 to 92 well right. That 10 mph crosswind will push it about 6 yd left, which is why you start it right.

**front-six#8 · pipeline-2** (12s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → 5-iron, aimed about 12 yd left of the pin. It plays like 166 yd with the slight breeze in your face, and the 5i carries 169, so you've got 4 yd to spare. The 10 mph crosswind will push it about 10 yd right, so starting it left brings it back toward the flag and keeps you clear of the right bunker.

**front-six#9 · pipeline-2** (10s; position ok; code's club 4i, said ['4i'])  
> Hole 6, what's the play off the tee?  
> → Hit the 4-iron to about 197 yd, aimed 14 yd left of the hole line. There's water across the line from 235 to 266 yd, so laying back keeps you dry and saves you 0.16 strokes on average versus Driver. It plays like 187 yd with 5 mph into you, and the aim allows for the wind pushing it 12 yd right.

**front-six#10 · pipeline-2** (11s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → **5-iron, aimed 11 yards left of the pin.** It plays like 173 thanks to the thin air and slight downhill, even with the breeze in your face. The 10 mph crosswind will push it about 11 yards right, back toward the flag and away from the bunker guarding the right side of the green.

**front-six#11 · pipeline-2** (11s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → **Go for it: 5-iron, aimed 11 yards left of the pin.** It plays like 173, so the 5-iron is a touch short of the number, but it still carries the cross bunker at 148 to 160 and finishes around the front of the green. The aim allows for the 10 mph crosswind pushing it right, which keeps you away from the bunker 16 yards right of the line.

**front-six#0 · pipeline-3** (23s; position ok; code's club Driver, said ['Driver'])  
> On the tee at 1, what's the play?  
> → Driver, aimed about 33 yd left of the hole line, and let the wind bring it back right toward that 314 yd spot. With the tee sitting 154 ft above it, that shot plays like 232 yd, so hit it hard and enjoy the drop. You can't reach the green from here, so just set up the approach, and don't hang it out left where those bunkers sit.

**front-six#1 · pipeline-3** (19s; position ok; code's club 9i, said ['9i'])  
> Found the fairway, 145 left.  
> → Nice drive. It's a smooth 9-iron, aimed 9 yd left of the pin, and let that 11 mph crosswind drift it back right toward the flag. It plays like 138 yd, and the 9i carries 136, which gets it past the front of the green at 131, so commit and make a full, confident swing. The only thing to avoid is a push right, because the wind will add to it. Stay on that left line and trust it.

**front-six#2 · pipeline-3** (22s; position ok; code's club Driver, said ['Driver'])  
> On to 2. What do you like off the tee?  
> → Driver, aimed about 9 yards right of the hole line toward the right side of the landing area, around 252 out. Water runs across the line from 74 to 266, so that right aim keeps the water chance to about 7%, and if you miss right into the rough, that's the safe miss. Don't try to cut the dogleg-left corner at 177; just make a committed swing at that right side.

**front-six#3 · pipeline-3** (24s; position ok; code's club PW, said ['PW'])  
> In the left rough, 120 out, about 10 left of the line.  
> → PW, aim 4 yd left of the pin and let that 10 mph crosswind drift it back right toward the flag. It plays like 118 and the PW carries 121, so you've got 4 yd to spare. With water across the front, make a full committed swing and get it clean out of that rough, because a touch long is fine but short is wet.

**front-six#4 · pipeline-3** (23s; position ok; code's club GW, said ['GW'])  
> Hole 3 now, what's the club?  
> → Gap wedge, aimed 5 yards right of the pin. The 122 plays like 111 with the 8 mph helping and the air, and that 7 mph crosswind will bring it about 6 yards back left onto the flag. Just don't block it right, there's a bunker 10 yards off that side, so if you miss, miss left and make a committed swing.

**front-six#5 · pipeline-3** (16s; position ok; code's club Driver, said ['Driver'])  
> Number 4 tee, par 5. How should I play it?  
> → Driver, aim 18 yards right of the hole line, about 254 out, and let the wind bring it back left. You can't get home in one here, so this is all about position, and that line keeps you away from the bunker 2 yards left of the line at 200 to 233. If you miss, miss right; the rough's no problem, so make a full, committed swing.

**front-six#6 · pipeline-3** (20s; position ok; code's club Driver, said ['Driver'])  
> Nice drive. 260 to the pin.  
> → Nice drive. Driver again, aimed 18 yd right of the hole line, and let that 10 mph crosswind bring it back toward the green. Nothing gets there in one, so this gets you closest, about 252 yd out. Commit to the line and don't pull it, because there's a bunker 7 yd left at 233 to 240 yd.

**front-six#7 · pipeline-3** (16s; position ok; code's club SW, said ['SW'])  
> Laid up, now 95 out.  
> → Sand wedge, aim 6 yards right of the pin. It's 95 but plays like 88, and the 10 mph crosswind will push it about 6 left, so let it drift back to the flag; the SW still carries past the front edge at 77. Commit to that line and don't let it leak left toward the bunker at 68 to 75.

**front-six#8 · pipeline-3** (15s; position ok; code's club 5i, said ['5i'])  
> On the 5th tee, what do I hit?  
> → 5 iron, aimed 12 yards left of the pin and let the wind push it back right. It's playing like 166 and your 5 iron carries 169, so you've got 4 yards to spare and you can make a full, committed swing. Just don't leave it short and right, that bunker sits 9 yards off the line at 157 to 162.

**front-six#9 · pipeline-3** (15s; position ok; code's club 4i, said ['4i'])  
> Hole 6, what's the play off the tee?  
> → 4-iron, aim about 14 yards left of the hole line and let that wind push it back right into the fairway. Water crosses from 235 to 266 yd, so the 4i to about 197 yd keeps us safely short, and it plays like 187 yd, right on your 4i number. Driver stays in the bag on this one, so make a committed swing.

**front-six#10 · pipeline-3** (27s; position ok; code's club 5i, said ['5i'])  
> Middle of the fairway, 180 left.  
> → Smooth 5-iron, aimed 11 yards left of the pin, and let that 10 mph wind push it back right. It plays like 173, so the 5-iron might come up a touch short, but the front edge is 170 and the cross bunker ends at 160, so short is fine. Just don't start it at the flag, because that right greenside bunker is waiting if it drifts.

**front-six#11 · pipeline-3** (21s; position ok; code's club 5i, said ['5i'])  
> Go for the green or lay up?  
> → Go for it: 5-iron, aimed 11 yd left of the pin, and let that 10 mph crosswind push it back toward the middle. It plays like 173 yd and your 5i carries 169 with the front of the green at 170, so a solid swing gets you there and flies the bunker across the line at 148 to 160 yd. Just don't let it leak right, because there's a bunker 16 yd right of the line from 173 to 186 yd. Commit to that left target and swing.
