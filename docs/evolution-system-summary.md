# The slime RPG: how the whole system works (one page)

A text RPG on a local model. **Python owns every number and rule; the model only tells the story** (and names adaptations). You play Halon, a slime that grows by absorbing what it defeats. Hybrid rules: the combat maths is D&D 3.5, growth follows the novel *Slime Evolution* where the two differ.

## Stats and combat (3.5)
Six abilities with modifiers, level and XP (1000, 3000, 6000...), HP from a hit die, AC, three saves, d20 attacks with crits (a natural 20 threatens, a second roll confirms), d20 skill and save checks against difficulty words (easy, tough, challenging...). Every 4th level gives **one ability point** you spend. At 0 HP you dissolve and respawn at the Spawn Pool, losing half your Bio-Mass (a VR game, no dying).

## Bio-Mass: the one currency
You gain it by **absorbing** defeated creatures (plus bonuses). You spend it on everything that grows you: evolutions, skills, healing, regeneration, fusion, the Mythical Step, adaptations. You start with 20.

## Evolutions, ranks and the cost curve
An evolution has **ranks, with no upper limit**. Rank 1 costs the base price, **each rank costs 1.5x the one before** (8, 12, 18, 27, 41, 61...). The effect is the same at every rank, so it adds up. Skills use the same curve (class skills start at 2, others at 4) and have no level cap; ranks 11 and 21 of a skill give +4 each.

## Rank traits (the "qualitative evolution")
At **rank 11, 21, 31...** of one evolution you get a **new trait**, not just bigger numbers (novel ch 80). Each evolution has its own (Hardened Membrane: Non-Newtonian Resilience, then Adamant Membrane...).

## Fusion
Two evolutions both at rank 11 can **fuse** into a new one that starts at rank 1 with its own traits (the book's Hive Mother + Magical Weaving = Weaver Mother). You keep both parents at their ranks, so their next ranks cost what they would have without the fusion. Recipes: Corrosive Digestion, Armored Core, and the book's Weaver Mother (Hive Mother + Magical Weaving at rank 3, strengthens allies).

## Healing and regeneration
**Biomass Healing** is an action: spend Bio-Mass for 2 HP per rank each; a living foe strikes back. **Biomass Regeneration** is automatic: each fight round it burns 1 Bio-Mass for HP equal to its rank. Both have traits at ranks 11 and 21. Healing an ally (the book's Weaver Mother transfer) waits for an ally in the game.

## Mythical Step (character level 11, 21, 31...)
A class feature you choose to take: it costs a lot of Bio-Mass and a Fortitude save. Failing loses a quarter of your Bio-Mass and needs a rest before you retry. Success: absorbing gives 50% more Bio-Mass, one more adaptation slot, more max HP, and at level 11 you also pick **one of three forms**, like a prestige class: Bulwark (tank), Stalker (hunter) or Mender (Bio-Mass healer). Later steps (21, 31, 41...) are made by code: each offers 2-3 paths from the themes where you hold the most evolution ranks, and the bonuses grow with the step and your ranks.

## Adaptations: the slime adapts to what hurts it
Code counts **pressure** (hits from one creature kind, failed skills, failed saves). At a threshold it makes an **offer** (for example +2 AC against wolves) with a size and price fixed by code, at most 2 waiting. The **model only names it** and writes one sentence (no numbers allowed). **You** pay or dismiss.

## Inventory and the world
Items drop as loot and lie on the ground until you pick them up; your load comes from Strength (light, medium, heavy; heavy loads hurt Strength and Dexterity skills). The model remembers a long game through a **lorebook** (summaries every 10 turns, promises, cards) and Python **checks** every story against the save (wrong numbers, hit vs miss) and rewrites it. A dice report under every story shows what really happened.

## Who decides what
| You | Code | Model |
|---|---|---|
| Actions in the story, skills, evolutions, fusion, Mythical Step, adaptations, ability points | Dice, numbers, prices, rules, offers, saves, checks | Narration, names of adaptations, lorebook summaries |

Retired from 3.5: skill points and feat slots (feats can be switched back on with one line). Kept from 3.5: abilities, d20 checks, AC, saves, crits, HP, ability points, load.

Guide with every test: [step6-level5-rpg.md](step6-level5-rpg.md).

**From the novel (step 17):** 15 more evolutions. Six are in the shop; the rest come **free at rank 1 the first time you absorb the right prey** (ant, wolf, bear, goblin, explosive rabbit, Glass-Shell Queen, weaver spider) or eat your first Mana Stone, then rank up like any other. Details: [step6-level5-rpg.md](step6-level5-rpg.md), Step 17.
