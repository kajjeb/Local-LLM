#!/bin/sh
# Build the Android app: build/slime-rpg.apk
#
#   GODOT=/path/to/godot ART=/path/to/level5/art ./build_apk.sh
#
# Needs: Godot 4.8 with its Android export templates, Java, apksigner, and in Godot's
# editor settings the Android SDK path (with build-tools/*/apksigner) and a debug keystore.
# ART is optional: without it the fight shows a pixel ant instead of the painting.
#
# Updating an installed app: raise version/code in export_presets.cfg and sign with the
# same keystore as the installed APK (keep it out of this repository). Android then
# installs over the old one and keeps the saved game link.
set -e
cd "$(dirname "$0")"
GODOT="${GODOT:-godot}"
rm -rf art && mkdir -p art build
if [ -n "$ART" ]; then cp "$ART/creatures/giant-ant.webp" art/; fi
"$GODOT" --headless --import .
"$GODOT" --headless --export-debug Android build/slime-rpg.apk
