#!/usr/bin/env python3
"""Resumable NASA data downloader for PRISM-Faustini.

Datasets supported:
  - pgda    : NASA PGDA Product 78 (LM7 Faustini Rim A, 5 m/px)
  - lola    : NASA PDS LOLA South Polar Gridded DEMs (85S 10 m, 80S 20 m)
  - diviner : NASA PDS LRO Diviner South Polar PRP + seasonal GDR L3 TBOL

All paths are resolved relative to the repository root (prism-faustini/).
Downloads use HTTP Range resume to `<target>.part`, verify byte counts and
Content-Type (rejecting soft-404 text/html responses), compute streaming
SHA-256 checksums, and atomically update `data/manifest.json` after every
successful file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import random
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
DIR_PGDA = DATA_RAW / "lola_pgda_lm7"
DIR_LOLA = DATA_RAW / "lola_pds"
DIR_DIVINER_PRP = DATA_RAW / "diviner_pds" / "prp"
DIR_DIVINER_GDR = DATA_RAW / "diviner_pds" / "gdr_l3"
MANIFEST_PATH = ROOT / "data" / "manifest.json"

PGDA_INDEX_URL = "https://pgda.gsfc.nasa.gov/products/78"
PGDA_LM7_PREFIX = "LM7_final_adj_5mpp_"
PGDA_LM7_SUFFIXES = ("surf.tif", "slp.tif", "toterr.tif", "slperr.tif", "ldec.tif")
PGDA_LM7_XYZI = "LM7_final_adj.xyzi"

LOLA_BASE_URL = (
    "https://pds-geosciences.wustl.edu/lro/lro-l-lola-3-rdr-v1/"
    "lrolol_1xxx/data/lola_gdr/polar/img/"
)
LOLA_REQUIRED_FILES = (
    "ldem_85s_10m.lbl",
    "ldem_85s_10m.img",
    "ldem_80s_20m.lbl",
    "ldem_80s_20m.img",
)

DIVINER_PRP_URL = (
    "https://pds-geosciences.wustl.edu/lro/lro-l-dlre-4-rdr-v1/"
    "lrodlr_1001/data/prp/"
)
DIVINER_PRP_FILES = (
    "dlre_prp_south.tab",
    "dlre_prp_south.lbl",
    "dlre_prp_south.xml",
)
DIVINER_GDR_URL = (
    "https://pds-geosciences.wustl.edu/lro/lro-l-dlre-4-rdr-v1/"
    "lrodlr_1001/data/gdr_l3/"
)

ONE_GB = 1_000_000_000  # decimal 1 GB cap for dynamically discovered Diviner files
ONE_GIB = 1024**3
ONE_MIB = 1024**2
HASH_CHUNK_BYTES = 8 * ONE_MIB
DOWNLOAD_CHUNK_BYTES = ONE_MIB
CONNECT_TIMEOUT = 30
READ_TIMEOUT = 120
MAX_RETRIES = 5
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
USER_AGENT = "PRISM-Faustini-Downloader/1.0 (scientific data ingestion; resumable)"

GDR_POLS_TBOL_RE = re.compile(
    r"^(?P<stem>.*pols_(?P<date>\d{8})(?P<dn>[dn]).*tbol.*|.*tbol.*pols_(?P<date2>\d{8})(?P<dn2>[dn]).*)\.(?P<ext>img|lbl|xml)$",
    re.IGNORECASE,
)
YEAR_DIR_RE = re.compile(r"^(\d{4})/?$")
CONTENT_RANGE_RE = re.compile(r"^bytes\s+(?:(\d+)-(\d+)|\*)/(\d+|\*)$", re.IGNORECASE)

LOG = logging.getLogger("prism.download")


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class DownloadItem:
    """Represents a single remote file targeted for download."""

    dataset: str
    filename: str
    source_url: str
    dest_path: Path
    enforce_size_cap: bool = False
    size_bytes: Optional[int] = None
    content_type: str = ""
    resolved_url: str = ""
    status: str = "pending"
    note: str = ""

    @property
    def local_rel_path(self) -> str:
        return self.dest_path.resolve().relative_to(ROOT.resolve()).as_posix()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    logging.Formatter.converter = time.gmtime


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def filename_from_url(url: str) -> str:
    path = urlparse(url).path
    return unquote(path.rstrip("/").split("/")[-1])


def is_html_content_type(content_type: str) -> bool:
    if not content_type:
        return False
    media_type = content_type.split(";", 1)[0].strip().lower()
    return media_type in {"text/html", "application/xhtml+xml"}


def parse_content_range_total(header_val: Optional[str]) -> Optional[Tuple[Optional[int], Optional[int], Optional[int]]]:
    """Parse HTTP Content-Range header -> (start, end, total)."""
    if not header_val:
        return None
    m = CONTENT_RANGE_RE.match(header_val.strip())
    if not m:
        return None
    start = int(m.group(1)) if m.group(1) is not None else None
    end = int(m.group(2)) if m.group(2) is not None else None
    total = int(m.group(3)) if m.group(3) != "*" else None
    return start, end, total


def sleep_backoff(attempt: int) -> None:
    delay = min(2.0 ** (attempt - 1), 30.0) + random.uniform(0.0, 0.75)
    time.sleep(delay)


def fetch_html(session: requests.Session, url: str) -> Tuple[str, str]:
    """Fetch an HTML directory or index page with retries.

    Returns (final_url_after_redirects, html_text).
    """
    last_exc: Optional[Exception] = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(
                url,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                allow_redirects=True,
            )
            if resp.status_code in RETRYABLE_STATUS_CODES:
                LOG.warning(
                    "HTTP %d fetching %s (attempt %d/%d); retrying...",
                    resp.status_code,
                    url,
                    attempt,
                    MAX_RETRIES,
                )
                last_exc = requests.HTTPError(f"HTTP {resp.status_code} for {url}")
                if attempt < MAX_RETRIES:
                    sleep_backoff(attempt)
                    continue
            resp.raise_for_status()
            return resp.url, resp.text
        except (requests.RequestException,) as exc:
            last_exc = exc
            if attempt >= MAX_RETRIES:
                break
            LOG.warning(
                "Error fetching %s (attempt %d/%d): %s; retrying...",
                url,
                attempt,
                MAX_RETRIES,
                exc,
            )
            sleep_backoff(attempt)
    assert last_exc is not None
    raise last_exc


def extract_links(base_url: str, html: str) -> List[Tuple[str, str]]:
    """Return list of (raw_href, absolute_url) parsed via BeautifulSoup."""
    soup = BeautifulSoup(html, "html.parser")
    links: List[Tuple[str, str]] = []
    for tag in soup.find_all("a", href=True):
        href = str(tag["href"]).strip()
        if not href or href.startswith("#") or href.startswith("?"):
            continue
        links.append((href, urljoin(base_url, href)))
    return links


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest using streaming 8 MiB reads."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Manifest I/O (atomic)
# ---------------------------------------------------------------------------


def load_manifest(path: Path) -> List[dict]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        LOG.warning("Could not read existing manifest %s (%s); starting fresh.", path, exc)
        return []
    if isinstance(data, dict) and isinstance(data.get("files"), list):
        return [entry for entry in data["files"] if isinstance(entry, dict)]
    if isinstance(data, list):
        return [entry for entry in data if isinstance(entry, dict)]
    return []


def upsert_manifest(entry: dict, path: Path = MANIFEST_PATH) -> None:
    """Insert or update a manifest entry keyed by local_path atomically."""
    entries = load_manifest(path)
    by_path: Dict[str, dict] = {}
    for existing in entries:
        key = existing.get("local_path")
        if isinstance(key, str) and key:
            by_path[key] = existing
    by_path[entry["local_path"]] = entry

    payload = {
        "schema_version": 1,
        "updated_utc": utc_now_iso(),
        "files": [by_path[k] for k in sorted(by_path.keys())],
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".manifest_",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Dataset Discovery
# ---------------------------------------------------------------------------


def discover_pgda(session: requests.Session, include_clones: bool) -> List[DownloadItem]:
    LOG.info("Discovering PGDA Product 78 LM7 links from %s", PGDA_INDEX_URL)
    final_url, html = fetch_html(session, PGDA_INDEX_URL)
    links = extract_links(final_url, html)

    wanted_main: Dict[str, DownloadItem] = {}
    wanted_rois: Dict[str, DownloadItem] = {}
    wanted_clones: Dict[str, DownloadItem] = {}

    allowed_main_names = {f"{PGDA_LM7_PREFIX}{suffix}" for suffix in PGDA_LM7_SUFFIXES}
    allowed_main_names.add(PGDA_LM7_XYZI)

    for _raw, abs_url in links:
        parsed = urlparse(abs_url)
        if parsed.scheme not in {"http", "https"}:
            continue
        fname = filename_from_url(abs_url)
        if not fname:
            continue
        path_lower = parsed.path.lower()
        is_clone = "/clones/" in path_lower

        if is_clone:
            if include_clones and fname.startswith(PGDA_LM7_PREFIX):
                wanted_clones.setdefault(
                    fname,
                    DownloadItem(
                        dataset="lola_pgda_lm7",
                        filename=fname,
                        source_url=abs_url,
                        dest_path=DIR_PGDA / "Clones" / fname,
                    ),
                )
            continue

        if fname in allowed_main_names:
            wanted_main.setdefault(
                fname,
                DownloadItem(
                    dataset="lola_pgda_lm7",
                    filename=fname,
                    source_url=abs_url,
                    dest_path=DIR_PGDA / fname,
                ),
            )
        elif "lm7_rois" in fname.lower():
            # Verified against Content-Type during probe so soft-404 HTML is rejected.
            wanted_rois.setdefault(
                fname,
                DownloadItem(
                    dataset="lola_pgda_lm7",
                    filename=fname,
                    source_url=abs_url,
                    dest_path=DIR_PGDA / fname,
                ),
            )

    items: List[DownloadItem] = []
    ordered_main = [f"{PGDA_LM7_PREFIX}{suffix}" for suffix in PGDA_LM7_SUFFIXES] + [PGDA_LM7_XYZI]
    for name in ordered_main:
        if name in wanted_main:
            items.append(wanted_main[name])
        else:
            LOG.warning("Expected PGDA LM7 file not found on index page: %s", name)

    for name in sorted(wanted_rois.keys()):
        items.append(wanted_rois[name])

    if not wanted_rois:
        LOG.info("PGDA LM7_ROIs link not present on Product 78 page (skipped).")

    if include_clones:
        LOG.info("Including %d PGDA LM7 clone files.", len(wanted_clones))
        for name in sorted(wanted_clones.keys()):
            items.append(wanted_clones[name])

    return items


def discover_lola() -> List[DownloadItem]:
    LOG.info("Preparing mandatory PDS LOLA South Polar DEM pairs from %s", LOLA_BASE_URL)
    items: List[DownloadItem] = []
    for fname in LOLA_REQUIRED_FILES:
        items.append(
            DownloadItem(
                dataset="lola_pds",
                filename=fname,
                source_url=urljoin(LOLA_BASE_URL, fname),
                dest_path=DIR_LOLA / fname,
                enforce_size_cap=False,  # Required >1 GB DEMs
            )
        )
    return items


def discover_diviner_prp(session: requests.Session) -> List[DownloadItem]:
    LOG.info("Discovering Diviner PRP South files from %s", DIVINER_PRP_URL)
    final_url, html = fetch_html(session, DIVINER_PRP_URL)
    LOG.info("Diviner PRP resolved directory: %s", final_url)
    links = extract_links(final_url, html)

    by_name: Dict[str, str] = {}
    for _raw, abs_url in links:
        fname = filename_from_url(abs_url)
        if fname in DIVINER_PRP_FILES:
            by_name.setdefault(fname, abs_url)

    items: List[DownloadItem] = []
    for fname in DIVINER_PRP_FILES:
        if fname in by_name:
            items.append(
                DownloadItem(
                    dataset="diviner_prp",
                    filename=fname,
                    source_url=by_name[fname],
                    dest_path=DIR_DIVINER_PRP / fname,
                    enforce_size_cap=True,
                )
            )
        else:
            LOG.warning("Expected Diviner PRP file not found in listing: %s", fname)
    return items


def select_seasonal_stems(
    records: Sequence[Tuple[str, str, str]],
    max_sets: int,
) -> List[str]:
    """Select evenly-spaced seasonal pols TBOL stems, preferring day/night mix.

    `records` contains tuples of (date_yyyymmdd, dn_flag, stem) sorted by (date, dn, stem).
    """
    if max_sets <= 0 or not records:
        return []
    n = len(records)
    if n <= max_sets:
        return [r[2] for r in records]
    if max_sets == 1:
        return [records[0][2]]

    indices = [round(i * (n - 1) / (max_sets - 1)) for i in range(max_sets)]
    # Ensure uniqueness while staying monotonic.
    selected: List[int] = []
    used = set()
    for idx in indices:
        cand = idx
        if cand in used:
            for delta in range(1, n):
                if cand + delta < n and (cand + delta) not in used:
                    cand = cand + delta
                    break
                if cand - delta >= 0 and (cand - delta) not in used:
                    cand = cand - delta
                    break
        selected.append(cand)
        used.add(cand)
    selected.sort()

    # Check day/night diversity if both exist in the available records.
    available_flags = {r[1] for r in records}
    selected_flags = {records[i][1] for i in selected}
    if len(available_flags) > 1 and len(selected_flags) == 1:
        missing_flag = next(iter(available_flags - selected_flags))
        # Prefer adjusting an interior slot closest to a matching flag.
        slot_order = list(range(1, len(selected) - 1)) + [len(selected) - 1, 0]
        replaced = False
        for slot in slot_order:
            target = selected[slot]
            best_cand = None
            best_dist = n + 1
            for j, rec in enumerate(records):
                if j in used or rec[1] != missing_flag:
                    continue
                dist = abs(j - target)
                if dist < best_dist:
                    best_dist = dist
                    best_cand = j
            if best_cand is not None:
                used.remove(target)
                selected[slot] = best_cand
                used.add(best_cand)
                replaced = True
                break
        if replaced:
            selected.sort()

    return [records[i][2] for i in selected]


def discover_diviner_gdr_l3(session: requests.Session, max_diviner_gdr: int) -> List[DownloadItem]:
    if max_diviner_gdr <= 0:
        LOG.info("Skipping Diviner GDR L3 (--max-diviner-gdr=%d).", max_diviner_gdr)
        return []

    LOG.info("Discovering Diviner GDR L3 years from %s", DIVINER_GDR_URL)
    root_url, root_html = fetch_html(session, DIVINER_GDR_URL)
    LOG.info("Diviner GDR L3 resolved directory: %s", root_url)
    root_links = extract_links(root_url, root_html)

    year_candidates: List[Tuple[int, str]] = []
    for raw_href, abs_url in root_links:
        tail = raw_href.rstrip("/").split("/")[-1]
        m = YEAR_DIR_RE.match(tail)
        if m and abs_url.endswith("/"):
            year_candidates.append((int(m.group(1)), abs_url))

    if not year_candidates:
        raise RuntimeError(f"No year directories found under {root_url}")

    year_candidates.sort(key=lambda pair: pair[0])
    latest_year, latest_year_url = year_candidates[-1]
    polar_img_url = urljoin(latest_year_url, "polar/img/")
    LOG.info("Latest Diviner GDR L3 year: %d -> crawling %s", latest_year, polar_img_url)

    img_dir_url, img_dir_html = fetch_html(session, polar_img_url)
    img_links = extract_links(img_dir_url, img_dir_html)

    # Group .img/.lbl/.xml sidecars by stem for pols + tbol products.
    groups: Dict[str, Dict[str, str]] = {}
    meta: Dict[str, Tuple[str, str]] = {}
    for _raw, abs_url in img_links:
        fname = filename_from_url(abs_url)
        m = GDR_POLS_TBOL_RE.match(fname)
        if not m:
            continue
        stem = m.group("stem")
        ext = m.group("ext").lower()
        date_str = m.group("date") or m.group("date2")
        dn_flag = (m.group("dn") or m.group("dn2")).lower()
        groups.setdefault(stem, {})[ext] = abs_url
        meta.setdefault(stem, (date_str, dn_flag))

    complete_records: List[Tuple[str, str, str]] = [
        (meta[stem][0], meta[stem][1], stem)
        for stem, exts in groups.items()
        if "img" in exts
    ]
    complete_records.sort(key=lambda r: (r[0], r[1], r[2]))

    if not complete_records:
        raise RuntimeError(f"No pols TBOL .img files found under {img_dir_url}")

    chosen_stems = select_seasonal_stems(complete_records, max_diviner_gdr)
    LOG.info(
        "Selected %d/%d seasonal Diviner %d GDR L3 pols TBOL sets: %s",
        len(chosen_stems),
        len(complete_records),
        latest_year,
        ", ".join(chosen_stems),
    )

    items: List[DownloadItem] = []
    for stem in chosen_stems:
        exts = groups[stem]
        for ext in ("img", "lbl", "xml"):
            if ext not in exts:
                LOG.warning("Sidecar .%s missing for %s", ext, stem)
                continue
            url = exts[ext]
            fname = filename_from_url(url)
            items.append(
                DownloadItem(
                    dataset="diviner_gdr_l3",
                    filename=fname,
                    source_url=url,
                    dest_path=DIR_DIVINER_GDR / fname,
                    enforce_size_cap=True,
                )
            )
    return items


# ---------------------------------------------------------------------------
# Probing & Resumable Downloading
# ---------------------------------------------------------------------------


def probe_remote(
    session: requests.Session,
    item: DownloadItem,
    allow_large_diviner: bool,
) -> DownloadItem:
    """Resolve URL, verify non-HTML Content-Type, and discover byte size via HEAD/Range."""
    headers = {"Accept-Encoding": "identity"}
    last_error: Optional[str] = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.head(
                item.source_url,
                headers=headers,
                allow_redirects=True,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
            )
            try:
                status = resp.status_code
                item.resolved_url = resp.url
                item.content_type = resp.headers.get("Content-Type", "")
                cl = resp.headers.get("Content-Length")
                size_bytes = int(cl) if cl and cl.isdigit() else None
            finally:
                resp.close()

            if status in RETRYABLE_STATUS_CODES and attempt < MAX_RETRIES:
                last_error = f"HTTP {status}"
                sleep_backoff(attempt)
                continue

            # Fall back to 1-byte Range GET when HEAD is unsupported or omits Content-Length.
            if status in {403, 405, 501} or (status == 200 and size_bytes is None):
                r_headers = {"Accept-Encoding": "identity", "Range": "bytes=0-0"}
                with session.get(
                    item.source_url,
                    headers=r_headers,
                    allow_redirects=True,
                    stream=True,
                    timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                ) as g_resp:
                    status = g_resp.status_code
                    item.resolved_url = g_resp.url
                    item.content_type = g_resp.headers.get("Content-Type", "")
                    if status == 206:
                        cr = parse_content_range_total(g_resp.headers.get("Content-Range"))
                        if cr and cr[2] is not None:
                            size_bytes = cr[2]
                    elif status == 200:
                        gcl = g_resp.headers.get("Content-Length")
                        if gcl and gcl.isdigit():
                            size_bytes = int(gcl)

            if status >= 400:
                item.status = "error"
                item.note = f"HTTP {status}"
                return item

            if is_html_content_type(item.content_type):
                item.status = "skip_html"
                item.note = f"soft-404 ({item.content_type})"
                return item

            item.size_bytes = size_bytes
            if (
                item.enforce_size_cap
                and not allow_large_diviner
                and size_bytes is not None
                and size_bytes > ONE_GB
            ):
                item.status = "skip_size_cap"
                item.note = f"exceeds 1 GB cap ({size_bytes / ONE_GB:.2f} GB)"
                return item

            item.status = "ready"
            if item.dest_path.exists() and size_bytes is not None:
                if item.dest_path.stat().st_size == size_bytes:
                    item.note = "already downloaded"
                else:
                    item.note = "local size mismatch"
            return item

        except requests.RequestException as exc:
            last_error = str(exc)
            if attempt >= MAX_RETRIES:
                break
            sleep_backoff(attempt)

    item.status = "error"
    item.note = last_error or "probe failed"
    return item


def download_item(
    session: requests.Session,
    item: DownloadItem,
    allow_large_diviner: bool,
) -> DownloadItem:
    """Download a single item with HTTP Range resume, validation, SHA-256, and manifest update."""
    probe_remote(session, item, allow_large_diviner=allow_large_diviner)
    if item.status in {"skip_html", "skip_size_cap", "error"}:
        if item.status == "skip_html":
            LOG.warning("SKIP [soft-404] %s: %s (%s)", item.filename, item.note, item.source_url)
        elif item.status == "skip_size_cap":
            LOG.warning("SKIP [size-cap] %s: %s", item.filename, item.note)
        else:
            LOG.error("FAIL [probe] %s: %s (%s)", item.filename, item.note, item.source_url)
        return item

    expected_size = item.size_bytes
    download_url = item.resolved_url or item.source_url
    dest = item.dest_path
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Skip re-download when existing file matches expected Content-Length.
    if dest.exists() and expected_size is not None:
        local_size = dest.stat().st_size
        if local_size == expected_size:
            LOG.info(
                "SKIP [exists] %s (%d bytes) -> verifying SHA-256 for manifest",
                item.local_rel_path,
                local_size,
            )
            digest = sha256_file(dest)
            upsert_manifest(
                {
                    "dataset": item.dataset,
                    "filename": item.filename,
                    "source_url": item.source_url,
                    "local_path": item.local_rel_path,
                    "size_bytes": local_size,
                    "sha256": digest,
                    "downloaded_utc": utc_now_iso(),
                }
            )
            item.status = "exists"
            item.note = "verified & recorded"
            return item
        LOG.warning(
            "Local file %s has %d bytes, expected %d bytes; re-downloading.",
            item.local_rel_path,
            local_size,
            expected_size,
        )

    part_path = dest.with_name(dest.name + ".part")
    last_exc: Optional[Exception] = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            offset = part_path.stat().st_size if part_path.exists() else 0
            if expected_size is not None and offset > expected_size:
                LOG.warning(
                    "Partial file %s (%d B) larger than expected (%d B); restarting.",
                    part_path.name,
                    offset,
                    expected_size,
                )
                part_path.unlink(missing_ok=True)
                offset = 0

            if expected_size is not None and offset == expected_size:
                LOG.info("Partial file %s already complete (%d B); finalizing.", part_path.name, offset)
                break

            req_headers = {"Accept-Encoding": "identity"}
            if offset > 0:
                req_headers["Range"] = f"bytes={offset}-"
                LOG.info(
                    "Resuming %s from byte %d (attempt %d/%d)",
                    item.filename,
                    offset,
                    attempt,
                    MAX_RETRIES,
                )

            with session.get(
                download_url,
                headers=req_headers,
                stream=True,
                allow_redirects=True,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
            ) as resp:
                ct = resp.headers.get("Content-Type", "")
                if is_html_content_type(ct):
                    item.status = "skip_html"
                    item.note = f"soft-404 ({ct})"
                    LOG.warning("SKIP [soft-404] %s returned %s", item.filename, ct)
                    return item

                if resp.status_code in RETRYABLE_STATUS_CODES:
                    raise requests.HTTPError(f"HTTP {resp.status_code} for {download_url}")

                if resp.status_code == 416:
                    cr = parse_content_range_total(resp.headers.get("Content-Range"))
                    if cr and cr[2] is not None and offset == cr[2]:
                        expected_size = cr[2]
                        break
                    LOG.warning("HTTP 416 for %s at offset %d; restarting from 0.", item.filename, offset)
                    part_path.unlink(missing_ok=True)
                    raise IOError("Range not satisfiable; restarted")

                if resp.status_code == 206:
                    cr = parse_content_range_total(resp.headers.get("Content-Range"))
                    if not cr or cr[0] != offset:
                        part_path.unlink(missing_ok=True)
                        raise IOError(f"Unexpected Content-Range header: {resp.headers.get('Content-Range')}")
                    if cr[2] is not None:
                        expected_size = cr[2]
                    mode = "ab"
                elif resp.status_code == 200:
                    if offset > 0:
                        LOG.info("Server returned 200 OK instead of 206 for %s; restarting cleanly.", item.filename)
                    offset = 0
                    mode = "wb"
                    cl = resp.headers.get("Content-Length")
                    if cl and cl.isdigit():
                        expected_size = int(cl)
                else:
                    resp.raise_for_status()
                    raise IOError(f"Unexpected HTTP status {resp.status_code}")

                if (
                    item.enforce_size_cap
                    and not allow_large_diviner
                    and expected_size is not None
                    and expected_size > ONE_GB
                ):
                    item.status = "skip_size_cap"
                    item.note = f"exceeds 1 GB cap ({expected_size / ONE_GB:.2f} GB)"
                    LOG.warning("SKIP [size-cap] %s: %s", item.filename, item.note)
                    return item

                written = offset
                desc = f"{item.dataset}/{item.filename}"
                if len(desc) > 48:
                    desc = desc[:20] + "..." + desc[-25:]

                with part_path.open(mode) as fh, tqdm(
                    total=expected_size,
                    initial=offset,
                    unit="B",
                    unit_scale=True,
                    unit_divisor=1024,
                    desc=desc,
                    dynamic_ncols=True,
                ) as pbar:
                    for chunk in resp.iter_content(chunk_size=DOWNLOAD_CHUNK_BYTES):
                        if not chunk:
                            continue
                        written += len(chunk)
                        if (
                            item.enforce_size_cap
                            and not allow_large_diviner
                            and written > ONE_GB
                        ):
                            fh.close()
                            part_path.unlink(missing_ok=True)
                            item.status = "skip_size_cap"
                            item.note = "exceeded 1 GB cap during streaming"
                            LOG.warning("SKIP [size-cap] %s: %s", item.filename, item.note)
                            return item
                        fh.write(chunk)
                        pbar.update(len(chunk))
                    fh.flush()

            actual_size = part_path.stat().st_size if part_path.exists() else 0
            if expected_size is not None and actual_size != expected_size:
                raise IOError(
                    f"Incomplete download for {item.filename}: got {actual_size} bytes, expected {expected_size}"
                )
            break

        except (requests.RequestException, OSError) as exc:
            last_exc = exc
            if attempt >= MAX_RETRIES:
                item.status = "error"
                item.note = f"failed after {MAX_RETRIES} attempts: {exc}"
                LOG.error("FAIL %s: %s", item.filename, item.note)
                return item
            LOG.warning(
                "Download error for %s (attempt %d/%d): %s; retrying...",
                item.filename,
                attempt,
                MAX_RETRIES,
                exc,
            )
            sleep_backoff(attempt)
    else:
        item.status = "error"
        item.note = f"failed: {last_exc}"
        return item

    # Final verification before atomic rename.
    final_size = part_path.stat().st_size
    if expected_size is not None and final_size != expected_size:
        item.status = "error"
        item.note = f"size mismatch: {final_size} != {expected_size}"
        LOG.error("FAIL %s: %s", item.filename, item.note)
        return item

    os.replace(part_path, dest)
    item.size_bytes = final_size
    digest = sha256_file(dest)
    upsert_manifest(
        {
            "dataset": item.dataset,
            "filename": item.filename,
            "source_url": item.source_url,
            "local_path": item.local_rel_path,
            "size_bytes": final_size,
            "sha256": digest,
            "downloaded_utc": utc_now_iso(),
        }
    )
    item.status = "downloaded"
    item.note = f"sha256={digest[:12]}..."
    LOG.info("DONE %s (%d bytes, sha256=%s)", item.local_rel_path, final_size, digest)
    return item


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


def format_size_mib(size_bytes: Optional[int]) -> str:
    if size_bytes is None:
        return "unknown"
    return f"{size_bytes / ONE_MIB:,.2f}"


def print_dry_run_report(items: Sequence[DownloadItem]) -> None:
    headers = ("Dataset", "Filename", "Size (MiB)", "Status", "Note")
    rows = [
        (
            it.dataset,
            it.filename,
            format_size_mib(it.size_bytes),
            it.status,
            it.note,
        )
        for it in items
    ]
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))

    sep = "-+-".join("-" * w for w in widths)
    fmt = " | ".join(f"{{:<{w}}}" if i != 2 else f"{{:>{w}}}" for i, w in enumerate(widths))

    print()
    print(fmt.format(*headers))
    print(sep)
    for row in rows:
        print(fmt.format(*row))
    print(sep)

    # Subtotals per dataset for ready items.
    subtotals: Dict[str, int] = {}
    counts: Dict[str, int] = {}
    unknown_count = 0
    skipped_count = 0
    error_count = 0
    total_bytes = 0

    for it in items:
        if it.status == "ready":
            counts[it.dataset] = counts.get(it.dataset, 0) + 1
            if it.size_bytes is not None:
                subtotals[it.dataset] = subtotals.get(it.dataset, 0) + it.size_bytes
                total_bytes += it.size_bytes
            else:
                unknown_count += 1
        elif it.status.startswith("skip_"):
            skipped_count += 1
        else:
            error_count += 1

    print("\nSubtotals (downloadable files):")
    for ds in sorted(counts.keys()):
        b = subtotals.get(ds, 0)
        print(f"  {ds:<16} {counts[ds]:>3} files  {b / 1e9:>8.3f} GB  ({b / ONE_GIB:>8.3f} GiB)")

    print()
    print(f"Total expected download: {total_bytes / 1e9:.3f} GB ({total_bytes / ONE_GIB:.3f} GiB) across {sum(counts.values())} files")
    if unknown_count:
        print(f"Files with unknown size: {unknown_count}")
    if skipped_count:
        print(f"Skipped (soft-404 / size-cap): {skipped_count}")
    if error_count:
        print(f"Errors: {error_count}")
    print()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Resumable NASA data downloader for PRISM-Faustini.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Download all datasets (pgda + lola + diviner).",
    )
    parser.add_argument(
        "--pgda",
        action="store_true",
        help="Download PGDA Product 78 LM7 (Faustini Rim A, 5 m/px).",
    )
    parser.add_argument(
        "--lola",
        action="store_true",
        help="Download PDS LOLA South Polar gridded DEMs (85S 10 m, 80S 20 m).",
    )
    parser.add_argument(
        "--diviner",
        action="store_true",
        help="Download PDS LRO Diviner South Polar PRP and seasonal GDR L3 TBOL.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve URLs, probe sizes via HEAD/Range, print summary table, download nothing.",
    )
    parser.add_argument(
        "--include-clones",
        action="store_true",
        help="Include PGDA LM7 100 Monte Carlo clone GeoTIFFs (default: False).",
    )
    parser.add_argument(
        "--max-diviner-gdr",
        type=int,
        default=4,
        help="Number of representative seasonal Diviner GDR L3 pols TBOL sets to download (default: 4).",
    )
    parser.add_argument(
        "--allow-large-diviner",
        action="store_true",
        help="Disable the 1 GB per-file cap on dynamically discovered Diviner files (default: False).",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    configure_logging()
    parser = build_parser()
    args = parser.parse_args(argv)

    run_pgda = args.all or args.pgda
    run_lola = args.all or args.lola
    run_diviner = args.all or args.diviner

    if not (run_pgda or run_lola or run_diviner):
        parser.print_help(sys.stderr)
        print(
            "\nError: select at least one dataset flag (--all, --pgda, --lola, or --diviner).",
            file=sys.stderr,
        )
        return 2

    if args.max_diviner_gdr < 0:
        print("Error: --max-diviner-gdr must be >= 0.", file=sys.stderr)
        return 2

    session = make_session()
    items: List[DownloadItem] = []

    try:
        if run_pgda:
            items.extend(discover_pgda(session, include_clones=args.include_clones))
        if run_lola:
            items.extend(discover_lola())
        if run_diviner:
            items.extend(discover_diviner_prp(session))
            items.extend(discover_diviner_gdr_l3(session, max_diviner_gdr=args.max_diviner_gdr))
    except Exception as exc:
        LOG.error("Discovery failed: %s", exc)
        return 1

    if not items:
        LOG.warning("No candidate files discovered.")
        return 0

    if args.dry_run:
        LOG.info("Dry-run: probing %d candidate files (no downloads)...", len(items))
        for item in tqdm(items, desc="Probing URLs", unit="file", dynamic_ncols=True):
            probe_remote(session, item, allow_large_diviner=args.allow_large_diviner)
        print_dry_run_report(items)
        has_errors = any(it.status == "error" for it in items)
        return 1 if has_errors else 0

    downloaded = 0
    existed = 0
    skipped = 0
    failed = 0

    for idx, item in enumerate(items, start=1):
        LOG.info("[%d/%d] %s / %s", idx, len(items), item.dataset, item.filename)
        download_item(session, item, allow_large_diviner=args.allow_large_diviner)
        if item.status == "downloaded":
            downloaded += 1
        elif item.status == "exists":
            existed += 1
        elif item.status.startswith("skip_"):
            skipped += 1
        else:
            failed += 1

    LOG.info(
        "Summary: %d downloaded, %d already existed (verified), %d skipped, %d failed. Manifest: %s",
        downloaded,
        existed,
        skipped,
        failed,
        MANIFEST_PATH,
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
