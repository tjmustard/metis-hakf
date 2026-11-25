"""``TTYConfirmer``: the human gate for the CLI's human verbs (R12).

It is a ``Confirmer`` (a callable taking the summary and returning True) that refuses unless
stdin is an interactive terminal and the person types ``yes``. There is no flag or environment
variable that skips it: a non-interactive caller is refused, not defaulted.
"""

import getpass
import sys
from collections.abc import Callable
from typing import TextIO

from hakf.errors import HakfError

PROMPT = 'Type "yes" to confirm: '
NOT_INTERACTIVE = "this command requires an interactive terminal; it was not run"


class NotInteractive(HakfError):
    """Raised when a human verb is run without an interactive terminal."""


def human_actor() -> str:
    """Return the actor for a human verb: ``human:<login name>``."""
    return f"human:{getpass.getuser()}"


class TTYConfirmer:
    """Show a summary on the terminal and return True only for a typed ``yes``."""

    def __init__(
        self,
        detail: str = "",
        *,
        stdin: TextIO | None = None,
        out: TextIO | None = None,
        ask: Callable[[str], str] | None = None,
    ) -> None:
        """Bind the extra lines to show and, for tests, the streams.

        Args:
            detail: Lines shown under the summary (for ``approve``: escalations and demotions).
            stdin: The stream whose ``isatty()`` is checked; ``sys.stdin`` when omitted.
            out: Where the prompt is printed; ``sys.stderr`` when omitted.
            ask: Reads the answer; ``input`` when omitted.
        """
        self.detail = detail
        self._stdin, self._out, self._ask = stdin, out, ask

    def __call__(self, summary: str) -> bool:
        """Confirm ``summary``.

        Raises:
            NotInteractive: when stdin is not a terminal.
        """
        stdin = self._stdin if self._stdin is not None else sys.stdin
        if not stdin.isatty():
            raise NotInteractive(NOT_INTERACTIVE)
        out = self._out if self._out is not None else sys.stderr
        print(summary, file=out)
        if self.detail:
            print(self.detail, file=out)
        answer = (self._ask or input)(PROMPT)
        return answer.strip() == "yes"
