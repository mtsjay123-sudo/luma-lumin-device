"""A person's voice for Luma, with their agreement (src/luma/audio/donor.py).

    python scripts/voice_donor.py script                         what to read out, and the words they agree to
    python scripts/voice_donor.py agreement "Their Name" > consent.json     the form to fill in WITH them
    python scripts/voice_donor.py check recording.wav            is the recording good enough? (.m4a and .mp3 need ffmpeg)
    python scripts/voice_donor.py install recording.wav consent.json
    python scripts/voice_donor.py status
    python scripts/voice_donor.py remove                         they took it back: everything is deleted
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from luma.audio import donor  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=["script", "agreement", "check", "install", "status", "remove"])
    ap.add_argument("rest", nargs="*")
    args = ap.parse_args()
    try:
        if args.what == "script":
            print("Somewhere quiet, the phone a hand's width from your mouth, the way you'd talk to a friend:\n")
            for line in donor.SCRIPT:
                print("  " + line)
            print("\nWhat you're agreeing to (version %d):\n\n  %s" % (donor.CONSENT_VERSION, donor.CONSENT))
        elif args.what == "agreement":
            print(json.dumps(donor.agreement(" ".join(args.rest), time.strftime("%Y-%m-%d")), indent=2))
        elif args.what == "check":
            with tempfile.TemporaryDirectory() as work:
                got = donor.check(donor._wav(Path(args.rest[0]), Path(work)))
            print(f"{got['seconds']} seconds, speech at {got['speech_db']} dB, the room at {got['room_db']} dB")
            print("Good enough to learn from." + ("" if got["best"] else " A full minute would be better.") if got["good"] else "Needs another take:")
            for line in got["fix"]:
                print("  - " + line)
            sys.exit(0 if got["good"] else 1)
        elif args.what == "install":
            got = donor.install(args.rest[0], args.rest[1])
            print(f"In. Luma's new voice learns from it the next time it starts ({got['seconds']} seconds).")
        elif args.what == "status":
            print(json.dumps(donor.status(), indent=2))
        else:
            print("Deleted: the recording, the agreement and everything in its folder." if donor.remove() else "There was nothing to delete.")
    except (ValueError, IndexError) as why:
        print(str(why) or "Say which file.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
