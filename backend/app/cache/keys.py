"""Structured Redis cache keys."""

from hashlib import sha256


def ohlcv_key(provider: str, yahoo_symbol: str, start: str, end: str) -> str:
    return f"ohlcv:{provider}:{yahoo_symbol}:{start}:{end}"


def meta_key(yahoo_symbol: str) -> str:
    return f"meta:{yahoo_symbol}"


def indicator_key(yahoo_symbol: str, spec_hash: str) -> str:
    return f"ind:{yahoo_symbol}:{spec_hash}"


def news_digest_key(ticker: str, bucket: str) -> str:
    return f"news:{ticker}:{bucket}"


def sentiment_key(text_hash: str) -> str:
    return f"sent:{text_hash}"


def hash_text(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()[:32]
