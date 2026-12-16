"""Resolve only official AlphaPrism repositories. Offline builds reuse the saved inputs."""

from base64 import b64encode
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

ORG = "AlphaPrism-dev"
ENGINE = "https://registry.npmjs.org/@alexaltea/unicorn-js/-/unicorn-js-2.1.4.tgz"
INTEGRITY = (
    "UAml23tgHyXEuP2A7Y50qDCNYMIRHJobsjlhetPRrtH+PXg0+BNAyvPQEKoCd+VHAF1nDfPHE4yJCqSLVtOrXA=="
)
BASE = "a7m3-fw404-ram-test-v1"
BASE_SHA = "1c3824fe704cd249d8a3a48f1fde0e914b2c705b96905f9b3446465e7730629e"


def download(url):
    return subprocess.check_output(
        ["curl", "-fsSL", "--proto", "=https", "--retry", "3", "--max-time", "90", url]
    )


def github(repo, route):
    return json.loads(download(f"https://api.github.com/repos/{ORG}/{repo}/{route}"))


def extract(data, root, keep):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            if not member.isfile():
                continue
            name = Path(member.name)
            if name.is_absolute() or ".." in name.parts or len(name.parts) < 2:
                raise ValueError("Unexpected archive path")
            relative = Path(*name.parts[1:])
            if keep(relative):
                out = root / relative
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(archive.extractfile(member).read())


def refresh(cache):
    versions = {}
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        root = Path(tmp)
        for key in ["mods", "loader"]:
            repo = "prism-" + key
            commit = github(repo, "commits/main")["sha"]
            if not re.fullmatch("[a-f0-9]{40}", commit):
                raise ValueError("Invalid commit")
            versions[key] = commit
            data = download(f"https://codeload.github.com/{ORG}/{repo}/tar.gz/{commit}")
            extract(
                data,
                root if key == "mods" else root / "loader",
                lambda p: p.parts[0] in ("mods", "LICENSE") if key == "mods" else True,
            )
        releases = []
        for repo in ("prism-research", "prism-mods"):
            for rel in github(repo, "releases?per_page=100"):
                if rel["prerelease"] or rel["draft"]:
                    continue
                for asset in rel["assets"]:
                    if re.fullmatch(
                        r"(?:a7m3|ilce-?7m3).*?(?:404|4\.04).*?pack.*?\.zip", asset["name"], re.I
                    ):
                        releases.append((rel["published_at"], repo, rel, asset))
        if not releases:
            raise ValueError("No published α7 III pack found")
        _, repo, rel, asset = max(releases, key=lambda item: item[0])
        digest = asset["digest"].removeprefix("sha256:")
        versions.update(release=rel["tag_name"], releaseUrl=rel["html_url"], digest=digest)
        url = asset["browser_download_url"]
        if not url.startswith(f"https://github.com/{ORG}/{repo}/releases/download/"):
            raise ValueError(url)
        pack = download(url)
        if hashlib.sha256(pack).hexdigest() != digest:
            raise ValueError("Release digest mismatch")
        (root / "release.zip").write_bytes(pack)
        base = (
            pack
            if digest == BASE_SHA
            else download(
                f"https://github.com/{ORG}/prism-research/releases/download/{BASE}/a7m3-fw404-ram-test-pack.zip"
            )
        )
        if hashlib.sha256(base).hexdigest() != BASE_SHA:
            raise ValueError("Base digest mismatch")
        (root / "base.zip").write_bytes(base)
        engine = download(ENGINE)
        if b64encode(hashlib.sha512(engine).digest()).decode() != INTEGRITY:
            raise ValueError("Unexpected Unicorn package")
        extract(
            engine,
            root / "engine",
            lambda p: str(p) in ("dist/unicorn_arm.js", "LICENSE", "README.md", "package.json"),
        )
        (root / "versions.json").write_text(json.dumps(versions, indent=2) + "\n")
        if cache.exists():
            shutil.rmtree(cache)
        shutil.move(root, cache)
