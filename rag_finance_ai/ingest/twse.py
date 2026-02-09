# rag_finance_ai/ingest/twse.py
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

# 正確 TWSE OpenAPI
TWSE_URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"

ENDPOINT_NAME = "eod_stock_day_all"

DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 2
DEFAULT_BACKOFF_SEC = 1.0


@dataclass
class HttpDiag:
    request_url: str
    status: int
    final_url: str
    content_type: str
    content_len: int
    sha256: str
    headers_subset: Dict[str, str]
    redirect_location: str


def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _subset_headers(h: Dict[str, str]) -> Dict[str, str]:
    keys = ["Server", "Date", "Content-Type", "Cache-Control", "Location"]
    out: Dict[str, str] = {}
    for k in keys:
        if k in h:
            out[k] = h[k]
    return out


def _is_json_content_type(ct: str) -> bool:
    ct = (ct or "").lower()
    return ("application/json" in ct) or ct.endswith("+json")


def _preview_text(content: bytes, limit: int = 800) -> str:
    if not content:
        return ""
    return content.decode("utf-8", errors="replace")[:limit]


def _save_raw(path: Path, content: bytes) -> None:
    _ensure_dir(path.parent)
    path.write_bytes(content)


def _json_load_bytes(content: bytes) -> Any:
    # allow UTF-8 BOM
    content2 = content.lstrip(b"\xef\xbb\xbf")
    return json.loads(content2.decode("utf-8", errors="strict"))


def _http_get(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff_sec: float = DEFAULT_BACKOFF_SEC,
) -> Tuple[requests.Response, HttpDiag]:
    params = params or {}
    headers = {
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "finance-rag-ai/1.0 (+requests)",
    }

    last_exc: Optional[Exception] = None
    for i in range(1, retries + 1):
        try:
            r = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=timeout,
                allow_redirects=False,  # TWSE 通常不需要，但保險
            )
            content = r.content or b""
            diag = HttpDiag(
                request_url=url,
                status=r.status_code,
                final_url=r.url,
                content_type=r.headers.get("Content-Type", ""),
                content_len=len(content),
                sha256=_sha256(content),
                headers_subset=_subset_headers(dict(r.headers)),
                redirect_location=r.headers.get("Location", ""),
            )
            return r, diag
        except Exception as e:
            last_exc = e
            if i < retries:
                time.sleep(backoff_sec * i)

    raise RuntimeError(f"[TWSE] HTTP GET failed after retries={retries}: {last_exc}") from last_exc


def ingest_all(d: date, outdir: str, enable: bool = True) -> None:
    if not enable:
        logger.info("[TWSE] ingest_all skipped because enable=False")
        return

    outdir_p = Path(outdir)
    day_str = d.strftime("%Y%m%d")

    raw_dir = outdir_p / "raw" / day_str / "twse"
    json_dir = outdir_p / "json" / day_str / "twse"
    _ensure_dir(raw_dir)
    _ensure_dir(json_dir)

    saved_nonjson = raw_dir / f"{ENDPOINT_NAME}.nonjson.txt"
    saved_raw_json = raw_dir / f"{ENDPOINT_NAME}.json"
    saved_pretty_json = json_dir / f"{ENDPOINT_NAME}.json"

    r, diag = _http_get(TWSE_URL, params={})

    logger.info(
        "[TWSE][HTTP] status=%s url=%s final_url=%s content_type=%s content_len=%s sha256=%s location=%s",
        diag.status,
        diag.request_url,
        diag.final_url,
        diag.content_type,
        diag.content_len,
        diag.sha256,
        diag.redirect_location,
    )

    content = r.content or b""

    # redirect
    if diag.status in (301, 302, 303, 307, 308):
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TWSE] Redirect detected",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Location: {diag.redirect_location}",
                    f"Content-Type: {diag.content_type}",
                    f"Headers(subset): {diag.headers_subset}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        )

    # non-200
    if diag.status != 200:
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TWSE] HTTP status not OK",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Content-Type: {diag.content_type}",
                    f"Headers(subset): {diag.headers_subset}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        )

    # content-type gate
    if not _is_json_content_type(diag.content_type):
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TWSE] Response is NOT JSON",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Content-Type: {diag.content_type}",
                    f"Headers(subset): {diag.headers_subset}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        )

    # parse JSON
    try:
        data = _json_load_bytes(content)
    except Exception as e:
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TWSE] JSON decode failed",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Content-Type: {diag.content_type}",
                    f"DecodeError: {repr(e)}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        ) from e

    # save raw + pretty
    _save_raw(saved_raw_json, content)
    saved_pretty_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    logger.info("[TWSE] saved raw_json=%s pretty_json=%s", str(saved_raw_json), str(saved_pretty_json))