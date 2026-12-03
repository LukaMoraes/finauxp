import csv
import sqlite3
from pathlib import Path

from paths import DB_PATH, PROCESSED_RAW_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS transacao (
    id         INTEGER PRIMARY KEY,
    data       DATE    NOT NULL,
    descricao  TEXT    NOT NULL,
    valor      REAL    NOT NULL,
    banco      TEXT    NOT NULL,
    tipo       TEXT    NOT NULL,
    fonte      TEXT    NOT NULL,
    criado_em  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(data, descricao, valor, banco, tipo)
);
CREATE INDEX IF NOT EXISTS idx_data ON transacao(data);
"""

REGRAS_FONTE: list[tuple[str, str, str]] = [
    ("NU_", "Nubank", "conta"),
    ("Nubank_", "Nubank", "credito"),
    ("mp-wallet", "Mercado Pago", "conta"),
    ("fatura", "Mercado Pago", "credito"),
]


def classificar_fonte(nome: str) -> tuple[str, str]:
    """Retorna (banco, tipo) conforme o prefixo do arquivo ou levanta ValueError."""
    for prefixo, banco, tipo in REGRAS_FONTE:
        if nome.startswith(prefixo):
            return banco, tipo
    raise ValueError(f"Arquivo sem regra de classificação: {nome}")


def importar_csvs(origem: Path = PROCESSED_RAW_DIR, db_path: Path = DB_PATH) -> int:
    """Importa todos os CSVs padronizados de origem para o banco SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA)
        antes = conn.total_changes

        for csv_path in sorted(origem.glob("*.csv")):
            banco, tipo = classificar_fonte(csv_path.name)
            with open(csv_path, newline="", encoding="utf-8") as f:
                rows = [
                    (r["date"], r["description"], float(r["amount"]), banco, tipo, csv_path.name)
                    for r in csv.DictReader(f)
                ]
            conn.executemany(
                """
                INSERT OR IGNORE INTO transacao (data, descricao, valor, banco, tipo, fonte)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

        conn.commit()
        return conn.total_changes - antes


if __name__ == "__main__":
    inseridos = importar_csvs()
    print(f"Importação concluída: {inseridos} novas transações em {DB_PATH}")
