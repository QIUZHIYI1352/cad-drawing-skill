"""Shared linear tolerance in mm and validation used before loading the CAD kernel."""
EPS = 1e-4


def demand(ok, msg):
    if not ok:
        raise ValueError(msg)
