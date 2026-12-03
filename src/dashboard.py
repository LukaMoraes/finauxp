import sqlite3

import pandas as pd
import streamlit as st

from paths import DB_PATH

st.set_page_config(page_title="FinauxP — Gastos Pessoais", layout="wide")
st.title("FinauxP — Controle de Gastos")

if not DB_PATH.exists():
    st.warning("Banco de dados não encontrado. Execute `src/db.py` primeiro.")
    st.stop()

with sqlite3.connect(DB_PATH) as conn:
    df = pd.read_sql_query(
        "SELECT data, descricao, valor, banco, tipo, fonte FROM transacao ORDER BY data",
        conn,
    )

if df.empty:
    st.info("Nenhuma transação encontrada no banco.")
    st.stop()

df["data"] = pd.to_datetime(df["data"])
df["mes"] = df["data"].dt.to_period("M").astype(str)

# Filtros na barra lateral
st.sidebar.header("Filtros")
min_d, max_d = df["data"].min().date(), df["data"].max().date()
periodo = st.sidebar.date_input("Período", value=(min_d, max_d), min_value=min_d, max_value=max_d)
bancos = st.sidebar.multiselect("Banco", sorted(df["banco"].unique()), default=sorted(df["banco"].unique()))
tipos = st.sidebar.multiselect("Tipo", sorted(df["tipo"].unique()), default=sorted(df["tipo"].unique()))

if isinstance(periodo, (list, tuple)) and len(periodo) == 2:
    ini, fim = pd.Timestamp(periodo[0]), pd.Timestamp(periodo[1])
else:
    ini = fim = pd.Timestamp(periodo)

filtrado = df[
    (df["data"] >= ini)
    & (df["data"] <= fim)
    & (df["banco"].isin(bancos))
    & (df["tipo"].isin(tipos))
]

if filtrado.empty:
    st.warning("Nenhuma transação corresponde aos filtros selecionados.")
    st.stop()

# KPIs básicas para pessoa física (apenas gastos)
total_gasto = filtrado["valor"].sum()
media_mensal = filtrado.groupby("mes")["valor"].sum().mean()
maior_idx = filtrado["valor"].idxmax()
maior_row = filtrado.loc[maior_idx]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total gasto", f"R$ {total_gasto:,.2f}")
c2.metric("Média mensal", f"R$ {media_mensal:,.2f}")
c3.metric(
    "Maior gasto",
    f"R$ {maior_row['valor']:,.2f}",
    help=f"{maior_row['data'].strftime('%Y-%m-%d')} — {maior_row['descricao']}",
)
c4.metric("Transações", f"{len(filtrado)}")

# Gráficos nativos
col_esq, col_dir = st.columns(2)

with col_esq:
    st.subheader("Evolução mensal dos gastos")
    por_mes = filtrado.groupby("mes")["valor"].sum()
    st.line_chart(por_mes)

with col_dir:
    st.subheader("Gastos por banco e tipo")
    por_banco_tipo = filtrado.groupby(["banco", "tipo"])["valor"].sum().unstack(fill_value=0)
    st.bar_chart(por_banco_tipo)

st.subheader("Transações")
exibir = filtrado.assign(data=filtrado["data"].dt.strftime("%Y-%m-%d"))[
    ["data", "descricao", "valor", "banco", "tipo"]
].sort_values("data", ascending=False)
st.dataframe(exibir, use_container_width=True, hide_index=True)
