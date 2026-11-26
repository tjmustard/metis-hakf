"""CassetteJudge: record and replay judge verdicts at the frozen ``Judge`` protocol (v0.3.2).

Replay is the default and fails closed: a miss, or a file that is renamed, edited against its
manifest or not what its name says, is a ``JudgeError``. Recording happens only in a TJ-run live
run, under ``tests/candidate_outputs/``, and a text holding a host path or a secret is never
written. The key covers exactly what ``DspyJudge`` sends (candidate, parent, findings), so it is
valid for DspyJudge-shaped judges only (R32-07). Nothing here imports dspy.

``python -m evals.cassette manifest <dir> --run-id <id>`` is TJ's promotion step (R2).
"""

import argparse
import base64
import hashlib
import inspect
import json
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from hakf import __version__
from hakf.connectors import keyed, scanner
from hakf.core.ids import version_ref
from hakf.core.models import JudgeError, JudgeVerdict, Node
from hakf.curate.nli import MockNLIScorer
from hakf.curate.triage import load_triage_config
from hakf.defaults import JUDGE_DEFAULTS, JUDGE_PROVIDER_PREFIX
from hakf.errors import HakfError
from hakf.gates import judge_dspy
from hakf.gates.judge import (
    Judge,
    JudgeContext,
    JudgeEnsemble,
    MockJudge,
    Outcome,
    canon_compliant,
    deterministic_invariants,
    no_unresolved_contradiction,
)
from hakf.gates.judge_config import JudgeConfig, JudgeSpec, resolve_model
from hakf.live.outputs import inside_repo, scan_for_secrets

REPO = Path(__file__).resolve().parents[1]
CANDIDATES_BASE = REPO / "tests" / "candidate_outputs"  # the only place record mode may write
FIXTURES_BASE = REPO / "tests" / "fixtures"
VERSION_DIR = "v0.3.2"

CASSETTE_SCHEMA = 1
MANIFEST_SCHEMA = 1
MANIFEST_NAME = "MANIFEST.json"
INPUT_NAMES = ("candidate", "parent", "findings")
ROOT_PLACEHOLDER = "local_fs:<root>"
MODES = ("replay", "record")
ENV_MODE = "HAKF_CASSETTE_MODE"
ENV_LIVE = "HAKF_LIVE"

_HOST_PATTERNS = (re.compile(r'/(?:home|Users)/[^/"]+/'), re.compile(r"pytest-of-"))


class CassetteConfigError(HakfError):
    """The cassette mode, target or input is not allowed."""


