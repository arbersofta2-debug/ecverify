"""Build and exercise the Windows x64 app from a checkout."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from app import icon
from PySide6.QtWidgets import QApplication

from ecverify import __version__

root = Path(__file__).resolve().parents[1]
out = root / "dist" / "windows"
name = f"ecverify-{__version__}-win64"


def build():
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise RuntimeError("Use 64-bit Python on Windows.")
    os.chdir(root)
    work = root / "build" / "windows"
    work.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    if not icon().pixmap(128, 128).save(str(work / "icon.ico")):
        raise RuntimeError("Could not write application icon.")
    app.quit()
    ver = tuple(map(int, __version__.split("."))) + (0,)
    info = work / "version.txt"
    info.write_text(
        f"""VSVersionInfo(
    ffi=FixedFileInfo(filevers={ver},prodvers={ver},mask=63,flags=0,OS=262148,
    fileType=1,subtype=0,date=(0,0)),
    kids=[StringFileInfo([StringTable('040904B0',[
        StringStruct('ProductName','ecverify'),
        StringStruct('FileDescription','ecverify - RFEM revision comparison'),
        StringStruct('FileVersion','{__version__}'),
        StringStruct('ProductVersion','{__version__}'),
        StringStruct('OriginalFilename','{name}.exe')])]),
        VarFileInfo([VarStruct('Translation',[1033,1200])])])""",
        encoding="utf8",
    )
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--windowed",
        "--onefile",
        "--noconfirm",
        "--noupx",
        "--log-level",
        "WARN",
        "--name",
        name,
        "--paths",
        str(root / "src"),
        "--specpath",
        str(work),
        "--workpath",
        str(work),
        "--distpath",
        str(work / "candidate"),
        "--icon",
        str(work / "icon.ico"),
        "--version-file",
        str(info),
        "--add-data",
        f"{root / 'LICENSE'}:.",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "pytest",
    ]
    for side in "AB":
        for member in ("B01", "B02"):
            for case in ("LC1", "LC2"):
                table = root / "desktop" / "demo" / side / f"{member}_{side}_{case}.txt"
                cmd.extend(["--add-data", f"{table}:demo/{side}"])
    subprocess.run([*cmd, str(root / "desktop" / "app.py")], check=True)
    exe = work / "candidate" / (name + ".exe")
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("PYTHON", "QT_", "VIRTUAL_ENV"))
    }
    env["PATH"] = os.environ["SYSTEMROOT"] + r"\System32"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(exe), "--self-test"], cwd=tmp, env=env, check=True, timeout=120)
        marker = Path(tmp) / "ecverify-self-test.ok"
        if not marker.is_file() or marker.read_text(encoding="utf8") != __version__:
            raise RuntimeError("Packaged app did not complete comparison and PDF export.")
    out.mkdir(parents=True, exist_ok=True)
    staged = out / (name + ".tmp")
    shutil.copyfile(exe, staged)
    exe = out / exe.name
    staged.replace(exe)
    print(f"Verified {exe} ({exe.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build()
