from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class CoolingManager:
    """Manage trust-zero cooling so rupture can recover without memory erasure."""

    last_trust_zero: datetime | None = None
    cooling_duration: timedelta = timedelta(hours=8)

    def enter_cooling(self) -> None:
        """Start cooling once when trust first reaches zero."""
        if self.last_trust_zero is None:
            self.last_trust_zero = datetime.now()

    def is_cooling(self) -> bool:
        """Return whether the current cooling window is still active."""
        if self.last_trust_zero is None:
            return False

        return datetime.now() < (
            self.last_trust_zero + self.cooling_duration
        )

    def cooling_expired(self) -> bool:
        """Return whether cooling has elapsed and trust repair may begin."""
        if self.last_trust_zero is None:
            return False

        return datetime.now() >= (
            self.last_trust_zero + self.cooling_duration
        )

    def restore_trust_floor(self, trust: int) -> int:
        """Restore trust-zero to a minimum repairable floor after cooling."""
        if trust == 0 and self.cooling_expired():
            return 1

        return trust

    def complete_cooling(self) -> None:
        """Clear cooling state after recovery handling completes."""
        self.last_trust_zero = None
