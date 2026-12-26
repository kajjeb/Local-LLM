#!/bin/sh
# Build the Android app: build/slime-rpg.apk
#
#   GODOT=/path/to/godot ART=/path/to/level5/art ./build_apk.sh
#
# Needs: Godot 4.8 with its Android export templates, Java, apksigner, and in Godot's
# editor settings the Android SDK path (with build-tools/*/apksigner) and a debug keystore.
# ART is optional: without it the creatures are plain pixel figures and there are no paintings.
# SPRITES (also optional) is the folder made by style/sprites.py from the same paintings.
#
# Updating an installed app: raise version/code in export_presets.cfg and config/version in
# project.godot (the title screen shows it), and sign with the
# same keystore as the installed APK (keep it out of this repository). Android then
# installs over the old one and keeps the saved game link.
set -e
cd "$(dirname "$0")"
GODOT="${GODOT:-godot}"
rm -rf art && mkdir -p art build
if [ -n "$ART" ]; then
	cp "$ART"/creatures/*.webp art/
	for f in characters/halon.jpg characters/lisa.jpg characters/lisa-living-armor.jpg places/cover.webp; do
		if [ -f "$ART/$f" ]; then cp "$ART/$f" art/; fi
	done
fi
if [ -n "$SPRITES" ]; then mkdir -p art/sprites && cp "$SPRITES"/*.png art/sprites/; fi
"$GODOT" --headless --import .
"$GODOT" --headless --export-debug Android build/slime-rpg.apk
