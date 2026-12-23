from __future__ import annotations

import base64
import importlib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from verified_discounts import load_shared_snapshot, render_client, render_coverage, action_rows


APP_DIR = Path(__file__).resolve().parent
LOCAL_DATA_DIR = APP_DIR / "data" / "processed"
MASCOT_PATH = APP_DIR / "assets" / "assistant_mascot.png"


st.set_page_config(
    page_title="Consulta Trade Spend",
    page_icon="%",
    layout="centered",
)

st.markdown(
    """
    <style>
    .block-container {
        max-width: 680px;
        padding-top: 1.4rem;
        padding-left: 0.9rem;
        padding-right: 0.9rem;
    }
    h1 {
        font-size: 1.9rem !important;
        margin-bottom: 0.25rem;
    }
    div[data-testid="stTextInput"] input {
        font-size: 1.3rem;
        min-height: 3rem;
    }
    div[data-testid="stFormSubmitButton"] button {
        min-height: 3rem;
        font-size: 1.05rem;
        font-weight: 700;
    }
    .assistant-hero {
        display: flex;
        gap: 14px;
        align-items: center;
        border: 1px solid rgba(120, 120, 120, 0.22);
        border-radius: 8px;
        padding: 14px;
        margin: 10px 0 18px;
        background: linear-gradient(135deg, rgba(18, 119, 192, 0.16), rgba(41, 171, 135, 0.14));
    }
    .mascot-img {
        width: 74px;
        min-width: 74px;
        height: 74px;
        border-radius: 50%;
        object-fit: cover;
        object-position: 50% 19%;
        background: #1277c0;
        box-shadow: 0 8px 18px rgba(18, 119, 192, 0.24);
    }
    .hero-copy {
        min-width: 0;
    }
    .hero-copy strong {
        display: block;
        font-size: 1.08rem;
        margin-bottom: 4px;
    }
    .client-card {
        border: 1px solid rgba(120, 120, 120, 0.24);
        border-radius: 8px;
        padding: 16px;
        margin: 12px 0;
        background: rgba(120, 120, 120, 0.08);
    }
    .client-name {
        font-size: 1.2rem;
        font-weight: 700;
        margin-bottom: 6px;
    }
    .muted {
        opacity: 0.78;
        font-size: 0.95rem;
    }
    .discount-card {
        border: 1px solid rgba(120, 120, 120, 0.24);
        border-radius: 8px;
        padding: 16px;
        margin: 12px 0;
        background: rgba(120, 120, 120, 0.06);
    }
    .discount-title {
        font-size: 1rem;
        font-weight: 700;
        margin-bottom: 4px;
    }
    .discount-pct {
        font-size: 2.1rem;
        font-weight: 800;
        line-height: 1.1;
    }
    .answer {
        font-size: 1.05rem;
        line-height: 1.45;
        margin-top: 8px;
    }
    @media (max-width: 520px) {
        .assistant-hero {
            align-items: flex-start;
        }
        .mascot-img {
            width: 62px;
            min-width: 62px;
            height: 62px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def image_data_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@st.cache_data(ttl=300)
def verified_snapshot():
    return load_shared_snapshot()

@st.cache_data(ttl=300)
def verified_data():
    snap=verified_snapshot()
    return pd.DataFrame(list(action_rows(snap))), pd.DataFrame(snap["actions"])

if st.session_state.get("client_view") == "assistant":
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))
    import assistant_page
    import assistant_service

    st.session_state["assistant_discount_loader"] = verified_data
    importlib.reload(assistant_service)
    importlib.reload(assistant_page)
    try:
        render_coverage(st,verified_snapshot())
    except (OSError,ValueError):
        st.warning("Los descuentos verificados no están disponibles; las consultas de compras siguen activas.")
    assistant_page.render_assistant()
    st.stop()

st.title("Consulta Trade Spend")
if st.button("Consultar compradores y no compradores", use_container_width=True, type="primary"):
    st.session_state["client_view"] = "assistant"
    st.rerun()


try:
    snapshot=verified_snapshot()
except (OSError, ValueError) as exc:
    st.error("No se pudo cargar un relevamiento válido de Chess.")
    st.stop()
st.caption(f"Actualizado: {snapshot['as_of']} · Chess ERP")
render_coverage(st,snapshot)
mascot_src = image_data_uri(MASCOT_PATH)
st.markdown(
    f"""
    <div class="assistant-hero">
        <img class="mascot-img" src="{mascot_src}" alt="Asistente de descuentos">
        <div class="hero-copy">
            <strong>Asistente de descuentos</strong>
            <div class="muted">Buscá por código o nombre de fantasía para consultar acciones, mínimos y escalas de descuentos.</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
with st.form("client_lookup", clear_on_submit=False):
    query=st.text_input("Código o nombre de fantasía",placeholder="Ej: 3992 u ORIENTE")
    st.form_submit_button("Consultar",use_container_width=True)
render_client(st,snapshot,query)
