"""Verify both distributions, then exercise the installed CLI in a clean directory."""

import argparse
import hashlib
import json
import os
import subprocess
import tarfile
import tempfile
import venv
import zipfile
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", help="Expected release tag, including the v prefix")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]
    version = project["version"]
    if args.tag is not None:
        require(args.tag == f"v{version}", f"Expected tag v{version}, got {args.tag}")
    dist = args.dist.resolve()
    wheel = dist / f"ecverify-{version}-py3-none-any.whl"
    source = dist / f"ecverify-{version}.tar.gz"
    require(set(dist.iterdir()) == {wheel, source}, "Expected exactly one matching wheel and sdist")
    with zipfile.ZipFile(wheel) as whl, tarfile.open(source) as tar:
        require(whl.testzip() is None, "Invalid wheel")
        require("ecverify/py.typed" in whl.namelist(), "Missing typing marker")
        require(f"ecverify-{version}/docs/PYPI.md" in tar.getnames(), "Missing package README")
        for name in whl.namelist() + tar.getnames():
            require(
                not name.lower().endswith((".rf6", ".rf6bak", ".rs9", ".dxf", ".tsv", ".xlsx"))
                and "/raw/" not in name
                and "/mapped/" not in name,
                f"Private input: {name}",
            )
    for artifact in (wheel, source):
        print(hashlib.sha256(artifact.read_bytes()).hexdigest(), artifact.name)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        venv.create(root, with_pip=True)
        bin_dir = root / ("Scripts" if os.name == "nt" else "bin")
        python = bin_dir / ("python.exe" if os.name == "nt" else "python")
        cli = bin_dir / ("ecverify.exe" if os.name == "nt" else "ecverify")
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}

        def run(*cmd, code=0):
            p = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True)
            require(p.returncode == code, f"{cmd} returned {p.returncode}\n{p.stderr}\n{p.stdout}")
            return p.stdout

        run(python, "-I", "-m", "pip", "install", "--no-index", "--no-deps", wheel)
        run(python, "-I", "-m", "pip", "check")
        require(run(cli, "--version").strip() == f"ecverify {version}", "CLI version mismatch")
        run(cli, "batch", ROOT / "examples/sample_project.json", "--html", "report.html")
        json.loads(run(cli, "schema"))
        for letter in "AB":
            (root / f"{letter}.csv").write_bytes(
                (ROOT / "examples" / f"review-{letter}.csv").read_bytes()
            )
        result = json.loads(
            run(cli, "review", "A.csv", "B.csv", "--format", "json", "--html", "out.html", code=1)
        )
        require(result["version"] == version and result["counts"]["NEW"] == 1, "Review mismatch")
        require("B02" in (root / "out.html").read_text(encoding="utf8"), "Review HTML missing")
        run(cli, "review", "A.csv", "A.csv")
        run(cli, "review", "A.csv", "missing.csv", code=2)
    print("Clean wheel smoke test passed")


if __name__ == "__main__":
    main()
