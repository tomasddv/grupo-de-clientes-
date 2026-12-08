from __future__ import annotations

import io
import re
import tempfile
from pathlib import Path

import gdown
import openpyxl
import pandas as pd
import streamlit as st

from chat_queries import normalize_text


FOLDER_URL = "https://drive.google.com/drive/folders/1mJzBjsvUpD-SffoT9HsUir9RXtUA98Yh"


def parse_price_book(content: bytes) -> pd.DataFrame:
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheet = workbook["Hoja1"]
    records = []
    for category_col, first_product_col, last_product_col, drop in ((3, 5, 15, "Bajo drop"), (17, 19, 29, "Alto drop")):
        category = None
        products = {}
        for row in range(1, sheet.max_row + 1):
            label = sheet.cell(row, category_col).value
            if isinstance(label, str) and not re.search(r"\b\d+\s*bultos?\b", normalize_text(label)):
                candidates = {col: sheet.cell(row, col).value for col in range(first_product_col, last_product_col + 1, 2)}
                candidates = {col: value.strip() for col, value in candidates.items() if isinstance(value, str) and value.strip() and not value.startswith("#")}
                if candidates:
                    category = label.strip()
                    products = candidates
            match = re.search(r"\b(\d+)\s*bultos?\b", normalize_text(label)) if isinstance(label, str) else None
            if not match or not products or row >= sheet.max_row:
                continue
            if normalize_text(sheet.cell(row, category_col + 1).value) != "precio costo":
                continue
            if normalize_text(sheet.cell(row + 1, category_col + 1).value) != "sugerido":
                continue
            for col, product in products.items():
                cost = sheet.cell(row, col).value
                suggested = sheet.cell(row + 1, col).value
                if not isinstance(cost, (int, float)) or not isinstance(suggested, (int, float)) or cost <= 0 or suggested <= 0:
                    continue
                records.append({"Categoría": category, "Drop": drop, "Producto": product, "Bultos": int(match.group(1)), "Costo": float(cost), "Sugerido": float(suggested)})
    if not records:
        raise ValueError("No encontré escalones con costo y sugerido en Resumen Precios.xlsx")
    return pd.DataFrame(records)


@st.cache_data(ttl=600, show_spinner=False)
def load_nabs_prices() -> pd.DataFrame:
    try:
        folder_url = st.secrets.get("nabs_prices_folder_url", FOLDER_URL)
    except Exception:
        folder_url = FOLDER_URL
    items = gdown.download_folder(url=str(folder_url), output=None, quiet=True, use_cookies=False, skip_download=True) or []
    item = next((item for item in items if Path(str(item.path)).name.casefold() == "resumen precios.xlsx"), None)
    if item is None:
        raise RuntimeError("No encontré Resumen Precios.xlsx en escalonadas nabs")
    with tempfile.TemporaryDirectory(prefix="consulta_nabs_") as folder:
        path = Path(folder) / "Resumen Precios.xlsx"
        if not gdown.download(id=item.id, output=str(path), quiet=True, use_cookies=False) or not path.exists():
            raise RuntimeError("No pude descargar Resumen Precios.xlsx")
        return parse_price_book(path.read_bytes())


def price_question(question: str) -> bool:
    text = normalize_text(question)
    return bool(re.search(r"\b(escalonad\w*|precio\w*|costo|sugerido|drop|cuesta|vale|valen|sale)\b", text))


def answer_nabs_prices(question: str, prices: pd.DataFrame) -> tuple[str, pd.DataFrame | None]:
    text = normalize_text(question).replace(",", ".")
    quantity = re.search(r"\b(\d+)\s*bultos?\b", text)
    if "bajo drop" in text:
        prices = prices[prices["Drop"].eq("Bajo drop")]
    elif "alto drop" in text:
        prices = prices[prices["Drop"].eq("Alto drop")]
    if quantity:
        text = text.replace(quantity.group(0), " ")
    query = re.sub(r"\b(escalonada\w*|precio\w*|costo|sugerido|bultos?|drop|bajo|alto|cuesta|vale|valen|sale|de|del|la|el|los|las|para|cual|cuales|cuanto|cuantos|que|tiene|me|das|por|marca|nabs|es|a)\b", " ", text)
    tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", query)
    if not tokens:
        return "Decime la marca o presentación de NABS que querés consultar.", None
    def matches(row) -> bool:
        haystack = normalize_text(f"{row['Categoría']} {row['Producto']}").replace(",", ".")
        haystack = haystack.replace("7up", "7up 7 up").replace("h2oh", "h2oh h2o")
        haystack = re.sub(r"(\d)(cc|l t s|lts)\b", r"\1 \2", haystack)
        return all(re.search(rf"(?<!\w){re.escape(token)}(?!\w)", haystack) for token in tokens)
    selected = prices[prices.apply(matches, axis=1)].copy()
    if selected.empty:
        return "No encontré esa marca, presentación o cantidad de bultos en la escalonada NABS disponible.", None
    unavailable = 0
    if quantity:
        requested = int(quantity.group(1))
        groups = selected[["Categoría", "Producto", "Drop"]].drop_duplicates()
        selected = selected[selected["Bultos"].ge(requested)]
        unavailable = len(groups) - selected.groupby(["Categoría", "Producto", "Drop"]).ngroups
        if selected.empty:
            return f"No hay un escalón de {requested} bultos o superior para ese producto en la tabla NABS. No aplicaré un tramo inferior.", None
        selected = selected.loc[selected.groupby(["Categoría", "Producto", "Drop"])["Bultos"].idxmin()].copy()
    selected = selected.sort_values(["Categoría", "Producto", "Drop", "Bultos"]).reset_index(drop=True)
    selected["Costo"] = selected["Costo"].map(lambda value: f"$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    selected["Sugerido"] = selected["Sugerido"].map(lambda value: f"$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    if quantity:
        note = f" Para {requested} bultos tomé el siguiente escalón disponible hacia arriba en cada producto y drop."
        if unavailable:
            note += f" {unavailable} combinación(es) no tienen un escalón suficiente y se omitieron."
    else:
        note = ""
    return "Esta es la escalonada NABS del Resumen Precios, con costo y sugerido por bultos:" + note, selected
