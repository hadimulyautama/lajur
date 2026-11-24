"""Process entrypoint; importing fails until trusted components exist."""
from hosted_bootstrap import start_process

application = start_process()
