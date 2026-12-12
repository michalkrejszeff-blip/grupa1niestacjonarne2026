from datetime import date, timedelta
import random
import pandas as pd
import streamlit as st


def _formatuj_indeks(numer: int) -> str:
    """Zwraca czytelny indeks towarowy w formacie SKU-001."""
    return f"SKU-{numer:03d}"


def _nastepny_indeks(df: pd.DataFrame) -> str:
    """Wyznacza kolejny unikalny indeks SKU na podstawie istniejących wierszy."""
    if df.empty or "indeks" not in df.columns:
        return _formatuj_indeks(1)

    numery = []
    for val in df["indeks"].dropna().astype(str):
        if val.startswith("SKU-"):
            czesc = val.replace("SKU-", "", 1)
            if czesc.isdigit():
                numery.append(int(czesc))

    nastepny = (max(numery) + 1) if numery else (len(df) + 1)
    return _formatuj_indeks(nastepny)


def _dopasuj_towar(df: pd.DataFrame, identyfikator: str) -> pd.Series:
    """Zwraca maskę logiczną dopasowującą towar po nazwie lub indeksie SKU."""
    szukany = identyfikator.strip().lower()
    dopasowanie_nazwa = df["nazwa"].str.lower() == szukany
    dopasowanie_indeks = (
        df["indeks"].str.lower() == szukany
        if "indeks" in df.columns
        else pd.Series(False, index=df.index)
    )
    return dopasowanie_nazwa | dopasowanie_indeks


def generuj_towary(seed: int = 42) -> pd.DataFrame:
    """Generuje początkowy stan magazynu spożywczego z cenami, terminami i zapotrzebowaniem."""
    rng = random.Random(seed)
    dzis = pd.Timestamp(date.today())

    produkty = [
        ("Mąka pszenna typ 500 (1 kg)", "Zboża i mąki", 180, 14, 3.20, 5),
        ("Cukier biały kryształ (1 kg)", "Cukier i wyroby sypkie", 365, 20, 4.10, 5),
        ("Olej rzepakowy (1 l)", "Tłuszcze", 240, 10, 7.50, 5),
        ("Makaron świderki (500 g)", "Zboża i mąki", 300, 7, 3.80, 5),
        ("Ryż biały długoziarnisty (1 kg)", "Zboża i mąki", 270, 12, 4.60, 5),
        ("Kawa mielona (500 g)", "Kawa i herbata", 210, 5, 19.90, 23),
        ("Mleko UHT 3,2% (1 l)", "Nabiał i napoje", 21, 3, 3.40, 5),
        ("Płatki owsiane górskie (500 g)", "Zboża i mąki", 150, 9, 4.20, 5),
        ("Kasza gryczana prażona (4x100 g)", "Cukier i wyroby sypkie", 290, 15, 6.40, 5),
        ("Masło ekstra 82% (200 g)", "Nabiał i napoje", 5, 2, 6.90, 5),
        ("Tuńczyk w kawałkach w oleju (170 g)", "Konserwy i przetwory", 540, 25, 7.80, 8),
        ("Passata pomidorowa (500 g)", "Konserwy i przetwory", 320, 11, 4.90, 5),
        ("Herbata czarna liściasta (100 g)", "Kawa i herbata", 400, 18, 9.50, 8),
        ("Sok jabłkowy 100% (1 l)", "Nabiał i napoje", 4, 4, 4.50, 5),
        ("Jogurt naturalny gęsty (400 g)", "Nabiał i napoje", 6, 2, 2.80, 5),
    ]

    dane = []
    for idx, (nazwa, kategoria, dni_waznosci, dni_przyjecia, netto, vat) in enumerate(
        produkty, start=1
    ):
        mialo_wydanie = rng.choice([True, False])
        data_wyd = (
            dzis - pd.Timedelta(days=rng.randint(1, max(1, dni_przyjecia)))
            if mialo_wydanie
            else pd.NaT
        )
        zapotrzebowanie_14d = rng.randint(5, 45)
        brutto = round(float(netto) * (1.0 + float(vat) / 100.0), 2)

        dane.append(
            {
                "indeks": _formatuj_indeks(idx),
                "nazwa": nazwa,
                "kategoria": kategoria,
                "liczba": rng.randint(3, 50),
                "zapotrzebowanie_14d": int(zapotrzebowanie_14d),
                "cena_netto": round(float(netto), 2),
                "stawka_vat": int(vat),
                "cena_brutto": brutto,
                "termin_przydatnosci": dzis + pd.Timedelta(days=dni_waznosci),
                "data_przyjecia": dzis - pd.Timedelta(days=dni_przyjecia),
                "data_wydania": data_wyd,
            }
        )

    df = pd.DataFrame(dane)
    df["indeks"] = df["indeks"].astype(str)
    df["nazwa"] = df["nazwa"].astype(str)
    df["kategoria"] = df["kategoria"].astype(str)
    df["liczba"] = df["liczba"].astype(int)
    df["zapotrzebowanie_14d"] = df["zapotrzebowanie_14d"].astype(int)
    df["cena_netto"] = df["cena_netto"].astype(float)
    df["stawka_vat"] = df["stawka_vat"].astype(int)
    df["cena_brutto"] = df["cena_brutto"].astype(float)
    df["termin_przydatnosci"] = pd.to_datetime(df["termin_przydatnosci"])
    df["data_przyjecia"] = pd.to_datetime(df["data_przyjecia"])
    df["data_wydania"] = pd.to_datetime(df["data_wydania"])
    return df


