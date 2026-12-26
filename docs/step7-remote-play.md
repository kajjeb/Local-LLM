# Level 5, step 4: wake Eli and play the slime game from my phone

Goal: lie on the couch, press a button on the phone, Eli wakes up, and the slime game opens on the phone. First on the home Wi-Fi (Parts A to C), later from outside home (Part D).

This guide changes settings on Eli and nothing on the router. Every change has an undo line. Do the parts in order: each one ends with something you can see.

New words are in [glossary.md](glossary.md). The ones that matter most here:
- **IP address**: a device's number on a network, like `192.168.1.42`. **127.0.0.1** is special: it means "this same PC" (*loopback*).
- **Port**: a numbered door on a PC. The game uses port **8000**, LM Studio uses **1234**.
- **LAN** (local area network): the home network, your router and everything on its Wi-Fi or cables.
- **Firewall**: the part of Windows that decides which doors may be knocked on from other devices.
- **MAC address**: the fixed hardware ID of a network card, like `AA-BB-CC-DD-EE-FF`.

## How it fits together

```
phone ──Wi-Fi──► router ──cable──► Eli
                                    ├─ rpg_web.py   port 8000, locked with a key   ◄── the phone talks only to this
                                    └─ LM Studio    port 1234, 127.0.0.1 only       ◄── never reachable from outside Eli
```

The phone never talks to LM Studio. It talks to the play window (`rpg_web.py`), which runs on Eli and asks LM Studio itself, as today. So only **one door** opens: port 8000, and only with the key.

## Safety first: what's new in rpg_web.py

Until now the play window listened on 127.0.0.1 only, so only Eli could open it. Opening it to the phone needed two things first:

