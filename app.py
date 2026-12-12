from datetime import date, timedelta
import pandas as pd
import streamlit as st
from magazyn import (
    generuj_towary,
    przyjecie,
    wydanie,
    sortuj_towary,
    szukaj_towary,
    pobierz_krotki_termin,
    pobierz_niskie_stany,
)

st.set_page_config(
    page_title="Magazyn Spożywczy",
    page_icon="📦",
    layout="wide",
)

st.title("📦 Magazyn Towarów Spożywczych")
st.caption("Etap 1 • Pamięć sesji • Indeksy SKU, ceny netto/brutto, zapotrzebowanie 14d i kontrola terminów")

# Generujemy dane tylko raz na sesję użytkownika
if "towary" not in st.session_state:
    st.session_state["towary"] = generuj_towary(seed=42)

if "komunikat" not in st.session_state:
    st.session_state["komunikat"] = None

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
    """Formatuje daty, ceny oraz wylicza dni do końca terminu i wartości pozycji."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                "indeks",
                "nazwa",
                "kategoria",
                "liczba",
                "zapotrzebowanie_14d",
                "cena_netto",
                "stawka_vat",
                "cena_brutto",
                "wartosc_netto",
                "wartosc_brutto",
                "dni_do_konca",
                "termin_przydatnosci",
                "data_przyjecia",
                "data_wydania",
            ]
        )

    dzis = pd.Timestamp(date.today())
    widok = df.copy()
    widok["dni_do_konca"] = (widok["termin_przydatnosci"] - dzis).dt.days
    widok["wartosc_netto"] = (widok["liczba"] * widok["cena_netto"]).round(2)
    widok["wartosc_brutto"] = (widok["liczba"] * widok["cena_brutto"]).round(2)

    for kol_daty in ["termin_przydatnosci", "data_przyjecia", "data_wydania"]:
        widok[kol_daty] = widok[kol_daty].dt.strftime("%Y-%m-%d").fillna("—")

    return widok[
        [
            "indeks",
            "nazwa",
            "kategoria",
            "liczba",
            "zapotrzebowanie_14d",
            "cena_netto",
            "stawka_vat",
            "cena_brutto",
            "wartosc_netto",
            "wartosc_brutto",
            "dni_do_konca",
            "termin_przydatnosci",
            "data_przyjecia",
            "data_wydania",
        ]
    ]


KONFIGURACJA_KOLUMN = {
    "indeks": st.column_config.TextColumn("Indeks SKU", width="small"),
    "nazwa": st.column_config.TextColumn("Nazwa towaru", width="large"),
    "kategoria": st.column_config.TextColumn("Kategoria", width="medium"),
    "liczba": st.column_config.NumberColumn("Stan (szt.)", format="%d szt."),
    "zapotrzebowanie_14d": st.column_config.NumberColumn("Zapotrzebowanie 14d", format="%d szt."),
    "cena_netto": st.column_config.NumberColumn("Netto (szt.)", format="%.2f zł"),
    "stawka_vat": st.column_config.NumberColumn("VAT", format="%d%%"),
    "cena_brutto": st.column_config.NumberColumn("Brutto (szt.)", format="%.2f zł"),
    "wartosc_netto": st.column_config.NumberColumn("Wartość netto", format="%.2f zł"),
    "wartosc_brutto": st.column_config.NumberColumn("Wartość brutto", format="%.2f zł"),
    "dni_do_konca": st.column_config.NumberColumn("Dni do terminu", format="%d dni"),
    "termin_przydatnosci": st.column_config.TextColumn("Termin ważności"),
    "data_przyjecia": st.column_config.TextColumn("Data przyjęcia"),
    "data_wydania": st.column_config.TextColumn("Data wydania"),
}

# Wyraźny komunikat po ostatniej operacji przyjęcia lub wydania
if st.session_state["komunikat"] is not None:
    st.success(st.session_state["komunikat"])

df_baza = st.session_state["towary"]
wartosc_magazynu_netto = float((df_baza["liczba"] * df_baza["cena_netto"]).sum())
wartosc_magazynu_brutto = float((df_baza["liczba"] * df_baza["cena_brutto"]).sum())

# Górny pasek podsumowania (KPI)
k1, k2, k3, k4 = st.columns(4)
k1.metric("Liczba indeksów (SKU)", len(df_baza))
k2.metric("Łączny stan / Zapotrzebowanie 14d", f"{int(df_baza['liczba'].sum())} / {int(df_baza['zapotrzebowanie_14d'].sum())} szt.")
k3.metric("Wartość magazynu netto", f"{wartosc_magazynu_netto:.2f} zł")
k4.metric("Wartość magazynu brutto", f"{wartosc_magazynu_brutto:.2f} zł")

st.divider()

# Dwukolumnowy układ: po lewej formularz ruchu, po prawej wyszukiwarka + tabela główna
kol_lewa, kol_prawa = st.columns([1.05, 1.95], gap="large")

with kol_lewa:
    st.subheader("📝 Przyjęcie / Wydanie")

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
        srodek = wybrany_gotowiec.split("—", 1)[1].strip()
        domyslna_nazwa = srodek.rsplit("(", 1)[0].strip()

    with st.form("formularz_ruchu", clear_on_submit=False):
        nazwa_towaru = st.text_input(
            "Towar (nazwa lub indeks SKU)",
            value=domyslna_nazwa,
            placeholder="np. Masło ekstra 82% (200 g) lub SKU-010",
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

        c1, c2, c3 = st.columns(3)
        with c1:
            cena_netto = st.number_input("Cena netto (zł)", min_value=0.0, step=0.1, value=5.0)
        with c2:
            stawka_vat = st.selectbox("VAT (%)", options=[5, 8, 23], index=0)
        with c3:
            zapotrzebowanie_14d = st.number_input(
                "Zapotrzebowanie 14d (szt.)", min_value=0, step=1, value=15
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
                    cena_netto=float(cena_netto),
                    stawka_vat=int(stawka_vat),
                    zapotrzebowanie_14d=int(zapotrzebowanie_14d),
                )
                st.session_state["komunikat"] = (
                    f"✅ DODANO DO MAGAZYNU: {nazwa_towaru.strip()} — +{int(ilosc)} szt. "
                    f"(data przyjęcia: {data_przyjecia}, netto: {float(cena_netto):.2f} zł, "
                    f"VAT: {int(stawka_vat)}%, zapotrzebowanie 14d: {int(zapotrzebowanie_14d)} szt.)"
                )
            else:
                st.session_state["towary"] = wydanie(
                    st.session_state["towary"],
                    nazwa_towaru,
                    int(ilosc),
                    data_wydania=data_wydania,
                )
                st.session_state["komunikat"] = (
                    f"📤 WYDANO Z MAGAZYNU: {nazwa_towaru.strip()} — -{int(ilosc)} szt. "
                    f"(data wydania: {data_wydania})"
                )
            st.rerun()
        except ValueError as blad:
            st.error(f"Błąd operacji: {blad}")

with kol_prawa:
    st.subheader("🔎 Wyszukiwarka, filtry i sortowanie")

    w1, w2 = st.columns([2, 1])
    with w1:
        fraza_wyszukiwania = st.text_input(
            "Szukaj produktu (indeks SKU, nazwa, kategoria)",
            placeholder="Wpisz np. SKU-010, masło, nabiał lub sok...",
        )
    with w2:
        kategorie_w_bazie = sorted(st.session_state["towary"]["kategoria"].unique().tolist())
        wybrana_kategoria = st.selectbox(
            "Filtr kategorii",
            options=["Wszystkie"] + kategorie_w_bazie,
        )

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
        column_config=KONFIGURACJA_KOLUMN,
    )

# Dodatkowa tabela: termin przydatności krótszy niż 1 tydzień (< 7 dni)
st.divider()
st.subheader("⏳ Termin przydatności krótszy niż 1 tydzień (< 7 dni)")

df_krotki_termin = pobierz_krotki_termin(st.session_state["towary"], max_dni=7)
if df_krotki_termin.empty:
    st.info("Brak produktów z terminem przydatności krótszym niż 7 dni.")
else:
    st.warning(
        f"Znaleziono {len(df_krotki_termin)} pozycji z terminem przydatności krótszym niż 7 dni — "
        "wymagają pilnej rotacji lub wyprzedaży."
    )
    df_krotki_posortowany = sortuj_towary(
        df_krotki_termin, kryterium="termin_przydatnosci", rosnaco=True
    )
    st.dataframe(
        _przygotuj_widok_tabeli(df_krotki_posortowany),
        use_container_width=True,
        hide_index=True,
        column_config=KONFIGURACJA_KOLUMN,
    )

# Kontrola niskich stanów magazynowych
st.divider()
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
        column_config=KONFIGURACJA_KOLUMN,
    )
    
