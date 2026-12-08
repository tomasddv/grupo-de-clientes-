from __future__ import annotations

import io
import re
import tempfile
from pathlib import Path

import gdown
import pandas as pd
import streamlit as st

from chat_queries import normalize_text


FRESHNESS_FOLDER_URL = "https://drive.google.com/drive/folders/1cukgXLUaPsEDK_yD7tSwgaBFZAbiDUot"
SUPERVISOR_CITY = {"ISMAEL BRUNO": "Trelew", "CASCO HERNAN": "Madryn"}


def promoter_city(promoter: str, promoters: pd.DataFrame) -> str | None:
    matches = promoters.loc[promoters["promotor"].eq(promoter), "supervisor"].dropna().unique()
    return SUPERVISOR_CITY.get(str(matches[0]).upper()) if len(matches) == 1 else None


def parse_freshness(name: str, content: bytes) -> pd.DataFrame:
    raw = pd.read_excel(io.BytesIO(content), sheet_name=0, header=None)
    header_row = next((i for i, row in raw.iterrows() if {"cod", "descripcion"}.issubset(set(map(normalize_text, row))) or {"codigo", "descripcion"}.issubset(set(map(normalize_text, row)))), None)
    if header_row is None:
        raise ValueError(f"No se encontró el encabezado de {name}")
    header = [normalize_text(v).replace(" ", "_") for v in raw.iloc[header_row]]
    data = raw.iloc[header_row + 1:]
    city = "Madryn" if "madryn" in normalize_text(name) else "Trelew" if "trelew" in normalize_text(name) else name
    frames = []
    for i, value in enumerate(header):
        if value != "stock_lote" or i + 1 >= len(header):
            continue
        frame = pd.DataFrame({
            "Ciudad": city,
            "Código": pd.to_numeric(data.iloc[:, 0], errors="coerce").astype("Int64").astype("string"),
            "Producto": data.iloc[:, 1].fillna("").astype(str).str.strip(),
            "Stock lote": pd.to_numeric(data.iloc[:, i], errors="coerce"),
            "Vencimiento": pd.to_datetime(data.iloc[:, i + 1], errors="coerce"),
        })
        frames.append(frame)
    if not frames:
        raise ValueError(f"No se encontraron lotes en {name}")
    lots = pd.concat(frames, ignore_index=True)
    return lots[lots["Código"].notna() & lots["Vencimiento"].notna() & (lots["Stock lote"] > 0)].copy()


@st.cache_data(ttl=600, show_spinner=False)
def load_freshness() -> pd.DataFrame:
    try:
        folder_url = st.secrets.get("freshness_drive_folder_url", FRESHNESS_FOLDER_URL)
    except Exception:
        folder_url = FRESHNESS_FOLDER_URL
    items = gdown.download_folder(url=str(folder_url), output=None, quiet=True, use_cookies=False, skip_download=True) or []
    items = [item for item in items if re.search(r"plantillafrescura", normalize_text(Path(str(item.path)).stem)) and Path(str(item.path)).suffix.lower() in {".xlsx", ".xls"}]
    if not items:
        raise RuntimeError("No encontré las plantillas de Frescura en Drive")
    frames = []
    with tempfile.TemporaryDirectory(prefix="consulta_frescura_") as folder:
        for item in items:
            target = Path(folder) / Path(str(item.path)).name
            result = gdown.download(id=item.id, output=str(target), quiet=True, use_cookies=False)
            if not result or not target.exists():
                raise RuntimeError(f"No pude descargar {target.name} de Drive")
            frames.append(parse_freshness(target.name, target.read_bytes()))
    return pd.concat(frames, ignore_index=True)


def freshness_question(question: str) -> bool:
    return bool(re.search(r"\b(vence|vencen|vencimiento|vencimientos|caduca|caducidad|frescura|fecha|fechas)\b", normalize_text(question)))


def answer_freshness(question: str, lots: pd.DataFrame, previous_code: str | None = None, city: str | None = None) -> tuple[str, pd.DataFrame | None, str | None]:
    if city:
        lots = lots[lots["Ciudad"].str.casefold().eq(city.casefold())].copy()
    normalized = normalize_text(question)
    codes = set(lots["Código"].astype(str))
    numbers = re.findall(r"\b\d{3,}\b", normalized)
    code = next((token for token in numbers if token in codes), None)
    if code is None:
        names = lots[["Código", "Producto"]].drop_duplicates()
        query = re.sub(r"\b(fecha|fechas|de|del|la|el|los|las|cuando|vence|vencen|vencimiento|vencimientos|frescura)\b", " ", normalized)
        query_tokens = set(re.findall(r"\b[a-z0-9]+\b", query))
        if "laton" in query_tokens or "latones" in query_tokens:
            query_tokens.difference_update({"laton", "latones"})
            query_tokens.add("710")
        if "lata" in query_tokens and "269" in query_tokens:
            query_tokens.discard("lata")
        def matches_product(value: str) -> bool:
            product = normalize_text(value)
            product_tokens = set(re.findall(r"\b[a-z0-9]+\b", product))
            product_tokens.update(re.findall(r"\b(\d+)(?:cc|ml)\b", product))
            return bool(query_tokens) and query_tokens.issubset(product_tokens)
        matches = names[names["Producto"].map(matches_product)]
        if matches["Código"].nunique() == 1:
            code = str(matches.iloc[0]["Código"])
        elif matches["Código"].nunique() > 1:
            return "Encontré varios códigos para ese producto. Indicame cuál querés consultar.", matches.reset_index(drop=True), None
    if code is None and numbers and len(numbers[0]) >= 5:
        return f"No encontré el código {numbers[0]} con stock y vencimiento en Frescura.", None, None
    code = code or previous_code
    if code is None:
        return "Decime el código de producto de Frescura o su descripción completa para consultar los vencimientos.", None, None
    result = lots[lots["Código"].astype(str).eq(code)].sort_values("Vencimiento").copy()
    if result.empty:
        location = f" en {city}" if city else ""
        return f"No hay lotes con stock y fecha de vencimiento para el código {code}{location} en Frescura.", None, code
    result["Vencimiento"] = result["Vencimiento"].dt.strftime("%d/%m/%Y")
    location = f" en {city}" if city else ""
    return f"Frescura registra {len(result)} lote(s) con stock{location} para {code} - {result.iloc[0]['Producto']}. Estos son sus vencimientos:", result.reset_index(drop=True), code
