"""Trusted maintenance-branch publisher. Candidate files are data only."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


BINARY = "ompx-linux-x64"
PUBLIC_KEY = "packages/coding-agent/src/cli/ompx-release.pem"
INDEX = "index.json"
SIGNATURE = "index.sig"
CHANNELS = {
    "nightly": "nightly",
    "promote": "stable",
    "restore-nightly": "nightly",
    "restore-stable": "stable",
}


def gh(*args):
    return subprocess.check_output(["gh", *args])


def manifest(channel, version, binary):
    if binary.is_symlink() or not binary.is_file() or not binary.stat().st_size:
        raise SystemExit("Missing Linux x64 executable")
    with binary.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "product": "ompx",
        "channel": channel,
        "version": version,
        "assets": {"linux-x64": {"file": BINARY, "sha256": digest}},
    }


def verify(directory, expected, public_key):
    index = directory / INDEX
    subprocess.run([
        "openssl", "dgst", "-sha256", "-verify", public_key,
        "-signature", directory / SIGNATURE, index,
    ], check=True)
    if json.loads(index.read_bytes()) != expected:
        raise SystemExit("Signed index does not match the requested release and binary")


def sign(directory, data, private_key, public_key):
    index = directory / INDEX
    index.write_bytes((json.dumps(data, separators=(",", ":")) + "\n").encode())
    subprocess.run([
        "openssl", "dgst", "-sha256", "-sign", "/dev/stdin",
        "-out", directory / SIGNATURE, index,
    ], input=private_key, check=True)
    verify(directory, data, public_key)


def download(tag, directory, *files):
    for name in files:
        gh("release", "download", tag, "-p", name, "-O", directory / name)


def publish(directory, operation, version, private_key):
    channel = CHANNELS[operation]
    tag = f"v{version}"
    sha = os.environ["GITHUB_SHA"]
    public_key = directory / "release.pem"
    public_key.write_bytes(gh("api", "-H", "Accept: application/vnd.github.raw+json",
                              f"repos/{{owner}}/{{repo}}/contents/{PUBLIC_KEY}?ref={sha}"))
    # Only accept the RSA key corresponding to the public key compiled into dist.
    pinned = subprocess.check_output(["openssl", "rsa", "-pubin", "-in", public_key,
                                      "-pubout", "-outform", "DER"])
    actual = subprocess.check_output(["openssl", "rsa", "-pubout", "-outform", "DER"],
                                     input=private_key)
    if pinned != actual:
        raise SystemExit("Signing key does not match the pinned public key")

    if operation == "nightly":
        head = gh("api", "repos/{owner}/{repo}/git/ref/heads/dist", "--jq", ".object.sha")
        if head.decode().strip() != sha:
            raise SystemExit("dist advanced during the build")
        binary = Path(os.environ["RUNNER_TEMP"]) / "candidate" / BINARY
        data = manifest(channel, version, binary)
        sign(directory, data, private_key, public_key)
        # Archive the signed nightly alongside the binary. Never clobber a version.
        gh("release", "create", tag, binary, directory / INDEX, directory / SIGNATURE,
           "--target", sha, "--prerelease", "--latest=false", "--title", f"OMP-X {version}",
           "--notes", f"Linux x64 built from {sha}")
    else:
        release = json.loads(gh("release", "view", tag, "--json", "isDraft,isPrerelease"))
        if release["isDraft"] or (operation == "restore-stable" and release["isPrerelease"]):
            raise SystemExit("Select a published release previously promoted to this channel")
        download(tag, directory, INDEX, SIGNATURE, BINARY)
        data = manifest("nightly", version, directory / BINARY)
        verify(directory, data, public_key)
        if channel == "stable":
            data["channel"] = channel
            sign(directory, data, private_key, public_key)

    pointer = f"channel-{channel}"
    assets = [directory / INDEX, directory / SIGNATURE]
    # The two uploads are not atomic. A mismatched pair fails verification.
    # Restore from the archived version even if a previous upload was interrupted.
    exists = subprocess.run(["gh", "release", "view", pointer, "--json", "tagName"],
                            stdout=subprocess.DEVNULL)
    if exists.returncode == 0:
        gh("release", "upload", pointer, *assets, "--clobber")
    else:
        gh("release", "create", pointer, *assets, "--target", sha, "--prerelease",
           "--latest=false", "--title", f"OMP-X {channel}", "--notes", "Signed update index")
    published = directory / "published"
    published.mkdir()
    download(pointer, published, INDEX, SIGNATURE)
    verify(published, data, public_key)
    if channel == "stable":
        gh("release", "edit", tag, "--prerelease=false", "--latest")
    print(f"Published {pointer} -> {tag}")


def main():
    operation = os.environ["OPERATION"]
    version = os.environ["VERSION"]
    if operation not in CHANNELS or not re.fullmatch(r"[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*", version):
        raise SystemExit("Expected an operation and version YYYY.MDD.N without v")
    private_key = os.environ.pop("OMPX_RELEASE_PRIVATE_KEY").encode()
    if not private_key:
        raise SystemExit("Configure OMPX_RELEASE_PRIVATE_KEY in the ompx-release environment")
    with tempfile.TemporaryDirectory() as directory:
        publish(Path(directory), operation, version, private_key)


if __name__ == "__main__":
    main()
