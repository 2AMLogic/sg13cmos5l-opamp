"""Generic PDK discovery.

GENERIC CORE. No PDK path is ever hardcoded into a netlist or a testbench;
everything resolves through this module so the harness runs unchanged on a
developer box, a CI runner, or a fresh agent container. Unlike a
single-PDK harness, this module does not know the PDK's name, model file
names, or variant scheme in advance — those live in ``sim/pdk.json``, a
config file the block author writes once when bootstrapping (see
"EXTENSION POINT" below).

Resolution order (first hit wins):

1. ``<PDK_NAME_UPPER>_PDK_PATH`` -- absolute path to the *variant* directory
   itself, e.g. ``GF180_PDK_PATH=~/.volare/gf180mcuD`` when
   ``sim/pdk.json``'s ``"name"`` is ``"gf180"``.
2. ``PDK_ROOT`` (+ ``PDK``, default from config) -- the conventional
   open_pdks / volare / ciel / OpenLane environment.
3. ``sim/pdk.local.json`` -- machine-local override, git-ignored.
4. ``sim/pdk.json`` -- committed defaults: name, variant, search roots, and
   the relative paths to the files that make a variant directory "valid".
5. Built-in search roots -- volare store, ciel store, common install
   prefixes.

EXTENSION POINT -- ``sim/pdk.json`` (block-authored, not part of this core):

    {
      "name": "gf180",                          // required; drives the
                                                  // <NAME>_PDK_PATH env var
      "default_variant": "gf180mcuD",            // required
      "model_lib": "libs.tech/ngspice/sm141064.ngspice",   // required,
                                                  // relative to the variant
                                                  // dir -- the file
                                                  // corners.py's ``.lib``
                                                  // sections are read from
      "design_include": "libs.tech/ngspice/design.ngspice", // optional --
                                                  // global switches/params
                                                  // included ahead of the
                                                  // model library, if the
                                                  // PDK ships one
      "search_roots": ["/extra/pdk/store"]       // optional, prepended to
                                                  // the built-in roots
    }

A block with PDK-specific derived properties -- gf180-sar-adc's
``Pdk.mim_stack`` / ``Pdk.mim_subckt()``, which map a variant to the metal
pair its MIM capacitor model sits between -- adds them by subclassing
:class:`Pdk` or wrapping :func:`find_pdk`'s result, not by editing this
module. That is exactly the kind of block-specific derived data this core
has no way to know in advance.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import dataclasses
from dataclasses import dataclass, field
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parent
SIM_DIR = HARNESS_DIR.parent
REPO_ROOT = SIM_DIR.parent

CONFIG_FILENAME = "pdk.json"
LOCAL_CONFIG_FILENAME = "pdk.local.json"

# Search roots used when nothing else pins the PDK down. Each is a directory
# expected to *contain* variant directories.
BUILTIN_SEARCH_ROOTS: tuple[str, ...] = (
    "~/.volare",
    "~/.ciel",
    "/usr/share/pdk",
    "/usr/local/share/pdk",
    "~/share/pdk",
    "/opt/pdk",
)

INSTALL_HINT = """\
PDK not found (or sim/pdk.json is not configured yet).

sim/pdk.json must name the PDK and the model file this harness resolves
paths against, e.g.:

    {
      "name": "<pdk-name>",
      "default_variant": "<variant>",
      "model_lib": "path/relative/to/the/variant/dir/models.ngspice"
    }

Once configured, point the harness at an install with one of:

    export <NAME>_PDK_PATH=/path/to/<variant>       # exact variant dir
    # or the conventional pair:
    export PDK_ROOT=/path/to/pdk-root
    export PDK=<variant>

