# Halon's evolutions and rank steps

Generated from the world file by `scripts/make_evolution_list.py`. Numbers are ours; names and ideas come from the novel notes in [novel-notes/](novel-notes/README.md). Rank 21 traits are **our design** (the book shows no second qualitative jump at skill level 20).

## How ranks work

- **Price:** rank 1 costs the base price, every next rank costs the evolution's *growth* times the one before. Basics grow x1.25, strong or magic ones x1.4, rare or boss-sourced x1.5 (the default is x1.5). Sharpened Instinct is *linear* (a weak common source, book ch 135).
- **Effect:** ranks 1-3 give the full effect, ranks 4-10 half, 11-20 a quarter, 21+ a tenth (the effect per full rank is in the tables; rank 10 is worth 6.5 full ranks, rank 20 is 9, rank 30 is 10).
- **Traits:** at rank 11 you get a new trait (the novel's *qualitative evolution*, ch 80) and at rank 21 a second one (our extension).
- **Getting one:** *shop* ones you buy from the start. *Prey* ones come free at rank 1 the first time you absorb that creature (or eat that item), and then you buy more ranks.
- **Fusion:** two evolutions at the rank shown can fuse into a new one that starts at rank 1 (you keep both at their ranks).
- **Caps:** natural armor is capped at +10 in total.

### Effect weight by rank

| Rank | 1 | 2 | 3 | 4 | 5 | 8 | 10 | 11 | 15 | 20 | 21 | 30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Full ranks of effect | 1 | 2 | 3 | 3.5 | 4 | 5.5 | 6.5 | 6.75 | 7.75 | 9 | 9.1 | 10 |

## Shop evolutions (14)

| Evolution | Where from | Base x growth | Effect per full rank | Total Bio-Mass to rank 5 / 11 / 21 | Rank 11 trait | Rank 21 trait (ours) |
|---|---|---|---|---|---|---|
| **Efficient Digestion** | shop | 5 x1.25 | Absorbing gives 2 more Bio-Mass. | 41 / 213 / 2150 | Digestive Filter: Absorbing gives 4 more Bio-Mass: you sort what you digest and keep only the good parts. | Gut Furnace Prime: Absorbing gives 8 more Bio-Mass. |
| **Hardened Membrane** | shop | 8 x1.25 | Natural armor +1 (AC +1), max HP +4. | 67 / 343 / 3439 | Non-Newtonian Resilience: The membrane stiffens on a hard blow: natural armor +2. | Adamant Membrane: Natural armor +3 more. |
| **Acid Spit** | shop | 10 x1.4 | Slam damage +1 every other rank or so (acid). | 109 / 987 / 29259 | Corrosive Film: Slam damage +1 more (acid). | Dissolving Strike: Slam damage +2 more (acid). |
| **Dense Core** | shop | 12 x1.4 | Strength +2. | 132 / 1185 / 35111 | Heavy Core: Constitution +2. | Core of Mass: Strength +2 and max HP +10. |
| **Pigment Mimicry** | shop | 8 x1.25 | A skill that costs Mana: vanish, so the creature strikes blind and your next slam lands hard. Higher ranks make the ambush stronger. | 67 / 343 / 3439 | Living Camouflage: Hide +6 more. | Perfect Mimicry: Hide +8 more. |
| **Biomass Healing** | shop | 6 x1.4 | Unlocks the biomass_heal action: spend Bio-Mass to heal, 2 HP per Bio-Mass for each rank. Taking the action lets a living foe strike. | 65 / 592 / 17554 | Rapid Reconstruction: Healing restores 2 more HP per Bio-Mass. | Flesh Reweave: Healing restores 3 more HP per Bio-Mass. |
| **Biomass Regen** | shop | 8 x1.4 | Every fight round, burns 1 Bio-Mass to restore HP equal to its rank. Stops when you have no Bio-Mass. | 88 / 789 / 23406 | Reserve Pump: Regeneration restores 2 more HP per round. | Deep Reserve: Regeneration restores 3 more HP per round. |
| **Structural Stability** | shop | 8 x1.25 | Balance +3, Escape Artist +1: you hold your shape under strain. | 67 / 343 / 3439 | Morphological Memory: Escape Artist +4 and max HP +6: the body remembers shapes. | Perfect Shape: Balance +6, Escape Artist +6. |
| **Viscous Flow** | shop | 6 x1.25 | Dexterity +1, Escape Artist +2: you flow faster. | 50 / 257 / 2578 | Selective Adherence: Climb +4 and Escape Artist +4: stick where you choose. | Frictionless Body: Dexterity +2. |
| **Instinctive Perception** | shop | 6 x1.25 | Spot +2, Listen +2: you feel vibrations and movement. | 50 / 257 / 2578 | Spatial Echo Location: Search +4, Spot +4 and Listen +4: you map a room by its echoes. | Living Sonar: Spot +6, Listen +6. |
| **Mass Expansion** | shop | 10 x1.25 | Max HP +6: a bigger body with more room for Bio-Mass. | 83 / 428 / 4298 | Super Mass Expansion: Strength +2 and max HP +10: you grow beyond your normal limit. | Giant Slime: Max HP +25. |
| **Passive Digestion** | shop | 8 x1.25 | Absorbing gives 1 more Bio-Mass, and your body digests as you go: 1 Bio-Mass per move or fight round (+1 per 3 ranks), plus the leftovers of absorbed prey, 2 per turn per rank, up to half of what the meal gave. | 67 / 343 / 3439 | Passive Digestion Engine: Absorbing gives 3 more Bio-Mass. | Endless Appetite: Absorbing gives 6 more Bio-Mass. |
| **Partial Division** | shop | 12 x1.4 | Attack +1, Search +2: a small clone of you flanks and scouts. | 132 / 1185 / 35111 | Mental Connection: Attack +2 and Wisdom +2: the clone shares what it sees. | Hive of One: Attack +3. |
| **Selective Viscosity** | shop | 8 x1.25 | A skill that costs Mana: glue a creature so it loses strikes. Higher ranks make it harder to pull free. | 67 / 343 / 3439 | Living Glue: Climb +4 and Escape Artist +4. | Perfect Grip: Climb +6. |

## Evolutions that come from prey or items (26)

| Evolution | Where from | Base x growth | Effect per full rank | Total Bio-Mass to rank 5 / 11 / 21 | Rank 11 trait | Rank 21 trait (ours) |
|---|---|---|---|---|---|---|
| **Reinforced Exoskeleton** | Absorb a giant ant | 8 x1.25 | Natural armor +1: a hard outer shell. | 67 / 343 / 3439 | Layered Shell: Natural armor +2 more. | Plated Carapace: Natural armor +3 more. |
| **Body Density** | Absorb a brown bear | 10 x1.25 | Natural armor +1 and slam damage +1: a denser body. | 83 / 428 / 4298 | Gravitational Anchoring: Natural armor +2 and Balance +4. | Neutron Core: Slam damage +4. |
| **Hemolymphatic Tissue** | Absorb a goblin | 8 x1.25 | Max HP +3, absorbing +1 Bio-Mass: tissue that turns food into energy while you fight. | 67 / 343 / 3439 | Bio-Synthetic Mana Circulation: Max HP +8 and absorbing gives 2 more Bio-Mass. | Living Furnace: Max HP +15. |
| **Pack Instinct** | Absorb a grey wolf | 10 x1.4 | Attack +1, Survival +2: you fight like a pack. | 109 / 987 / 29259 | Collective Synaptic Synchrony: Attack +2 and Listen +4. | One Mind, Many Bodies: Attack +3. |
| **Magic Core** | Eat a Mana Stone | 12 x1.4 | Attack +1, slam damage +1: a core that makes mana. Starts when you eat your first Mana Stone. | 132 / 1185 / 35111 | Parallel Processing Core: Attack +2 and Intelligence +2. | Mana Heart: Slam damage +4. |
| **Explosive Steps** | Absorb an explosive rabbit | 14 x1.4 | A skill that costs Mana: burst into a creature for heavy damage. Higher ranks hit harder. | 153 / 1382 / 40963 | Shockwave: Slam damage +4 more. | Quake Step: Slam damage +6 more. |
| **Hive Mother** | Absorb the Glass-Shell Queen | 14 x1.5 | Max HP +4: a channel that feeds allies. | 185 / 2393 / 139633 | Brood Channel: Max HP +10. | Mother of Many: Max HP +20. |
| **Magical Weaving** | Absorb a weaver spider | 12 x1.4 | A skill that costs Mana: a web that weakens a creature and drains Mana back. Higher ranks weaken it more. | 132 / 1185 / 35111 | Silk of Mana: Climb +4 and Hide +4. | Web of Worlds: Climb +6 and Hide +6. |
| **Natural Energy Core** | Eat a Basic Life Seed (the Beetle Tree quest reward) | 16 x1.5 | Allies' abilities +3% chance and allies' damage +1: your life energy feeds them (Lisa's flames turn gold). | 211 / 2736 / 159579 | Nourishing Aura: Allies' abilities +5% chance and damage +2. | Wellspring: Allies' abilities +8% chance and damage +3. |
| **Obsidian Scales** | Absorb an Elite Kobold | 10 x1.4 | Natural armor +1, slam damage +1: black hexagonal scales. | 109 / 987 / 29259 | Scatter Damage: Natural armor +2 more (blows scatter over the scales). | Volcanic Plate: Natural armor +2 more. |
| **Poison Production** | Absorb a swamp slug | 8 x1.4 | Slam damage +1: you spend Bio-Mass to make a little poison. | 88 / 789 / 23406 | Neuro-Paralyzing Toxin: Slam damage +3 more: the poison numbs the creature's nerves. | Venom Gland: Slam damage +4 more. |
| **Biological Elasticity** | Absorb a dog-sized chameleon | 8 x1.25 | Max HP +3, Escape Artist +2: your body stretches and absorbs impacts. | 67 / 343 / 3439 | Rubber Core: Max HP +8. | Elastic Mass: Max HP +15. |
| **Harmonizer** | Finish 'A Stone for the Elf' (Aeliana's gift) | 12 x1.4 | Attack +1 and +2 on the Mythical Step save: an artificial organ links your mana control to your body and lowers the collapse risk (book ch 201). A gift from Aeliana (ch 66). | 132 / 1185 / 35111 | Seamless Casting: Attack +2 and damage +2. | Instant Thought: Attack +3. |
| **Natural Harmonizer** | Absorb Rick (a player) while holding the Harmonizer | 12 x1.4 | Attack +1 and +1 on the Mythical Step save: your Harmonizer is now a natural organ, with less delay between thought and spell. | 132 / 1185 / 35111 | Thought Casting: Attack +2. | Seamless Circuits: Slam damage +3. |
| **Sharpened Instinct** | Absorb an ambush ocelot | 14 +20 each | Attack +1, Listen +1: cat reflexes. | 270 / 1254 / 4494 | Feline Reflexes: Attack +2 and Spot +4. | Perfect Reflexes: Attack +3. |
| **Vacuum Detonation** | Absorb an elite explosive rabbit | 24 x1.5 | A skill that costs Mana: strike the air so hard it makes a vacuum that pulls prey in and bursts. | 317 / 4104 / 239369 | Implosion: Slam damage +5 more. | Event Horizon: Slam damage +8 more. |
| **Mark Of Rupture** | Absorb an Elite Kobold's Mana Stone | 16 x1.4 | A skill that costs Mana: a crimson sigil that doubles the next hit on a creature; Halon marks, Lisa strikes (ch 40, 223, 247). | 174 / 1579 / 46814 | Stigma of Rupture: Allies' damage +4 more. | Sigil of Ruin: Allies' damage +6 more. |
| **Superior Magic Core** | Absorb Gideon (a High Elf player) while holding a Magic Core | 40 x1.5 | Attack +1 and natural armor +1: wider mana channels, a tougher membrane (book ch 200). Starts when you digest a High Elf player while you hold a Magic Core. | 528 / 6841 / 398953 | Mana Highways: Attack +2 and max HP +10. | Heart of the Forest: Slam damage +4. |
| **Memory Resonance** | Absorb a Kroak warrior | 8 x1.25 | Absorbing a creature also gives you 10% of the XP it was worth: you relive its memories (book ch 25). Comes from eating a Kroak warrior's brain. | 67 / 343 / 3439 | Memory Absorption: Absorbing gives 25% more of its XP, and +5% chance of a free rank (book ch 213: keep one chosen memory forever). | Library of Lives: Absorbing gives 25% more of its XP. |
| **Hydrophobic Coating** | Absorb a swamp slug | 6 x1.25 | Swim +2, max HP +2: water can no longer dilute your mass (book ch 88-90). | 50 / 257 / 2578 | Water Shedding: Swim +4 and max HP +8. | Dry as Dust: Max HP +12. |
| **Holy Light** | Absorb the Light Guardian Mana Stone (Yrneha) | 40 x1.5 | A skill that costs Mana: light that heals wounds and burns corrupted creatures. | 528 / 6841 / 398953 | Warm Light: Regeneration +1. | Searing Light: Slam damage +3. |
| **Sacred Light Core** | Holy Light and Natural Energy Core fuse into it by themselves | 90 x1.5 | Biomass healing +1, max HP +6: a core of holy light, born when Holy Light fuses with Natural Energy Core (ch 173). | 1188 / 15391 / 897641 | Purifying Light: Regeneration +2. | White Flame: Slam damage +5. |
| **Pressurized Acid Detonation** | Absorb the Sentinel of Rot | 80 x1.5 | Slam damage +3: a silk cocoon of acid with a tiny clone inside that bursts on the target (ch 319). | 1055 / 13679 / 797902 | Corroding Blast: Attack +2. | Melting Storm: Slam damage +5. |
| **Wind Blade** | Absorb a gale falcon | 60 x1.4 | A skill that costs Mana: a blade of hard air from a gale falcon (ch 360). Higher ranks cut deeper. | 657 / 5925 / 175555 | Twin Blades: Slam damage +3. | Cutting Gale: Attack +3. |
| **Rock Shell** | Absorb an ironshell litho-crab | 60 x1.4 | Natural armor +1, max HP +4: the hard shell of a crab that hides as a rock (ch 365-367). | 657 / 5925 / 175555 | Stone Skin: Max HP +12. | Living Boulder: Max HP +20. |
| **White Wood** | Absorb the Arboreal Guardian | 90 x1.5 | Max HP +10, Hide +1: a shell of white wood you raise and pull back at will (ch 336-337). | 1188 / 15391 / 897641 | Deep Roots: Regeneration +2. | Heartwood: Natural armor +1. |

## Fusions (5)

| Evolution | Where from | Base x growth | Effect per full rank | Total Bio-Mass to rank 5 / 11 / 21 | Rank 11 trait | Rank 21 trait (ours) |
|---|---|---|---|---|---|---|
| **Corrosive Digestion** | **fusion** (see below) | 14 x1.5 | Fusion of Efficient Digestion and Acid Spit. Each rank: absorbing gives 3 more Bio-Mass and slam damage +2. | 185 / 2393 / 139633 | Acid Stomach: Slam damage +3 more and absorbing gives 4 more Bio-Mass. | Universal Solvent: Slam damage +5 more. |
| **Armored Core** | **fusion** (see below) | 16 x1.5 | Fusion of Hardened Membrane and Dense Core. Each rank: AC +1, Strength +1, max HP +6. | 211 / 2736 / 159579 | Bastion Body: Natural armor +3 more and max HP +15. | Living Fortress: Natural armor +4 more and Strength +3. |
| **Weaver Mother** | **fusion** (see below) | 24 x1.5 | Fusion of Hive Mother and Magical Weaving (book ch 118). Each rank: allies' attack +1 and damage +1 (Bio-Mass and mana flow into them), ally abilities +5% chance, max HP +4. | 317 / 4104 / 239369 | Emergency Drip: Allies' attack +2 and damage +2 more. | Mother Weaver: Allies' attack +3 and damage +3 more. |
| **Obsidian Exoskeleton** | **fusion** (see below) | 24 x1.5 | Fusion of Reinforced Exoskeleton and Obsidian Scales (book ch 40). Each rank: natural armor +2, max HP +4. Costly. | 317 / 4104 / 239369 | Scatter Damage: Natural armor +2 more (blows scatter, like the book's trait at rank 11). | Basalt Shell: Natural armor +3 more. |
| **Purifying Venom** | **fusion** (see below) | 80 x1.5 | Fusion of Poison Production and Sacred Light Core (ch 374-375). Each rank: slam damage +3, Biomass healing +1. | 1055 / 13679 / 797902 | Bane of the Dead: Attack +2 and damage +3. | Cleansing Fang: Regeneration +3. |

### Fusion recipes

| Result | Parents | Both at rank | Price |
|---|---|---|---|
| Corrosive Digestion | Efficient Digestion + Acid Spit | 11 | 500 Bio-Mass |
| Armored Core | Hardened Membrane + Dense Core | 11 | 600 Bio-Mass |
| Weaver Mother | Hive Mother + Magical Weaving | 3 | 300 Bio-Mass |
| Obsidian Exoskeleton | Reinforced Exoskeleton + Obsidian Scales | 3 | 250 Bio-Mass |
| Purifying Venom | Poison Production + Sacred Light Core | 3 | 300 Bio-Mass |

## Other rank steps

### Skills (Bio-Mass, no level cap)

A class skill's rank 1 costs 2 Bio-Mass, other skills 4; each next rank costs x1.5 (2, 3, 5, 7, 10, 15, 23, 34... for a class skill). Each rank is +1; ranks 11 and 21 give +4 extra.

### Biomass Healing and Regeneration

Ranks use the same soft cap: healing is 2 HP per Bio-Mass per *counted* rank, regeneration is 1 HP per round per counted rank (rank 10 counts as 7, rank 20 as 9).

### Character level, ability points, Mythical Steps

- Levels follow the 3.5 table (level 2 at 1,000 XP, 3 at 3,000, 4 at 6,000...). XP from creatures far below you shrinks.
- Every 4th level (4, 8, 12...) gives one ability point you spend.

- **Level 11, Mythical Step:** Race and class both go Mythical (book ch 201-203). Race: a denser, near-frictionless body. Class: faster digestion, Traits Extraction (+15% chance of a free rank when you absorb prey you already know), and one more waiting adaptation offer. Costs 1000 Bio-Mass and a Fortitude save (challenging).
  - *Bulwark Form:* The tank: natural armor +3, max HP +20, Constitution +2.
  - *Stalker Form:* The hunter: attack +2, slam damage +3, Hide +4.
  - *Mender Form:* The Bio-Mass healer: Healing restores 4 more HP per Bio-Mass, Regeneration 2 more HP per round, Wisdom +2.
- **Level 21, Mythical Step II:** A second change of kind (our design: the book shows only level 11). Race: max HP +20, natural armor +1. Class: absorbing gives 50% more again, Traits Extraction +10%, one more adaptation offer. Costs 10000 Bio-Mass and a Fortitude save (formidable).
- **Levels 31, 41...** are made by code: price x10 per step, harder save, +10 x step max HP, and a choice of 2-3 paths (Bulwark, Stalker, Mender, Devourer Aspect) picked from the themes where you hold most ranks.

### Which theme each evolution counts for (the Mythical Step paths)

- **tank:** hardened membrane, dense core, armored core, reinforced exoskeleton, body density, mass expansion, structural stability, obsidian scales, obsidian exoskeleton, biological elasticity, hydrophobic coating, rock shell, white wood
- **hunter:** acid spit, pigment mimicry, corrosive digestion, viscous flow, instinctive perception, pack instinct, magic core, explosive steps, partial division, selective viscosity, harmonizer, sharpened instinct, vacuum detonation, poison production, superior magic core, mark of rupture, natural harmonizer, pressurized acid detonation, wind blade
- **healer:** biomass healing, biomass regen, hemolymphatic tissue, hive mother, weaver mother, natural energy core, sacred light core, holy light, purifying venom
- **devourer:** efficient digestion, passive digestion, magical weaving, memory resonance
