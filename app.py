from datetime import date, timedelta
import pandas as pd
import streamlit as st
from magazyn import (
    generuj_towary,
    przyjecie,
    wydanie,
    sortuj_towary,
    szukaj_towary,
    pobierz_niskie_stany,
)

st.set_page_config(
    page_title="Magazyn Spożywczy",
    page_icon="📦",
    layout="wide",
)

st.title("📦 Magazyn Towarów Spożywczych")
st.caption("Etap 1 • Pamięć sesji • Indeksy SKU, wyszukiwarka, daty i sortowanie")

# Generujemy dane tylko raz na sesję użytkownika
if "towary" not in st.session_state:
    st.session_state["towary"] = generuj_towary(seed=42)

KATEGORIE_DOMYSLNE = [
    "Zboża i mąki",
    "Cukier i wyroby sypkie",
    "Tłuszcze",
    "Kawa i herbata",
    "Nabiał i napoje",
    "Konserwy i przetwory",
    "Inne spożywcze",
]

ETYKIETY_SORTOWANIA = {
    "alfabet": "Alfabet (nazwa towaru)",
    "termin_przydatnosci": "Termin przydatności (FEFO)",
    "data_przyjecia": "Data przyjęcia (FIFO / dostawy)",
    "data_wydania": "Data wydania",
}


