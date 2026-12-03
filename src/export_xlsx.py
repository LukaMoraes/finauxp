import sqlite3
from pathlib import Path

import pandas as pd

from paths import DB_PATH, PROCESSED_DIR


def exportar(destino: Path = PROCESSED_DIR / "financas.xlsx") -> Path:
    """Exporta todas as transações do SQLite ordenadas por data para Excel."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query("SELECT * FROM transacao ORDER BY data", conn)

    df.to_excel(destino, index=False, engine="openpyxl")
    print(f"Exportado {len(df)} transações -> {destino}")
    return destino


if __name__ == "__main__":
    exportar()
