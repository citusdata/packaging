#!/usr/bin/env python3
"""Check upgrade paths in built packages, before uploading them."""

import argparse
import collections
import io
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile


def package_files(package):
    if package.suffix == ".deb":
        data = subprocess.check_output(["dpkg-deb", "--fsys-tarfile", str(package)])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            names = archive.getnames()
            controls = {
                name: archive.extractfile(name).read().decode()
                for name in names
                if name.endswith(("/citus.control", "/citus_columnar.control"))
            }
    else:
        data = subprocess.check_output(["rpm2cpio", str(package)])
        names = subprocess.check_output(
            ["cpio", "--list", "--quiet"], input=data
        ).decode().splitlines()
        controls = {
            name: subprocess.check_output(
                ["cpio", "--extract", "--to-stdout", "--quiet", name], input=data
            ).decode()
            for name in names
            if name.endswith(("/citus.control", "/citus_columnar.control"))
        }
    return names, controls


def check_package(package, sources):
    names, controls = package_files(package)
    for extension in ("citus", "citus_columnar"):
        source = sources[extension]
        matches = [
            (name, content) for name, content in controls.items()
            if PurePosixPath(name).name == extension + ".control"
        ]
        if len(matches) != 1:
            raise ValueError(f"{package}: expected one {extension}.control")
        control_name, control_content = matches[0]
        extension_directory = PurePosixPath(control_name).parent
        target_match = re.search(
            r"^\s*default_version\s*=\s*'([^']+)'", control_content, re.MULTILINE
        )
        if not target_match:
            raise ValueError(f"{package}: missing {extension} default_version")
        target = target_match[1]
        graph = collections.defaultdict(list)
        pattern = re.compile(re.escape(extension) + r"--(.+)--(.+)\.sql")
        for name in names:
            if PurePosixPath(name).parent != extension_directory:
                continue
            match = pattern.fullmatch(PurePosixPath(name).name)
            if match:
                graph[match[1]].append(match[2])
        queue = collections.deque([[source]])
        seen = {source}
        while queue:
            path = queue.popleft()
            if path[-1] == target:
                print(f"{package}: {extension}: {' -> '.join(path)}")
                break
            for next_version in graph[path[-1]]:
                if next_version not in seen:
                    seen.add(next_version)
                    queue.append(path + [next_version])
        else:
            raise ValueError(
                f"{package}: no {extension} update path from {source} to {target}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-version", required=True, help="Installed SQL version")
    parser.add_argument(
        "--columnar-from-version", help="Installed columnar SQL version, if different"
    )
    parser.add_argument("packages", type=Path, help="Built package directory")
    args = parser.parse_args()
    packages = sorted(
        p for p in args.packages.rglob("*")
        if p.suffix in (".deb", ".rpm")
        and not any(marker in p.name for marker in ("-dbgsym_", "-debuginfo-", "-debugsource-"))
    )
    if not packages:
        parser.error("No built packages found")
    sources = {
        "citus": args.from_version,
        "citus_columnar": args.columnar_from_version or args.from_version,
    }
    for package in packages:
        check_package(package, sources)
