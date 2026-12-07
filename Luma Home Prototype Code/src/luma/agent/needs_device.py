"""The app is for a Luma at home (the owner, Dec 7: "People can't use the app without the device ... unless you're a
developer ... But for right now, yes").

On a computer, Luma Desktop answers only when one of these holds:
- it's a Luma device itself (the lamp's own Luma);
- this computer is paired with a Luma device (Luma Link), so it's that home's app;
- it's a developer's Luma (`LUMA_DEVELOPER=1`).

The rule is on only in a build made for the public (`LUMA_NEEDS_DEVICE=1`, set by Luma Desktop from its package's
`lumaNeedsDevice`). Builds made today leave it off, so the owner and testers use Luma on a MacBook now; when the device
ships, the public build turns it on.

The safety net is never behind it: anything the safety readers read is answered as always, paired or not (rule 2).
"""
from __future__ import annotations

import os

LINE = ("Luma Desktop works with your Luma at home. Pair this computer with your Luma (Settings, then Luma device) "
        "and everything here comes alive. Don't have one yet? You can reserve yours at lumin-holdings-site.vercel.app.")


def required(env=None):
    env = os.environ if env is None else env
    return env.get("LUMA_NEEDS_DEVICE") == "1" and env.get("LUMA_DEVELOPER") != "1"


def blocked(agent, env=None):
    """The sentence Luma says instead of answering, or None when this Luma may answer."""
    if not required(env):
        return None
    if getattr(agent, "link_host", None) is not None:       # this is a Luma device
        return None
    try:
        if agent._has_device():                              # a computer paired with one
            return None
    except Exception:
        pass
    return LINE
