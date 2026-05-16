"""Streamlit client for the FinIntel API."""

from __future__ import annotations

import os
import re
from typing import Any

import httpx
import streamlit as st

API_BASE = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")


def extract_ticker(data: dict[str, Any]) -> str:
    facts = data.get("facts") or {}
    analysis = data.get("analysis") or {}
    advisory = analysis.get("advisory") or {}

    ticker = facts.get("ticker") or facts.get("symbol")
    if ticker:
        return str(ticker)

    advisory_facts = advisory.get("facts") or []
    for item in advisory_facts:
        match = re.search(r"ticker symbol is\s+([A-Z]{2,5})", str(item), re.IGNORECASE)
        if match:
            return match.group(1).upper()

    return "-"


def format_cache(cache: Any) -> str:
    if not isinstance(cache, dict):
        return "-"

    hits = cache.get("hits") or []
    misses = cache.get("misses") or []

    return f"{len(hits)} hit / {len(misses)} miss"


def render_list(title: str, items: list[Any]) -> None:
    if not items:
        return

    with st.container(border=True):
        st.subheader(title)
        for item in items:
            st.markdown(f"- {item}")


def render_key_value_block(title: str, values: dict[str, Any]) -> None:
    if not values:
        return

    with st.container(border=True):
        st.subheader(title)

        for key, value in values.items():
            if value is None:
                continue

            label = key.replace("_", " ").title()

            if isinstance(value, list):
                st.markdown(f"**{label}**")
                for item in value:
                    st.markdown(f"- {item}")
            elif isinstance(value, dict):
                st.markdown(f"**{label}**")
                for sub_key, sub_value in value.items():
                    sub_label = sub_key.replace("_", " ").title()
                    st.markdown(f"- **{sub_label}:** {sub_value}")
            else:
                st.markdown(f"**{label}:** {value}")


st.set_page_config(
    page_title="VN FinIntel",
    page_icon="📈",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        max-width: 1180px;
    }

    .app-header {
        padding: 1.25rem 1.5rem;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        background: #ffffff;
        margin-bottom: 1rem;
    }

    .app-title {
        font-size: 1.75rem;
        font-weight: 700;
        color: #111827;
        margin-bottom: 0.25rem;
    }

    .app-caption {
        color: #6b7280;
        font-size: 0.95rem;
    }

    .summary-card {
        padding: 1rem 1.25rem;
        border: 1px solid #dbeafe;
        border-left: 4px solid #2563eb;
        border-radius: 10px;
        background: #eff6ff;
        margin-bottom: 1rem;
    }

    .summary-title {
        font-size: 1rem;
        font-weight: 700;
        color: #111827;
        margin-bottom: 0.5rem;
    }

    .summary-body {
        color: #1f2937;
        line-height: 1.55;
    }

    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
    }

    textarea {
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "session_id" not in st.session_state:
    st.session_state.session_id = None

if "last_response" not in st.session_state:
    st.session_state.last_response = None

st.markdown(
    """
    <div class="app-header">
        <div class="app-title">VN FinIntel</div>
        <div class="app-caption">
            Trợ lý phân tích chứng khoán Việt Nam cho nhà đầu tư cá nhân và tổ chức.
            Nội dung chỉ phục vụ tham khảo, không phải khuyến nghị đầu tư.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.subheader("Thiết lập")
    show_debug = st.toggle("Hiển thị dữ liệu kỹ thuật", value=False)

    st.divider()
    st.caption(f"API: `{API_BASE}`")
    st.caption("Set `API_BASE_URL` khi chạy bằng Docker.")

quick_prompts = [
    "VCB RSI 14 trong 3 tháng gần nhất",
    "Đánh giá triển vọng FPT",
    "Tin tức nhóm ngân hàng hôm nay",
    "So sánh HPG và HSG 6 tháng gần nhất",
]

st.markdown("##### Câu hỏi mẫu")
cols = st.columns(len(quick_prompts))
selected_prompt = None

for col, prompt_text in zip(cols, quick_prompts):
    if col.button(prompt_text, use_container_width=True):
        selected_prompt = prompt_text

question = st.text_area(
    "Nhập câu hỏi phân tích",
    value=selected_prompt or "",
    placeholder="Ví dụ: VCB RSI 14 trong 3 tháng gần nhất, bank sector sentiment, đánh giá triển vọng FPT...",
    height=120,
    label_visibility="collapsed",
)

run = st.button("Phân tích", type="primary", use_container_width=True)

if run:
    if not question.strip():
        st.warning("Vui lòng nhập câu hỏi cần phân tích.")
    else:
        payload = {
            "message": question.strip(),
            "session_id": st.session_state.session_id,
        }

        try:
            with st.status("Đang phân tích dữ liệu thị trường...", expanded=True) as status:
                st.write("Đang gửi câu hỏi tới FinIntel API...")

                with httpx.Client(timeout=120.0) as client:
                    response = client.post(f"{API_BASE}/v1/chat", json=payload)
                    response.raise_for_status()
                    data = response.json()

                st.write("Đang tổng hợp kết quả...")
                st.session_state.session_id = data.get("session_id")
                st.session_state.last_response = data

                status.update(
                    label="Hoàn tất phân tích",
                    state="complete",
                    expanded=False,
                )

        except Exception as exc:
            st.error(f"Request failed: {exc}")

data = st.session_state.last_response

if data:
    facts = data.get("facts") or {}
    analysis = data.get("analysis") or {}
    advisory = analysis.get("advisory") or {}

    st.divider()

    metric_cols = st.columns(4)
    metric_cols[0].metric("Ticker", extract_ticker(data))
    metric_cols[1].metric("Độ trễ", f"{data.get('latency_ms', '-')} ms")
    metric_cols[2].metric("Cache", format_cache(data.get("cache")))
    metric_cols[3].metric("Session", st.session_state.session_id or "-")

    narrative = (
        data.get("answer")
        or data.get("answer_markdown")
        or advisory.get("narrative")
        or analysis.get("summary")
        or analysis.get("conclusion")
        or analysis.get("investment_view")
    )

    if narrative:
        st.markdown(
            f"""
            <div class="summary-card">
                <div class="summary-title">Tóm tắt nhận định</div>
                <div class="summary-body">{narrative}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    advisory_facts = advisory.get("facts") or []
    opinions = advisory.get("opinions") or []
    assumptions = advisory.get("assumptions") or []

    render_list("Dữ liệu chính", advisory_facts)
    render_list("Nhận định", opinions)
    render_list("Giả định & giới hạn", assumptions)

    remaining_analysis = {
        key: value
        for key, value in analysis.items()
        if key != "advisory" and value is not None
    }

    if remaining_analysis:
        render_key_value_block("Thông tin phân tích bổ sung", remaining_analysis)

    remaining_facts = {
        key: value
        for key, value in facts.items()
        if value is not None and not isinstance(value, (dict, list))
    }

    if remaining_facts:
        st.markdown("### Chỉ số nhanh")
        fact_items = list(remaining_facts.items())
        fact_cols = st.columns(min(3, len(fact_items)))

        for idx, (key, value) in enumerate(fact_items):
            label = key.replace("_", " ").title()
            fact_cols[idx % len(fact_cols)].metric(label, value)

    disclaimer = data.get("disclaimer")
    if disclaimer:
        st.info(disclaimer)

    if show_debug:
        with st.expander("Dữ liệu kỹ thuật"):
            st.json(data)
