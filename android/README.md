# Slime RPG on Android: small test

One map (the Mossy Path), Halon walking with an on-screen d-pad, and one Giant Ant fight
in the style of the old 16-bit RPGs. Made with [Godot](https://godotengine.org) 4.8.

## Where the dice come from

| | |
|---|---|
| no game link | the phone rolls a small copy of the level 1 fight (`_local` in `main.gd`) |
| game link pasted under **Link** | the server rolls, with the real rules (`scripts/rpg_battle.py`) |

The server fight is a fresh level 1 Halon every time. It never reads or changes your save,
and it uses no model. The server needs to run a game version that has `/api/battle`, and
the phone must be able to reach it (home Wi-Fi or Tailscale).

## Art

The map, Halon and the little ant are pixel art drawn by `main.gd`. The painting in the
fight is **not** in this repository (public repo, rights not confirmed): `build_apk.sh`
copies it in from the `ART` folder. Don't publish an APK built with it.

## Build

See the top of `build_apk.sh`.
