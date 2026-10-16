import pandas as pd


def to_excel(path, rows: list[dict], summary: list[tuple[str, object]], errors: list[dict]):
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        pd.DataFrame(rows).to_excel(w, sheet_name="Plantas", index=False)
        pd.DataFrame(summary, columns=["concepto", "valor"]).to_excel(w, sheet_name="Resumen", index=False)
        pd.DataFrame(errors, columns=["sid", "nombre", "error"]).to_excel(w, sheet_name="Errores", index=False)
        for ws in w.book.worksheets:
            ws.freeze_panes = "A2"
