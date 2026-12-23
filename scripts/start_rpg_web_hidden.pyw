"""
start_rpg_web_hidden.pyw: the same as start_rpg_web.bat, with NO window on the screen.

A .pyw file is Python run without a console window, so there is nothing for anyone to close.
Put a shortcut to this file in your Startup folder (Win+R, shell:startup) instead of the .bat one.
Messages (including the two links with the key) go to scripts/rpg_saves/web.log.
Stop it with stop_rpg_web.bat.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.chdir(HERE.parent)

saves = HERE / "rpg_saves"                      # in .gitignore
saves.mkdir(exist_ok=True)
sys.stdout = sys.stderr = open(saves / "web.log", "w", encoding="utf-8", buffering=1)
(saves / "web.pid").write_text(str(os.getpid()), encoding="utf-8")

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)     # Windows: don't flash a console
lms = shutil.which("lms")
if lms:                                         # ask LM Studio to start its server
    try:
        subprocess.run([lms, "server", "start"], creationflags=NO_WINDOW, stdin=subprocess.DEVNULL,
                       stdout=sys.stdout, stderr=sys.stderr, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as err:
        print(f"could not start the LM Studio server: {err}")

import rpg_web                                  # noqa: E402  (after the log is set up)

sys.argv = [sys.argv[0], "--host", "0.0.0.0", "--model", "gpt-oss-20b"] + sys.argv[1:]
try:
    rpg_web.main()
except BaseException:                           # no window to show the error: keep it in the log
    import traceback
    traceback.print_exc()
    raise