1. **A bind address choice** (`--host`). Default stays `127.0.0.1`. `--host 0.0.0.0` means "every network card of Eli", which the phone needs.
2. **A key.** As soon as `--host` is not 127.0.0.1, the game is locked. At the first start it makes a long random key (144 bits, made by Python's `secrets` module) and keeps it in `scripts/rpg_saves/web_key.txt` (that folder is never put on GitHub). It prints a link ending in `?key=...`. Open that link **once** on each phone or browser: the page puts the key in a *cookie* (a small note the browser sends back each time) and jumps to the plain address. Without the key you only see **Locked**, and every game action is refused.

`py scripts\rpg_web.py --host 0.0.0.0 --new-key` makes a new key, so every old phone link stops working. Use it if the link was ever seen by someone else.

What the key does **not** do, honestly:
- At home the game is plain `http`, not `https`. The Wi-Fi password (WPA2/WPA3) scrambles everything in the air, so a neighbour can't read it, but a device already **on** your Wi-Fi could, in theory, read the key as it passes. For a slime game at home, that's acceptable. Outside home, Part D's private network adds its own encryption.
- Python's built-in web server is made for small local use. Python's own docs say it is "not recommended for production" and only does basic security checks. That's why this guide **never** opens port 8000 to the internet.

The tests in `scripts/test_rpg_web_access.py` check the lock: no key → Locked, wrong key → Locked, right key → cookie → the game. Run them any time:
```
py scripts\test_rpg_web_access.py
```
They print `OK` at the end (8 tests).

## Part A: wake Eli from the phone (home network, 20 minutes)

**Wake-on-LAN** (WoL): when Eli sleeps, its network card still listens for one special message, the *magic packet*, which carries its MAC address. When it hears it, it wakes the PC. The packet only travels inside the home network.

### A1. Is Eli on a cable?
WoL works with the **wired** network card. Desktop Wi-Fi cards almost never wake a PC. If Eli is on Wi-Fi only, stop here: run a network cable first, or skip to Part B and wake Eli by hand.

On Eli, open a terminal (Windows key, type `cmd`, Enter) and type:
```
ipconfig /all
```
Find the block for the wired card (on Windows in French: **Carte Ethernet**, its description says something like Realtek 2.5GbE). Write down:
- **Physical Address** (*Adresse physique*): the MAC, like `AA-BB-CC-DD-EE-FF`;
- **IPv4 Address** (*Adresse IPv4*): like `192.168.1.42`.

Tip: in the router's settings page, you can usually ask it to always give Eli the same IPv4 address (a "DHCP reservation"). Not needed today; useful later so the phone link never changes. This guide doesn't touch the router.

### A2. BIOS: let the network card wake the PC
Restart Eli and press **F2** or **Del** for setup (ASRock B650M Pro RS WiFi).
- **Advanced > ACPI Configuration > PCIE Devices Power On: Enabled.** ASRock's manual says this lets a PCIe device (the network card is one) wake the system.
- If you see **ErP** or **Deep Sleep**: leave it **Disabled**. When enabled, it cuts power to the network card in sleep, so WoL can't work.

Save and exit (F10). Undo: set it back to Disabled. Nobody else on Eli will notice this setting.

### A3. Windows: let the card wake the PC
1. Right-click Start > **Device Manager** (*Gestionnaire de périphériques*) > **Network adapters** (*Cartes réseau*) > double-click the Realtek 2.5GbE card.
2. **Power Management** tab (*Gestion de l'alimentation*): tick **Allow this device to wake the computer** and **Only allow a magic packet to wake the computer**. The second one stops random network chatter from waking Eli all night.
3. **Advanced** tab (*Avancé*): set **Wake on Magic Packet** to **Enabled**. Leave the others as they are.

### A4. Test it: sleep first
**Sleep** (*Mise en veille*) keeps Windows, your login and every open program in memory with very little power. On wake, everything is just there again: LM Studio, the play window, the game. That's why this guide uses sleep, not shutdown.

1. Get a free **Wake-on-LAN app** for the phone. Pick one that needs no account and no internet; it asks for the MAC address and maybe a "broadcast address" (try `255.255.255.255`, or your network with `.255` at the end, like `192.168.1.255`).
2. On Eli: Start > Power > **Sleep**. Wait 30 seconds, until the fans stop.
3. Phone (on home Wi-Fi): press the button in the app.
4. **Visible result:** Eli's fans spin and the screen comes back in a few seconds.

From another computer at home (laptop, Steam Deck) the same thing works with this repo's script:
```
py scripts/wake_eli.py AA-BB-CC-DD-EE-FF
```

### A5. Optional: wake from shutdown
Whether WoL also works from a full shutdown depends on the board and on Windows' *Fast Startup*. Following the dual-boot rule, **don't change Fast Startup**. Just try: Shut down, wait a minute, press the app button. If Eli starts, good; if not, use sleep. If Eli starts from off, the boot menu decides the system: Windows Boot Manager must be first (step 8 of the Ubuntu guide), so it starts Windows, where the game lives.

**Shared PC note:** if someone else uses Eli and shuts it down or logs you out, your programs stop. Sleep from your own account, or tell the others "please use Sleep, not Shut down" on the evenings you want to play.

## Part B: LM Studio and the game start by themselves (15 minutes)

### B1. LM Studio settings (once)
Open LM Studio, then its settings with **Ctrl+,**:
1. Tick the box to **run the LLM server on login**. LM Studio's docs: then closing the window only hides it in the tray (near the clock), and the server keeps running.
2. In the server settings (the **Model Server** page in LM Studio 0.4):
   - **Just-in-time (JIT) model loading: on.** The model loads only when the first game turn arrives, instead of sitting in the GPU all day.
   - **Idle TTL** (time to live) for JIT models: LM Studio unloads a JIT model after **60 minutes** without requests by default. Set it to about **15 minutes** if the setting is there. Then, after you stop playing, the GPU's 16 GB are free again for the others on Eli.
   - **Serve on Local Network: OFF.** LM Studio stays on 127.0.0.1. Only the play window talks to it.

The exact names of these switches move between LM Studio versions. If you can't find one, write down what you see and tell me.

### B2. Try the start file by hand
In File Explorer, open the repo's `scripts` folder and double-click **`start_rpg_web.bat`**. It:
1. asks LM Studio to start its server (if the `lms` command is installed, otherwise B1 did it already);
2. starts the play window with `--host 0.0.0.0 --model gpt-oss-20b`, which prints the two links with the key.

**Visible result:** a black window with
```
Game running on 0.0.0.0:8000, locked with a key. Ctrl+C to stop.
  On Eli:   http://127.0.0.1:8000/?key=...
  On phone: http://192.168.1.42:8000/?key=...
```
The first turn after a fresh start is slower, because LM Studio loads gpt-oss-20b then. Write down how long it takes.

### B3. Start it at login, with no window
`start_rpg_web_hidden.pyw` does what the `.bat` does, but shows **no window**, so nobody can close it by accident. (A `.pyw` file is a Python program that runs without the black window.)
1. Windows key + R, type `shell:startup`, Enter. A folder opens: whatever is in it starts when **you** log in (not the other people on Eli).
2. If you made a shortcut to `start_rpg_web.bat` before, **delete it**.
3. Right-click `start_rpg_web_hidden.pyw` > **Show more options > Create shortcut**, and move the shortcut into that folder.
4. Log out and in again. **Visible result:** no window, and the phone still opens the game.

- **The links with the key** are in `scripts\rpg_saves\web.log` (open it with Notepad).
- **Stop the game** (for example before `git pull`): double-click `stop_rpg_web.bat`. Start it again by double-clicking the `.pyw` file.
- **Don't run both** the `.bat` and the `.pyw` at once.
- If the `.pyw` file opens in an editor instead of running: right-click > **Open with** > **Python**.

Undo: delete the shortcut.

### Not recommended yet: start before anyone logs in
It's possible to start everything at boot with no login (Windows Task Scheduler, "run whether user is logged on or not", with LM Studio's headless service `llmster`). LM Studio documents that for Linux, not Windows, so it's untested here, and the easy alternative, automatic login, is a bad idea on a shared PC. Sleep (A4) avoids the problem: you stay logged in, and the programs wake with the PC.

## Part C: play on the phone over home Wi-Fi (15 minutes)

### C1. Is the home network "Private" in Windows?
Windows opens fewer doors on networks marked *Public* (cafés, hotels) than on *Private* (home). Open PowerShell (Windows key, type `powershell`, Enter):
```
Get-NetConnectionProfile
```
Look at **NetworkCategory** for your home network. If it says `Public`: Settings > Network & internet > Ethernet > **Private network**.

### C2. Open door 8000, only at home
Open PowerShell **as administrator** (right-click > Run as administrator) and paste this one line:
```
New-NetFirewallRule -DisplayName "Slime RPG (home)" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private -RemoteAddress LocalSubnet
```
In words: let devices **from the home network only** (`LocalSubnet`) knock on **port 8000 only**, and **only** while Eli is on a Private network.

Undo:
```
Remove-NetFirewallRule -DisplayName "Slime RPG (home)"
```

If Windows pops up a "Windows Security / allow Python?" window the first time the game starts: tick **Private networks only**, never Public, and click Allow.

### C3. Play
1. Start the game (B2, or it's already running from B3).
2. Phone on the **home Wi-Fi**: type the **On phone** link exactly, with the key. Tip: send it to yourself from Eli in a way that stays at home, or type it once.
3. **Visible result:** the page jumps to `http://192.168.1.42:8000/` (the key is gone from the address bar) and shows the game with the **Chat** and **Sheet** buttons at the top. Add it to the home screen or bookmark it now: the bookmark has no key in it; the cookie keeps you in.

### C4. Check that it's really only at home
1. Phone: turn **Wi-Fi off** (mobile data on) and open the bookmark. It must **fail** (timeout). That shows the game is not on the internet.
2. A second browser on the phone (or a private tab) at `http://192.168.1.42:8000/` without the key: it must show **Locked**.

## Part D: play from outside home

### What not to do: open a port on the router
*Port forwarding* tells the router "send anything from the internet on port 8000 to Eli". Then every scanner on the internet finds the page within hours, and the only thing in its way is a tiny Python web server that isn't built for that. Cloud tunnels (Cloudflare Tunnel, ngrok and the like) also give the game a public web address, and they need an account. **Avoid both.**

### The safe idea: a private network for your own devices (VPN)
A **VPN** (virtual private network) here means: Eli and your phone get a private, encrypted link between them, wherever the phone is. Nobody else on the internet can see the game, and the key lock stays as a second wall.

| | **Tailscale** (recommended) | **Own WireGuard** | **Port forward / tunnel** |
|---|---|---|---|
| What it is | A ready service built on WireGuard. Apps for Windows, Android, iPhone. | The open-source VPN itself, set up by hand. | The game itself on the internet. |
| Account | **Yes:** sign in with Google, Microsoft, GitHub, Apple or similar. A passkey alone can't start a new Tailscale network. | No account. | Tunnels: yes. |
| Router change | None. Works even when the ISP shares one internet address between homes (*CGNAT*). | Open one UDP port; needs a public home IP and a way to find it when it changes. | Yes. |
| Cost | Free Personal plan: $0, up to 6 users, unlimited devices, non-commercial use (tailscale.com/pricing, checked 2026-12-18). | Free. | — |
| Who sees what | Tailscale's server sees your device list and names, not the game (it's encrypted end to end). | Nobody. | Everybody. |
| Effort for you | About 20 minutes. | An evening or more, plus router steps. | — |

**Recommendation: Tailscale**, because it opens nothing on the router and is the fewest steps. The catch is the account: this repo's rule says "no accounts". That rule was about the models and agents, but it's your call, so I asked you before writing the Tailscale steps in detail.

If you choose Tailscale, the steps will be, in short:
1. Install Tailscale on Eli and the phone, sign in to the **same** account on both. Each gets an address like `100.101.102.103`.
2. Add Tailscale's addresses to the firewall rule from C2 (`-RemoteAddress LocalSubnet,100.64.0.0/10`), and check which category Windows gave the Tailscale network.
3. Phone on mobile data: open `http://100.101.102.103:8000/?key=...` once. **Visible result:** the game, away from home.
4. Tailscale's own access settings can limit the phone to port 8000 on Eli.

### Waking Eli from outside
The magic packet can't travel over the internet or Tailscale: it only works inside the home network. Tailscale's own blog says the same and uses an always-on small computer at home for it. So from outside, choose one:
1. **Leave Eli awake** on the evenings you plan to play (longer sleep timer).
2. **Wake on a schedule:** in Task Scheduler, a task with "Wake the computer to run this task" can wake Eli at, say, 19:00 every day. No extra hardware.
3. **A tiny always-on helper at home** that is on Tailscale and sends the magic packet for you, such as a Raspberry Pi with a network cable (Tailscale's example uses one, with the free app UpSnap). An ESP32-S3 can send a magic packet, but it can't join Tailscale, so it doesn't fit here without opening something on the router.

## Part E: play on the pet (the 1.54" touch screen)

The NeuroEvo pet (kajjeb/lab-notebook, branch `neuroevo-pet`) has an **RPG** button. It plays the same game and the same save as the web page, over the home Wi-Fi only.

[scripts/rpg_pet.py](../scripts/rpg_pet.py) makes the small view: `GET /api/pet` gives HP, place, up to 12 choices and the story as plain text; `POST /api/pet` with `{"do": "<choice id>"}` plays one of those choices. Both need the same key as the phone. The pet can only send a choice the code just listed, never its own text.

On the computer that runs the game (oldbeast), once the change is merged:

```
cd ~/dev/Local-LLM
git pull
systemctl --user restart slime-rpg
```

The pet needs that computer's home address (`hostname -I`, the one that starts with 192.168 or 10.) and the key (`cat scripts/rpg_saves/web_key.txt`). They go in the pet's private settings file as `RPG_HOST` and `RPG_KEY`: see the pet's README. Never put the key on GitHub.

Test: `python3 scripts/test_rpg_pet.py` (8 tests, no model).

## Part F: let a model play its own game

A second key is for an AI model that plays by itself (for example a run of
kajjeb/persistence-harness). `rpg_web.py` makes it at its next start, in
`scripts/rpg_saves/model_key.txt`.

With that key, only `GET` and `POST /api/pet` work, on one game called
"The model's game". The server picks that game itself, whatever the request
says. Every other game, the menu, the web page and every other action answer
403. The model can only pick from the choices the code lists, never type text.

On the computer that runs the game, after `git pull`:

```
systemctl --user restart slime-rpg
cat ~/dev/Local-LLM/scripts/rpg_saves/model_key.txt
```

Give the model's program this key, never `web_key.txt`: that one opens every game.
You can watch: choose "The model's game" in the menu on the web page. The server
answers one request at a time, so your own turn can wait while the model's runs.

Test: `python3 scripts/test_rpg_pet.py` (no model).

## What to write down for Results
- A4: did WoL wake Eli from sleep? From shutdown?
- B2: seconds for the first turn after a fresh start (model loading), and a normal turn from the phone.
- C3/C4: game on the phone over Wi-Fi? Fails on mobile data? Locked without the key?
- Anything that looked different from this guide (French names of settings, LM Studio switches).

## What was tested
- In the cloud only, not on Eli: `test_rpg_web_access.py` (8 tests: lock, wrong key, right key and cookie, local-only names, key file, magic packet). The play window ran with `--host 0.0.0.0`; a phone-sized browser (Pixel 7 view) opened the key link, was sent to the plain address, and the game loaded.
- Not tested: the BIOS and Windows WoL settings, the firewall rule, LM Studio's JIT and TTL switches, a real phone, Tailscale. Those need Eli.

## Results on Eli (2026-12-19)
- **B2, first turn after a fresh start:** the model loaded in the normal time and a turn from the phone ran as normal. Karl saw the model working in LM Studio.
- **C3, game on the phone over home Wi-Fi:** works.
- **C4, mobile data (Wi-Fi off):** the page fails to open, as it should.
- **C4, plain address without the key (private tab):** shows Locked, as it should.
- **Part A (wake from sleep):** skipped by choice, not needed. **B3 (start at login):** not reported.
- **Part D (outside home):** not wanted for now. Home Wi-Fi only; Part D stays as a plan.

## Sources (checked 2026-12-18)
- LM Studio: [headless / run on login](https://lmstudio.ai/docs/developer/core/headless), [JIT, TTL and auto-evict](https://lmstudio.ai/docs/app/api/ttl-and-auto-evict), [llmster](https://lmstudio.ai/docs/developer/core/headless_llmster)
- ASRock B650M Pro RS BIOS guide, ACPI page: [manualowl.com](https://www.manualowl.com/m/ASRock/B650M-Pro-RS/Manual/702704?page=52)
- Wake-on-LAN and Fast Startup on Windows 11: [elevenforum.com](https://www.elevenforum.com/t/if-you-are-at-all-interested-in-wake-on-lan-wol-read-this.19662/post-368505)
- Tailscale: [pricing](https://tailscale.com/pricing?plan=personal), [passkeys](https://tailscale.com/kb/1269/passkeys), [Wake-on-LAN with Tailscale](https://tailscale.com/blog/wake-on-lan-tailscale-upsnap)