def _przygotuj_widok_tabeli(df: pd.DataFrame) -> pd.DataFrame:
    """Formatuje daty i dodaje informację o liczbie dni do końca terminu przydatności."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                "indeks",
                "nazwa",
                "kategoria",
                "liczba",
                "dni_do_konca",
                "termin_przydatnosci",
                "data_przyjecia",
                "data_wydania",
            ]
        )

    dzis = pd.Timestamp(date.today())
    widok = df.copy()
    widok["dni_do_konca"] = (widok["termin_przydatnosci"] - dzis).dt.days

    for kol_daty in ["termin_przydatnosci", "data_przyjecia", "data_wydania"]:
        widok[kol_daty] = widok[kol_daty].dt.strftime("%Y-%m-%d").fillna("—")

    return widok[
        [
            "indeks",
            "nazwa",
            "kategoria",
            "liczba",
            "dni_do_konca",
            "termin_przydatnosci",
            "data_przyjecia",
            "data_wydania",
        ]
    ]


df_baza = st.session_state["towary"]

# Górny pasek podsumowania (KPI)
k1, k2, k3, k4 = st.columns(4)
k1.metric("Liczba indeksów (SKU)", len(df_baza))
k2.metric("Łączna liczba sztuk", int(df_baza["liczba"].sum()))
k3.metric("Niskie stany (≤ 10 szt.)", len(pobierz_niskie_stany(df_baza, prog=10)))
blisko_terminu = int(
    ((df_baza["termin_przydatnosci"] - pd.Timestamp(date.today())).dt.days <= 30).sum()
)
k4.metric("Termin ≤ 30 dni", blisko_terminu)

st.divider()

# Dwukolumnowy układ: po lewej formularz ruchu, po prawej wyszukiwarka + tabela
kol_lewa, kol_prawa = st.columns([1.05, 1.95], gap="large")

with kol_lewa:
    st.subheader("📝 Przyjęcie / Wydanie")

    # Szybka podpowiedź dostępnych indeksów i nazw
    lista_podpowiedzi = [
        f"{row['indeks']} — {row['nazwa']} ({row['liczba']} szt.)"
        for _, row in df_baza.iterrows()
    ]
    wybrany_gotowiec = st.selectbox(
        "Szybki wybór z kartoteki (opcjonalnie)",
        options=["— Wpisz ręcznie lub wybierz —"] + lista_podpowiedzi,
    )

    domyslna_nazwa = ""
    if wybrany_gotowiec != "— Wpisz ręcznie lub wybierz —":
        # Wyciągamy samą nazwę towaru po znaku '—'
        srodek = wybrany_gotowiec.split("—", 1)[1].strip()
        domyslna_nazwa = srodek.rsplit("(", 1)[0].strip()

    with st.form("formularz_ruchu", clear_on_submit=False):
        nazwa_towaru = st.text_input(
            "Towar (nazwa lub indeks SKU)",
            value=domyslna_nazwa,
            placeholder="np. Mleko UHT 3,2% (1 l) lub SKU-007",
        )
        ilosc = st.number_input("Ilość", min_value=1, step=1, value=1)

        operacja = st.radio(
            "Rodzaj operacji",
            options=["Przyjęcie (Dostawa)", "Wydanie"],
            horizontal=True,
        )

        st.markdown("**Parametry dla przyjęcia (dostawy):**")
        kategoria = st.selectbox("Kategoria produktu", options=KATEGORIE_DOMYSLNE)
        termin_przydatnosci = st.date_input(
            "Termin przydatności",
            value=date.today() + timedelta(days=90),
        )

        st.markdown("**Daty operacji:**")
        d1, d2 = st.columns(2)
        with d1:
            data_przyjecia = st.date_input("Data przyjęcia", value=date.today())
        with d2:
            data_wydania = st.date_input("Data wydania", value=date.today())

        zatwierdz = st.form_submit_button("Wykonaj operację", use_container_width=True)

    if zatwierdz:
        try:
            if operacja == "Przyjęcie (Dostawa)":
                st.session_state["towary"] = przyjecie(
                    st.session_state["towary"],
                    nazwa_towaru,
                    int(ilosc),
                    kategoria=kategoria,
                    termin_przydatnosci=termin_przydatnosci,
                    data_przyjecia=data_przyjecia,
                )
                st.success(
                    f"Przyjęto: {nazwa_towaru.strip()} ({int(ilosc)} szt.) | "
                    f"Data przyjęcia: {data_przyjecia}"
                )
            else:
                st.session_state["towary"] = wydanie(
                    st.session_state["towary"],
                    nazwa_towaru,
                    int(ilosc),
                    data_wydania=data_wydania,
                )
                st.success(
                    f"Wydano: {nazwa_towaru.strip()} ({int(ilosc)} szt.) | "
                    f"Data wydania: {data_wydania}"
                )
            st.rerun()
        except ValueError as blad:
            st.error(f"Błąd operacji: {blad}")

with kol_prawa:
    st.subheader("🔎 Wyszukiwarka, filtry i sortowanie")

    # Panel wyszukiwania i filtrowania
    w1, w2 = st.columns([2, 1])
    with w1:
        fraza_wyszukiwania = st.text_input(
            "Szukaj produktu (indeks SKU, nazwa, kategoria)",
            placeholder="Wpisz np. SKU-010, mleko, zboża lub mąkę...",
        )
    with w2:
        kategorie_w_bazie = sorted(st.session_state["towary"]["kategoria"].unique().tolist())
        wybrana_kategoria = st.selectbox(
            "Filtr kategorii",
            options=["Wszystkie"] + kategorie_w_bazie,
        )

    # Panel sortowania
    s1, s2 = st.columns([2, 1])
    with s1:
        wybrane_kryterium = st.selectbox(
            "Sortuj według:",
            options=list(ETYKIETY_SORTOWANIA.keys()),
            format_func=lambda k: ETYKIETY_SORTOWANIA[k],
        )
    with s2:
        kierunek = st.selectbox(
            "Kierunek sortowania:",
            options=["Rosnąco", "Malejąco"],
        )

    df_przefiltrowany = szukaj_towary(
        st.session_state["towary"],
        fraza=fraza_wyszukiwania,
        kategoria=wybrana_kategoria,
    )
    df_posortowany = sortuj_towary(
        df_przefiltrowany,
        kryterium=wybrane_kryterium,
        rosnaco=(kierunek == "Rosnąco"),
    )

    st.caption(
        f"Wyświetlono {len(df_posortowany)} z {len(st.session_state['towary'])} indeksów towarowych."
    )

    st.dataframe(
        _przygotuj_widok_tabeli(df_posortowany),
        use_container_width=True,
        hide_index=True,
        column_config={
            "indeks": st.column_config.TextColumn("Indeks SKU", width="small"),
            "nazwa": st.column_config.TextColumn("Nazwa towaru", width="large"),
            "kategoria": st.column_config.TextColumn("Kategoria", width="medium"),
            "liczba": st.column_config.NumberColumn("Stan (szt.)", format="%d szt."),
            "dni_do_konca": st.column_config.NumberColumn("Dni do terminu", format="%d dni"),
            "termin_przydatnosci": st.column_config.TextColumn("Termin ważności"),
            "data_przyjecia": st.column_config.TextColumn("Data przyjęcia"),
            "data_wydania": st.column_config.TextColumn("Data wydania"),
        },
    )

st.divider()

# Sekcja alertów niskich stanów
st.subheader("⚠️ Kontrola stanów minimalnych (Alert zamówień)")
prog_minimalny = st.slider("Próg ostrzegawczy (szt.):", min_value=0, max_value=30, value=10)

df_niskie = pobierz_niskie_stany(st.session_state["towary"], prog=prog_minimalny)

if df_niskie.empty:
    st.info("Wszystkie towary mają bezpieczny zapas powyżej wybranego progu.")
else:
    st.warning(f"Towary wymagające uzupełnienia (stan ≤ {prog_minimalny} szt.):")
    st.dataframe(
        _przygotuj_widok_tabeli(df_niskie),
        use_container_width=True,
        hide_index=True,
    )
