import logging
import os
import platform
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread


log = logging.getLogger(__name__)


def start_panel(port):
    if platform.system() == "Darwin":
        Thread(target=open_panel, args=(port,), name="walkingpad-macos", daemon=True).start()


def open_panel(port):
    try:
        bundle = build_panel()
        executable = bundle / "Contents" / "MacOS" / "WalkingPad"
        subprocess.run(
            [str(executable), f"http://127.0.0.1:{port}/", str(os.getpid())],
            check=True,
            start_new_session=True,
        )
    except (OSError, subprocess.CalledProcessError):
        log.exception("Could not open the macOS panel. The service is available at http://127.0.0.1:%s/", port)


def build_panel():
    root = Path(__file__).resolve().parent
    source = root / "macos" / "WalkingPad.swift"
    plist = root / "macos" / "Info.plist"
    icon = root / "macos" / "WalkingPad.icns"
    build = root / "build"
    bundle = build / "WalkingPad.app"
    executable = bundle / "Contents" / "MacOS" / "WalkingPad"
    bundle_plist = bundle / "Contents" / "Info.plist"
    bundled_icon = bundle / "Contents" / "Resources" / icon.name
    signature = bundle / "Contents" / "_CodeSignature" / "CodeResources"
    if executable.is_file() and bundle_plist.is_file() and signature.is_file() and bundled_icon.is_file():
        if executable.stat().st_mtime_ns >= max(path.stat().st_mtime_ns for path in (source, plist, icon)):
            return bundle

    build.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build) as temp:
        compiled = Path(temp) / "WalkingPad"
        subprocess.run(
            ["/usr/bin/xcrun", "swiftc", "-parse-as-library", "-target", f"{platform.machine()}-apple-macos13.0", "-module-cache-path",
             str(build / "swift-module-cache"), str(source), "-o", str(compiled)],
            check=True,
        )
        executable.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(plist, bundle_plist)
        bundled_icon.parent.mkdir(exist_ok=True)
        shutil.copyfile(icon, bundled_icon)
        compiled.replace(executable)
        subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", str(bundle)], check=True)
    return bundle
