"""Execute com Python 3.13 x64 no Windows após instalar windows/requirements.txt."""

import os
import platform
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

if os.name != "nt" or platform.machine().lower() not in ("amd64", "x86_64") or sys.maxsize < 2**32:
    raise SystemExit("Use Python 64 bits para Windows x64.")

base = Path(__file__).resolve().parents[1]
os.chdir(base)
build = base / "build"
build.mkdir(exist_ok=True)
args = [
    sys.executable,
    "-m",
    "PyInstaller",
    "--clean",
    "--noconfirm",
    "--noupx",
    "--onefile",
    "--windowed",
    "--name",
    "Em-call-Windows-x64",
    "--paths",
    "app",
    "--specpath",
    str(build),
    "--icon",
    str(base / "windows/assets/em-call.ico"),
    "--version-file",
    str(base / "windows/version.txt"),
    "--exclude-module",
    "pulsectl",
    "--exclude-module",
    "gi",
]


def include(source, dest):
    args.extend(["--add-data", f"{source}:{dest}"])


include(base / "windows/assets", "assets")
include(base / "app/images", "images")
include(base / "app/licenses", "licenses")
include(base / "LICENSE", "licenses")
prefix = Path(sys.base_prefix)
for f, dest in (
    (prefix / "LICENSE.txt", "python"),
    (prefix / "tcl/tk8.6/license.terms", "tk"),
    (prefix / "tcl/tcl8.6/license.terms", "tcl"),
):
    if f.exists():
        include(f, "licenses/" + dest)
for name in ("pillow", "pyinstaller"):
    pkg = distribution(name)
    for item in pkg.files or ():
        if ".dist-info/licenses/" in str(item).replace(chr(92), "/"):
            include(pkg.locate_file(item), "licenses/" + name)
args.append(str(base / "windows/main.py"))
subprocess.run(args, check=True)
