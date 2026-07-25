from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import httpx

RELEASES_API = "https://api.github.com/repos/ssewwa/YTCraft/releases/latest"


@dataclass(slots=True)
class UpdateInfo:
    version: str
    installer_url: str
    checksum_url: str
    notes: str = ""


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", value)[:3])


class UpdateService:
    def __init__(self, current_version: str, updates_dir: Path):
        self.current_version = current_version
        self.updates_dir = updates_dir

    def check(self) -> UpdateInfo | None:
        response = httpx.get(RELEASES_API, timeout=15, follow_redirects=True)
        response.raise_for_status()
        data = response.json()
        version = str(data.get("tag_name") or "").lstrip("v")
        if not version or version_tuple(version) <= version_tuple(self.current_version):
            return None
        assets = data.get("assets") or []
        installer = next(
            (asset for asset in assets if str(asset.get("name", "")).endswith(".exe")), None
        )
        checksum = next(
            (asset for asset in assets if asset.get("name") == "SHA256SUMS.txt"), None
        )
        if not installer or not checksum:
            return None
        return UpdateInfo(
            version,
            str(installer["browser_download_url"]),
            str(checksum["browser_download_url"]),
            str(data.get("body") or ""),
        )

    def download(self, info: UpdateInfo) -> Path:
        self.updates_dir.mkdir(parents=True, exist_ok=True)
        target = self.updates_dir / f"YTCraft-{info.version}-Setup.exe"
        checksum_text = httpx.get(info.checksum_url, timeout=20).text
        expected = checksum_text.strip().split()[0].lower()
        with httpx.stream(
            "GET", info.installer_url, timeout=120, follow_redirects=True
        ) as response:
            response.raise_for_status()
            with target.open("wb") as handle:
                for chunk in response.iter_bytes():
                    handle.write(chunk)
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected:
            target.unlink(missing_ok=True)
            raise ValueError("Update checksum mismatch")
        return target
