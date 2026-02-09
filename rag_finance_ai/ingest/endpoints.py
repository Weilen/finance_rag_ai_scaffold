from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class Endpoint:
    name: str
    domain: str          # eod / valuation / ...
    url: str
    params: dict
    parser: str          # eod / valuation / ...
    enabled: bool = True


def build_twse_endpoints(d: date, enable: Optional[dict[str, bool]] = None) -> list[Endpoint]:
    """
    TWSE OpenAPI base: https://openapi.twse.com.tw/v1  (OAS2)
    以「最穩」為原則：STOCK_DAY_ALL 不強依賴 date 參數。
    """
    enable = enable or {}
    base = "https://openapi.twse.com.tw/v1"

    eps: list[Endpoint] = [
        Endpoint(
            name="eod_stock_day_all",
            domain="eod",
            url=f"{base}/exchangeReport/STOCK_DAY_ALL",
            params={},              # <= 改：不帶 date，最穩
            parser="eod",
            enabled=enable.get("eod", True),
        ),
        Endpoint(
            name="valuation_bwibbu_all",
            domain="valuation",
            url=f"{base}/exchangeReport/BWIBBU_ALL",
            params={},              # <= 多數情況也可直接拿最新
            parser="valuation",
            enabled=enable.get("valuation", False),
        ),
    ]
    return [e for e in eps if e.enabled]


def build_tpex_endpoints(d: date, enable: Optional[dict[str, bool]] = None) -> list[Endpoint]:
    """
    TPEx OpenAPI 入口在 https://www.tpex.org.tw/openapi/ (OAS3/swagger.json)
    這裡採用可解析的 host：www.tpex.org.tw
    """
    enable = enable or {}

    # 重要：不要用 openapi.tpex.org.tw（你的環境 DNS 不存在）
    base = "https://www.tpex.org.tw/openapi/v1"

    eps: list[Endpoint] = [
        Endpoint(
            name="eod_stock_day_all",
            domain="eod",
            url=f"{base}/exchangeReport/STOCK_DAY_ALL",
            params={},              # <= 先不帶 date，避免參數不支援
            parser="eod",
            enabled=enable.get("eod", True),
        ),
        # 估值（如果 TPEx 有對應端點再開）
        Endpoint(
            name="valuation_bwibbu_all",
            domain="valuation",
            url=f"{base}/exchangeReport/BWIBBU_ALL",
            params={},
            parser="valuation",
            enabled=enable.get("valuation", False),
        ),
    ]
    return [e for e in eps if e.enabled]
