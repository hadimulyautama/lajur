"""Hosted build hold: no local sample identities or data are created."""
DEMO_EMAIL = ""
DEMO_PASSWORD = ""

def seed(*args, **kwargs):
    raise RuntimeError("Local sample bootstrap is unavailable in hosted builds")
