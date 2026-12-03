"""
        Converte PDFs do Mercado Pago (wallet e fatura) em CSV.
"""
import csv
import hashlib
import json
import re
from pathlib import Path

import pdfplumber
from paths import RAW_DIR

# ---------- wallet ----------
WALLET_HEADER_RE = re.compile(r"^Data\s+Descri", re.IGNORECASE)
WALLET_STOP_RE = re.compile(r"Data de gera[çc][ãa]o", re.IGNORECASE)
WALLET_DATE_RE = re.compile(
    r"^(\d{2}-\d{2}-\d{2,4})(?:\s+(.*?))?\s+(\d{10,})\s+(R\$\s*-?[\d.,]+)\s+(R\$\s*-?[\d.,]+)$"
)

# ---------- fatura ----------
FATURA_HEADER = "Data Movimentações Valor em R$"
FATURA_ROW_RE = re.compile(r"^(\d{2}/\d{2})\s+(.+?)\s+R\$\s*(-?[\d.,]+)$")


def _brl_to_float(s: str) -> float:
    """'R$ -5,00' -> -5.0 ; 'R$ 1.234,56' -> 1234.56"""
    return float(s.replace("R$", "").strip().replace(".", "").replace(",", "."))


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


# ===================== idempotência =====================

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _meta_path(pdf: Path) -> Path:
    """Sidecar ao lado do PDF: 'fatura.pdf' -> 'fatura.pdf.meta'."""
    return pdf.with_suffix(pdf.suffix + ".meta")


def _ja_processado(pdf: Path) -> bool:
    meta_path = _meta_path(pdf)
    if not (pdf.with_suffix(".csv").exists() and meta_path.exists()):
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    return meta.get("sha256") == _sha256(pdf)


def _marcar_processado(pdf: Path, linhas: int) -> None:
    _meta_path(pdf).write_text(
        json.dumps(
            {"sha256": _sha256(pdf), "linhas": linhas, "pdf": pdf.name},
            indent=2,
        ),
        encoding="utf-8",
    )


# ===================== wallet =====================

def _wallet_lines(pdf) -> list[str]:
    lines, seen = [], False
    for page in pdf.pages:
        for raw in (page.extract_text() or "").splitlines():
            line = raw.strip()
            if not line:
                continue
            if WALLET_STOP_RE.search(line):
                return lines
            if WALLET_HEADER_RE.search(line):
                seen = True
                continue
            if seen:
                lines.append(line)
    return lines


def _wallet_group(lines: list[str]) -> list[tuple[str, str, str]]:
    is_date = lambda l: bool(WALLET_DATE_RE.match(l))
    out, i, n = [], 0, len(lines)
    while i < n:
        if is_date(lines[i]):
            if i + 1 < n and not is_date(lines[i + 1]):
                if i + 2 < n and is_date(lines[i + 2]):
                    out.append((lines[i], "", "")); i += 1
                else:
                    out.append((lines[i], "", lines[i + 1])); i += 2
            else:
                out.append((lines[i], "", "")); i += 1
        elif i + 1 < n and is_date(lines[i + 1]):
            d = lines[i + 1]
            if i + 2 < n and not is_date(lines[i + 2]):
                out.append((d, lines[i], lines[i + 2])); i += 3
            else:
                out.append((d, lines[i], "")); i += 2
        else:
            i += 1
    return out


def wallet_to_csv(pdf_path, csv_path=None) -> int:
    pdf_path = Path(pdf_path)
    csv_path = Path(csv_path) if csv_path else pdf_path.with_suffix(".csv")

    with pdfplumber.open(pdf_path) as pdf:
        lines = _wallet_lines(pdf)

    rows = []
    for date_line, pre, post in _wallet_group(lines):
        m = WALLET_DATE_RE.match(date_line)
        if not m:
            continue
        data, mid, id_op, valor, saldo = m.groups()
        desc = " ".join(p for p in (pre, mid or "", post) if p).strip()
        rows.append([data, desc, id_op, _brl_to_float(valor), _brl_to_float(saldo)])

    if not rows:
        raise ValueError(f"wallet: nenhuma transação em {pdf_path.name}")

    _write_csv(csv_path, ["Data", "Descrição", "ID da operação", "Valor", "Saldo"], rows)
    print(f"[wallet] {len(rows)} → {csv_path}")
    return len(rows)


# ===================== fatura =====================

def fatura_to_csv(pdf_path, csv_path=None) -> int:
    pdf_path = Path(pdf_path)
    csv_path = Path(csv_path) if csv_path else pdf_path.with_suffix(".csv")

    m_ano = re.search(r"(\d{2,4})$", pdf_path.stem)
    ano = f"20{m_ano.group(1)}" if m_ano and len(m_ano.group(1)) == 2 else (m_ano.group(1) if m_ano else "")

    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if FATURA_HEADER not in text:
                continue
            bloco = text.split(FATURA_HEADER)[-1].split("Total")[0]
            for line in bloco.splitlines():
                m = FATURA_ROW_RE.match(line.strip())
                if m:
                    data, desc, valor = m.groups()
                    data_fmt = f"{data}/{ano}" if ano else data
                    rows.append([data_fmt, desc.strip(), _brl_to_float(valor)])

    if not rows:
        raise ValueError(f"fatura: nenhuma transação em {pdf_path.name}")

    _write_csv(csv_path, ["Data", "Movimentações", "Valor em R$"], rows)
    print(f"[fatura] {len(rows)} → {csv_path}")
    return len(rows)


# ===================== despachante =====================

PARSERS = {"wallet": wallet_to_csv, "fatura": fatura_to_csv}


def _tipo(nome: str) -> str:
    return "wallet" if nome.lower().startswith(("mp-wallet", "wallet-mp")) else "fatura"


def main() -> None:
    pdfs = list(RAW_DIR.glob("*.pdf"))
    if not pdfs:
        raise SystemExit(f"nenhum .pdf em {RAW_DIR}")
    for pdf in pdfs:
        if _ja_processado(pdf):
            print(f"[skip] {pdf.name} (já processado)")
            continue
        tipo = _tipo(pdf.name)
        print(f"[{tipo}] {pdf.name}")
        try:
            n = PARSERS[tipo](pdf)
            _marcar_processado(pdf, n)
        except Exception as e:
            print(f"  erro: {e}")

if __name__ == "__main__":
    main()