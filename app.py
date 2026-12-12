from datetime import date, timedelta
import streamlit as st
from magazyn import (
    generuj_towary,
    przyjecie,
    wydanie,
    sortuj_towary,
    pobierz_niskie_stany,
)

st.set_page_config(page_title="Magazyn Spożywczy", page_icon="📦", layout="centered")

st.title("📦 Magazyn Towarów Spożywczych")
st.caption("Etap 1: Kategorie, terminy przydatności, daty dostaw/wydań i sortowanie w pamięci sesji")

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

st.subheader("Rejestracja ruchu magazynowego (Dostawa / Wydanie)")

with st.form("formularz_ruchu", clear_on_submit=False):
    col1, col2 = st.columns([2, 1])
    with col1:
        nazwa_towaru = st.text_input(
            "Towar",
            placeholder="np. Mleko UHT 3,2% (1 l) lub Jogurt naturalny (400 g)",
        )
    with col2:
        ilosc = st.number_input("Ilość", min_value=1, step=1, value=1)

    operacja = st.radio(
        "Rodzaj operacji",
        options=["Przyjęcie (Dostawa)", "Wydanie"],
        horizontal=True,
    )

    col3, col4 = st.columns(2)
    with col3:
        kategoria = st.selectbox("Kategoria produktu (dla przyjęcia)", options=KATEGORIE_DOMYSLNE)
    with col4:
        termin_przydatnosci = st.date_input(
            "Termin przydatności (dla przyjęcia)",
            value=date.today() + timedelta(days=90),
        )

    col5, col6 = st.columns(2)
    with col5:
        data_przyjecia = st.date_input("Data przyjęcia (dostawy)", value=date.today())
    with col6:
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
    except ValueError as blad:
        st.error(f"Błąd operacji: {blad}")

st.divider()

# Sekcja sortowania i wyświetlania tabeli
st.subheader("Aktualny stan magazynu")

ETYKIETY_SORTOWANIA = {
    "alfabet": "Alfabet (nazwa towaru)",
    "termin_przydatnosci": "Termin przydatności (FEFO)",
    "data_przyjecia": "Data przyjęcia (FIFO / dostawy)",
    "data_wydania": "Data wydania",
}

s1, s2 = st.columns([2, 1])
with s1:
    wybrane_kryterium = st.selectbox(
        "Sortuj według:",
        options=list(ETYKIETY_SORTOWANIA.keys()),
        format_func=lambda k: ETYKIETY_SORTOWANIA[k],
    )
with s2:
    kierunek = st.selectbox(
        "Kierunek:",
        options=["Rosnąco", "Malejąco"],
    )

df_posortowany = sortuj_towary(
    st.session_state["towary"],
    kryterium=wybrane_kryterium,
    rosnaco=(kierunek == "Rosnąco"),
)

m1, m2 = st.columns(2)
m1.metric("Liczba indeksów (SKU)", len(df_posortowany))
m2.metric("Łączna liczba sztuk", int(df_posortowany["liczba"].sum()))

# Przygotowanie czytelnego formatu dat do wyświetlenia w tabeli
df_widok = df_posortowany.copy()
for kol_daty in ["termin_przydatnosci", "data_przyjecia", "data_wydania"]:
    df_widok[kol_daty] = df_widok[kol_daty].dt.strftime("%Y-%m-%d").fillna("—")

st.dataframe(df_widok, use_container_width=True, hide_index=True)

# Kontrola niskich stanów magazynowych
st.divider()
st.subheader("⚠️ Kontrola stanów minimalnych (Alert zamówień)")
prog_minimalny = st.slider("Próg ostrzegawczy (szt.):", min_value=0, max_value=30, value=10)

df_niskie = pobierz_niskie_stany(df_posortowany, prog=prog_minimalny)

if df_niskie.empty:
    st.info("Wszystkie towary mają bezpieczny zapas powyżej wybranego progu.")
else:
    st.warning(f"Towary wymagające uzupełnienia (stan ≤ {prog_minimalny} szt.):")
    df_niskie_widok = df_niskie.copy()
    for kol_daty in ["termin_przydatnosci", "data_przyjecia", "data_wydania"]:
        df_niskie_widok[kol_daty] = df_niskie_widok[kol_daty].dt.strftime("%Y-%m-%d").fillna("—")
    st.dataframe(df_niskie_widok, use_container_width=True, hide_index=True)
