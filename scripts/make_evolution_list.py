"""
make_evolution_list.py: writes docs/evolution-list.md, the full list of evolutions and rank steps,
straight from the world file (so it can never disagree with the game).

    py scripts\\make_evolution_list.py        (python3 scripts/make_evolution_list.py on Ubuntu)
"""

import json, pathlib
import rpg_game as game
import rpg_paths as paths

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent / "docs" / "evolution-list.md"


def cumulative(evo, ranks):
    return sum(game.rank_cost(evo, r) for r in range(1, ranks + 1))


def source(k, v):
    if v.get("fused_only"):
        return "**fusion** (see below)"
    return v.get("from_prey") or "shop"


def effects(effect):
    return ", ".join(f"{k} {v:+d}" for k, v in effect.items()) or "special (see text)"


def main():
    w = json.loads(game.WORLD_FILE.read_text(encoding="utf-8"))
    E = w["evolutions"]
    lines = ["# Halon's evolutions and rank steps", "",
             "Generated from the world file by `scripts/make_evolution_list.py`. Numbers are ours; names and ideas come from the novel notes in [novel-notes/](novel-notes/README.md). "
             "Rank 21 traits are **our design** (the book shows no second qualitative jump at skill level 20).", "",
             "## How ranks work", "",
             f"- **Price:** rank 1 costs the base price, every next rank costs the evolution's *growth* times the one before. Basics grow x1.25, strong or magic ones x1.4, rare or boss-sourced x1.5 (the default is x{game.PRICE_GROWTH}). Sharpened Instinct is *linear* (a weak common source, book ch 135).",
             "- **Effect:** ranks 1-3 give the full effect, ranks 4-10 half, 11-20 a quarter, 21+ a tenth (the effect per full rank is in the tables; rank 10 is worth 6.5 full ranks, rank 20 is 9, rank 30 is 10).",
             "- **Traits:** at rank 11 you get a new trait (the novel's *qualitative evolution*, ch 80) and at rank 21 a second one (our extension).",
             "- **Getting one:** *shop* ones you buy from the start. *Prey* ones come free at rank 1 the first time you absorb that creature (or eat that item), and then you buy more ranks.",
             "- **Fusion:** two evolutions at the rank shown can fuse into a new one that starts at rank 1 (you keep both at their ranks).",
             "- **Caps:** natural armor is capped at +10 in total.", "",
             "### Effect weight by rank", "", "| Rank | 1 | 2 | 3 | 4 | 5 | 8 | 10 | 11 | 15 | 20 | 21 | 30 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
             "| Full ranks of effect | " + " | ".join(f"{game.rank_weight(r):g}" for r in (1, 2, 3, 4, 5, 8, 10, 11, 15, 20, 21, 30)) + " |", ""]
    def table(title, keys):
        lines.extend([f"## {title}", "", "| Evolution | Where from | Base x growth | Effect per full rank | Total Bio-Mass to rank 5 / 11 / 21 | Rank 11 trait | Rank 21 trait (ours) |", "|---|---|---|---|---|---|---|"])
        for k in keys:
            v = E[k]
            g = f"+{v['linear']} each" if v.get("linear") else f"x{v.get('growth', game.PRICE_GROWTH)}"
            q = v["qualitative"]
            lines.append(f"| **{k.replace('_', ' ').title()}** | {source(k, v)} | {v['cost']} {g} | {v['text'].split(' From ')[0]} | {cumulative(v, 5)} / {cumulative(v, 11)} / {cumulative(v, 21)} | {q['11']['name']}: {q['11']['text']} | {q['21']['name']}: {q['21']['text']} |")
        lines.append("")
    shop = [k for k, v in E.items() if not v.get("fused_only") and not v.get("from_prey")]
    prey = [k for k, v in E.items() if v.get("from_prey") and not v.get("fused_only")]
    fused = [k for k, v in E.items() if v.get("fused_only")]
    table(f"Shop evolutions ({len(shop)})", shop)
    table(f"Evolutions that come from prey or items ({len(prey)})", prey)
    table(f"Fusions ({len(fused)})", fused)
    lines.extend(["### Fusion recipes", "", "| Result | Parents | Both at rank | Price |", "|---|---|---|---|"])
    for k, f in w["fusions"].items():
        lines.append(f"| {k.replace('_', ' ').title()} | {' + '.join(p.replace('_', ' ').title() for p in f['parents'])} | {f['min_rank']} | {f['cost']} Bio-Mass |")
    lines.extend(["", "## Other rank steps", "",
                  "### Skills (Bio-Mass, no level cap)", "", f"A class skill's rank 1 costs 2 Bio-Mass, other skills 4; each next rank costs x1.5 ({', '.join(str(int(2 * 1.5 ** i + 0.5)) for i in range(8))}... for a class skill). Each rank is +1; ranks 11 and 21 give +4 extra.", "",
                  "### Biomass Healing and Regeneration", "", "Ranks use the same soft cap: healing is 2 HP per Bio-Mass per *counted* rank, regeneration is 1 HP per round per counted rank (rank 10 counts as 7, rank 20 as 9).", "",
                  "### Character level, ability points, Mythical Steps", "",
                  "- Levels follow the 3.5 table (level 2 at 1,000 XP, 3 at 3,000, 4 at 6,000...). XP from creatures far below you shrinks.",
                  "- Every 4th level (4, 8, 12...) gives one ability point you spend.", ""])
    for lv, s in w["class_steps"].items():
        lines.append(f"- **Level {lv}, {s['name']}:** {s['text']} Costs {s['cost']} Bio-Mass and a Fortitude save ({s['difficulty']}).")
        for fid, f in s.get("forms", {}).items():
            lines.append(f"  - *{f['name']}:* {f['text']}")
    lines.extend(["- **Levels 31, 41...** are made by code: price x10 per step, harder save, +10 x step max HP, and a choice of 2-3 paths (Bulwark, Stalker, Mender, Devourer Aspect) picked from the themes where you hold most ranks.", "",
                  "### Which theme each evolution counts for (the Mythical Step paths)", ""])
    for th in paths.ORDER:
        lines.append(f"- **{th}:** " + ", ".join(k.replace("_", " ") for k, v in paths.THEME_OF.items() if v == th))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT, f"({len(E)} evolutions)")


if __name__ == "__main__":
    main()
