from __future__ import annotations

import importlib.metadata
import os
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DESTINATION = PROJECT_ROOT / "dist" / "YTCraft" / "licenses"
PACKAGES = ("PySide6", "shiboken6", "yt-dlp", "python-vlc", "httpx", "platformdirs")


def collect_package_licenses(package: str) -> int:
    distribution = importlib.metadata.distribution(package)
    copied = 0
    package_dir = DESTINATION / package
    for file in distribution.files or []:
        name = Path(str(file)).name.upper()
        if not any(token in name for token in ("LICENSE", "COPYING", "NOTICE")):
            continue
        source = Path(distribution.locate_file(file))
        if not source.is_file() or source.stat().st_size > 2_000_000:
            continue
        package_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, package_dir / source.name)
        copied += 1
    return copied


def collect_vlc_license() -> int:
    vlc_dir = Path(os.environ.get("VLC_DIR", r"C:\Program Files\VideoLAN\VLC"))
    candidates = [vlc_dir / "COPYING.txt", vlc_dir / "COPYING", vlc_dir / "LICENSE"]
    source = next((candidate for candidate in candidates if candidate.is_file()), None)
    if source is None:
        return 0
    target = DESTINATION / "VLC"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target / source.name)
    return 1


def main() -> int:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    missing: list[str] = []
    for package in PACKAGES:
        try:
            if collect_package_licenses(package) == 0:
                missing.append(package)
        except importlib.metadata.PackageNotFoundError:
            missing.append(package)
    if collect_vlc_license() == 0:
        missing.append("VLC")
    if missing:
        raise SystemExit(f"Missing license files: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