def przyjecie(
    df: pd.DataFrame,
    nazwa: str,
    n: int,
    kategoria: str = "Inne spożywcze",
    termin_przydatnosci: date | None = None,
    data_przyjecia: date | None = None,
    cena_netto: float | None = None,
    stawka_vat: int = 5,
    zapotrzebowanie_14d: int | None = None,
) -> pd.DataFrame:
    """Rejestruje dostawę (przyjęcie) n sztuk towaru (po nazwie lub indeksie SKU)."""
    nazwa_czysta = nazwa.strip()
    kategoria_czysta = kategoria.strip() or "Inne spożywcze"

    if not nazwa_czysta:
        raise ValueError("Nazwa lub indeks towaru nie może być pusty.")
    if n <= 0:
        raise ValueError("Liczba przyjmowanych sztuk musi być większa od zera.")
    if cena_netto is not None and cena_netto < 0:
        raise ValueError("Cena netto nie może być ujemna.")
    if zapotrzebowanie_14d is not None and zapotrzebowanie_14d < 0:
        raise ValueError("Zapotrzebowanie na 14 dni nie może być ujemne.")

    termin_ts = (
        pd.Timestamp(termin_przydatnosci)
        if termin_przydatnosci is not None
        else pd.Timestamp(date.today() + timedelta(days=90))
    )
    przyjecie_ts = (
        pd.Timestamp(data_przyjecia)
        if data_przyjecia is not None
        else pd.Timestamp(date.today())
    )

    nowy_df = df.copy()
    maska = _dopasuj_towar(nowy_df, nazwa_czysta)

    if maska.any():
        nowy_df.loc[maska, "liczba"] = nowy_df.loc[maska, "liczba"] + int(n)
        nowy_df.loc[maska, "data_przyjecia"] = przyjecie_ts
        if kategoria and kategoria.strip():
            nowy_df.loc[maska, "kategoria"] = kategoria_czysta
        if termin_przydatnosci is not None:
            nowy_df.loc[maska, "termin_przydatnosci"] = termin_ts

        if cena_netto is not None:
            nowy_netto = round(float(cena_netto), 2)
            nowy_vat = int(stawka_vat)
            nowy_brutto = round(nowy_netto * (1.0 + nowy_vat / 100.0), 2)
            nowy_df.loc[maska, "cena_netto"] = nowy_netto
            nowy_df.loc[maska, "stawka_vat"] = nowy_vat
            nowy_df.loc[maska, "cena_brutto"] = nowy_brutto

        if zapotrzebowanie_14d is not None:
            nowy_df.loc[maska, "zapotrzebowanie_14d"] = int(zapotrzebowanie_14d)
    else:
        nowy_indeks = _nastepny_indeks(nowy_df)
        netto_val = round(float(cena_netto if cena_netto is not None else 5.00), 2)
        vat_val = int(stawka_vat)
        brutto_val = round(netto_val * (1.0 + vat_val / 100.0), 2)
        zap_val = int(zapotrzebowanie_14d if zapotrzebowanie_14d is not None else 15)

        nowy_wiersz = pd.DataFrame(
            [
                {
                    "indeks": nowy_indeks,
                    "nazwa": nazwa_czysta,
                    "kategoria": kategoria_czysta,
                    "liczba": int(n),
                    "zapotrzebowanie_14d": zap_val,
                    "cena_netto": netto_val,
                    "stawka_vat": vat_val,
                    "cena_brutto": brutto_val,
                    "termin_przydatnosci": termin_ts,
                    "data_przyjecia": przyjecie_ts,
                    "data_wydania": pd.NaT,
                }
            ]
        )
        nowy_df = pd.concat([nowy_df, nowy_wiersz], ignore_index=True)

    return nowy_df


