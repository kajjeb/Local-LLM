"""
wake_eli.py: wake Eli from sleep with a Wake-on-LAN "magic packet", then wait for the game.

    py scripts/wake_eli.py AA-BB-CC-DD-EE-FF
    py scripts/wake_eli.py AA-BB-CC-DD-EE-FF --wait http://192.168.1.42:8000

Run it on ANOTHER computer on the same home network (laptop, Steam Deck). On a
phone, use a Wake-on-LAN app instead: it does the same thing.

Wake-on-LAN (WoL): the network card of a sleeping PC still listens. A magic packet
is 6 bytes of 0xFF followed by the card's MAC address (its fixed hardware ID)
16 times. It goes out as a "broadcast" (to every device on the home network) on
UDP port 9, because a sleeping PC has no working IP address. Routers don't pass
broadcasts, so this only works from inside the home network.
Standard library only, nothing to install.
"""

import argparse, re, socket, sys, time, urllib.error, urllib.request


def magic_packet(mac):
    digits = re.sub(r"[^0-9A-Fa-f]", "", mac)
    if len(digits) != 12:
        raise ValueError(f"a MAC address has 12 hex digits, like AA-BB-CC-DD-EE-FF; got {mac!r}")
    return b"\xff" * 6 + bytes.fromhex(digits) * 16


def wait_for(url, seconds):
    """Ask url every 2 s until something answers (even 'Locked' counts: the server is up)."""
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except urllib.error.HTTPError:          # 403 Locked = it answered
            return True
        except OSError:
            time.sleep(2)
    return False


def main():
    ap = argparse.ArgumentParser(description="Wake Eli with Wake-on-LAN.")
    ap.add_argument("mac", help="Eli's wired network card MAC, from 'ipconfig /all' on Eli")
    ap.add_argument("--broadcast", default="255.255.255.255",
                    help="broadcast address; try e.g. 192.168.1.255 if the default doesn't work")
    ap.add_argument("--wait", metavar="URL", help="then wait for this page to answer")
    ap.add_argument("--seconds", type=int, default=120)
    a = ap.parse_args()
    try:
        packet = magic_packet(a.mac)
    except ValueError as e:
        sys.exit(e)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(3):                      # send 3 times: UDP can lose a packet
            s.sendto(packet, (a.broadcast, 9))
            time.sleep(0.2)
    print(f"Magic packet sent to {a.mac} via {a.broadcast}.")
    if a.wait:
        print(f"Waiting up to {a.seconds} s for {a.wait} ...")
        print("It answered: Eli is awake." if wait_for(a.wait, a.seconds)
              else "No answer. Check Part A of docs/step7-remote-play.md.")


if __name__ == "__main__":
    main()
