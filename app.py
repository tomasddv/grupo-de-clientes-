from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st
from verified_discounts import load_shared_snapshot, render_client, render_coverage, action_rows, fold, today


APP_DIR = Path(__file__).resolve().parent
LOCAL_DATA_DIR = APP_DIR / "data" / "processed"


st.set_page_config(
    page_title="Trade Spend",
    page_icon="%",
    layout="wide",
)

st.markdown(
    """
    <style>
    div[data-testid="stDataFrame"] {
        font-size: 17px;
    }
    div[data-testid="stDataFrame"] [role="gridcell"],
    div[data-testid="stDataFrame"] [role="columnheader"] {
        min-height: 42px;
    }
    .discount-card {
        border: 1px solid rgba(120, 120, 120, 0.22);
        border-radius: 8px;
        padding: 18px;
        margin: 10px 0 18px;
        background: rgba(120, 120, 120, 0.08);
    }
    .discount-card h3 {
        margin: 0 0 8px;
    }
    .discount-line {
        font-size: 1.1rem;
        margin: 8px 0;
    }
    .discount-total {
        font-size: 1.45rem;
        font-weight: 700;
    }
    @media (max-width: 720px) {
        .block-container {
            padding-top: 1.25rem;
            padding-left: 0.8rem;
            padding-right: 0.8rem;
        }
        h1 {
            font-size: 1.8rem !important;
        }
        div[data-testid="stDataFrame"] {
            font-size: 15px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def unique_options(df: pd.DataFrame, column: str) -> list[str]:
    if column not in df.columns:
        return []
    values = df[column].dropna().astype(str).str.strip()
    values = values[values.ne("")]
    return sorted(values.unique().tolist())


def apply_filter(df: pd.DataFrame, column: str, selected: list[str]) -> pd.DataFrame:
    if not selected or column not in df.columns:
        return df
    return df[df[column].astype(str).isin(selected)]



@st.cache_data(ttl=300)
def verified_snapshot():
    return load_shared_snapshot()

@st.cache_data(ttl=300)
def current_rows():
    snapshot=verified_snapshot()
    return pd.DataFrame(list(action_rows(snapshot)))

st.title("Trade Spend")
try:
    snapshot=verified_snapshot()
    clients=current_rows()
except (OSError, ValueError):
    st.error("No se pudo cargar un relevamiento válido de Chess.")
    st.stop()
st.caption(f"Fuente: Chess ERP · Relevado el {snapshot['as_of']}")
render_coverage(st,snapshot)
with st.form("client_assistant_form",clear_on_submit=False):
    query=st.text_input("Código o nombre de fantasía", placeholder="Ej: 3992 u ORIENTE")
    st.form_submit_button("Consultar descuento", use_container_width=True)
if query:
    render_client(st,snapshot,query)
st.caption("Los descuentos se muestran por acción, sin sumarlos. Las escalas incluyen sus límites y topes.")
changes=[x for x in snapshot.get("group_changes",[]) if x.get("previous") is not None and (x.get("added",0) or x.get("removed",0))]
if changes:
    with st.expander(f"{len(changes)} grupos con cambios de integrantes frente al 10/11/2026"):
        st.dataframe(pd.DataFrame(changes).rename(columns={"group_id":"Grupo","description":"Descripción","current":"Clientes hoy","previous":"Clientes 10/11","added":"Altas","removed":"Bajas"}),hide_index=True,use_container_width=True)
elif snapshot.get("group_changes"):
    st.caption("Sin cambios de integrantes detectados en los grupos comparables con el 10/11/2026.")
st.caption("Los grupos sin respaldo anterior no se incluyen en la comparación. No se infieren altas/bajas de acciones a partir de la auditoría antigua incompleta.")

if clients.empty:
    st.info("No hay acciones vigentes en el relevamiento a la fecha.")
    st.stop()

# The existing sales assignment source remains available for convenience,
# but is not a source of discount eligibility. Label it as historical.
try:
    legacy=pd.read_csv(LOCAL_DATA_DIR/"client_percentages.csv",dtype={"cliente":str})
    metadata=legacy[["cliente","supervisor","promotor","ruta"]].drop_duplicates()
    metadata=metadata[~metadata["cliente"].duplicated(keep=False)]
    clients=clients.drop(columns=["supervisor","promotor","ruta"]).merge(metadata,on="cliente",how="left")
except (OSError,KeyError):
    pass

with st.sidebar:
    st.header("Filtros")
    segment=st.multiselect("Segmento",unique_options(clients,"segmento"))
    subsegment=st.multiselect("Subsegmento",unique_options(clients,"subsegmento"))
    st.caption("Asignaciones comerciales: Chess en archivo anterior del 10/11/2026 (no verificadas hoy)")
    supervisor=st.multiselect("Supervisor",unique_options(clients,"supervisor"))
    promotor=st.multiselect("Promotor",unique_options(clients,"promotor"))
    ruta=st.multiselect("Ruta venta",unique_options(clients,"ruta"))
    client_code=st.text_input("Código cliente")
    search=st.text_input("Nombre fantasía")
    group=st.multiselect("Grupo de clientes",unique_options(clients,"grupos"))

filtered=clients.copy()
for col,sel in [("segmento",segment),("subsegmento",subsegment),("supervisor",supervisor),("promotor",promotor),("ruta",ruta),("grupos",group)]:
    filtered=apply_filter(filtered,col,sel)
if client_code: filtered=filtered[filtered.cliente.eq(client_code.strip())]
if search: filtered=filtered[filtered.fantasia.map(lambda x:fold(search) in fold(x))]
st.subheader("Clientes y acciones")
st.caption("Segmentos orientativos según el grupo de productos; consultar la descripción exacta.")
cols={"cliente":"Cliente","fantasia":"Nombre fantasía","accion_id":"Acción","descripcion":"Descripción","grupos":"Grupo de clientes","productos":"Productos","desde_bultos":"Desde bultos","escalas":"Escalas","tope":"Tope","renovacion":"Renovación","vigencia_hasta":"Vigente hasta","segmento":"Segmento","subsegmento":"Subsegmento","supervisor":"Supervisor (histórico)","promotor":"Promotor (histórico)","ruta":"Ruta (histórica)","estado":"Estado"}
st.caption(f"{filtered.cliente.nunique():,} clientes · {len(filtered):,} filas de cliente/acción/segmento")
page_size=1000
pages=max(1,(len(filtered)+page_size-1)//page_size)
page=st.number_input("Página",min_value=1,max_value=pages,value=1,step=1) if pages>1 else 1
table=filtered.iloc[(page-1)*page_size:page*page_size][list(cols)].copy()
table["estado"]=table["estado"].map({"verified":"Verificada","conditional":"Validar condiciones"}).fillna(table["estado"])
st.dataframe(table.rename(columns=cols),use_container_width=True,hide_index=True,height=720)


with st.expander("Grupos de clientes y acciones vigentes"):
    current_groups=[]
    for a in snapshot["actions"]+snapshot.get("scheduled_actions",[]):
        if a["start"]<=today()<=a["end"]:
            current_groups.append({"Acción":a["id"],"Descripción":a["name"],"Grupo":a["group"],"Clientes del grupo":(str(len(snapshot["members"][a["group_id"]])) if a["group_id"] in snapshot["members"] else "Pendiente de verificación"),"Desde bultos":a["tiers"][0]["min"] if a.get("tiers") else "Ver condiciones","Hasta":a["end"]})
    st.dataframe(pd.DataFrame(current_groups),hide_index=True,use_container_width=True)
