from app.agents.router import heuristic_plan


def test_router_extracts_ticker_and_sma():
    p = heuristic_plan("Compare SMA 20 and SMA 50 for VCB last 3 months")
    assert "VCB" in p.tickers
    assert p.needs_market is True
    kinds = [x.kind for x in p.indicators]
    assert len([k for k in kinds if k.value == "sma"]) >= 1


def test_news_only_skips_market():
    p = heuristic_plan("tin tức và sentiment cổ phiếu HPG")
    assert p.needs_news is True
    assert p.needs_market is False
