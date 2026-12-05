import pandas as pd
from paths import PROCESSED_RAW_DIR, RAW_DIR


def clean_amount(val) -> float:
    """Converte valor monetário (float ou string BR) para float."""
    if pd.isna(val):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(" ", "").replace("R$", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_dates(series: pd.Series) -> pd.Series:
    """Padroniza datas (YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY) para YYYY-MM-DD."""
    s = series.astype(str).str.strip()
    if s.str.match(r"^\d{4}-\d{2}-\d{2}").all():
        return pd.to_datetime(s, format="%Y-%m-%d").dt.strftime("%Y-%m-%d")
    return pd.to_datetime(s, format="mixed", dayfirst=True).dt.strftime("%Y-%m-%d")


def remove_canceling_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Remove pares consecutivos na mesma data com valores opostos (ex: +10 e -10)."""
    dates = df["date"].tolist()
    amounts = df["amount"].tolist()
    keep = [True] * len(df)

    i = 0
    while i < len(df) - 1:
        if (
            dates[i] == dates[i + 1]
            and amounts[i] != 0
            and abs(amounts[i] + amounts[i + 1]) < 1e-9
        ):
            keep[i] = False
            keep[i + 1] = False
            i += 2
        else:
            i += 1

    return df.loc[keep].reset_index(drop=True)


def standardize() -> None:
    PROCESSED_RAW_DIR.mkdir(parents=True, exist_ok=True)

    for csv_path in RAW_DIR.glob("*.csv"):
        try:
            df = pd.read_csv(csv_path)
            cols = {str(c).lower().strip(): c for c in df.columns}

            date_col = next((cols[c] for c in cols if "data" in c or "date" in c), None)
            desc_col = next((cols[c] for c in cols if "desc" in c or "mov" in c or "title" in c), None)
            amount_col = next((cols[c] for c in cols if "valor" in c or "amount" in c), None)

            if not (date_col and desc_col and amount_col):
                print(f"Aviso: Não foi possível mapear colunas em {csv_path.name}: {df.columns.tolist()}")
                continue

            new_df = pd.DataFrame({
                "date": parse_dates(df[date_col]),
                "description": df[desc_col],
                "amount": df[amount_col].apply(clean_amount),
            })

            new_df = remove_canceling_pairs(new_df)

            fname = csv_path.name
            if "Nubank" in fname:
                new_df = new_df[new_df["amount"] >= 0]
            elif "NU" in fname:
                new_df = new_df[new_df["amount"] < 0]
                new_df = new_df[~new_df["description"].str.contains("Aplicação RDB", case=False, na=False)]
                new_df["amount"] = new_df["amount"].abs()
            elif fname.lower().startswith(("mp-wallet", "wallet-mp")):
                new_df = new_df[new_df["amount"] < 0]
                new_df = new_df[~new_df["description"].str.contains("Dinheiro reservado", case=False, na=False)]
                new_df["amount"] = new_df["amount"].abs()

            out_path = PROCESSED_RAW_DIR / fname
            new_df.to_csv(out_path, index=False, encoding="utf-8")
            print(f"Padronizado com sucesso: {fname} -> processed_raw/")
        except Exception as e:
            print(f"Erro ao processar {csv_path.name}: {e}")


if __name__ == "__main__":
    standardize()
