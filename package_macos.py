"""Build the local Mac app with a relocatable CPython runtime and installed dependencies."""
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import flask
from macos_panel import build_panel


def package():
    root = Path(__file__).resolve().parent
    app = root / "dist/WalkingPad.app"
    shutil.copytree(build_panel(), app, dirs_exist_ok=True)
    resources = app / "Contents/Resources"
    service = resources / "service"
    service.mkdir(exist_ok=True)
    for name in ("restserver.py", "session_history.py", "sample_config.yaml"):
        shutil.copy2(root / name, service / name)
    for name in ("templates", "static"):
        shutil.copytree(root / name, service / name, dirs_exist_ok=True)
    runtime = resources / "runtime"
    (runtime / "bin").mkdir(parents=True, exist_ok=True)
    shutil.copy2(Path(sys.executable).resolve(), runtime / "bin/python3")
    stdlib = Path(sysconfig.get_path("stdlib"))
    target = runtime / "lib" / stdlib.name
    shutil.copytree(stdlib, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("site-packages", "__pycache__", "test", "tests"))
    packages = Path(flask.__file__).resolve().parent.parent
    shutil.copytree(packages, target / "site-packages", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pth", "pip", "pip-*"))
    subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True)
    print(app)


if __name__ == "__main__":
    package()
