from datetime import date, timedelta
import random
import pandas as pd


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

    # (nazwa, kategoria, dni_do_konca_terminu, dni_temu_przyjeto, cena_netto, vat_procent)
    # Celowo dodano kilka produktów z krótkim terminem (< 7 dni), aby przetestować dodatkową tabelę.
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
    kategoria: str =
