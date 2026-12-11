"""Builds catalogo.json and feed.xml, the two files the website and the apps read.

catalogo.json joins each app's hand-written description (apps/<id>.json) with the versions
recorded in releases.json. The `add` command records one new version; `build` only
regenerates the output, for when an apps/<id>.json description changed.
"""

import argparse
import json
import re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
VERSIONS_KEPT_PER_APP = 20
FEED_ITEMS = 30


def version_code(version):
    """major.minor.patch → one increasing integer that Android accepts as versionCode."""
    match = SEMVER.match(version)
    if not match:
        raise SystemExit(f"'{version}' is not a vMAJOR.MINOR.PATCH version")
    major, minor, patch = (int(part) for part in match.groups())
    if minor > 999 or patch > 999 or major > 2000:
        raise SystemExit(f"'{version}' is out of range for an Android versionCode")
    return major * 1_000_000 + minor * 1_000 + patch


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_apps(root):
    apps = {}
    for path in sorted((root / "apps").glob("*.json")):
        app = read_json(path, {})
        if app.get("id") != path.stem:
            raise SystemExit(f"{path.name}: 'id' must be '{path.stem}'")
        apps[app["id"]] = app
    return apps


def add_release(root, args):
    apps = load_apps(root)
    if args.app not in apps:
        raise SystemExit(f"Unknown app '{args.app}': add apps/{args.app}.json first")

    version = args.version.lstrip("v")
    releases = read_json(root / "releases.json", {})
    history = [entry for entry in releases.get(args.app, []) if entry["version"] != version]
    history.insert(0, {
        "version": version,
        "versionCode": version_code(version),
        "date": args.date or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "apk": args.apk_url,
        "sha256": args.sha256,
        "size": args.size,
        "notes": Path(args.notes_file).read_text(encoding="utf-8").strip(),
    })
    history.sort(key=lambda entry: entry["versionCode"], reverse=True)
    releases[args.app] = history[:VERSIONS_KEPT_PER_APP]
    write_json(root / "releases.json", releases)
    build(root, args.base_url)


def build(root, base_url):
    apps = load_apps(root)
    releases = read_json(root / "releases.json", {})

    catalog_apps = []
    for app_id, app in apps.items():
        history = releases.get(app_id, [])
        catalog_apps.append({**app, "latest": history[0] if history else None, "versions": history})

    write_json(root / "catalogo.json", {
        "schema": 1,
        "updated": max((h[0]["date"] for h in releases.values() if h), default=None),
        "feed": f"{base_url}/feed.xml",
        "apps": catalog_apps,
    })
    (root / "feed.xml").write_text(render_feed(apps, releases, base_url), encoding="utf-8")


def render_feed(apps, releases, base_url):
    items = [
        (entry, apps[app_id])
        for app_id, history in releases.items() if app_id in apps
        for entry in history
    ]
    items.sort(key=lambda pair: pair[0]["date"], reverse=True)

    xml_items = []
    for entry, app in items[:FEED_ITEMS]:
        published = datetime.strptime(entry["date"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        xml_items.append(
            "    <item>\n"
            f"      <title>{escape(app['name'])} {escape(entry['version'])}</title>\n"
            f"      <link>{escape(entry['apk'])}</link>\n"
            f"      <guid isPermaLink=\"false\">{escape(app['id'])}-{escape(entry['version'])}</guid>\n"
            f"      <pubDate>{format_datetime(published)}</pubDate>\n"
            f"      <description>{escape(entry['notes'])}</description>\n"
            "    </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        "    <title>Campesino: novedades</title>\n"
        f"    <link>{escape(base_url)}</link>\n"
        "    <description>Cada versión nueva de las apps Campesino.</description>\n"
        "    <language>es</language>\n"
        + "\n".join(xml_items) + ("\n" if xml_items else "")
        + "  </channel>\n"
        "</rss>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="the campesino-releases checkout")
    parser.add_argument("--base-url", default="https://horaciobosio.github.io/campesino-releases")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("build", help="regenerate catalogo.json and feed.xml")

    add = commands.add_parser("add", help="record a new version, then regenerate")
    add.add_argument("--app", required=True)
    add.add_argument("--version", required=True)
    add.add_argument("--apk-url", required=True)
    add.add_argument("--sha256", required=True)
    add.add_argument("--size", required=True, type=int)
    add.add_argument("--notes-file", required=True)
    add.add_argument("--date", help="ISO 8601 UTC; defaults to now")

    version = commands.add_parser("code", help="print the versionCode of a version")
    version.add_argument("version")

    args = parser.parse_args()
    root = Path(args.root)
    if args.command == "add":
        add_release(root, args)
    elif args.command == "build":
        build(root, args.base_url)
    else:
        print(version_code(args.version))


if __name__ == "__main__":
    main()
