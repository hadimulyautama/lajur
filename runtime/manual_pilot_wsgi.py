"""Dedicated web entrypoint; importing it fails closed until trust is ready."""
from manual_pilot_bootstrap import start_process
application=start_process()
