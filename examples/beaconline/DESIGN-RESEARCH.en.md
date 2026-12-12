# Fantasy tower defense mechanics

[По-русски](DESIGN-RESEARCH.ru.md) · [Play Moonward](https://zoriyai.github.io/Robot-System/play/moonward/)

Review dated 12 December 2026. The comparison uses developer changelogs, design notes and product descriptions. The Moonward tests exercise the shipped browser game.

## What comparable games do

| Game | Documented mechanics | Implication for Moonward |
| --- | --- | --- |
| **Kingdom Rush 6: Genesis** | The 2026 balance patch adjusts starting gold, per-enemy bounties, tower and skill prices, and stage compositions separately. Global tower progression superseded replay-driven individual tower upgrades. Heroes and spells retain distinct development. Barracks units block infantry, enabling area damage from other towers. [Patch 2](https://www.ironhidegames.com/News/Details/540) · [Progression rework](https://www.ironhidegames.com/News/Details/522) · [Knights design notes](https://www.ironhidegames.com/News/Details/472) | Keep immediate kill rewards and in-battle tower levels apart from hero XP. Calculate a viable starting defense for each map and measure the gold gained before the first upgrade. |
| **Orcs Must Die! Deathtrap** | The player starts waves, chooses tactical boons between waves, and uses permanent upgrades back in the hub. Developer patches tune per-enemy coin values independently. [Design director's progression notes](https://robotentertainment.com/news-archive/2024/8/15/orcs-must-die-deathtrap-our-new-loop-and-progression-systems) · [Coin balance](https://robotentertainment.com/news-archive/2025/1/31/patch-108) | Keep planning time under player control. Make incoming threats and the cost of a choice readable before tapping Start. |
| **Thronefall** | Construction and economy happen before a new wave. A controllable character fights alongside defenses. Surviving economic buildings pay income, and each map places different demands on the army. [Developer overview](https://store.steampowered.com/app/2239150/Thronefall/) | Let the hero move in preparation and combat. Test map positions and lane priorities before adding additional currencies or building chains. |
| **Dawn of Defense** | The November 2026 launch pairs commanded warriors with defensive installations, permanent skill trees, tower-unit synergies and ascending difficulties. [Launch design overview](https://store.steampowered.com/news/app/2781660/view/713417933269763299) | Give each hero class useful interactions with a tower role. An explicit next threat makes positioning a tactical choice on short mobile maps. |
| **Element TD 2** | Elements combine into different tower abilities and upgrade paths. Distinct biomes, enemy waves and modifiers change what an effective defense looks like. [Developer press kit](https://www.eletd.com/press) | Try a small, legible interaction before building a large tree. A frosted armored enemy could briefly become vulnerable to a ballista bolt. Check the behavior across all three maps. |
| **GemCraft – Frostborn Wrath** | Gems and spells can modify defenses, riskier waves trade danger for experience, and fixed-loadout trials isolate a tactical puzzle. [Developer overview](https://store.steampowered.com/app/1106530/GemCraft/) | Try an optional wave modifier or a fixed-loadout challenge only after the base campaign passes consistently. Keep failure and recovery understandable. |
| **Dungeon Defenders: Awakened** | Movable combat heroes, placeable defenses, equipment, levels and co-op share a single match loop. [Chromatic Games overview](https://store.steampowered.com/app/1101190/Dungeon_Defenders_Awakened/) | Class identity and arena positioning can carry the core loop. Separate evaluation would be needed for equipment and multiplayer on phones. |
| **The King is Watching** | Prioritize resource production or training through limited simultaneous attention. [Hypnohead overview](https://store.steampowered.com/app/2753900/The_King_is_Watching/) | Budget a choice across few actions. A single visible trade-off is easier to understand than a second upgrade currency. |
| **Dwerve** | Moving in boss fights, turret and trap trees, and deliberate positioning are part of the same loop. [Half Human Games overview](https://store.steampowered.com/app/1132760/) | Test one visibly telegraphed attack and a short move before adding terrain hazards. |

## Implemented and verified

- **Combat economy.** A defeated enemy credits its bounty once. A gold amount appears on the map. Four tower roles can spend gold on two upgrade steps during an active wave. The balance test pays for an otherwise unaffordable upgrade with a kill.
- **Hero progression.** Normal attacks and active skills have independent training tiers. First-time wins give campaign XP. Purchasing a tier preserves lifetime rank and persists through reload. The player can command warriors, mages and archers on the map.
- **Enemy counters and campaign.** Ground mobs can be held by guards. Flying mobs and the boss bypass those guards. Mages chip through armor, archers deal sustained fire, and ballistas cover groups. A three-role touch playthrough completed all 13 waves. [Playtest record](public/evidence.json)

## Kingdom Rush as a mobile design reference

| Area | What Ironhide documents | Moonward implementation |
| --- | --- | --- |
| Touch | Tap an available site before choosing a defense. Ready upgrades have a visible highlight. | An empty site opens four priced choices. An occupied site shows its stats and actions. The menu opens above or below the tile and closes when the player switches to a hero skill. [Mobile guide](https://support.ironhidegames.com/support/solutions/articles/4000223620-kingdom-rush-battles-beginners-guide) · [Developer Q&A](https://www.ironhidegames.com/News/Details/420) |
| Counters | Classic mode has archers, barracks, mages and artillery. Armor creates different counterplay. | Archers target one foe before the technique purchase, mages pierce some physical armor and slow, and guards hold foot enemies within reach of ballista fire. Flying enemies and the boss bypass the guard line. [Classic roles](https://www.ironhidegames.com/News/Details/504) · [Armor guide](https://support.ironhidegames.com/support/solutions/articles/4000223666-armor-types-breakdown-kingdom-rush-battles-guide) |
| Economy | Gold, fixed tower sites and waves are tuned together. | Start-of-stage gold and wave income are listed below. Downgrading returns 55% of the removed tier and its technique, rounded down. Dismantling returns 55% of the remaining investment. [Balance notes](https://www.ironhidegames.com/News/Details/532) |
| Art and motion | Ironhide hand-paints terrain and surfaces contextual information during a battle. | The stage uses original raster sprites with contact shadows, depth ordering and lights matched to the sector. Ballista flight and impact animation show when and where damage happens. [Map devlog](https://www.ironhidegames.com/News/Details/485) · [In-battle information](https://www.ironhidegames.com/News/Details/341) |

The touch test uses real pointer coordinates at 320×640 and 390×844. The combat test proves a shot can miss an enemy leaving the impact area and that repeated upgrade and refund cycles consume gold.

## Economy and combat physics in numbers

Gold is produced by the starting reserve, successful kills and cleared waves. It is spent on placing and leveling towers. Hero XP is a separate campaign budget. Modeling each source and sink makes it possible to tune the timing of a purchase. [Machinations resource model](https://machinations.io/why-machinations) · [Genesis stage balance](https://www.ironhidegames.com/News/Details/540)

| Sector | Start | Gold available from kills by wave | Clear bonuses | Maximum stage gold |
| --- | ---: | --- | ---: | ---: |
| Moon Grove | 220 | 72 / 117 / 72 / 124 | 140 | 745 |
| Ashen Pass | 245 | 117 / 120 / 130 / 81 | 168 | 861 |
| Heart of the Rift | 295 | 117 / 120 / 130 / 81 / 197 | 245 | 1,185 |

A ballista and archer tower cost 165 at the start of Moon Grove, leaving 55. A scout gives 12 gold, taking the player to 67, enough to buy the archer upgrade for 64. Readable bounties and a forecast communicate when the player can make that choice.

Enemy motion is expressed as distance along an authored path. Infantry stops at a guard line while the squad can still fight. Hero movement is a bounded command to a point. Archers, mages and ballistas apply damage when the game resolves the shot. The beams and bolts on screen are feedback. [Distance-based path following](https://docs.godotengine.org/en/stable/classes/class_pathfollow2d.html) · [Projectile overlap model](https://docs.godotengine.org/en/stable/tutorials/physics/using_area_2d.html)

The Ashen Pass probe previously ended at integrity **16 / 14 / 14** with the same starting plan stepped at **30 / 60 / 120 Hz**. With the 60 Hz simulation clock all three synthetic display cadences now finish the identical plan at **14** after **79.283 simulated seconds**. The same experiment yields matching results in the other two sectors. This probe uses stationary automatic attacks. The separate touchscreen playthrough uses hero movement and clears the campaign with 16, 16 and 8 of 16 seal integrity. [Fixed simulation timestep](https://new.gafferongames.com/post/fix_your_timestep/) · [Measured receipt](public/evidence.json)

A ballista bolt moves at 540 map units per second. At 168 units it arrives after about 0.31 seconds. At tier one it damages enemies within 52 units of the impact point. Guards can keep foot enemies in the area, and mage slow can keep a moving target inside until impact.

## Tower tiers and tactical techniques

Ironhide describes three standard tiers per role and a subsequent specialist choice in its classic lineup. Its other titles and Battles illustrate barrages, frost control, burning ground and infantry defense. Moonward has one separately priced technique per tower at tier three. [Classic towers](https://www.ironhidegames.com/News/Details/504) · [Archer barrage](https://support.ironhidegames.com/support/solutions/articles/4000223665-archer-tower-skills-breakdown-master-every-shot-in-kingdom-rush-battles) · [Frost example](https://support.ironhidegames.com/support/solutions/articles/4000223681-elora-hero-guide-glacial-mage-crowd-control-in-kingdom-rush-battles) · [Burning ground example](https://support.ironhidegames.com/support/solutions/articles/4000223672-ashbite-hero-guide-firepower-and-crowd-control-in-kingdom-rush-battles)

| Tower | Stats at I → II → III | Technique at tier III |
| --- | --- | --- |
| Archers | Damage 22 → 39 → 64. Interval 0.52 → 0.47 → 0.40 s. | **Lunar Volley, 72 ◈.** Up to two additional targets each receive an arrow at 55% base damage. |
| Mages | Damage 14 → 28 → 48. Slow 1.75 → 2.5 → 3.25 s. | **Glass Frost, 80 ◈.** Every third hit stops a regular enemy for 1.1 s. The boss receives the ordinary slow. |
| Ballista | Damage 53 → 82 → 129. Impact radius 52 → 68 → 85 map units. | **Smolder, 92 ◈.** An impact leaves a fire zone for 2.4 s. Ground enemies in the fire take 18 damage per second. |
| Barracks | Squad size 2 → 3 → 4. Squad health 100 → 160 → 230. | **Lunar Bulwark, 60 ◈.** A stationed squad takes 30% less melee damage. |

The squad moves to the ordered point, leaves the former post during travel, and intercepts foot enemies when it arrives. The game highlights reachable road segments. A fallen squad can take a new post after recovering. An invalid tap leaves the order intact. Ironhide documents a fix for snapping rally points beyond their allowed range. [Rally range note](https://www.ironhidegames.com/News/Details/411)

In Moon Grove, a ballista, archer tower and both archer tiers account for 337 of the 479 gold available by wave three if all enemies are defeated. With 142 available and a technique priced at 72, the player can compare it with another new tower. The inspector shows before-and-after values and any shortfall. The forecast lists the clear bonus separately from kill bounty.

## Tier-IV choices and tier-V mastery

Ironhide's classic lineup supplies two tier-IV specialists after three common levels. Moonward adopts the decision structure and adds mastery at tier V. The tier-III technique remains a separate purchase. The chooser lists both branches, their prices and mastery effects. [Ironhide classic lineup](https://www.ironhidegames.com/News/Details/504) · [Prices for tiers and abilities](https://www.ironhidegames.com/News/Details/534)

| Tower | First specialization | Second specialization |
| --- | --- | --- |
| Archers | Silver Watch, armor penetration, IV 110 / V 102 ◈ | Wind Fletchers, wider volleys, IV 124 / V 112 ◈ |
| Mages | Ice Crown, frequent control of one target, IV 112 / V 105 ◈ | Lunar Prism, chained hits, IV 126 / V 116 ◈ |
| Ballista | Steel Piercer, long-range armor damage, IV 126 / V 116 ◈ | Resonant Ballista, broad slowing hit, IV 140 / V 129 ◈ |
| Barracks | Forest Patrol, more infantry, IV 106 / V 96 ◈ | Bastion Guard, stronger squad and quicker recovery, IV 116 / V 104 ◈ |

In the Grove control route, a ballista and two archer upgrades leave 142 gold after wave two. Silver Watch IV costs 110. Clearing every enemy in the next wave yields 107, leaving enough for V at 102 and 37 gold afterward in this calculation. Choosing the optional tier-III technique changes that timing. [Measured playtest](public/evidence.json)

## Candidate experiments

| Order | Original experiment | Playtest |
| --- | --- | --- |
| 1 | **Evaluate the wave forecast.** The build already shows enemy types and potential bounty before a wave. | Observe whether players change their defense after reading the forecast and understand the hint without opening help. |
| 2 | **Frost and fracture.** Frost briefly weakens a golem against one ballista hit. | Script a hit from each tower alone and a combined hit. The combo applies once and leaves archer and barracks strategies viable. |
| 3 | **Rift pulse.** Telegraph one boss shockwave and give the hero time to move to safer ground. | Players can see the warning, issue a touch move and recover without a precision gesture. |
| 4 | **A frostbound variant.** Preview an optional map modifier before the fight. | The default campaign remains clear. The variant creates a measurable change in tower placement or class selection on the same route. |

Huihui 9B reviewed summaries of these sources. Its suggestions around hero positioning and biome modifiers informed the experiments. The benchmark conclusions above were checked against the original pages.