def wydanie(
    df: pd.DataFrame,
    nazwa: str,
    n: int,
    data_wydania: date | None = None,
) -> pd.DataFrame:
    """Rejestruje wydanie n sztuk towaru (po nazwie lub indeksie SKU)."""
    nazwa_czysta = nazwa.strip()
    if not nazwa_czysta:
        raise ValueError("Nazwa lub indeks towaru nie może być pusty.")
    if n <= 0:
        raise ValueError("Liczba wydawanych sztuk musi być większa od zera.")

    wydanie_ts = (
        pd.Timestamp(data_wydania)
        if data_wydania is not None
        else pd.Timestamp(date.today())
    )

    nowy_df = df.copy()
    maska = _dopasuj_towar(nowy_df, nazwa_czysta)

    if not maska.any():
        raise ValueError(f"Brak towaru '{nazwa_czysta}' w magazynie.")

    aktualny_stan = int(nowy_df.loc[maska, "liczba"].iloc[0])

    if aktualny_stan < n:
        raise ValueError(
            f"Niewystarczający stan towaru '{nazwa_czysta}'. "
            f"Dostępne: {aktualny_stan} szt., próba wydania: {n} szt."
        )

    nowy_df.loc[maska, "liczba"] = aktualny_stan - int(n)
    nowy_df.loc[maska, "data_wydania"] = wydanie_ts
    return nowy_df


def sortuj_towary(
    df: pd.DataFrame,
    kryterium: str = "alfabet",
    rosnaco: bool = True,
) -> pd.DataFrame:
    """Sortuje towary według: alfabet, termin_przydatnosci, data_przyjecia lub data_wydania."""
    mapa_kolumn = {
        "alfabet": "nazwa",
        "termin_przydatnosci": "termin_przydatnosci",
        "data_przyjecia": "data_przyjecia",
        "data_wydania": "data_wydania",
    }

    if kryterium not in mapa_kolumn:
        raise ValueError(
            f"Nieznane kryterium sortowania: '{kryterium}'. "
            f"Dostępne: {', '.join(mapa_kolumn.keys())}."
        )

    kolumna = mapa_kolumn[kryterium]

    if kolumna == "nazwa":
        posortowane = df.assign(_klucz_tekst=df["nazwa"].str.lower()).sort_values(
            by="_klucz_tekst",
            ascending=rosnaco,
            na_position="last",
        )
        return posortowane.drop(columns=["_klucz_tekst"]).reset_index(drop=True)

    return df.sort_values(
        by=kolumna,
        ascending=rosnaco,
        na_position="last",
    ).reset_index(drop=True)


def szukaj_towary(
    df: pd.DataFrame,
    fraza: str = "",
    kategoria: str = "Wszystkie",
) -> pd.DataFrame:
    """Filtruje towary po frazie (indeks SKU, nazwa, kategoria) oraz wybranej kategorii."""
    wynik = df.copy()

    if kategoria and kategoria != "Wszystkie":
        wynik = wynik.loc[wynik["kategoria"] == kategoria]

    fraza_czysta = fraza.strip().lower()
    if fraza_czysta:
        maska_fraza = (
            wynik["indeks"].str.lower().str.contains(fraza_czysta, regex=False)
            | wynik["nazwa"].str.lower().str.contains(fraza_czysta, regex=False)
            | wynik["kategoria"].str.lower().str.contains(fraza_czysta, regex=False)
        )
        wynik = wynik.loc[maska_fraza]

    return wynik.reset_index(drop=True)


def pobierz_krotki_termin(df: pd.DataFrame, max_dni: int = 7) -> pd.DataFrame:
    """Zwraca towary, których termin przydatności jest krótszy niż max_dni (domyślnie < 7 dni)."""
    dzis = pd.Timestamp(date.today())
    dni_do_konca = (df["termin_przydatnosci"] - dzis).dt.days
    return df.loc[dni_do_konca < max_dni].copy().reset_index(drop=True)


def pobierz_niskie_stany(df: pd.DataFrame, prog: int = 10) -> pd.DataFrame:
    """Zwraca towary, których stan jest mniejszy lub równy progowi."""
    return df.loc[df["liczba"] <= prog].copy().reset_index(drop=True)


st.set_page_config(
    page_title="Magazyn Spożywczy",
    page_icon="📦",
    layout="wide",
)

st.title("📦 Magazyn Towarów Spożywczych")
st.caption("Etap 1 • Pamięć sesji • Indeksy SKU, ceny netto/brutto, zapotrzebowanie 14d i kontrola terminów")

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

if st.session_state["komunikat"] is not None:
    st.success(st.session_state["komunikat"])

df_baza = st.session_state["towary"]
wartosc_magazynu_netto = float((df_baza["liczba"] * df_baza["cena_netto"]).sum())
wartosc_magazynu_brutto = float((df_baza["liczba"] * df_baza["cena_brutto"]).sum())

k1, k2, k3, k4 = st.columns(4)
k1.metric("Liczba indeksów (SKU)", len(df_baza))
k2.metric(
    "Łączny stan / Zapotrzebowanie 14d",
    f"{int(df_baza['liczba'].sum())} / {int(df_baza['zapotrzebowanie_14d'].sum())} szt.",
)
k3.metric("Wartość magazynu netto", f"{wartosc_magazynu_netto:.2f} zł")
k4.metric("Wartość magazynu brutto", f"{wartosc_magazynu_brutto:.2f} zł")

st.divider()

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
