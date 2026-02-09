# rag_finance_ai/ingest/tpex.py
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

# ============================================================
# TPEX Official OpenAPI (OAS3)
# - Swagger UI: https://www.tpex.org.tw/openapi/
# - Base URL in swagger servers: https://www.tpex.org.tw/openapi/v1
# - Mainboard closing quotes endpoint: /tpex_mainboard_quotes
# ============================================================

TPEX_BASE_URL = "https://www.tpex.org.tw/openapi/v1"

# 版本2：正確端點（上櫃股票收盤行情）
DEFAULT_ENDPOINT_PATH = "/tpex_mainboard_quotes"
ENDPOINT_NAME = "tpex_mainboard_quotes"

# 允許用環境變數覆蓋端點（方便你做 A/B 或切換 daily_close）
# 例如：
#   set TPEX_ENDPOINT_PATH=/tpex_mainboard_daily_close_quotes
ENV_ENDPOINT_PATH = "TPEX_ENDPOINT_PATH"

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
    """
    核心防呆：
    - allow_redirects=False：不跟 redirect，避免被導回首頁 HTML 卻誤判成功
    - 先收集 diag（status/final_url/content-type/sha256/location）
    """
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
                allow_redirects=False,  # <<< critical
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

    raise RuntimeError(f"[TPEX] HTTP GET failed after retries={retries}: {last_exc}") from last_exc


def ingest_all(d: date, outdir: str, enable: bool = True) -> None:
    """
    run_daily.py 會呼叫這支：
      tpex.ingest_all(d, outdir, enable=enable)

    輸出路徑：
      out/raw/YYYYMMDD/tpex/{ENDPOINT_NAME}.json                 (raw bytes)
      out/json/YYYYMMDD/tpex/{ENDPOINT_NAME}.json                (pretty JSON)
      out/raw/YYYYMMDD/tpex/{ENDPOINT_NAME}.nonjson.txt          (若非 JSON)
    """
    if not enable:
        logger.info("[TPEX] ingest_all skipped because enable=False")
        return

    # === output dirs
    outdir_p = Path(outdir)
    day_str = d.strftime("%Y%m%d")
    raw_dir = outdir_p / "raw" / day_str / "tpex"
    json_dir = outdir_p / "json" / day_str / "tpex"
    _ensure_dir(raw_dir)
    _ensure_dir(json_dir)

    # === endpoint selection
    endpoint_path = os.getenv(ENV_ENDPOINT_PATH, DEFAULT_ENDPOINT_PATH).strip()
    if not endpoint_path.startswith("/"):
        endpoint_path = "/" + endpoint_path
    url = f"{TPEX_BASE_URL}{endpoint_path}"

    # === output files
    saved_nonjson = raw_dir / f"{ENDPOINT_NAME}.nonjson.txt"
    saved_raw_json = raw_dir / f"{ENDPOINT_NAME}.json"
    saved_pretty_json = json_dir / f"{ENDPOINT_NAME}.json"

    # === request
    r, diag = _http_get(url, params={})

    logger.info(
        "[TPEX][HTTP] status=%s url=%s final_url=%s content_type=%s content_len=%s sha256=%s location=%s",
        diag.status,
        diag.request_url,
        diag.final_url,
        diag.content_type,
        diag.content_len,
        diag.sha256,
        diag.redirect_location,
    )

    content = r.content or b""

    # 1) redirect => dump + raise
    if diag.status in (301, 302, 303, 307, 308):
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TPEX] Redirect detected (endpoint wrong or blocked)",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Location: {diag.redirect_location}",
                    f"Content-Type: {diag.content_type}",
                    f"Content-Len: {diag.content_len}",
                    f"SHA256: {diag.sha256}",
                    f"Headers(subset): {diag.headers_subset}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        )

    # 2) non-200 => dump + raise
    if diag.status != 200:
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TPEX] HTTP status not OK",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Content-Type: {diag.content_type}",
                    f"Content-Len: {diag.content_len}",
                    f"SHA256: {diag.sha256}",
                    f"Headers(subset): {diag.headers_subset}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        )

    # 3) content-type gate => not JSON => dump + raise
    if not _is_json_content_type(diag.content_type):
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TPEX] Response is NOT JSON (do not call r.json())",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Content-Type: {diag.content_type}",
                    f"Content-Len: {diag.content_len}",
                    f"SHA256: {diag.sha256}",
                    f"Headers(subset): {diag.headers_subset}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        )

    # 4) parse JSON (bytes) => fail => dump + raise
    try:
        data = _json_load_bytes(content)
    except Exception as e:
        _save_raw(saved_nonjson, content)
        raise RuntimeError(
            "\n".join(
                [
                    "[TPEX] JSON decode failed (bytes decode/json.loads)",
                    f"EndpointName: {ENDPOINT_NAME}",
                    f"RequestURL: {diag.request_url}",
                    f"FinalURL: {diag.final_url}",
                    f"Status: {diag.status}",
                    f"Content-Type: {diag.content_type}",
                    f"Content-Len: {diag.content_len}",
                    f"SHA256: {diag.sha256}",
                    f"Headers(subset): {diag.headers_subset}",
                    f"DecodeError: {repr(e)}",
                    "Body preview (first 800 chars):",
                    _preview_text(content),
                    f"SavedRaw: {str(saved_nonjson)}",
                ]
            )
        ) from e

    # 5) save raw + pretty
    _save_raw(saved_raw_json, content)
    saved_pretty_json.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    logger.info("[TPEX] saved raw_json=%s pretty_json=%s", str(saved_raw_json), str(saved_pretty_json))