"""Thunderstore inbox → local Obsidian-oriented files.

Loaded by the repo-root run.py. Do not invoke this file directly.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse


API_URL = "https://thunderstore.io/api/experimental/package/{namespace}/{name}/"
USER_AGENT = "thunderstore-to-md/1.0 (+local converter)"
HTTP_TIMEOUT = 30

URL_RE = re.compile(
    r"https?://(?:www\.)?thunderstore\.io/c/([^/]+)/p/([^/]+)/([^/]+)/?",
    re.IGNORECASE,
)
MAP_LINE_RE = re.compile(r"^[-*+]\s+(.+)$")
COMMENT_RE = re.compile(r"^\s*#")
UNSAFE_FILENAME = re.compile(r'[\\/:*?"<>|]')


@dataclass
class GameMapRow:
    slug: str
    english_name: str
    vault_note: str


@dataclass
class InboxItem:
    raw_line: str
    line_no: int
    url: str = ""
    community: str = ""
    namespace: str = ""
    package: str = ""


@dataclass
class ItemResult:
    item: InboxItem
    ok: bool
    reason: str = ""
    note_name: str = ""
    icon_name: str = ""


def repo_paths(root: Path) -> dict[str, Path]:
    return {
        "root": root,
        "inbox": root / "00-inbox",
        "output": root / "01-output",
        "archived": root / "10-archived",
        "game_map": root / "12-config" / "game-map.md",
    }


def list_inbox_mds(inbox_dir: Path) -> list[Path]:
    if not inbox_dir.is_dir():
        return []
    return sorted(p for p in inbox_dir.iterdir() if p.is_file() and p.suffix.lower() == ".md")


def load_game_map(path: Path) -> dict[str, GameMapRow]:
    rows: dict[str, GameMapRow] = {}
    if not path.is_file():
        return rows
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or COMMENT_RE.match(line):
            continue
        m = MAP_LINE_RE.match(line)
        if not m:
            continue
        parts = [p.strip() for p in m.group(1).split("|")]
        if len(parts) < 3:
            continue
        slug, english, vault = parts[0], parts[1], parts[2]
        if not slug or not vault:
            continue
        rows[slug.lower()] = GameMapRow(slug=slug, english_name=english, vault_note=vault)
    return rows


def parse_inbox(text: str) -> list[InboxItem]:
    items: list[InboxItem] = []
    for line_no, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or COMMENT_RE.match(stripped):
            continue
        body = stripped
        m = MAP_LINE_RE.match(stripped)
        if m:
            body = m.group(1).strip()
        item = InboxItem(raw_line=raw.rstrip("\n"), line_no=line_no)
        url_m = URL_RE.search(body)
        if not url_m:
            items.append(item)
            continue
        item.community = url_m.group(1)
        item.namespace = url_m.group(2)
        item.package = url_m.group(3)
        item.url = (
            f"https://thunderstore.io/c/{item.community}/p/{item.namespace}/{item.package}/"
        )
        items.append(item)
    return items


def part_underscores(text: str) -> str:
    cleaned = UNSAFE_FILENAME.sub("_", text).strip()
    return "_".join(cleaned.split())


def note_basename(mod_name: str, author: str, game_english: str) -> str:
    return (
        f"{part_underscores(mod_name)} "
        f"@{part_underscores(author)} "
        f"{part_underscores(game_english + ' Mod')}"
    )


def yaml_quote(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
    )
    return f'"{escaped}"'


def render_note(
    *,
    title: str,
    author: str,
    description: str,
    tags: list[str],
    url_github: str,
    url_thunderstore: str,
    vault_game: str,
    time_published: str,
    icon_filename: str,
) -> str:
    if tags:
        thunderstore_tags = "\n" + "\n".join(f"  - {yaml_quote(t)}" for t in tags)
    else:
        thunderstore_tags = ""
    body_desc = description.strip()
    lines = [
        "---",
        f"title: {yaml_quote(title)}",
        f"list_author: {yaml_quote(author)}",
        f"description: {yaml_quote(description)}",
        "list_gamemod_tags:",
        f"list_gamemod_tags_thunderstore:{thunderstore_tags}",
        f"url_github: {yaml_quote(url_github)}",
        f"url_thunderstore: {yaml_quote(url_thunderstore)}",
        f"list_mod_for: {yaml_quote('[[' + vault_game + ']]')}",
        f"time_published: {yaml_quote(time_published)}",
        f"icon: {yaml_quote('[[' + icon_filename + ']]')}",
        "---",
        "",
        f"# {title}",
        "",
    ]
    if body_desc:
        lines.append(body_desc)
        lines.append("")
    return "\n".join(lines)


def http_open(url: str):
    last_error: Exception | None = None
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=HTTP_TIMEOUT)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise last_error  # type: ignore[misc]


def http_get(url: str) -> bytes:
    with http_open(url) as resp:
        return resp.read()


def fetch_package(namespace: str, name: str) -> dict:
    raw = http_get(API_URL.format(namespace=namespace, name=name))
    return json.loads(raw.decode("utf-8"))


def icon_extension(icon_url: str, content_type: str = "") -> str:
    path = urlparse(icon_url).path
    suffix = Path(path).suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        return suffix
    ctype = (content_type or "").split(";")[0].strip().lower()
    return {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }.get(ctype, ".png")


def download_icon(icon_url: str, dest_without_suffix: Path) -> Path:
    with http_open(icon_url) as resp:
        data = resp.read()
        ctype = resp.headers.get("Content-Type", "")
    ext = icon_extension(icon_url, ctype)
    dest = dest_without_suffix.with_name(dest_without_suffix.name + ext)
    dest.write_bytes(data)
    return dest


def github_url(website_url: str) -> str:
    if not website_url:
        return ""
    if "github.com" in website_url.lower():
        return website_url.strip()
    return ""


def first_uploaded(package: dict) -> str:
    raw = package.get("date_created") or ""
    if not raw:
        return ""
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return raw[:10]


def tags_for_community(package: dict, community: str) -> list[str]:
    wanted = community.lower()
    tags: list[str] = []
    for listing in package.get("community_listings") or []:
        if str(listing.get("community") or "").lower() == wanted:
            for cat in listing.get("categories") or []:
                if cat and cat not in tags:
                    tags.append(str(cat))
    return tags


FAILED_COUNT_RE = re.compile(r"^- failed:\s*(\d+)\s*$", re.MULTILINE)


def is_legacy_archive(path: Path) -> bool:
    return path.is_dir() and (path / "inbox").is_dir() and (path / "output").is_dir()


def report_failed_count(report_path: Path) -> Optional[int]:
    if not report_path.is_file():
        return None
    try:
        text = report_path.read_text(encoding="utf-8")
    except OSError:
        return None
    m = FAILED_COUNT_RE.search(text)
    if not m:
        return None
    return int(m.group(1))


def resolve_archive_dir(archived: Path, stem: str) -> Path:
    """Pick 10-archived/<inbox-stem>/, or <stem>-2, -3, …

    Latest new-style folder whose report has failures (or is missing) → update it.
    Last run all succeeded, or the folder is a legacy timestamp archive → new suffix.
    """
    first = archived / stem
    chain: list[Path] = []
    if first.exists():
        chain.append(first)
    n = 2
    while True:
        p = archived / f"{stem}-{n}"
        if not p.exists():
            break
        chain.append(p)
        n += 1

    if not chain:
        return first

    latest = chain[-1]
    if not is_legacy_archive(latest):
        failed = report_failed_count(latest / "report.md")
        if failed is None or failed > 0:
            return latest
    return archived / f"{stem}-{n}"


def archive_success(result: ItemResult, output_dir: Path, archive_dir: Path) -> None:
    if not result.ok or not result.note_name:
        return
    src_note = output_dir / result.note_name
    if src_note.is_file():
        shutil.copy2(src_note, archive_dir / result.note_name)
    if not result.icon_name:
        return
    src_icon = output_dir / "icon" / result.icon_name
    if not src_icon.is_file():
        return
    icon_dir = archive_dir / "icon"
    icon_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_icon, icon_dir / result.icon_name)


def process_item(
    item: InboxItem,
    game_map: dict[str, GameMapRow],
    output_dir: Path,
) -> ItemResult:
    if not item.community or not item.namespace or not item.package:
        return ItemResult(item, False, "解析不到 Thunderstore 社区 URL（需要 /c/{community}/p/{author}/{mod}/）")

    row = game_map.get(item.community.lower())
    if row is None:
        return ItemResult(
            item,
            False,
            f"映射表缺少 community `{item.community}`，请在 12-config/game-map.md 补一行",
        )

    try:
        package = fetch_package(item.namespace, item.package)
    except urllib.error.HTTPError as exc:
        return ItemResult(item, False, f"API HTTP {exc.code}: {item.namespace}/{item.package}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return ItemResult(item, False, f"API 请求失败: {exc}")

    latest = package.get("latest") or {}
    title = str(package.get("name") or item.package)
    author = str(package.get("owner") or package.get("namespace") or item.namespace)
    description = str(latest.get("description") or "")
    icon_url = str(latest.get("icon") or "").strip()
    if not icon_url:
        return ItemResult(item, False, "API 未返回图标 URL")

    ts_url = str(package.get("package_url") or item.url)
    if "/c/" not in ts_url:
        ts_url = item.url

    basename = note_basename(title, author, row.english_name)
    icon_dir = output_dir / "icon"
    icon_dir.mkdir(parents=True, exist_ok=True)
    try:
        icon_path = download_icon(icon_url, icon_dir / f"{basename} icon")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return ItemResult(item, False, f"图标下载失败: {exc}")

    note_path = output_dir / f"{basename}.md"
    note_path.write_text(
        render_note(
            title=title,
            author=author,
            description=description,
            tags=tags_for_community(package, item.community),
            url_github=github_url(str(latest.get("website_url") or "")),
            url_thunderstore=ts_url,
            vault_game=row.vault_note,
            time_published=first_uploaded(package),
            icon_filename=icon_path.name,
        ),
        encoding="utf-8",
    )
    return ItemResult(item, True, note_name=note_path.name, icon_name=icon_path.name)


def write_report(path: Path, stamp: str, inbox_name: str, results: list[ItemResult]) -> None:
    ok = [r for r in results if r.ok]
    failed = [r for r in results if not r.ok]
    lines = [
        f"# Run {stamp}",
        "",
        f"- inbox: `{inbox_name}`",
        f"- success: {len(ok)}",
        f"- failed: {len(failed)}",
        "",
        "## Success",
        "",
    ]
    if ok:
        for r in ok:
            lines.append(f"- {r.item.namespace}/{r.item.package} → `{r.note_name}`")
    else:
        lines.append("- （无）")
    lines.extend(["", "## Failed", ""])
    if failed:
        for r in failed:
            label = f"{r.item.namespace}/{r.item.package}" if r.item.package else f"line {r.item.line_no}"
            lines.append(f"- {label} — {r.reason}")
    else:
        lines.append("- （无）")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def print_summary(stamp: str, inbox_name: str, results: list[ItemResult], leftover: Optional[Path]) -> None:
    ok = sum(1 for r in results if r.ok)
    failed = [r for r in results if not r.ok]
    print(f"run {stamp}")
    print(f"inbox: {inbox_name}")
    print(f"success: {ok}")
    print(f"failed: {len(failed)}")
    for r in failed:
        label = f"{r.item.namespace}/{r.item.package}" if r.item.package else f"line {r.item.line_no}"
        print(f"  - {label}: {r.reason}")
    if leftover is None:
        print("inbox file removed (all succeeded)")
    else:
        print(f"inbox leftover: {leftover.name}")


def update_inbox(inbox_file: Path, original_text: str, results: list[ItemResult]) -> Optional[Path]:
    failed_lines = {r.item.raw_line for r in results if not r.ok}
    if not any(not r.ok for r in results):
        inbox_file.unlink()
        return None
    kept: list[str] = []
    for raw in original_text.splitlines():
        stripped = raw.strip()
        if not stripped or COMMENT_RE.match(stripped):
            # Drop comments/blank only if we are rewriting to failed items;
            # keep a failed item's original line only.
            continue
        if raw.rstrip("\n") in failed_lines:
            kept.append(raw.rstrip("\n"))
    inbox_file.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    return inbox_file


def cleanup_pycache(root: Path) -> None:
    for path in root.rglob("__pycache__"):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)


def run(root: Path) -> int:
    try:
        return _run(root)
    finally:
        cleanup_pycache(root)


def _run(root: Path) -> int:
    paths = repo_paths(root)
    inbox_dir = paths["inbox"]
    output_dir = paths["output"]
    archived_dir = paths["archived"]
    inbox_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    archived_dir.mkdir(parents=True, exist_ok=True)

    mds = list_inbox_mds(inbox_dir)
    if len(mds) == 0:
        print("00-inbox 中没有 .md，没事做。")
        return 0
    if len(mds) > 1:
        names = ", ".join(p.name for p in mds)
        print(f"00-inbox 中有 {len(mds)} 个 .md（{names}），必须恰好 1 个。已拒绝运行。")
        return 2

    inbox_file = mds[0]
    original_text = inbox_file.read_text(encoding="utf-8")
    items = parse_inbox(original_text)
    game_map = load_game_map(paths["game_map"])

    archive_dir = resolve_archive_dir(archived_dir, inbox_file.stem)
    archive_dir.mkdir(parents=True, exist_ok=True)
    inbox_snapshot = archive_dir / inbox_file.name
    if not inbox_snapshot.exists():
        inbox_snapshot.write_text(original_text, encoding="utf-8")

    results: list[ItemResult] = []
    for item in items:
        result = process_item(item, game_map, output_dir)
        results.append(result)
        archive_success(result, output_dir, archive_dir)

    leftover = update_inbox(inbox_file, original_text, results) if items else inbox_file

    write_report(archive_dir / "report.md", archive_dir.name, inbox_file.name, results)
    print_summary(archive_dir.name, inbox_file.name, results, leftover)

    if not items:
        print("inbox 里没有可处理条目。")
        return 0
    if any(not r.ok for r in results):
        return 1
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    _ = argv
    root = Path(__file__).resolve().parent.parent
    return run(root)
