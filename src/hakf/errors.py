"""Exception types shared across HAKF."""


class HakfError(Exception):
    """Base class for every error HAKF raises on purpose."""


class MissingExtra(HakfError):
    """Raised when a feature needs an optional extra that is not installed."""

    def __init__(self, extra: str) -> None:
        """Name the missing extra and how to install it.

        Args:
            extra: The extra's name, for example ``"triage"``.
        """
        self.extra = extra
        super().__init__(f"This feature needs the optional extra: pip install 'hakf[{extra}]'")
