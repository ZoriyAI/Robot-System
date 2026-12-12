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

## Implemented and verified

- **Combat economy.** A defeated enemy credits its bounty once. A gold amount appears on the map. Four tower roles can spend gold on two upgrade steps during an active wave. The balance test pays for an otherwise unaffordable upgrade with a kill.
- **Hero progression.** Normal attacks and active skills have independent training tiers. First-time wins give campaign XP. Purchasing a tier preserves lifetime rank and persists through reload. The player can command warriors, mages and archers on the map.
- **Enemy counters and campaign.** Ground mobs can be held by guards. Flying mobs and the boss bypass those guards. Mages chip through armor, archers deal sustained fire, and ballistas cover groups. A three-role touch playthrough completed all 13 waves. [Playtest record](public/evidence.json)

## Candidate experiments

| Order | Original experiment | Playtest |
| --- | --- | --- |
| 1 | **Wave forecast.** Show a few icons for fast, flying, armored and boss threats before starting. | Players should identify the next threat and choose at least one appropriate defense without opening a second menu. |
| 2 | **Frost and fracture.** Frost briefly weakens a golem against one ballista hit. | Script a hit from each tower alone and a combined hit. The combo applies once and leaves archer and barracks strategies viable. |
| 3 | **Rift pulse.** Telegraph one boss shockwave and give the hero time to move to safer ground. | Players can see the warning, issue a touch move and recover without a precision gesture. |
| 4 | **A frostbound variant.** Preview an optional map modifier before the fight. | The default campaign remains clear. The variant creates a measurable change in tower placement or class selection on the same route. |

Huihui 9B reviewed summaries of these sources. Its suggestions around hero positioning and biome modifiers informed the experiments. The benchmark conclusions above were checked against the original pages.