...or commit-free machine-local config in sim/pdk.local.json (same shape as
sim/pdk.json; local wins on every key).
"""


class PdkConfigError(RuntimeError):
    """``sim/pdk.json`` is missing a key this module cannot proceed without."""


class PdkNotFound(RuntimeError):
    """Raised when no usable PDK install can be located."""


@dataclass(frozen=True)
class Pdk:
    """A located PDK install."""

    name: str            # e.g. "gf180" -- from sim/pdk.json's "name"
    path: Path            # the resolved variant directory
    variant: str          # e.g. "gf180mcuD"
    source: str           # how it was found (for provenance)
    model_lib_rel: str    # relative path to the model .lib file, from config
    design_include_rel: str | None = None
    #: Extra per-family model libraries (``model_libs``), e.g. res / cap.
    model_libs_rel: dict[str, str] = field(default_factory=dict)
    #: The proven install revision, when sim/pdk.json pins one.
    revision: str | None = None
    #: OSDI objects every deck loads, and where sim/tools/build-osdi.sh puts them.
    osdi_names: tuple[str, ...] = ()
    osdi_dir: Path | None = None

    def lib_for(self, family: str) -> Path:
        """Model ``.lib`` file holding ``family``'s corner sections."""
        rel = self.model_libs_rel.get(family)
        return self.path / rel if rel else self.model_lib

    @property
    def osdi_files(self) -> list[Path]:
        return [self.osdi_dir / f"{name}.osdi" for name in self.osdi_names]

    def check_osdi(self) -> None:
        """Raise :class:`PdkNotFound` naming every required object that is absent."""
        missing = [str(p) for p in self.osdi_files if not p.is_file()]
        if missing:
            raise PdkNotFound(
                "[OSDI_MISSING] required compiled device models are absent:\n  "
                + "\n  ".join(missing)
                + "\nBuild them with sim/tools/build-osdi.sh (see sim/README.md)."
            )

    def input_hashes(self) -> dict[str, str]:
        """SHA-256 of every model library, each file it includes (all
        sections), and each OSDI object the decks load."""
        pending = [self.lib_for(f) for f in ("mos", *self.model_libs_rel)]
        out: dict[str, str] = {}
        while pending:
            path = pending.pop()
            key = path.relative_to(self.path.parent).as_posix()
            if key in out:
                continue
            data = path.read_bytes()
            out[key] = hashlib.sha256(data).hexdigest()
            for target in _INCLUDE_RE.findall(data.decode("utf-8", errors="replace")):
                pending.append(Path(os.path.normpath(path.parent / target)))
        for path in self.osdi_files:
            out[f"osdi/{path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
        return dict(sorted(out.items()))

    @property
    def model_lib(self) -> Path:
        """Model ``.lib`` file. ``corners.py`` sections are read from here."""
        return self.path / self.model_lib_rel

    @property
    def design_include(self) -> Path | None:
        """Global switches/params include, if the PDK config names one."""
        return (self.path / self.design_include_rel) if self.design_include_rel else None

    @property
    def version(self) -> str:
        """The proven revision, else whatever SOURCES records."""
        if self.revision:
            return self.revision
        sources = self.path / "SOURCES"
        if sources.is_file():
            text = sources.read_text().strip()
            if text:
                return text.splitlines()[0].strip()
        return "unknown"

    def provenance(self) -> dict:
        return {
            "name": self.name,
            "path": str(self.path),
            "variant": self.variant,
            "version": self.version,
            "discovered_via": self.source,
            **({"input_sha256": self.input_hashes()} if self.osdi_names else {}),
        }


def _expand(path: str) -> Path:
    """Expand ``~``/``$VAR``, then anchor to an absolute, lexically normalized path.

    The result is relative to the cwd at discovery time, never the cwd of a
    later simulator subprocess (which runs in its own workdir). Uses
    ``os.path.abspath`` semantics: ``..``/``.`` are collapsed textually and
    symlinks are NOT resolved, so a symlinked install keeps its spelling.
    """
    return Path(os.path.abspath(os.path.expandvars(os.path.expanduser(path))))


def _load_config(sim_dir: Path) -> dict:
    """Merge ``sim/pdk.json`` with ``sim/pdk.local.json`` (local wins)."""
    config: dict = {}
    for name in (CONFIG_FILENAME, LOCAL_CONFIG_FILENAME):
        candidate = sim_dir / name
        if candidate.is_file():
            try:
                config.update(json.loads(candidate.read_text()))
            except json.JSONDecodeError as exc:  # pragma: no cover - config typo
                raise PdkConfigError(f"{candidate} is not valid JSON: {exc}") from exc
    return config


def _require_config(config: dict, key: str, path_hint: Path) -> str:
    value = config.get(key)
    if not value:
        raise PdkConfigError(
            f"{path_hint / CONFIG_FILENAME}: missing required key {key!r}.\n\n" + INSTALL_HINT
        )
    return value


def _is_valid_variant_dir(path: Path, model_lib_rel: str) -> bool:
    return (path / model_lib_rel).is_file()


_INCLUDE_RE = re.compile(r'^[ \t]*\.inc(?:lude)?[ \t]+"?([^"\s]+)', re.IGNORECASE | re.MULTILINE)


def installed_revision(variant_dir: Path) -> str:
    """The revision an install proves about itself: ``.pdk-revision``, else
    its git checkout's HEAD, else the fleet PDK store marker. Raises
    :class:`PdkNotFound` when none of them exists."""
    root = variant_dir.parent
    stamp = root / ".pdk-revision"
    if stamp.is_file():
        return stamp.read_text().strip()
    if (root / ".git").exists():
        proc = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            return proc.stdout.strip()
    marker = variant_dir / ".pdk-store.json"
    try:
        data = json.loads(marker.read_text())
        if data["name"] == variant_dir.name:
            return str(data["version"]).strip()
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise PdkNotFound(
        f"[PDK_REVISION_UNKNOWN] {root} has no .pdk-revision, no git checkout and "
        f"no {variant_dir.name}/.pdk-store.json; cannot prove its revision."
    )


def find_pdk(sim_dir: Path | None = None) -> Pdk:
    """Locate a PDK install and apply sim/pdk.json's pin, or raise
    :class:`PdkNotFound` / :class:`PdkConfigError`. OSDI presence is checked
    separately (:meth:`Pdk.check_osdi`) because building them needs the PDK."""
    sim_dir = sim_dir or SIM_DIR
    config = _load_config(sim_dir)
    pdk = _search(sim_dir, config)

    sibling = config.get("requires_sibling")
    if sibling and not (pdk.path.parent / sibling / "libs.tech" / "ngspice" / "models").is_dir():
        raise PdkNotFound(
            f"[SIBLING_MISSING] {pdk.path.parent / sibling} is absent; {pdk.variant} "
            "shares its models and needs a combined IHP-Open-PDK install."
        )
    revision = config.get("revision")
    if revision:
        found = installed_revision(pdk.path)
        if found != revision:
            raise PdkNotFound(
                f"[PDK_REVISION_MISMATCH] {pdk.path} is at {found}, "
                f"{CONFIG_FILENAME} pins {revision}."
            )
    name = pdk.name.upper()
    osdi_dir = os.environ.get(f"{name}_OSDI_DIR") or sim_dir / config.get("osdi_dir", "build/osdi")
    return dataclasses.replace(
        pdk,
        model_libs_rel=dict(config.get("model_libs") or {}),
        revision=revision,
        osdi_names=tuple(config.get("osdi") or ()),
        osdi_dir=_expand(str(osdi_dir)),
    )


def _search(sim_dir: Path, config: dict) -> Pdk:
    config = _load_config(sim_dir)

    name = _require_config(config, "name", sim_dir)
    model_lib_rel = _require_config(config, "model_lib", sim_dir)
    design_include_rel = config.get("design_include")
    variant = os.environ.get("PDK") or config.get("variant") or config.get("default_variant")
    if not variant:
        raise PdkConfigError(
            f"{sim_dir / CONFIG_FILENAME}: missing 'default_variant' (or set $PDK)."
        )

    env_var = f"{name.upper()}_PDK_PATH"
    direct = os.environ.get(env_var)
    if direct:
        path = _expand(direct)
        if not _is_valid_variant_dir(path, model_lib_rel):
            raise PdkNotFound(
                f"${env_var}={direct} does not look like a {name} variant directory "
                f"(expected {path / model_lib_rel}).\n\n" + INSTALL_HINT
            )
        return Pdk(
            name=name, path=path, variant=path.name, source=env_var,
            model_lib_rel=model_lib_rel, design_include_rel=design_include_rel,
        )

    tried: list[str] = []

    pdk_root = os.environ.get("PDK_ROOT")
    if pdk_root:
        path = _expand(pdk_root) / variant
        tried.append(str(path))
        if _is_valid_variant_dir(path, model_lib_rel):
            return Pdk(
                name=name, path=path, variant=variant, source="PDK_ROOT",
                model_lib_rel=model_lib_rel, design_include_rel=design_include_rel,
            )

    # Relative configured roots are relative to sim/, not the caller's cwd.
    roots = [
        r if r.startswith(("/", "~", "$")) else str(sim_dir / r)
        for r in config.get("search_roots") or ()
    ] + list(BUILTIN_SEARCH_ROOTS)
    for root in roots:
        path = _expand(root) / variant
        tried.append(str(path))
        if _is_valid_variant_dir(path, model_lib_rel):
            return Pdk(
                name=name, path=path, variant=variant, source=f"search_root:{root}",
                model_lib_rel=model_lib_rel, design_include_rel=design_include_rel,
            )

    raise PdkNotFound(
        "Looked for %s variant %r in:\n  %s\n\n%s"
        % (name, variant, "\n  ".join(tried), INSTALL_HINT)
    )



def main() -> int:
    """Print the shell exports sim/env.sh evaluates."""
    try:
        pdk = find_pdk()
    except (PdkNotFound, PdkConfigError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    for key, value in (("PDK_ROOT", pdk.path.parent), ("PDK", pdk.variant),
                       (f"{pdk.name.upper()}_OSDI_DIR", pdk.osdi_dir)):
        print(f"export {key}={shlex.quote(str(value))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
