"""Verify both distributions, then exercise the installed CLI in a clean directory."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
import venv
import zipfile
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def _read_project_version(pyproject_path: Path) -> str:
    text = pyproject_path.read_text(encoding="utf8")
    if tomllib is not None:
        return tomllib.loads(text)["project"]["version"]
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, flags=re.MULTILINE)
    require(match is not None, "Could not parse version from pyproject.toml")
    return match.group(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", help="Expected release tag, including the v prefix")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    version = _read_project_version(ROOT / "pyproject.toml")
    if args.tag is not None:
        require(args.tag == f"v{version}", f"Expected tag v{version}, got {args.tag}")
    dist = args.dist.resolve()
    wheel = dist / f"ecverify-{version}-py3-none-any.whl"
    source = dist / f"ecverify-{version}.tar.gz"
    require(set(dist.iterdir()) == {wheel, source}, "Expected exactly one matching wheel and sdist")
    with zipfile.ZipFile(wheel) as whl, tarfile.open(source) as tar:
        require(whl.testzip() is None, "Invalid wheel")
        metadata = whl.read(f"ecverify-{version}.dist-info/METADATA").decode("utf8")
        for phrase in ("Dlubal RFEM 6", "What pip installs", "diff-A.csv", "diff-B.csv"):
            require(phrase in metadata, f"Missing package description text {phrase}")
        require("ecverify/py.typed" in whl.namelist(), "Missing typing marker")
        require(f"ecverify-{version}/docs/PYPI.md" in tar.getnames(), "Missing package README")
        require(f"ecverify-{version}/docs/RFEM.md" in tar.getnames(), "Missing RFEM guide")
        require(
            f"ecverify-{version}/examples/review-scope.json" in tar.getnames(),
            "Missing coverage scope example",
        )
        for example in (
            "diff-A.csv", "diff-B.csv", "diff-scope-A.json", "diff-scope-B.json", "diff-map.json"
        ):
            require(f"ecverify-{version}/examples/{example}" in tar.getnames(), "Missing example")
        for name in whl.namelist() + tar.getnames():
            require(
                not name.lower().endswith((".rf6", ".rf6bak", ".rs9", ".dxf", ".tsv", ".xlsx"))
                and Path(name).name.lower() != "updates.md"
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
        (root / "scope.json").write_bytes(
            (ROOT / "examples" / "review-scope.json").read_bytes()
        )
        examples = ROOT / "examples"
        diff = json.loads(run(cli, "diff", examples / "diff-A.csv", examples / "diff-B.csv",
                              "--format", "json", code=1))
        require(len(diff["findings"]) == 4 and diff["affected_members"] == 3, "Diff mismatch")
        cov_ok = json.loads(
            run(cli, "coverage", "A.csv", "B.csv", "--scope", "scope.json", "--format", "json")
        )
        require(cov_ok["complete"] is True and cov_ok["version"] == version, "Coverage mismatch")
        result = json.loads(
            run(cli, "review", "A.csv", "B.csv", "--format", "json", "--html", "out.html", code=1)
        )
        require(result["version"] == version and result["counts"]["NEW"] == 1, "Review mismatch")
        require("B02" in (root / "out.html").read_text(encoding="utf8"), "Review HTML missing")
        run(cli, "review", "A.csv", "A.csv")
        run(cli, "review", "A.csv", "missing.csv", code=2)

        # Exercise synthetic RFEM TSV import -> coverage -> review from installed wheel
        desc = 'Beam | $:{link text="3 - IPE 300" data="Section,3" icon=""} | L : 6.000 m'
        for fname, mid_my, end_vz in (
            ("a1.txt", "189.00000", "126.00000"),
            ("a2.txt", "162.00000", "108.00000"),
            ("b1.txt", "189.00000", "126.00000"),
            ("b2.txt", "243.00000", "162.00000"),
        ):
            tsv_lines = [
                "\t".join(["1", "0.000", " ", "0", "0", end_vz, "0", "0.00000", "0", desc]),
                "\t".join(["2", "3.000", " ", "0", "0", "0.00000", "0", mid_my, "0", desc]),
            ]
            (root / fname).write_text("\n".join(tsv_lines) + "\n", encoding="utf8")
        rfem_scope = {
            "version": 1,
            "members": [
                {
                    "member_id": "B02",
                    "cases": [
                        {"combination": "ULS-1", "stations_m": ["0", "3"]},
                        {"combination": "ULS-2", "stations_m": ["0", "3"]},
                    ],
                }
            ],
        }
        (root / "rfem-scope.json").write_text(json.dumps(rfem_scope), encoding="utf8")
        rfem_manifest = {
            "version": 1,
            "format": "rfem6_member_internal_forces_tsv",
            "scope": "rfem-scope.json",
            "units": {"station": "m", "force": "kN", "moment": "kNm"},
            "members": [
                {
                    "source_member": "1",
                    "member_id": "B02",
                    "section": "IPE 300",
                    "grade": "S355",
                    "length_m": "6.000",
                    "axes": {"local_x": "start_to_end", "local_z": "down"},
                    "sign_convention": {"my": "-My", "vz": "+Vz"},
                }
            ],
            "tables": [
                {
                    "revision": "A",
                    "path": "a1.txt",
                    "source_member": "1",
                    "source_case": "LC1",
                    "combination": "ULS-1",
                },
                {
                    "revision": "A",
                    "path": "a2.txt",
                    "source_member": "1",
                    "source_case": "LC2",
                    "combination": "ULS-2",
                },
                {
                    "revision": "B",
                    "path": "b1.txt",
                    "source_member": "1",
                    "source_case": "LC1",
                    "combination": "ULS-1",
                    "preview": {
                        "x_m": "0",
                        "mapped_my_knm": "0",
                        "mapped_vz_kn": "126",
                    },
                },
                {
                    "revision": "B",
                    "path": "b2.txt",
                    "source_member": "1",
                    "source_case": "LC2",
                    "combination": "ULS-2",
                    "preview": {
                        "x_m": "3",
                        "mapped_my_knm": "-243",
                        "mapped_vz_kn": "0",
                    },
                },
            ],
        }
        (root / "mapping.json").write_text(json.dumps(rfem_manifest), encoding="utf8")
        imp = json.loads(
            run(
                cli,
                "import-rfem",
                "--manifest",
                "mapping.json",
                "--out",
                "imported",
                "--format",
                "json",
            )
        )
        require(imp["promoted"] is True and imp["total_detail_rows"] == 8, "RFEM import mismatch")
        traced = json.loads(run(cli, "diff", "imported/A.csv", "imported/B.csv",
                                "--rfem", "--forces", "--format", "json", code=1))
        require(traced["counts"]["forces_changed"] > 0, "RFEM difference missing")
        run(cli, "review", "imported/A.csv", "imported/B.csv", code=1)
        # A duplicated source must fail even when previews on B remain valid.
        tables = rfem_manifest["tables"]
        tables[1]["path"] = tables[0]["path"]
        (root / "mapping.json").write_text(json.dumps(rfem_manifest), encoding="utf8")
        run(cli, "import-rfem", "--manifest", "mapping.json", "--out", "duplicate", code=2)
        require(not (root / "duplicate").exists(), "Duplicate source promoted")
        # A single revision must not delete unrelated schedules in the target folder.
        rfem_manifest["revisions"] = ["B"]
        rfem_manifest["tables"] = rfem_manifest["tables"][2:]
        (root / "other").mkdir()
        unrelated = root / "other/A.csv"
        unrelated.write_bytes(b"unrelated")
        (root / "mapping.json").write_text(json.dumps(rfem_manifest), encoding="utf8")
        run(cli, "import-rfem", "--manifest", "mapping.json", "--out", "other", code=2)
        require(unrelated.read_bytes() == b"unrelated", "Unrelated file changed")
    print("Clean wheel smoke test passed")


if __name__ == "__main__":
    main()