def _sha256(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _under(path: Path, parent: Path) -> bool:
    path, parent = path.resolve(), parent.resolve()
    return path == parent or parent in path.parents


# --- the key (R32-04, R32-06, R32-07) -------------------------------------------------------------


def judge_inputs(candidate: Node, parent: Node | None, context: JudgeContext) -> dict[str, str]:
    """Return the three strings ``DspyJudge.evaluate`` sends, built with the same functions."""
    complete, grounded = deterministic_invariants(candidate, context)
    findings = {
        "version_ref": version_ref(candidate.id, candidate.version),
        "canon_compliant": canon_compliant(candidate, context),
        "provenance_grounded": grounded,
        "no_contradiction": no_unresolved_contradiction(candidate, context),
        "template_complete": complete,
    }
    return {
        "candidate": candidate.model_dump_json(),
        "parent": parent.model_dump_json() if parent else "null",
        "findings": json.dumps(findings),
    }


def normalise(text: str, root: Path | str | None) -> str:
    """Replace the resolved instance-root prefix of ``local_fs:`` ids with ``local_fs:<root>``."""
    if root is None:
        return text
    resolved = str(Path(root).resolve())
    for form in {
        resolved,
        json.dumps(resolved)[1:-1],
        json.dumps(resolved, ensure_ascii=False)[1:-1],
    }:
        # the lookahead keeps a sibling directory such as ``<root>-2`` untouched
        pattern = re.escape(f"local_fs:{form}") + r'(?=[/\\"]|$)'
        text = re.sub(pattern, ROOT_PLACEHOLDER, text)
    return text


def key_payload(
    *, judge_id: str, model: str, prompt_id: str, candidate: str, parent: str, findings: str
) -> dict[str, Any]:
    """Return the object whose canonical JSON is hashed into a cassette id."""
    return {
        "cassette_schema": CASSETTE_SCHEMA,
        "judge_id": judge_id,
        "model": model,
        "prompt_id": prompt_id,
        "candidate": candidate,
        "parent": parent,
        "findings": findings,
    }


def cassette_id(
    *, judge_id: str, model: str, prompt_id: str, candidate: str, parent: str, findings: str
) -> str:
    """Return the sha256 over the canonical JSON of the (already normalised) key fields."""
    payload = key_payload(
        judge_id=judge_id,
        model=model,
        prompt_id=prompt_id,
        candidate=candidate,
        parent=parent,
        findings=findings,
    )
    return _sha256(_canonical(payload))


def judge_slug(judge_id: str) -> str:
    """Return a directory name for ``judge_id`` that cannot collide (R32-10)."""
    base = re.sub("[^a-z0-9]+", "-", judge_id.lower()).strip("-")
    return f"{base}-{_sha256(judge_id)[:8]}"


class _Field:
    def __init__(self, desc: str | None = None) -> None:
        self.desc = desc


class _SignatureStub:
    @classmethod
    def with_instructions(cls, _instructions: str) -> type:
        return cls


#: Just enough of ``dspy`` for ``judge_dspy._signature`` to build its class, so the field names
#: and descriptions are read from the product code without installing or importing dspy.
_SIGNATURE_ONLY_DSPY = SimpleNamespace(
    Signature=_SignatureStub, InputField=_Field, OutputField=_Field
)


def _default_max_tokens() -> int:
    return inspect.signature(judge_dspy.DspyJudge.__init__).parameters["max_tokens"].default


def dspy_prompt_id(persona: str, *, max_tokens: int | None = None) -> str:
    """Derive the prompt id from what shapes ``DspyJudge``'s prompt for ``persona``.

    Covers the persona instructions, the signature's field names and descriptions, the provider
    prefix and ``max_tokens`` (``DspyJudge``'s default unless given).
    """
    signature = judge_dspy._signature(_SIGNATURE_ONLY_DSPY, persona)
    fields = [
        [name, type(value).__name__, value.desc]
        for name, value in ((n, vars(signature)[n]) for n in signature.__annotations__)
    ]
    shape = {
        "instructions": judge_dspy.PERSONA_INSTRUCTIONS[persona],
        "fields": fields,
        "provider_prefix": JUDGE_PROVIDER_PREFIX,
        "max_tokens": _default_max_tokens() if max_tokens is None else max_tokens,
    }
    return _sha256(_canonical(shape))


# --- what may never be written (R32-03, R32-04, R32-05) -------------------------------------------


def find_host_path(text: str, root: Path | str | None = None) -> bool:
    """True when ``text`` holds the root, repo, home or temp path, or looks like a host path."""
    paths: list[Path | str] = [REPO, Path.home(), tempfile.gettempdir()]
    if root is not None:
        paths.append(root)
    needles = {str(Path(p).resolve()) for p in paths}
    needles |= {str(p) for p in paths if os.path.isabs(p)}  # a relative "." would match all
    return any(n in text for n in needles) or any(p.search(text) for p in _HOST_PATTERNS)


def _key_env(root: Path | str) -> dict[str, str]:
    """The instance HMAC key as scannable env-like values; it is held in memory only."""
    key = keyed.instance_key(root, create=False)
    forms = {
        "HEX": key.hex(),
        "B64": base64.b64encode(key).decode("ascii"),
        "B64URL": base64.urlsafe_b64encode(key).decode("ascii"),
        "RAW": key.decode("utf-8", errors="replace"),
    }
    return {f"HAKF_INSTANCE_HMAC_KEY_{name}": value for name, value in forms.items()}


def find_secrets(
    text: str,
    directory: Path | str,
    *,
    root: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> list[str]:
    """Return the pattern ids that forbid writing ``text``; never the matched value.

    ``directory`` holds the staged file with ``text``. It is scanned for env secret values, with
    the instance HMAC key added when ``<root>/queue/state/instance_hmac.key`` exists. A key that
    exists but cannot be read is itself a refusal, because it cannot be checked for.
    """
    found = sorted({hit.pattern_id for hit in scanner.scan(text)})
    values = dict(os.environ if env is None else env)
    if root is not None and keyed.key_exists(root):
        try:
            values.update(_key_env(root))
        except keyed.MissingInstanceKey:
            found.append("hmac_key_unreadable")
    if scan_for_secrets(directory, values):
        found.append("env_secret")
    return found


# --- the judge ------------------------------------------------------------------------------------


def _dspy_version() -> str | None:
    try:
        return metadata.version("dspy")
    except metadata.PackageNotFoundError:
        return None


class CassetteJudge:
    """A ``Judge`` that replays recorded verdicts, and records them only in a live run."""

    def __init__(
        self,
        judge_id: str,
        model: str,
        prompt_id: str,
        cassette_dir: Path | str,
        *,
        inner: Callable[[], Judge] | None = None,
        mode: str | None = None,
        root: Path | str | None = None,
    ) -> None:
        """Fix the mode (read once) and check that recording is allowed.

        Args:
            judge_id: The wrapped judge's id; part of the key.
            model: The wrapped judge's model; part of the key.
            prompt_id: The prompt's id (``dspy_prompt_id``); part of the key.
            cassette_dir: The directory holding ``<judge_slug>/<cassette_id>.json`` files.
            inner: Builds the real judge; called only on a record-mode miss.
            mode: ``replay`` or ``record``; ``None`` reads ``HAKF_CASSETTE_MODE`` (unset: replay).
            root: The instance root, whose path is normalised out of ``local_fs:`` ids.

        Raises:
            CassetteConfigError: for an empty or unknown mode, or ``record`` without
                ``HAKF_LIVE=1``, without ``root`` or outside ``tests/candidate_outputs/``.
        """
        self.judge_id, self.model, self.prompt_id = judge_id, model, prompt_id
        self.cassette_dir = Path(cassette_dir)
        self.root = None if root is None else Path(root)
        self.mode = os.environ.get(ENV_MODE, "replay") if mode is None else mode
        if self.mode not in MODES:
            raise CassetteConfigError(f"cassette mode {self.mode!r} is not one of {MODES}")
        if self.mode == "record":
            self._check_record_allowed()
        self._inner = inner
        self.stats = {
            "hits": 0,
            "misses": 0,
            "invalid": 0,
            "recorded": 0,
            "refused_secret": 0,
            "refused_host_path": 0,
        }
        self.refusals: list[dict[str, str]] = []

    def _check_record_allowed(self) -> None:
        if os.environ.get(ENV_LIVE) != "1":
            raise CassetteConfigError(f"record mode needs {ENV_LIVE}=1 (a TJ-run live run)")
        if self.root is None:
            raise CassetteConfigError("record mode needs the instance root")
        if _under(self.cassette_dir, FIXTURES_BASE) or not _under(
            self.cassette_dir, CANDIDATES_BASE
        ):
            raise CassetteConfigError("record mode writes only under tests/candidate_outputs/")

    def request(
        self, candidate: Node, parent: Node | None, context: JudgeContext
    ) -> tuple[str, dict[str, str]]:
        """Return the cassette id and the normalised inputs of one call."""
        raw = judge_inputs(candidate, parent, context)
        inputs = {name: normalise(raw[name], self.root) for name in INPUT_NAMES}
        cid = cassette_id(
            judge_id=self.judge_id, model=self.model, prompt_id=self.prompt_id, **inputs
        )
        return cid, inputs

    def _path(self, cid: str) -> Path:
        return self.cassette_dir / judge_slug(self.judge_id) / f"{cid}.json"

    def _error(self, cid: str) -> JudgeError:
        return JudgeError(
            judge_id=self.judge_id, model=self.model, kind="other", detail=f"cassette_miss:{cid}"
        )

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        """Replay the recorded verdict; in record mode call the inner judge on a miss."""
        cid, inputs = self.request(candidate, parent, context)
        state, verdict = self._load(cid)
        if verdict is not None:
            self.stats["hits"] += 1
            return verdict
        if state == "invalid":
            self.stats["invalid"] += 1
        if self.mode == "record" and self._inner is not None:
            return self._record(cid, inputs, candidate, parent, context)
        if state == "absent":
            self.stats["misses"] += 1
        return self._error(cid)

    # --- load (US-338, R32-01) --------------------------------------------------------------------

    def _load(self, cid: str) -> tuple[str, JudgeVerdict | None]:
        """Return ``("ok", verdict)``, ``("absent", None)`` or ``("invalid", None)``."""
        path = self._path(cid)
        has_manifest = os.path.lexists(self.cassette_dir / MANIFEST_NAME)
        if has_manifest and manifest_problems(self.cassette_dir):
            return "invalid", None
        if not os.path.lexists(path):
            return "absent", None
        try:
            data = path.read_bytes()
            if has_manifest:
                relpath = path.relative_to(self.cassette_dir).as_posix()
                if _read_manifest(self.cassette_dir)[relpath] != _sha256(data):
                    return "invalid", None
            return "ok", self._validate(cid, json.loads(data))
        except (OSError, ValueError, KeyError, TypeError):
            return "invalid", None

    def _validate(self, cid: str, doc: Any) -> JudgeVerdict:
        """Return the verdict of a stored document, or raise ``ValueError``."""
        if not isinstance(doc, dict):
            raise ValueError("not an object")
        schema = doc.get("cassette_schema")
        if type(schema) is not int or schema != CASSETTE_SCHEMA:
            raise ValueError("unknown cassette schema")
        inputs = doc.get("inputs")
        if (
            not isinstance(inputs, dict)
            or set(inputs) != set(INPUT_NAMES)
            or not all(isinstance(v, str) for v in inputs.values())
        ):
            raise ValueError("bad inputs")
        recomputed = cassette_id(
            judge_id=doc["judge_id"], model=doc["model"], prompt_id=doc["prompt_id"], **inputs
        )
        if not cid == doc.get("cassette_id") == recomputed:
            raise ValueError("file name, stored id and recomputed id differ")
        verdict = JudgeVerdict.model_validate(doc.get("outcome"))
        if (verdict.judge_id, verdict.model) != (self.judge_id, self.model):
            raise ValueError("verdict belongs to another judge or model")
        return verdict

    # --- write (D-3, R32-03..05) ------------------------------------------------------------------

    def _record(
        self,
        cid: str,
        inputs: dict[str, str],
        candidate: Node,
        parent: Node | None,
        context: JudgeContext,
    ) -> Outcome:
        assert self._inner is not None  # evaluate() checks
        outcome = self._inner().evaluate(candidate, parent, context)
        if not isinstance(outcome, JudgeVerdict):
            self.stats["misses"] += 1  # nothing was recorded: the run is incomplete
            return outcome
        if (outcome.judge_id, outcome.model) != (self.judge_id, self.model):
            raise CassetteConfigError("the inner judge's id or model differs from the wrapper's")
        document = {
            "cassette_schema": CASSETTE_SCHEMA,
            "cassette_id": cid,
            "judge_id": self.judge_id,
            "model": self.model,
            "prompt_id": self.prompt_id,
            "inputs": inputs,
            "outcome": outcome.model_dump(mode="json"),
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "hakf_version": __version__,
            "dspy_version": _dspy_version(),
        }
        text = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        self._write(cid, text)
        return outcome

    def _write(self, cid: str, text: str) -> None:
        """Stage ``text`` outside the repository, scan it, and only then move it into place."""
        staging = Path(tempfile.mkdtemp(prefix="hakf-cassette-"))  # mode 0700
        try:
            if inside_repo(staging, REPO):
                raise CassetteConfigError("the temp directory is inside the repository")
            data = text.encode("utf-8")
            (staging / f"{cid}.json").write_bytes(data)
            if find_host_path(text, self.root):
                self.stats["refused_host_path"] += 1
                self.refusals.append({"cassette_id": cid, "reason": "host_path"})
                return
            found = find_secrets(text, staging, root=self.root)
            if found:
                self.stats["refused_secret"] += 1
                self.refusals += [{"cassette_id": cid, "pattern_id": p} for p in found]
                return
            _replace_into(self._path(cid), data)
            self.stats["recorded"] += 1
        finally:
            shutil.rmtree(staging, ignore_errors=True)


def _replace_into(target: Path, data: bytes) -> None:
    """Write the scanned bytes atomically.

    The staging directory may be on another filesystem, where ``os.replace`` fails, so the same
    bytes go to a hidden sibling of ``target`` and that is renamed over it.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=".", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


# --- the manifest (R32-01, R32-09) ----------------------------------------------------------------


def _digests(cassette_dir: Path) -> dict[str, str]:
    return {
        p.relative_to(cassette_dir).as_posix(): _sha256(p.read_bytes())
        for p in sorted(cassette_dir.rglob("*.json"))
        if p != cassette_dir / MANIFEST_NAME
    }


def _read_manifest(cassette_dir: Path) -> dict[str, str]:
    doc = json.loads((cassette_dir / MANIFEST_NAME).read_bytes())
    if not isinstance(doc, dict) or doc.get("manifest_schema") != MANIFEST_SCHEMA:
        raise ValueError("unknown manifest schema")
    files = doc["files"]
    if not isinstance(files, dict):
        raise ValueError("manifest files must be an object")
    return files


def manifest_problems(cassette_dir: Path | str) -> list[str]:
    """Return what differs between ``MANIFEST.json`` and the ``*.json`` files beside it.

    Any problem makes the whole directory invalid for replay: a mismatched, missing or extra file.
    """
    base = Path(cassette_dir)
    try:
        listed, present = _read_manifest(base), _digests(base)
    except (OSError, ValueError, KeyError):
        return ["unreadable manifest or cassette"]
    return (
        [f"missing: {n}" for n in sorted(set(listed) - set(present))]
        + [f"extra: {n}" for n in sorted(set(present) - set(listed))]
        + [f"mismatch: {n}" for n in sorted(set(listed) & set(present)) if listed[n] != present[n]]
    )


# --- the golden panel -----------------------------------------------------------------------------


def golden_judges(env: Mapping[str, str] | None = None) -> list[tuple[JudgeSpec, str, str]]:
    """Return ``(spec, model, prompt_id)`` for the live golden panel (the default dspy judges)."""
    config = JudgeConfig(backend="dspy", judges=JUDGE_DEFAULTS)
    return [
        (spec, resolve_model(spec, env), dspy_prompt_id(spec.persona, max_tokens=config.max_tokens))
        for spec in config.judges
    ]


def golden_panel(
    root: Path | str,
    cassette_dir: Path | str,
    inner: Callable[[JudgeSpec, str], Callable[[], Judge]],
    *,
    mode: str | None = None,
) -> list[CassetteJudge]:
    """Return one ``CassetteJudge`` per golden judge; ``inner(spec, model)`` gives its factory."""
    return [
        CassetteJudge(
            spec.id,
            model,
            prompt_id,
            cassette_dir,
            inner=inner(spec, model),
            mode=mode,
            root=root,
        )
        for spec, model, prompt_id in golden_judges()
    ]


class _KeyCollector:
    """A mock judge that notes the key payload of every call."""

    def __init__(self, keys: CassetteJudge, payloads: list[str]) -> None:
        self.keys, self.payloads = keys, payloads
        self.judge_id, self.model = keys.judge_id, keys.model
        self.mock = MockJudge(keys.judge_id, keys.model)

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        _, inputs = self.keys.request(candidate, parent, context)
        payload = key_payload(
            judge_id=self.judge_id, model=self.model, prompt_id=self.keys.prompt_id, **inputs
        )
        self.payloads.append(_canonical(payload))
        return self.mock.evaluate(candidate, parent, context)


def digest_of(payloads: Iterable[str]) -> str:
    """Return the sha256 over the sorted canonical key payloads."""
    return _sha256("\n".join(sorted(payloads)))


def golden_inputs_digest(workdir: Path | str | None = None) -> str:
    """Digest the key inputs of every golden call, computed offline with mock judges."""
    return digest_of(golden_payloads(workdir))


def golden_payloads(workdir: Path | str | None = None) -> list[str]:
    """Run the golden shadow replay offline and return every call's canonical key payload.

    Needs a source checkout: the golden steps live under ``tests/``.
    """
    from tests.live.replay import run_shadow_replay  # lazy: pulls in pytest and the golden steps

    payloads: list[str] = []

    def panel(root: Path) -> JudgeEnsemble:
        judges = golden_panel(root, root, lambda _s, _m: _no_inner, mode="replay")
        return JudgeEnsemble([_KeyCollector(j, payloads) for j in judges])

    triage = load_triage_config(None)
    with tempfile.TemporaryDirectory() as scratch:
        run_shadow_replay(
            Path(scratch) if workdir is None else Path(workdir),
            live_scorer=MockNLIScorer(),
            mock_cfg=triage,
            live_cfg=triage,
            live_panel=panel,
        )
    return payloads


def _no_inner() -> Judge:
    raise CassetteConfigError("replay never builds the inner judge")


def write_manifest(cassette_dir: Path | str, run_id: str) -> Path:
    """Write ``MANIFEST.json`` over every cassette in ``cassette_dir`` and return its path.

    ``record_git_sha`` comes from the promoting run's ``run.json``.

    Raises:
        CassetteConfigError: when the directory, the run id or the run's git sha is unusable.
    """
    base = Path(cassette_dir)
    if not base.is_dir():
        raise CassetteConfigError(f"no such cassette directory: {base}")
    if run_id in ("", ".", "..") or Path(run_id).name != run_id:
        raise CassetteConfigError("--run-id must be one path segment")
    run_file = CANDIDATES_BASE / VERSION_DIR / run_id / "run.json"
    try:
        sha = json.loads(run_file.read_text(encoding="utf-8"))["git_sha"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CassetteConfigError(f"no git_sha readable from {run_file}") from exc
    if not isinstance(sha, str) or not sha:
        raise CassetteConfigError(f"{run_file} records no git_sha")
    files = _digests(base)
    if not files:
        raise CassetteConfigError(f"no cassettes in {base}")
    manifest = {
        "manifest_schema": MANIFEST_SCHEMA,
        "promoting_run_id": run_id,
        "record_git_sha": sha,
        "golden_inputs_digest": golden_inputs_digest(),
        "files": files,
    }
    path = base / MANIFEST_NAME
    _replace_into(path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``manifest`` command; exit 0 on success, 1 on a refusal."""
    parser = argparse.ArgumentParser(prog="python -m evals.cassette")
    commands = parser.add_subparsers(dest="command", required=True)
    manifest = commands.add_parser("manifest", help="write MANIFEST.json (TJ, at promotion)")
    manifest.add_argument("directory", type=Path)
    manifest.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    try:
        path = write_manifest(args.directory, args.run_id)
    except CassetteConfigError as exc:
        print(f"cassette: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
