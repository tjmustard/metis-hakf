"""Credentials that never print (R308, D-301).

A token is read from the process environment only and wrapped in ``Secret``. Nothing here reads a
file, and nothing prints, pickles or compares the value; ``reveal()`` is the one accessor, and
``UrllibTransport`` is the one caller (a test pins that).
"""

import os
from typing import NoReturn


class MissingCredential(Exception):
    """An expected environment variable is unset or empty. The message names the variable only."""

    def __init__(self, env_name: str) -> None:
        """Record the variable name."""
        super().__init__(f"credential environment variable {env_name} is not set")
        self.env_name = env_name


class Secret:
    """A wrapped credential whose value never appears in ``repr``, ``str``, pickles or equality."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        """Wrap ``value``."""
        self._value = value

    def reveal(self) -> str:
        """Return the wrapped value. Only the HTTP transport calls this."""
        return self._value

    def __repr__(self) -> str:
        """Mask the value."""
        return "***"

    def __str__(self) -> str:
        """Mask the value."""
        return "***"

    def __eq__(self, other: object) -> bool:
        """Identity only: two secrets with the same value are not equal, so no oracle exists."""
        return self is other

    __hash__ = object.__hash__

    def __reduce__(self) -> NoReturn:
        """Refuse pickling and copying: the value must not leave the process by accident."""
        raise TypeError("Secret cannot be pickled or copied")


def read_token(env_name: str) -> Secret:
    """Return the token in environment variable ``env_name`` as a ``Secret``.

    Raises:
        MissingCredential: the variable is unset or blank. Only its name is reported.
    """
    value = os.environ.get(env_name, "").strip()
    if not value:
        raise MissingCredential(env_name)
    return Secret(value)
