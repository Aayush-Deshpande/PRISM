#!/usr/bin/env python3
"""Fast, polite, crash-safe multi-stream HTTP Range finisher for PRISM-Faustini NASA PDS files.

Resumes existing `.part` prefix bytes cleanly without discarding progress, downloads the remaining
tail in fixed 4 MiB chunks across up to `--workers` (default 8) parallel Range requests, verifies
exact byte size against Content-Length, computes SHA-256, and updates `data/manifest.json` atomically.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Any

import requests
from tqdm import tqdm

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_LOCK = threading.Lock()

# Exact verified URLs from live reconnaissance & 01_download_nasa_data.py dry-run
DIVINER_GDR_BASE = (
    "https://pds-geosciences.wustl.edu/lro/urn-nasa-pds-lro_diviner_derived1/"
    "data_derived_gdr_l3/2016/polar/img/"
)
DIVINER_GDR_SETS = [
    "dgdr_tbol_avg_pols_20160111d_240_img",
    "dgdr_tbol_avg_pols_20160416n_240_img",
    "dgdr_tbol_avg_pols_20160623n_240_img",
    "dgdr_tbol_avg_pols_20160926d_240_img",
]

DIVINER_PRP_BASE = (
    "https://pds-geosciences.wustl.edu/lro/urn-nasa-pds-lro_diviner_derived1/data_derived_prp/"
)


def build_targets() -> list[dict[str, str]]:
    items: list[dict[str, str]] = [
        {
            "dataset": "lola_pds",
            "filename": "ldem_80s_20m.img",
            "url": "https://pds-geosciences.wustl.edu/lro/lro-l-lola-3-rdr-v1/lrolol_1xxx/data/lola_gdr/polar/img/ldem_80s_20m.img",
            "rel_path": "data/raw/lola_pds/ldem_80s_20m.img",
        },
        {
            "dataset": "diviner_prp",
            "filename": "dlre_prp_south.lbl",
            "url": DIVINER_PRP_BASE + "dlre_prp_south.lbl",
            "rel_path": "data/raw/diviner_pds/prp/dlre_prp_south.lbl",
        },
        {
            "dataset": "diviner_prp",
            "filename": "dlre_prp_south.xml",
            "url": DIVINER_PRP_BASE + "dlre_prp_south.xml",
            "rel_path": "data/raw/diviner_pds/prp/dlre_prp_south.xml",
        },
        {
            "dataset": "diviner_prp",
            "filename": "dlre_prp_south.tab",
            "url": DIVINER_PRP_BASE + "dlre_prp_south.tab",
            "rel_path": "data/raw/diviner_pds/prp/dlre_prp_south.tab",
        },
    ]
    for stem in DIVINER_GDR_SETS:
        for ext in (".lbl", ".xml", ".img"):
            fname = stem + ext
            items.append(
                {
                    "dataset": "diviner_gdr_l3",
                    "filename": fname,
                    "url": DIVINER_GDR_BASE + fname,
                    "rel_path": f"data/raw/diviner_pds/gdr_l3/{fname}",
                }
            )
    return items


def head_size(url: str) -> int:
    r = requests.head(url, allow_redirects=True, timeout=30, headers={"Accept-Encoding": "identity"})
    if r.status_code == 200 and r.headers.get("Content-Length"):
        return int(r.headers["Content-Length"])
    # Fallback 1-byte Range GET
    r2 = requests.get(
        url,
        allow_redirects=True,
        timeout=30,
        headers={"Range": "bytes=0-0", "Accept-Encoding": "identity"},
    )
    cr = r2.headers.get("Content-Range", "")
    if "/" in cr:
        return int(cr.rsplit("/", 1)[1])
    raise RuntimeError(f"Could not determine Content-Length for {url} (HEAD={r.status_code}, GET={r2.status_code})")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def update_manifest(manifest_path: Path, entry: dict[str, Any]) -> None:
    with MANIFEST_LOCK:
        if manifest_path.exists():
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            data = {"schema_version": 1, "updated_utc": "", "files": []}
        by_key = {f["local_path"].replace("\\", "/"): f for f in data.get("files", [])}
        norm_key = entry["local_path"].replace("\\", "/")
        entry["local_path"] = norm_key
        by_key[norm_key] = entry
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
        out = {
            "schema_version": 1,
            "updated_utc": now,
            "files": [by_key[k] for k in sorted(by_key)],
        }
        tmp = manifest_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(out, indent=2), encoding="utf-8")
        os.replace(tmp, manifest_path)


def download_chunk(
    url: str, start: int, end: int, chunk_path: Path, expected_len: int, pbar: tqdm, lock: threading.Lock
) -> None:
    if chunk_path.exists() and chunk_path.stat().st_size == expected_len:
        with lock:
            pbar.update(expected_len)
        return

    tmp_path = chunk_path.with_suffix(chunk_path.suffix + ".tmp")
    for attempt in range(1, 8):
        downloaded = 0
        try:
            headers = {
                "Range": f"bytes={start}-{end}",
                "Accept-Encoding": "identity",
                "User-Agent": "Mozilla/5.0 PRISM-Faustini/1.0",
            }
            with requests.get(url, stream=True, headers=headers, timeout=(30, 90)) as r:
                if r.status_code not in (206, 200):
                    raise RuntimeError(f"HTTP {r.status_code} for bytes {start}-{end}")
                ctype = (r.headers.get("Content-Type") or "").lower()
                if "text/html" in ctype:
                    raise RuntimeError(f"Unexpected HTML Content-Type={ctype}")
                with tmp_path.open("wb") as fh:
                    for buf in r.iter_content(chunk_size=128 * 1024):
                        if buf:
                            fh.write(buf)
                            downloaded += len(buf)
                            with lock:
                                pbar.update(len(buf))
            if downloaded != expected_len:
                raise RuntimeError(f"Chunk short read: got {downloaded}, expected {expected_len}")
            os.replace(tmp_path, chunk_path)
            return
        except Exception as exc:
            # Roll back progress bar for failed attempt so ETA stays honest
            if downloaded > 0:
                with lock:
                    pbar.update(-downloaded)
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            if attempt == 7:
                raise RuntimeError(f"Chunk {start}-{end} failed after 7 attempts: {exc}") from exc
            time.sleep(min(2 ** attempt, 20))


def download_parallel_file(
    item: dict[str, str], root: Path, manifest_path: Path, workers: int, chunk_mib: int
) -> None:
    dest = root / item["rel_path"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    expected = head_size(item["url"])

    if dest.exists() and dest.stat().st_size == expected:
        print(f"[SKIP] {item['filename']} already complete ({expected:,} B)", flush=True)
        digest = sha256_file(dest)
        update_manifest(
            manifest_path,
            {
                "dataset": item["dataset"],
                "filename": item["filename"],
                "source_url": item["url"],
                "local_path": item["rel_path"],
                "size_bytes": expected,
                "sha256": digest,
                "downloaded_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            },
        )
        return

    part = dest.with_suffix(dest.suffix + ".part")
    chunk_dir = dest.with_name(dest.name + ".chunks")
    meta_path = chunk_dir / "_prefix.json"

    # Determine prefix offset from any existing `.part` file (locked once in _prefix.json)
    if meta_path.exists():
        prefix_offset = int(json.loads(meta_path.read_text(encoding="utf-8"))["prefix_offset"])
        if not part.exists() or part.stat().st_size != prefix_offset:
            raise RuntimeError(
                f"Prefix mismatch for {item['filename']}: _prefix.json={prefix_offset}, part={part.stat().st_size if part.exists() else None}"
            )
    else:
        prefix_offset = part.stat().st_size if part.exists() else 0
        if prefix_offset > expected:
            print(f"[WARN] Existing .part larger than Content-Length; resetting {item['filename']}", flush=True)
            part.unlink()
            prefix_offset = 0
        chunk_dir.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps({"prefix_offset": prefix_offset, "expected": expected}), encoding="utf-8")

    # Small files (< 1 MiB) or tiny remainder -> single direct chunk
    chunk_bytes = chunk_mib * 1024 * 1024
    tasks: list[tuple[int, int, Path, int]] = []
    pos = prefix_offset
    idx = 0
    while pos < expected:
        end = min(pos + chunk_bytes - 1, expected - 1)
        length = end - pos + 1
        cpath = chunk_dir / f"chunk_{idx:05d}.bin"
        tasks.append((pos, end, cpath, length))
        pos = end + 1
        idx += 1

    t0 = time.monotonic()
    n_workers = min(workers, max(1, len(tasks)))
    print(
        f"[START] {item['dataset']}/{item['filename']} | total={expected/1e6:.2f} MB | "
        f"resume_prefix={prefix_offset/1e6:.2f} MB | remaining={(expected-prefix_offset)/1e6:.2f} MB | "
        f"chunks={len(tasks)} | workers={n_workers}",
        flush=True,
    )
    lock = threading.Lock()
    with tqdm(
        total=expected,
        initial=prefix_offset,
        unit="B",
        unit_scale=True,
        unit_divisor=1024,
        desc=f"{item['dataset']}/{item['filename']}",
        mininterval=3.0,
    ) as pbar:
        with concurrent.futures.ThreadPoolExecutor(max_workers=n_workers) as ex:
            futs = [
                ex.submit(download_chunk, item["url"], s, e, cp, ln, pbar, lock)
                for s, e, cp, ln in tasks
            ]
            for fut in concurrent.futures.as_completed(futs):
                fut.result()

    # Stitch chunks cleanly onto `.part` in strict sequential order
    print(f"[MERGE] Assembling {len(tasks)} chunks -> {dest.name} ...", flush=True)
    mode = "ab" if prefix_offset > 0 and part.exists() else "wb"
    with part.open(mode) as out_fh:
        for _, _, cp, ln in tasks:
            if not cp.exists() or cp.stat().st_size != ln:
                raise RuntimeError(f"Missing/corrupt chunk {cp}")
            with cp.open("rb") as in_fh:
                shutil.copyfileobj(in_fh, out_fh, length=8 * 1024 * 1024)

    actual = part.stat().st_size
    if actual != expected:
        raise RuntimeError(f"Final size mismatch for {item['filename']}: got {actual}, expected {expected}")

    os.replace(part, dest)
    shutil.rmtree(chunk_dir, ignore_errors=True)

    digest = sha256_file(dest)
    dt = max(time.monotonic() - t0, 1e-3)
    rate_mbs = ((expected - prefix_offset) / (1024 * 1024)) / dt
    update_manifest(
        manifest_path,
        {
            "dataset": item["dataset"],
            "filename": item["filename"],
            "source_url": item["url"],
            "local_path": item["rel_path"],
            "size_bytes": expected,
            "sha256": digest,
            "downloaded_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        },
    )
    print(
        f"[DONE] {item['filename']} ({expected:,} B, avg={rate_mbs:.2f} MiB/s, sha256={digest})",
        flush=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-stream HTTP Range finisher for NASA PDS files.")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--chunk-mib", type=int, default=4)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    manifest_path = root / "data" / "manifest.json"
    t_all = time.monotonic()
    for item in build_targets():
        download_parallel_file(item, root, manifest_path, workers=args.workers, chunk_mib=args.chunk_mib)

    print(f"\n[ALL DONE] Completed all remaining NASA PDS files in {(time.monotonic()-t_all)/60:.1f} min.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

