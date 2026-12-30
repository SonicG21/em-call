import zipapp
import zipfile
from pathlib import Path
import sys

base = Path(__file__).resolve().parent
dst = Path(sys.argv[1]) if len(sys.argv)>1 else base/"Em-call.pyz"
zipapp.create_archive(base/"app", dst, interpreter="/usr/bin/python3 -I", compressed=True,
                      filter=lambda p: "__pycache__" not in p.parts and p.suffix != ".pyc")
with zipfile.ZipFile(dst, "a", compression=zipfile.ZIP_DEFLATED) as archive:
    archive.write(base / "LICENSE", "licenses/LICENSE")
dst.chmod(0o755)
