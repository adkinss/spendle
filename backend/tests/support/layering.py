"""The layering rule of `PLAN.md` section 3, walked with `ast`.

Inside each area, `domain` imports only the standard library and `shared/domain`; `application`
imports its own domain and its ports; `adapters` implement ports and import nothing from `api`; and
no area reaches into another area's layers, because a bounded context talks to its neighbours
through ports rather than through their internals.

This module only reports what it finds. `tests/unit/test_layering.py` decides what must fail, holds
the fixture trees that prove each arrow is really checked, and points the checker at the real tree.
The walk reads the source text, so an import under `TYPE_CHECKING` counts: it is still a dependency.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

LAYERS = ("domain", "application", "adapters", "api")


def module_name(path: Path, root: Path) -> str:
    """The dotted name of a file under `root`, as Python would import it."""
    parts = list(path.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def layers_of(path: Path, root: Path, *, package: str) -> tuple[str, str] | None:
    """The area and layer a file belongs to, read from where it sits, or `None`.

    A layer is a directory of the package, so `spendle/identity/domain/credentials.py` is in the
    identity area's domain layer. This reads the directory and not the dotted name, because
    `spendle/entrypoints/api.py` is the composition root rather than a module of an `api` layer.
    """
    parts = list(path.relative_to(root).parts)
    if len(parts) < 4 or parts[0] != package or parts[2] not in LAYERS:
        return None
    return (parts[1], parts[2])


def imported_names(path: Path, root: Path) -> list[str]:
    """Every module a file imports, in absolute dotted form, relative imports resolved."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    package_parts = module_name(path, root).split(".")[:-1]
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    names.append(node.module)
                continue
            keep = len(package_parts) - (node.level - 1)
            if keep < 0:
                continue
            base = package_parts[:keep]
            if node.module:
                names.append(".".join([*base, node.module]))
            else:
                names.extend(".".join([*base, alias.name]) for alias in node.names)
    return names


def _target(name: str, package: str) -> tuple[str | None, str | None]:
    """The area and layer a dotted name points at, or two `None`s when it points elsewhere."""
    parts = name.split(".")
    if len(parts) < 2 or parts[0] != package:
        return (None, None)
    area = parts[1]
    layer = parts[2] if len(parts) > 2 and parts[2] in LAYERS else None
    return (area, layer)


def _domain_problem(area: str, name: str, package: str) -> str | None:
    """A `domain` module may use the standard library and `shared/domain`, and nothing else."""
    target_area, target_layer = _target(name, package)
    if target_area is None:
        top = name.split(".")[0]
        if top not in sys.stdlib_module_names:
            return f"a domain module imports {name}, which is outside the standard library"
        return None
    if target_area != area and target_area != "shared":
        return f"a domain module imports {name}, which belongs to another area"
    if target_area == area and target_layer not in (None, "domain"):
        return f"a domain module imports {name} from its own area's {target_layer} layer"
    if target_area == "shared" and target_layer not in (None, "domain"):
        return f"a domain module imports {name} from shared's {target_layer} layer"
    return None


def _problem(area: str, layer: str, name: str, package: str) -> str | None:
    """Why this import breaks the rule, or `None` when it does not."""
    if layer == "domain":
        return _domain_problem(area, name, package)
    target_area, target_layer = _target(name, package)
    if target_area is None:
        return None
    if target_area != area and target_area != "shared":
        return f"a {layer} module imports {name}, which belongs to another area"
    if layer == "application" and target_layer in ("adapters", "api"):
        return f"an application imports {name} from the {target_layer} layer"
    if layer == "adapters" and target_layer == "api":
        return f"an adapter imports {name} from the api layer"
    return None


def layering_violations(root: Path, *, package: str = "spendle") -> list[str]:
    """Every import under `root` that points the wrong way, as `path: reason` lines.

    `root` is the directory that holds the package, `backend/src` for this project. Files outside
    the package, and modules in a directory that is not one of the four layers, are not judged:
    `entrypoints/` is the composition root and is allowed to assemble everything.
    """
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        where = layers_of(path, root, package=package)
        if where is None:
            continue
        area, layer = where
        for name in imported_names(path, root):
            problem = _problem(area, layer, name, package)
            if problem is not None:
                violations.append(f"{path.relative_to(root.parent)}: {problem}")
    return violations
