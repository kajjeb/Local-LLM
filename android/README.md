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
and the menu. The shop and free chat are still in the browser game, which shares the same
saves.
No model is called for the phone, so a press is answered at once, unless the server is busy
writing a story for someone in the browser game.

The server needs a game version with `/api/phone` and `/api/games`, and the phone must be able
to reach it (home Wi-Fi or Tailscale).

## Menu

**Menu** (top right) opens a party screen in the manner of Chrono Trigger (`sheet.gd`), with
Status, Tech, Evolve, Items, Quests, Map, Games and Link. The d20 skills still drive the rules on the
server but the app no longer shows them.

## Look

Places are built by `terrain.gd` in the manner of the 16-bit console RPGs: forest, clearings
and winding trails, from the place's id and the server's exits, so the land stays the same
when creatures die or things are picked up. Fights happen right there on the map. Walk up to
someone and press **Talk** to hear them and take or hand in their quest; "!" means a quest,
"?" one you can hand in. Talking calls no model. Allies walk behind Halon, and his face
follows how he feels. The app opens on a title screen with its version and waits for a touch. **Map** in the menu is a painted world map (`style/worldmap.py`, our own
reading of the novel's geography) with the places Halon knows, where he is, and where quests
wait; the rest stays under mist.

`style/scenery.py` draws the scenery and the slime into `gfx/` (our own art, committed).
`style/sprites.py` turns the paintings into map sprites. The paintings and everything made
from them are **not** in this repository (public repo, rights not confirmed): `build_apk.sh`
copies them in from the `ART` and `SPRITES` folders. Don't publish an APK built with them.
`style/sample.py` renders the style video.

## Build

See the top of `build_apk.sh`.
