#!/bin/sh
# Build the Android app: build/slime-rpg.apk
#
#   GODOT=/path/to/godot ART=/path/to/level5/art ./build_apk.sh
#
# Needs: Godot 4.8 with its Android export templates, Java, apksigner, and in Godot's
# editor settings the Android SDK path (with build-tools/*/apksigner) and a debug keystore.
# ART is optional: without it the fights show pixel creatures instead of the paintings.
#
# Updating an installed app: raise version/code in export_presets.cfg and sign with the
# same keystore as the installed APK (keep it out of this repository). Android then
# installs over the old one and keeps the saved game link.
set -e
cd "$(dirname "$0")"
GODOT="${GODOT:-godot}"
rm -rf art && mkdir -p art build
# The paintings are shrunk (needs Python with Pillow), so the APK stays small enough to
# download from a chat app on the phone: about 28 MB, against 49 MB with them as they are.
if [ -n "$ART" ]; then
  python3 -I -c '
import pathlib, sys
from PIL import Image
for f in pathlib.Path(sys.argv[1], "creatures").glob("*.webp"):
    im = Image.open(f).convert("RGB")
    im.thumbnail((640, 640))
    im.save(pathlib.Path("art", f.name), quality=78)
' "$ART"
fi
"$GODOT" --headless --import .
"$GODOT" --headless --export-debug Android build/slime-rpg.apk
