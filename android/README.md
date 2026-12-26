# Slime RPG on Android

Walk the world with an on-screen d-pad, walk into a creature to fight it, in the style of
the old 16-bit RPGs. Made with [Godot](https://godotengine.org) 4.8.

## Your game or practice

| | |
|---|---|
| no game link | a one-map practice fight that runs on the phone (`_local` in `main.gd`) |
| game link pasted under **Link** | your real game on the server (`scripts/rpg_phone.py`): choose a saved game or make one |

With a link, everything counts on the chosen save: fights, XP, Bio-Mass, loot, deaths.
The app has walking, attack, absorb, Tech (Mana skills and support powers), pick up, rest
and the menu. Quests, the shop and talking to people are still in the browser game, which
shares the same saves.
No model is called for the phone, so a press is answered at once, unless the server is busy
writing a story for someone in the browser game.

The server needs a game version with `/api/phone` and `/api/games`, and the phone must be able
to reach it (home Wi-Fi or Tailscale).

## Menu

**Menu** (top right) opens a party screen in the manner of Chrono Trigger (`sheet.gd`), with
Status, Tech, Evolve, Items, Games and Link. The d20 skills still drive the rules on the
server but the app no longer shows them.

## Look

Places are composed from the server's exits and creatures, in the manner of the 16-bit
console RPGs, and fights happen right there on the map. Allies walk behind Halon (the
server has to name them in `/api/phone`), and his face follows how he feels.

`style/scenery.py` draws the scenery and the slime into `gfx/` (our own art, committed).
`style/sprites.py` turns the paintings into map sprites. The paintings and everything made
from them are **not** in this repository (public repo, rights not confirmed): `build_apk.sh`
copies them in from the `ART` and `SPRITES` folders. Don't publish an APK built with them.
`style/sample.py` renders the style video.

## Build

See the top of `build_apk.sh`.
