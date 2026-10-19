"""Abre en el navegador (visible) las plantas con fallo del Excel para validarlas a ojo.
Uso: python recon/review.py [excel] [--lote N] [--filtro texto]   (filtro sobre motivo_fallo, ej. "sin dato" o "módulos")"""
import argparse

import pandas as pd
from playwright.sync_api import sync_playwright

from hoymiles_scraper import config

STATE = config.AUTH_FILE.with_name("state.json")  # sesión del navegador, en .auth/ (ignorado por git)

ap = argparse.ArgumentParser()
ap.add_argument("excel", nargs="?", default="hoymiles_2026-10-15.xlsx")
ap.add_argument("--lote", type=int, default=5, help="pestañas abiertas a la vez")
ap.add_argument("--filtro", default="")
a = ap.parse_args()

df = pd.read_excel(a.excel, sheet_name="Plantas")
df = df[df["motivo_fallo"].notna() & df["motivo_fallo"].str.contains(a.filtro)]
print(f"{len(df)} plantas a revisar")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    ctx = browser.new_context(storage_state=str(STATE) if STATE.exists() else None, no_viewport=True)
    if not STATE.exists():
        ctx.new_page().goto(config.LOGIN_URL)
        input("Inicia sesión en el navegador y pulsa Enter aquí... ")
        STATE.parent.mkdir(parents=True, exist_ok=True)
        ctx.storage_state(path=str(STATE))
    for i in range(0, len(df), a.lote):
        for page in ctx.pages:
            page.close()
        for r in df.iloc[i:i + a.lote].itertuples():
            print(f"\n[{r.nombre}] sid {r.sid}\n  {r.motivo_fallo}")
            ctx.new_page().goto(r.enlace)
        if i + a.lote < len(df):
            input(f"\n--- {min(i + a.lote, len(df))}/{len(df)} · Enter para el siguiente lote ---")
    input("\nFin. Enter para cerrar... ")
    browser.close()
