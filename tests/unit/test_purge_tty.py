"""``tty_confirm`` on a real pseudo-terminal (OPR.0.3.0.14, D30-0001).

Each child gets its own session; the pty is made its controlling terminal, so its ``/dev/tty`` is
that pty and never the terminal of the pytest process. Every read and every wait share one deadline.
"""

import errno
import json
import os
import select
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

fcntl = pytest.importorskip("fcntl")
termios = pytest.importorskip("termios")
if not hasattr(os, "openpty"):
    pytest.skip("no pseudo-terminals on this platform", allow_module_level=True)
try:
    _probe = os.openpty()
except OSError as exc:  # a container without devpts
    pytest.skip(f"cannot open a pseudo-terminal: {exc}", allow_module_level=True)
else:
    os.close(_probe[0])
    os.close(_probe[1])

from hakf.store.purge import AGENT_ENV_VARS  # noqa: E402
from tests.unit.test_purge import CANARY, SRC, build_world  # noqa: E402

DEADLINE_S = 10
PROMPT = b"Type the first 12 characters of the plan sha to apply it: "
EXPECTED = "abcdef012345"
CLAIM_TTY = "import fcntl, termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0)\n"

_CONFIRM = """
import json, os, sys
if sys.argv[2] == "tty":
    os.close(os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY))  # the pty is the terminal
from hakf.store.purge import tty_confirm
before = len(os.listdir("/proc/self/fd"))
try:
    result = {"ok": tty_confirm("summary", "abcdef012345")}
except BaseException as exc:
    result = {"exc": type(exc).__name__}
result["fds"] = [before, len(os.listdir("/proc/self/fd"))]
os.write(int(sys.argv[1]), json.dumps(result).encode() + b"\\n")
"""


class Pty:
    """A child process on a new pseudo-terminal, read against one deadline."""

    def __init__(self, proc: subprocess.Popen, master: int) -> None:
        self.proc, self.master = proc, master
        self.deadline = time.monotonic() + DEADLINE_S
        self.output = b""

    def left(self) -> float:
        return max(0.0, self.deadline - time.monotonic())

    def fail(self, why: str) -> None:
        pytest.fail(f"{why} (child exit {self.proc.poll()}); the pty showed {self.output!r}")

    def read(self) -> bool:
        """Read once; False at the end of output."""
        if not select.select([self.master], [], [], self.left())[0]:
            self.fail(f"no output within {DEADLINE_S}s")
        try:
            data = os.read(self.master, 4096)
        except OSError as exc:
            if exc.errno != errno.EIO:  # Linux reports a closed slave as EIO
                raise
            return False
        self.output += data
        return bool(data)

    def answer(self, typed: bytes) -> None:
        while PROMPT not in self.output:
            if not self.read():
                self.fail("the child ended before the prompt")
        os.write(self.master, typed)

    def finish(self) -> int:
        """Drain the terminal and return the exit code."""
        while self.read():
            pass
        try:
            return self.proc.wait(timeout=self.left())
        except subprocess.TimeoutExpired:
            self.fail(f"the child did not exit within {DEADLINE_S}s")


@contextmanager
def on_pty(argv: list[str], **popen) -> Iterator[Pty]:
    """Run ``argv`` with stdin, stdout and stderr on a new pty, in a new session."""
    master, slave = os.openpty()
    try:
        try:
            proc = subprocess.Popen(
                argv, stdin=slave, stdout=slave, stderr=slave, start_new_session=True, **popen
            )
        finally:
            os.close(slave)  # only the child holds it, so its exit ends the output
        try:
            yield Pty(proc, master)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    finally:
        os.close(master)


def confirm_on_pty(typed: bytes) -> dict:
    """Call ``tty_confirm`` in a child on a pty, type ``typed`` and return the child's result."""
    read_end, write_end = os.pipe()
    try:
        argv = [sys.executable, "-c", CLAIM_TTY + _CONFIRM, str(write_end), "tty"]
        with on_pty(argv, pass_fds=(write_end,)) as pty:
            os.close(write_end)
            write_end = -1
            # The old code never prompts: it ends at once, and its result is still read below.
            while PROMPT not in pty.output:
                if not pty.read():
                    break
            else:
                os.write(pty.master, typed)
            code = pty.finish()
            result = os.read(read_end, 4096)  # the child has exited: this cannot block
            if code != 0 or not result:
                pty.fail("the child reported no result")
            return json.loads(result)
    finally:
        os.close(read_end)
        if write_end >= 0:
            os.close(write_end)


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        (b"abcdef012345\n", {"ok": True}),
        (b"ABCDEF012345\n", {"ok": True}),
        (b"nope\n", {"ok": False}),
        (b"\x04", {"ok": False}),
        (b"\xff\n", {"exc": "UnicodeDecodeError"}),
    ],
    ids=["right", "right-upper-case", "wrong", "eof", "not-utf8"],
)
def test_the_confirmation_on_a_real_terminal(typed, expected):
    result = confirm_on_pty(typed)
    before, after = result.pop("fds")
    assert result == expected
    assert after == before  # nothing is left open


def test_without_a_controlling_terminal_it_is_not_interactive():
    read_end, write_end = os.pipe()
    try:
        done = subprocess.run(
            [sys.executable, "-c", _CONFIRM, str(write_end), "none"],
            stdin=subprocess.PIPE,
            capture_output=True,
            start_new_session=True,
            pass_fds=(write_end,),
            timeout=DEADLINE_S,
            check=False,
        )
        os.close(write_end)
        write_end = -1
        assert done.returncode == 0, done.stderr
        assert json.loads(os.read(read_end, 4096))["exc"] == "NotInteractive"
    finally:
        os.close(read_end)
        if write_end >= 0:
            os.close(write_end)


def _child_env() -> dict[str, str]:
    """The environment without the harness markers, ``HAKF_*`` and anything secret-named."""
    return {
        name: value
        for name, value in os.environ.items()
        if name not in AGENT_ENV_VARS
        and not name.startswith("HAKF_")
        and not any(word in name for word in ("KEY", "TOKEN", "SECRET"))
    }


def test_the_cli_applies_a_purge_confirmed_on_a_real_terminal(tmp_path: Path):
    world = build_world(tmp_path)
    assert world.root.resolve().is_relative_to(tmp_path.resolve())
    sha = world.store.plan("source", SRC).sha256
    argv = [sys.executable, "-c", CLAIM_TTY + "from hakf.cli import app; app()"]
    argv += ["purge", "source", SRC, "--root", str(world.root), "--apply", "--plan-sha", sha]
    with on_pty(argv, env=_child_env(), cwd=tmp_path) as pty:
        pty.answer(sha[:12].encode() + b"\n")
        code = pty.finish()
    assert code == 0, pty.output
    assert b"done: revision 3 -> 4" in pty.output
    assert not [p for p in world.root.rglob(f"*{CANARY}*")]
    assert CANARY.encode() not in pty.output
