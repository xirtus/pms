"""Neutral names for the comparison products.

This repo never names the software or sample products we compare against: it says "Ref A", "Ref B"
and so on. The files and apps behind them still carry their real names, so tools that open them go
through `real()`. The list of names is ref_names.json in the private reference repo. Point
PMS_REF_NAMES at it, or have PMS_REF point at that repo's ref/ folder.
"""
import json, os


def _pairs():
    places = [os.environ.get("PMS_REF_NAMES")]
    if os.environ.get("PMS_REF"):
        places.append(os.path.join(os.environ["PMS_REF"], "..", "ref_names.json"))
    places.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pms-frontier-refs", "ref_names.json"))
    for p in places:
        if p and os.path.exists(p):
            with open(p) as f:
                return json.load(f)["names"]
    return []


PAIRS = _pairs()


def real(name):
    """The path or app name to open. A path that exists as written is kept."""
    name = str(name)
    if not os.path.exists(name):
        for neutral, actual in PAIRS:
            name = name.replace(neutral, actual)
    return name


def neutral(name):
    """The name to write into a file of this repo."""
    name = str(name)
    for plain, actual in PAIRS:
        name = name.replace(actual, plain)
    return name
