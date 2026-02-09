from __future__ import annotations

import time
import logging
import requests

log = logging.getLogger("finance_rag_ai.http")


def get_with_retry(
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
    timeout: int = 30,
    retries: int = 3,
    backoff: float = 2.0,
):
    last_err = None

    for i in range(1, retries + 1):
        try:
            log.info(
                "[HTTP] GET try=%d url=%s params=%s",
                i,
                url,
                params,
            )

            r = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=timeout,
                allow_redirects=True,
            )

            # ⭐⭐⭐ 關鍵：永遠先打 HTTP 回應摘要 ⭐⭐⭐
            log.info(
                "[HTTP] RESP status=%s url=%s final_url=%s content_type=%s content_len=%s",
                r.status_code,
                url,
                r.url,
                r.headers.get("Content-Type"),
                len(r.content) if r.content is not None else None,
            )

            # 若非 2xx，直接丟例外（但先打 body）
            if not (200 <= r.status_code < 300):
                body_preview = (r.text or "")[:500]
                log.error(
                    "[HTTP] NON-2XX status=%s url=%s body_preview=%r",
                    r.status_code,
                    r.url,
                    body_preview,
                )
                r.raise_for_status()

            return r

        except Exception as e:
            last_err = e
            log.exception(
                "[HTTP] ERROR try=%d url=%s err=%s",
                i,
                url,
                repr(e),
            )
            if i < retries:
                time.sleep(backoff * i)

    raise RuntimeError(f"GET failed after retries: {url}") from last_err