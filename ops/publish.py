"""Trusted maintenance-branch publisher. Candidate files are data only."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HOME = "https://github.com/KamijoToma/ompx"
TARGETS = {
    "linux-x64": ("Linux x64", "ompx-linux-x64"),
    "linux-arm64": ("Linux ARM64", "ompx-linux-arm64"),
    "darwin-arm64": ("macOS Apple Silicon", "ompx-darwin-arm64"),
    "darwin-x64": ("macOS Intel", "ompx-darwin-x64"),
    "win32-x64": ("Windows x64", "ompx-windows-x64.exe"),
}
VERSION = r"[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*"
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


def manifest(channel, version, folder, hosts):
    assets = {}
    for host in hosts:
        name = TARGETS[host][1]
        binary = folder / name
        if binary.is_symlink() or not binary.is_file() or not binary.stat().st_size:
            raise SystemExit(f"Missing executable: {name}")
        with binary.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        assets[host] = {"file": name, "sha256": digest}
    return {"product": "ompx", "channel": channel, "version": version, "assets": assets}


def raw(path, ref):
    return gh("api", "-H", "Accept: application/vnd.github.raw+json",
              f"repos/{{owner}}/{{repo}}/contents/{path}?ref={ref}")


def notes(data, sha, previous=None, previous_files=(), pointer=False):
    version = data['version']
    tag = 'v' + version
    base = HOME + '/releases/download/' + ('channel-' + data['channel'] if pointer else tag)
    rows = [f"## OMPX [{tag}]({HOME}/releases/tag/{tag})", "",
            "| 平台 / Platform | 下载 / Download | SHA-256 |", "|---|---|---|"]
    for host, asset in data['assets'].items():
        name = asset['file']
        rows.append(f"| {TARGETS[host][0]} | [{name}]({base}/{name}) | `{asset['sha256']}` |")
    rows += ["", f"[安装指南 / Install]({HOME}#install) · [Index]({base}/index.json) · [Signature]({base}/index.sig)", ""]
    if pointer:
        rows += ["此页始终指向当前渠道版本。点击上方版本号查看更新说明。",
                 "These links follow the channel. Open the version above for release notes."]
    else:
        current = json.loads(raw('ops/patches.lock.json', sha))
        old = json.loads(raw('ops/patches.lock.json', previous)) if previous else {}
        before, after = old.get('patches', {}), current['patches']
        upstream = current['upstream']
        if not re.fullmatch('[0-9a-f]{40}', upstream):
            raise SystemExit('Invalid upstream revision')
        zh, en = [], []
        if previous:
            rows += [f"[完整差异 / Full diff]({HOME}/compare/{previous}...{sha})", ""]
        if old.get('upstream') != upstream:
            link = f"[{upstream[:12]}]({HOME}/commit/{upstream})"
            zh.append('同步上游到 ' + link)
            en.append('Synced upstream to ' + link)
        for name in sorted(before.keys() | after.keys()):
            if not re.fullmatch('patch/[a-z][a-z0-9-]*', name):
                raise SystemExit('Invalid patch name')
            if before.get(name) == after.get(name):
                continue
            change = ('新增补丁', 'Added') if name not in before else (
                ('移除补丁', 'Removed') if name not in after else ('更新补丁', 'Updated'))
            zh.append(f"{change[0]} `{name}`")
            en.append(f"{change[1]} `{name}`")
        if old.get('maintenance') != current['maintenance']:
            zh.append('更新了发行维护流程和配置。')
            en.append('Updated distribution automation and configuration.')
        new = [TARGETS[k][0] for k in data['assets'] if not previous or TARGETS[k][1] not in previous_files]
        if new:
            zh.append('新增下载包：' + '、'.join(new))
            en.append('New downloads for ' + ', '.join(new))
        rows += ['## 中文', *['- ' + x for x in zh or ['从相同的上游和补丁重新构建。']], '',
                 '## English', *['- ' + x for x in en or ['Rebuilt from the same upstream and patches.']], '',
                 f'[构建源码 / Source]({HOME}/commit/{sha}) · [补丁 / Patches]({HOME}/blob/{sha}/ops/patches.lock.json)']
    return '\n'.join(rows)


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
    public_key.write_bytes(raw(PUBLIC_KEY, sha))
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
        folder = Path(os.environ["RUNNER_TEMP"]) / "candidate"
        data = manifest(channel, version, folder, TARGETS)
        sign(directory, data, private_key, public_key)
        releases = json.loads(gh('api', 'repos/{owner}/{repo}/releases?per_page=100'))
        prior = next((r for r in releases if not r['draft'] and re.fullmatch('v' + VERSION, r['tag_name'])), None)
        previous = prior['target_commitish'] if prior else None
        if previous and not re.fullmatch('[0-9a-f]{40}', previous):
            raise SystemExit('Invalid previous release revision')
        files = {a['name'] for a in prior['assets']} if prior else set()
        body = notes(data, sha, previous, files)
        binaries = [folder / a['file'] for a in data['assets'].values()]
        gh('release', 'create', tag, *binaries, directory / INDEX, directory / SIGNATURE,
           '--target', sha, '--prerelease', '--latest=false', '--title', f'OMPX {version}', '--notes', body)
    else:
        release = json.loads(gh('release', 'view', tag, '--json', 'isDraft,isPrerelease,assets'))
        if release['isDraft'] or (operation == 'restore-stable' and release['isPrerelease']):
            raise SystemExit('Select a published release previously promoted to this channel')
        names = {a['name'] for a in release['assets']}
        hosts = [host for host, (_, name) in TARGETS.items() if name in names]
        if not hosts:
            raise SystemExit('No supported executables')
        binaries = [directory / TARGETS[h][1] for h in hosts]
        download(tag, directory, INDEX, SIGNATURE, *(b.name for b in binaries))
        data = manifest('nightly', version, directory, hosts)
        verify(directory, data, public_key)
        if channel == 'stable':
            data['channel'] = channel
            sign(directory, data, private_key, public_key)

    pointer = f'channel-{channel}'
    assets = [directory / INDEX, directory / SIGNATURE]
    description = ['--title', f'OMPX {channel.title()} · {version}', '--notes', notes(data, sha, pointer=True)]
    exists = subprocess.run(['gh', 'release', 'view', pointer, '--json', 'tagName'], stdout=subprocess.DEVNULL)
    if exists.returncode == 0:
        # Installers still use the previous immutable version until all direct links are ready.
        gh('release', 'upload', pointer, *binaries, '--clobber')
        existing = json.loads(gh('release', 'view', pointer, '--json', 'assets'))['assets']
        for item in existing:
            if item['name'] in {t[1] for t in TARGETS.values()} and item['name'] not in {b.name for b in binaries}:
                gh('release', 'delete-asset', pointer, item['name'], '--yes')
        gh('release', 'upload', pointer, *assets, '--clobber')
        gh('release', 'edit', pointer, *description)
    else:
        gh('release', 'create', pointer, *binaries, *assets, '--target', sha, '--prerelease', '--latest=false', *description)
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
    if operation not in CHANNELS or not re.fullmatch(VERSION, version):
        raise SystemExit("Expected an operation and version YYYY.MDD.N without v")
    private_key = os.environ.pop("OMPX_RELEASE_PRIVATE_KEY").encode()
    if not private_key:
        raise SystemExit("Configure OMPX_RELEASE_PRIVATE_KEY in the ompx-release environment")
    with tempfile.TemporaryDirectory() as directory:
        publish(Path(directory), operation, version, private_key)


if __name__ == "__main__":
    main()
