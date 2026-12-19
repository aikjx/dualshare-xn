"""DualShare XN pure-USB multi-host file sharing reference implementation.

Wire protocol DSXN/1, Python standard library core (no sockets, no telemetry).
The optional pyserial dependency is only needed on hosts that talk to real
CDC/ACM serial ports (client CLI/GUI and controller server).
"""

__version__ = "1.1.0"
PROTOCOL = "DSXN/1"
