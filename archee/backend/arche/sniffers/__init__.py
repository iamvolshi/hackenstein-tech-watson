"""ARCHE sniffer package.

Sniffers inspect engine packets for specific signals and emit normalized
DetectedEvent objects. They do not interpret final meaning, assign authority,
select state or mode, or speak to the user.
"""

from .text_security import TextSecuritySniffer, run_text_security_sniffer
from .registry import SnifferRegistry, run_sniffers

__all__ = [
    "TextSecuritySniffer",
    "run_text_security_sniffer",
    "SnifferRegistry",
    "run_sniffers",
]
