#!/usr/bin/env python3
"""One release-specific test case; never builds or publishes a Citus package."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request


SOURCE = "94c54d66c241023b4233bf4572cac6f2ed88c229"
TAG_OBJECT = "7189b1206fc4c05e4c876734c1635d5fcbb39322"
TOOLS = "ca4812212a369a5228672a689fd140ece7ea41bf"
REPO = "https://repos.citusdata.com/community/"
REPO_PRIMARY = "E6FFC1A8E2561FC004D1847F56F4FA441530DF18"
REPO_SIGNER = "750C072B51FEF549ACA71FDA0D750985D6AF6C22"
TARGETS = (
    ("bookworm", "amd64"), ("bookworm", "arm64"), ("trixie", "arm64"),
    ("jammy", "arm64"), ("noble", "arm64"), ("resolute", "arm64"),
)
BASELINES = {
    "bookworm/amd64": (
        "c398f9c38c2fb5260fe532a537388a20f32e02cf3c0b63bf519bef051ec3806e",
        "57797c521a7d5a58a456c15bea9b045ea13350015c5fb21e650b2a70d0f73df2",
        "6296336fad67e7ff66ef77a48e30319050142a8b2c4fb5fab90128e2d5d714ab",
    ),
    "bookworm/arm64": (
        "a38456c86a8a6a25730fe7cd52ca4bc6e0bb371a61ba678d9ab34096f61eb38a",
        "616c5fce5393d744344b9baa261bf0faeb0ea71d77058dc5f401438b6a35c7d5",
        "43b98fe23379dfdc19e4c6c54f1e15ab1a558b23998aa116bf4801b55623ba92",
    ),
    "trixie/arm64": (
        "0a6a049bc6ea940a146b9a7dc5457e3600b5bb1fd65ac74d9f5f9561bb797719",
        "1022404174cf889b1a8fc725e1f616b2a6a6e1f012f4c8bda7049050a85d2160",
        "cc6f17bcf6e192e9452c8efb3ef50669298797b659aadbb2356c60378307b858",
    ),
    "jammy/arm64": (
        "58cf8e3223d6b919ee530269f94e94a9e56395b109d9e20487c1c80e3879d3d7",
        "e1472c5693effe468cf662b2ddc7ad9eaf763dcc2db028410198f1f605b1ddae",
        "b20a3f87065ad90bd1514e7df841c3784b4f9840d9c96a4e597affa957d1e8e3",
    ),
    "noble/arm64": (
        "47329a929d322e6c4d74e750b7973d6283db50e92fb5f88c4bb72932925c7c13",
        "cd248962e100108fc11442545222ddd01c13bf4953bed9d6256ed6fff23c8843",
        "8c5b72e18a9d24d853d1662c432e9b52bd796f599c37d53c6dbae96a778845ef",
    ),
    "resolute/arm64": (
        "c471a998afa1d7b8ab2602cb8301077cde16377ffcaead5a22bcfda57d5d37a5",
        "7a7ab21c2c42d0813b3c47f1d609a3df0543316f96bb6598e0c7ea7b41149639",
        "b30d71949afacb0b75a07e6c9f2fc3d5bd2c4516705745e8e32ddfedd483f189",
    ),
}
SQL_SOURCES = {
    "citus--14.3-1--14.4-1.sql": (
        "src/backend/distributed/sql/", "c0ff8b533ab01c0bfa92d4f8a6b42993b6ed85f7"),
    "citus--14.4-1--14.3-1.sql": (
        "src/backend/distributed/sql/downgrades/", "88df7f35bf4ae805f7ea9664a0c344604df699ea"),
    "citus_columnar--14.3-1--14.4-1.sql": (
        "src/backend/columnar/sql/", "5133c3365f85f29f0e1f0b6d189d760e316f1bf1"),
    "citus_columnar--14.4-1--14.3-1.sql": (
        "src/backend/columnar/sql/downgrades/", "e5917057092903a2d9071553cd0c7e0721905420"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run(args, **kwargs):
    print("+", " ".join(map(str, args)), flush=True)
    return subprocess.check_output(list(map(str, args)), **kwargs)


def distro(suite):
    return "debian" if suite in ("bookworm", "trixie") else "ubuntu"


def package_record(suite, arch, pg, version, checksum):
    line = version.rsplit(".", 1)[0]
    name = "postgresql-{}-citus-{}".format(pg, line)
    filename = "{}_{}.citus-1_{}.deb".format(name, version, arch)
    return {
        "target": "{}/{}/{}".format(distro(suite), suite, arch), "pg": pg,
        "name": name, "version": version + ".citus-1", "architecture": arch,
        "filename": "pool/{}/main/p/citus/{}".format(suite, filename),
        "sha256": checksum,
    }


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON field")
        result[key] = value
    return result


def validate_manifest(raw, expected_sha):
    require(len(raw) < 60000 and re.fullmatch("[0-9a-f]{64}", expected_sha),
            "Invalid manifest size/hash")
    require(sha256(raw) == expected_sha, "Unapproved manifest bytes")
    data = json.loads(raw, object_pairs_hook=unique_json)
    require(isinstance(data, dict) and set(data) == {
        "source_tag", "source_commit", "source_tag_object", "packages"
    }, "Wrong manifest schema")
    require((data["source_tag"], data["source_commit"], data["source_tag_object"])
            == ("v14.4.1", SOURCE, TAG_OBJECT), "Wrong release identity")
    records = data["packages"]
    require(isinstance(records, list) and len(records) == 18, "Exactly18runtimebytesrequired")
    expected_keys = {
        ("{}/{}/{}".format(distro(s), s, a), p)
        for s, a in TARGETS for p in (16, 17, 18)
    }
    found = {}
    for record in records:
        require(isinstance(record, dict), "Package record must be object")
        require(type(record.get("pg")) is int, "PG major must be integer")
        key = (record.get("target"), record["pg"])
        require(key in expected_keys and key not in found, "Extra/duplicate runtime identity")
        _, suite, arch = key[0].split("/")
        checksum = record.get("sha256")
        require(isinstance(checksum, str) and re.fullmatch("[0-9a-f]{64}", checksum),
                "Missing full binary SHA256")
        require(record == package_record(suite, arch, key[1], "14.4.1", checksum),
                "Runtime package identity/path mismatch")
        found[key] = record
    require(set(found) == expected_keys, "Missing runtime identities")
    return found


def allowed_url(url):
    parsed = urllib.parse.urlsplit(url)
    require(parsed.scheme == "https" and parsed.hostname in {
        "repos.citusdata.com", "d3fo0g5hm7lbuv.cloudfront.net", "raw.githubusercontent.com"
    } and parsed.port in (None, 443) and not parsed.username and not parsed.password
            and not parsed.fragment, "Unapproved read-only download host")
    return url


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, allowed_url(newurl))


def fetch(url):
    request = urllib.request.Request(allowed_url(url), headers={"Cache-Control": "no-cache"})
    with urllib.request.build_opener(PublicRedirects()).open(request, timeout=90) as response:
        require(response.status == 200, "Download not successful")
        return response.read()


def paragraphs(data):
    for paragraph in data.decode("utf-8").split("\n\n"):
        yield dict(line.split(": ", 1) for line in paragraph.splitlines()
                   if line and not line[0].isspace() and ": " in line)


def authenticated_packages(root, suite, arch):
    key = fetch(REPO + "gpgkey")
    (root / "repository-key.asc").write_bytes(key)
    home = root / "gnupg"
    home.mkdir(mode=0o700)
    keys = run(["gpg", "--no-options", "--homedir", home, "--with-colons",
                "--show-keys", root / "repository-key.asc"], text=True)
    require(any(line.startswith("fpr:") and line.split(":")[9] == REPO_PRIMARY
                for line in keys.splitlines()), "Repository trust anchor changed")
    ring = root / "repository-key.gpg"
    run(["gpg", "--no-options", "--homedir", home, "--batch", "--dearmor",
         "--output", ring, root / "repository-key.asc"])
    base = REPO + distro(suite) + "/dists/" + suite + "/"
    inrelease = fetch(base + "InRelease")
    (root / "InRelease").write_bytes(inrelease)
    status = run(["gpgv", "--homedir", home, "--status-fd", "1", "--keyring", ring,
                  "--output", root / "Release", root / "InRelease"], text=True)
    valid = [line.split() for line in status.splitlines()
             if line.startswith("[GNUPG:] VALIDSIG ")]
    require(len(valid) == 1 and valid[0][2] == REPO_SIGNER
            and valid[0][-1] == REPO_PRIMARY and valid[0][9] in ("8", "9", "10", "11"),
            "Unexpected repository signer/hash")
    index_path = "main/binary-" + arch + "/Packages.gz"
    checksums = []
    section = False
    for line in (root / "Release").read_text().splitlines():
        if line == "SHA256:":
            section = True
        elif line and not line[0].isspace():
            section = False
        elif section and line.strip():
            checksum, size, path = line.split()
            if path == index_path:
                checksums.append((checksum, int(size)))
    compressed = fetch(base + index_path)
    require(checksums == [(sha256(compressed), len(compressed))], "Signed index mismatch")
    (root / "Packages.gz").write_bytes(compressed)
    return list(paragraphs(gzip.decompress(compressed)))


def download_package(root, records, entry, output_name):
    matches = [r for r in records if
               (r.get("Package"), r.get("Version"), r.get("Architecture"))
               == (entry["name"], entry["version"], entry["architecture"])]
    require(len(matches) == 1, "Missing/duplicate signed package record")
    record = matches[0]
    require(record.get("Filename") == entry["filename"]
            and record.get("SHA256") == entry["sha256"], "Approved byte identity changed")
    binary = fetch(REPO + entry["target"].split("/")[0] + "/" + entry["filename"])
    require(sha256(binary) == entry["sha256"], "Downloaded package checksum mismatch")
    path = root / output_name
    path.write_bytes(binary)
    identity = run(["dpkg-deb", "-f", path, "Package", "Version", "Architecture"], text=True)
    require(identity.splitlines() == [
        "Package: " + entry["name"], "Version: " + entry["version"],
        "Architecture: " + entry["architecture"]
    ], "Actual DEB identity mismatch")


def provision_sql(source_dir, sharedir, packaged_paths):
    evidence = []
    for name, (_, blob) in SQL_SOURCES.items():
        raw = (source_dir / name).read_bytes()
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                == blob, "Source SQL provenance mismatch")
        # Match the released Makefile's SQL preprocessing, not hand-written edges.
        compiled = run(["cpp", "-undef", "-w", "-P", source_dir / name])
        destination = sharedir / name
        reverse = "--14.4-1--14.3-1.sql" in name
        if str(destination) in packaged_paths:
            require(destination.read_bytes() == compiled, "Packaged migration differs from released SQL")
            origin = "package-provided"
        else:
            require(reverse and not destination.exists(), "Forward SQL missing or unmanaged SQL present")
            destination.write_bytes(compiled)
            destination.chmod(0o644)
            origin = "explicit verified-release install-downgrades provisioning, NOT package-provided"
        evidence.append({"name": name, "origin": origin, "git_blob": blob,
                         "compiled_sha256": sha256(compiled)})
    return evidence


def fixture_file(context, suite, output):
    fixture = context / (distro(suite) + "-" + suite) / "Dockerfile"
    if suite != "resolute":
        require(fixture.is_file(), "Pinned sanctioned fixture missing")
        return fixture
    # Pinned tools has no resolute fixture; only its base changes from noble.
    original = (context / "ubuntu-noble" / "Dockerfile").read_bytes()
    require(original.startswith(b"FROM ubuntu:noble\n")
            and original.count(b"FROM ") == 1, "Unexpected noble fixture structure")
    adapted = original.replace(b"FROM ubuntu:noble\n", b"FROM ubuntu:resolute\n", 1)
    fixture = output / "Dockerfile.resolute"
    fixture.write_bytes(adapted)
    (output / "resolute-fixture-provenance.json").write_text(json.dumps({
        "pinned_tools": TOOLS, "source": "test-images/ubuntu-noble/Dockerfile",
        "source_sha256": sha256(original), "adapted_sha256": sha256(adapted),
        "only_change": "FROM ubuntu:noble -> FROM ubuntu:resolute",
        "not_an_existing_resolute_fixture": True,
    }, indent=2) + "\n")
    return fixture


def arm_fixture(context, fixture, suite, output):
    original = fixture.read_bytes()
    installer = b"&& curl -s https://install.citusdata.com/community/deb.sh | bash"
    package = b"postgresql-${PG_MAJOR}-citus-${CITUS_MAJOR_VERSION}=${CITUS_VERSION}.citus-${FANCY}"
    require(original.count(installer) == 1 and original.count(package) == 1,
            "Unexpected pinned fixture installation commands")
    setup = (
        "&& test \"$(dpkg --print-architecture)\" = arm64 \\\n"
        "    && curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc -o /tmp/pgdg.asc \\\n"
        "    && gpg --batch --with-colons --show-keys /tmp/pgdg.asc "
        "| grep -Fx 'fpr:::::::::B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8:' \\\n"
        "    && gpg --batch --dearmor -o /usr/share/keyrings/citus1441-pgdg.gpg /tmp/pgdg.asc \\\n"
        "    && printf '%s\\n' 'deb [arch=arm64 signed-by=/usr/share/keyrings/citus1441-pgdg.gpg] "
        "https://apt.postgresql.org/pub/repos/apt/ " + suite + "-pgdg main' "
        "> /etc/apt/sources.list.d/pgdg.list \\\n"
        "    && printf '%s\\n' 'deb [arch=arm64 signed-by=/usr/share/keyrings/citus1441-community.gpg] "
        + REPO + distro(suite) + "/ " + suite + " main' "
        "> /etc/apt/sources.list.d/citusdata_community.list \\\n"
        "    && apt-get update"
    ).encode()
    copies = (b"COPY citus1441-apt/repository-key.gpg /usr/share/keyrings/citus1441-community.gpg\n"
              b"COPY citus1441-apt/old.deb /tmp/citus1441-old.deb\n")
    require(original.count(b"# install Citus\n") == 1, "Unexpected fixture install section")
    adapted = original.replace(b"# install Citus\n", b"# install Citus\n" + copies, 1)
    adapted = adapted.replace(installer, setup, 1).replace(package, b"/tmp/citus1441-old.deb", 1)
    inputs = context / "citus1441-apt"
    inputs.mkdir()
    for name in ("repository-key.gpg", "old.deb"):
        shutil.copyfile(output / name, inputs / name)
    path = output / "Dockerfile.native-arm64"
    path.write_bytes(adapted)
    (output / "arm-fixture-provenance.json").write_text(json.dumps({
        "pinned_tools": TOOLS, "source_sha256": sha256(original),
        "adapted_sha256": sha256(adapted),
        "changes": "Explicit signed ARM Citus/PGDG APT setup and authenticated local baseline DEB; all other fixture bytes/pins unchanged",
        "repository_key_sha256": sha256((inputs / "repository-key.gpg").read_bytes()),
        "baseline_deb_sha256": sha256((inputs / "old.deb").read_bytes()),
    }, indent=2) + "\n")
    return path


def update_extensions(sql, version):
    require(version in ("14.4-1", "14.3-1"), "Unapproved SQL version")
    columnar = "ALTER EXTENSION citus_columnar UPDATE TO '{}'".format(version)
    if version == "14.3-1":
        sql(9700, columnar)
    for port in (9700, 9701):
        sql(port, "ALTER EXTENSION citus UPDATE TO '{}'".format(version))
    if version == "14.4-1":
        sql(9700, columnar)


def host(args):
    require((args.suite, args.arch) in TARGETS and args.pg in (16, 17, 18), "Wrong case")
    require(platform.machine() == {"amd64": "x86_64", "arm64": "aarch64"}[args.arch],
            "Native runner architecture required")
    require(run(["git", "-C", args.fixtures, "rev-parse", "HEAD"], text=True).strip()
            == TOOLS, "Fixture revision drift")
    manifest = validate_manifest(args.manifest.read_bytes(), args.manifest_sha256)
    root = args.output.resolve()
    root.mkdir(parents=True)
    report = {"source_commit": SOURCE, "source_tag_object": TAG_OBJECT, "tools": TOOLS,
              "suite": args.suite, "architecture": args.arch, "pg": args.pg,
              "new_manifest_sha256": args.manifest_sha256, "status": "preflight"}
    (root / "scope.json").write_text(json.dumps(report, indent=2) + "\n")
    index = authenticated_packages(root, args.suite, args.arch)
    old = package_record(args.suite, args.arch, args.pg, "14.3.0",
                         BASELINES[args.suite + "/" + args.arch][args.pg - 16])
    target = "{}/{}/{}".format(distro(args.suite), args.suite, args.arch)
    new = manifest[(target, args.pg)]
    download_package(root, index, old, "old.deb")
    download_package(root, index, new, "new.deb")
    (root / "approved-packages.json").write_text(json.dumps({"old": old, "new": new}))
    source_dir = root / "released-sql"
    source_dir.mkdir()
    for name, (directory, blob) in SQL_SOURCES.items():
        raw = fetch("https://raw.githubusercontent.com/citusdata/citus/" + SOURCE
                    + "/" + directory + name)
        git_blob = b"blob " + str(len(raw)).encode() + b"\0" + raw
        require(hashlib.sha1(git_blob).hexdigest() == blob, "Released SQL blob changed")
        (source_dir / name).write_bytes(raw)
    token = "{}-{}-{}-pg{}".format(os.environ["GITHUB_RUN_ID"], args.suite, args.arch, args.pg)
    image = "citus1441-probe:" + token
    container = "citus1441-probe-" + token
    label = "io.citus1441.probe"
    context = args.fixtures.resolve() / "test-images"
    fixture = fixture_file(context, args.suite, root)
    if args.arch == "arm64":
        fixture = arm_fixture(context, fixture, args.suite, root)
    try:
        with (root / "docker-build.log").open("w") as log:
            subprocess.run([
                "docker", "build", "--pull", "--no-cache", "--label", label + "=" + token,
                "--tag", image, "--file", str(fixture), "--build-arg", "CITUS_VERSION=14.3.0",
                "--build-arg", "CITUS_MAJOR_VERSION=14.3", "--build-arg", "PG_MAJOR=" + str(args.pg),
                "--build-arg", "FANCY=1", "--build-arg", "HLL_VERSION=2.21.citus-1",
                "--build-arg", "TOPN_VERSION=2.7.1.citus-1", str(context)
            ], check=True, stdout=log, stderr=subprocess.STDOUT)
        inspection = json.loads(run(["docker", "image", "inspect", image], text=True))
        require(inspection[0]["Architecture"] == args.arch, "Container architecture mismatch")
        (root / "image-inspect.json").write_text(json.dumps(inspection, indent=2))
        results = root / "runtime"
        results.mkdir(mode=0o777)
        results.chmod(0o777)
        with (root / "docker-runtime.log").open("w") as log:
            subprocess.run([
                "docker", "run", "--name", container, "--label", label + "=" + token,
                "--user", "0", "--mount", "type=bind,src={},dst=/evidence,readonly".format(root),
                "--mount", "type=bind,src={},dst=/results".format(results),
                "--mount", "type=bind,src={},dst=/probe.py,readonly".format(Path(__file__).resolve()),
                "--entrypoint", "python3.8", image, "/probe.py", "--inside",
                "--suite", args.suite, "--arch", args.arch, "--pg", str(args.pg)
            ], check=True, stdout=log, stderr=subprocess.STDOUT)
        report["status"] = "runtime-passed-cleanup-pending"
    finally:
        if report["status"] != "runtime-passed-cleanup-pending":
            report["status"] = "failed"
        (root / "scope.json").write_text(json.dumps(report, indent=2) + "\n")
        for kind, name, command in (
            ("container", container, ["docker", "rm", "-f", container]),
            ("image", image, ["docker", "image", "rm", image]),
        ):
            inspected = subprocess.run(
                ["docker", kind, "inspect", "--format",
                 '{{ index .Config.Labels "' + label + '" }}', name],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if inspected.returncode == 0:
                require(inspected.stdout.strip() == token, "Cleanup ownership mismatch")
                run(command)
            else:
                require("No such" in inspected.stderr, "Uncertain task-resource cleanup: " + inspected.stderr)
                print("No confirmed task-owned {} to clean: {}".format(kind, inspected.stderr),
                      file=sys.stderr, flush=True)
        if report["status"] == "runtime-passed-cleanup-pending":
            report["status"] = "passed"
        (root / "scope.json").write_text(json.dumps(report, indent=2) + "\n")


def inside(args):
    require(os.geteuid() == 0 and args.pg in (16, 17, 18), "Disposable container only")
    require(run(["dpkg", "--print-architecture"], text=True).strip() == args.arch,
            "Installed architecture mismatch")
    evidence = Path("/evidence")
    results = Path("/results")
    packages = json.loads((evidence / "approved-packages.json").read_text())
    for name in ("old", "new"):
        require(sha256((evidence / (name + ".deb")).read_bytes()) == packages[name]["sha256"],
                "Mounted verified bytes changed")
    binary = Path("/usr/lib/postgresql") / str(args.pg) / "bin"
    data = Path("/var/lib/postgresql/citus1441-probe")
    data.mkdir()
    shutil.chown(data, "postgres", "postgres")
    receipt = {"status": "running", "stages": [], "sql_source_commit": SOURCE}
    nodes = (("worker", 9701), ("coordinator", 9700))

    def pg(command, *extra):
        return run(["runuser", "-u", "postgres", "--", binary / command] + list(extra),
                   text=True)

    def sql(port, query, database="postgres"):
        return pg("psql", "-X", "-v", "ON_ERROR_STOP=1", "-h", "127.0.0.1",
                  "-p", str(port), "-d", database, "-At", "-c", query).strip()

    def save(stage):
        receipt["stages"].append(stage)
        (results / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")

    def check_versions(version, sql_version, database="postgres"):
        for _, port in nodes:
            versions = sql(port, "SELECT extname||':'||extversion FROM pg_extension "
                           "WHERE extname IN ('citus','citus_columnar') ORDER BY extname",
                           database)
            require(versions.splitlines() == [
                "citus:" + sql_version, "citus_columnar:" + sql_version
            ], "Wrong extension catalog version")
            require(sql(port, "SELECT citus_version()", database).startswith("Citus " + version + " "),
                    "Wrong loaded Citus binary")

    def check_data(last):
        for table in ("distributed_probe", "columnar_probe"):
            actual = sql(9700, "SELECT count(*)||':'||sum(id)||':'||"
                         "md5(string_agg(payload,',' ORDER BY id)) FROM " + table)
            expected = sql(9700, "SELECT count(*)||':'||sum(id)||':'||"
                           "md5(string_agg('row-'||id,',' ORDER BY id)) "
                           "FROM generate_series(1,{}) id".format(last))
            require(actual == expected, "Data changed across migration: " + table)
        require(sql(9700, "SELECT count(*) FROM run_command_on_workers("
                    "'SELECT 1') WHERE success") == "1", "Worker connection failed")
        require(int(sql(9700, "SELECT count(*) FROM pg_dist_placement "
                        "WHERE shardid IN (SELECT shardid FROM pg_dist_shard "
                        "WHERE logicalrelid='distributed_probe'::regclass) "
                        "AND groupid=(SELECT groupid FROM pg_dist_node "
                        "WHERE nodeport=9701 AND noderole='primary')")) > 0,
                "No actual worker shard placements")

    def stop():
        for name, _ in nodes:
            pg("pg_ctl", "-D", data / name, "-m", "fast", "-w", "stop")

    def start():
        for name, _ in nodes:
            pg("pg_ctl", "-D", data / name, "-l", data / (name + ".log"), "-w", "start")

    def install(name, remove=None):
        env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
        if remove:
            run(["apt-get", "-y", "remove", packages[remove]["name"]], env=env)
        run(["apt-get", "-y", "--reinstall", "--no-install-recommends", "install",
             evidence / (name + ".deb")], env=env)
        installed = run(["dpkg-query", "-W", "-f=${Version}", packages[name]["name"]], text=True)
        require(installed == packages[name]["version"], "Wrong installed package")

    def dependencies():
        return run(["dpkg-query", "-W", "-f=${Package}=${Version}\n",
                    "postgresql-" + str(args.pg), "postgresql-client-" + str(args.pg),
                    "libpq5", "postgresql-{}-hll".format(args.pg),
                    "postgresql-{}-topn".format(args.pg)], text=True)

    try:
        install("old")
        dependency_versions = dependencies()
        receipt["unchanged_dependencies"] = dependency_versions
        for name, port in nodes:
            pg("initdb", "-D", data / name, "--auth=trust")
            with (data / name / "postgresql.conf").open("a") as conf:
                conf.write("\nshared_preload_libraries='citus'\nlisten_addresses='127.0.0.1'\n"
                           "port={}\nunix_socket_directories='{}'\n".format(port, data / name))
        start()
        for _, port in nodes:
            sql(port, "CREATE EXTENSION citus; CREATE EXTENSION IF NOT EXISTS citus_columnar")
        check_versions("14.3.0", "14.3-1")
        sql(9700, "SELECT citus_set_coordinator_host('127.0.0.1',9700); "
            "SELECT citus_add_node('127.0.0.1',9701); SET citus.shard_count=4; "
            "CREATE TABLE distributed_probe(id integer PRIMARY KEY,payload text); "
            "SELECT create_distributed_table('distributed_probe','id'); "
            "CREATE TABLE columnar_probe(id integer,payload text) USING columnar; "
            "INSERT INTO distributed_probe SELECT id,'row-'||id FROM generate_series(1,100) id; "
            "INSERT INTO columnar_probe SELECT * FROM distributed_probe")
        check_data(100)
        save("actual14.3.0binary_SQL14.3-1_distributed_and_columnar_baseline")
        stop()
        install("new", remove="old")
        require(dependencies() == dependency_versions, "Unexpected dependency version change")
        listed = set(run(["dpkg-query", "-L", packages["new"]["name"]], text=True).splitlines())
        controls = [Path(p) for p in listed
                    if p == "/usr/share/postgresql/{}/extension/citus.control".format(args.pg)]
        require(len(controls) == 1, "Cannot identify packaged PostgreSQL extension directory")
        sharedir = controls[0].parent
        receipt["migration_files"] = provision_sql(evidence / "released-sql", sharedir, listed)
        save("new14.4.1package_and_explicit_released_reverse_file_provenance")
        start()
        update_extensions(sql, "14.4-1")
        check_versions("14.4.1", "14.4-1")
        check_data(100)
        sql(9700, "INSERT INTO distributed_probe SELECT id,'row-'||id FROM generate_series(101,200) id; "
            "INSERT INTO columnar_probe SELECT * FROM distributed_probe WHERE id>100")
        check_data(200)
        save("actual_binary_and_SQL_upgrade_preserved_data_and_new_distributed_writes")
        for _, port in nodes:
            sql(port, "CREATE DATABASE fresh1441")
            sql(port, "CREATE EXTENSION citus; CREATE EXTENSION IF NOT EXISTS citus_columnar", "fresh1441")
        check_versions("14.4.1", "14.4-1", "fresh1441")
        sql(9700, "SELECT citus_set_coordinator_host('127.0.0.1',9700); "
            "SELECT citus_add_node('127.0.0.1',9701); "
            "CREATE TABLE fresh_probe(id integer PRIMARY KEY); "
            "SELECT create_distributed_table('fresh_probe','id'); "
            "INSERT INTO fresh_probe VALUES(1); "
            "CREATE TABLE fresh_columnar(id integer) USING columnar; "
            "INSERT INTO fresh_columnar VALUES(1)", "fresh1441")
        require(sql(9700, "SELECT (SELECT count(*) FROM fresh_probe)||':'||"
                    "(SELECT count(*) FROM fresh_columnar)", "fresh1441") == "1:1",
                "Fresh distributed/columnar data missing")
        for _, port in nodes:
            sql(port, "DROP DATABASE fresh1441")
        save("fresh14.4.1_default_SQL14.4-1_and_distributed_runtime")
        update_extensions(sql, "14.3-1")
        stop()
        install("old", remove="new")
        require(dependencies() == dependency_versions, "Reverse changed dependencies")
        start()
        check_versions("14.3.0", "14.3-1")
        check_data(200)
        save("released_reverse_SQL_and_actual14.3.0binary_downgrade_preserved_all_data")
        receipt["status"] = "passed"
    finally:
        if receipt["status"] != "passed":
            receipt["status"] = "failed"
        for name, _ in nodes:
            directory = data / name
            if (directory / "postmaster.pid").exists():
                pg("pg_ctl", "-D", directory, "-m", "fast", "-w", "stop")
            if (data / (name + ".log")).exists():
                shutil.copyfile(data / (name + ".log"), results / (name + ".log"))
        (results / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=sorted({s for s, _ in TARGETS}))
    parser.add_argument("--arch", required=True, choices=("amd64", "arm64"))
    parser.add_argument("--pg", required=True, type=int, choices=(16, 17, 18))
    parser.add_argument("--inside", action="store_true")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    require((arguments.suite, arguments.arch) in TARGETS, "Unapproved case")
    if arguments.inside:
        inside(arguments)
    else:
        require(all((arguments.manifest, arguments.manifest_sha256,
                     arguments.fixtures, arguments.output)), "Missing host preflight inputs")
        host(arguments)
