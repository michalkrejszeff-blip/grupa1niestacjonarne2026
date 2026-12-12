from datetime import date, timedelta
import random
import pandas as pd


def generuj_towary(seed: int = 42) -> pd.DataFrame:
    """Generuje początkowy stan magazynu spożywczego z kategoriami, datami i powtarzalnymi stanami."""
    rng = random.Random(seed)
    dzis = pd.Timestamp(date.today())

    # 7 przykładowych towarów spożywczych: (nazwa, kategoria, dni_do_konca_terminu, dni_temu_przyjeto)
    produkty = [
        ("Mąka pszenna typ 500 (1 kg)", "Zboża i mąki", 180, 14),
        ("Cukier biały kryształ (1 kg)", "Cukier i wyroby sypkie", 365, 20),
        ("Olej rzepakowy (1 l)", "Tłuszcze", 240, 10),
        ("Makaron świderki (500 g)", "Zboża i mąki", 300, 7),
        ("Ryż biały długoziarnisty (1 kg)", "Zboża i mąki", 270, 12),
        ("Kawa mielona (500 g)", "Kawa i herbata", 210, 5),
        ("Mleko UHT 3,2% (1 l)", "Nabiał i napoje", 45, 3),
    ]

    dane = []
    for nazwa, kategoria, dni_waznosci, dni_przyjecia in produkty:
        # Losujemy, czy towar miał już wcześniej jakieś wydanie
        mialo_wydanie = rng.choice([True, False])
        data_wyd = (
            dzis - pd.Timedelta(days=rng.randint(1, max(1, dni_przyjecia)))
            if mialo_wydanie
            else pd.NaT
        )

        dane.append(
            {
                "nazwa": nazwa,
                "kategoria": kategoria,
                "liczba": rng.randint(5, 50),
                "termin_przydatnosci": dzis + pd.Timedelta(days=dni_waznosci),
                "data_przyjecia": dzis - pd.Timedelta(days=dni_przyjecia),
                "data_wydania": data_wyd,
            }
        )

    df = pd.DataFrame(dane)
    df["nazwa"] = df["nazwa"].astype(str)
    df["kategoria"] = df["kategoria"].astype(str)
    df["liczba"] = df["liczba"].astype(int)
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
) -> pd.DataFrame:
    """Rejestruje dostawę (przyjęcie) n sztuk towaru do magazynu."""
    nazwa_czysta = nazwa.strip()
    kategoria_czysta = kategoria.strip() or "Inne spożywcze"

    if not nazwa_czysta:
        raise ValueError("Nazwa towaru nie może być pusta.")
    if n <= 0:
        raise ValueError("Liczba przyjmowanych sztuk musi być większa od zera.")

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

    # Pracujemy na kopii DataFrame
    nowy_df = df.copy()
    maska = nowy_df["nazwa"].str.lower() == nazwa_czysta.lower()

    if maska.any():
        # Aktualizacja stanu, daty przyjęcia oraz (opcjonalnie) kategorii i terminu
        nowy_df.loc[maska, "liczba"] = nowy_df.loc[maska, "liczba"] + int(n)
        nowy_df.loc[maska, "data_przyjecia"] = przyjecie_ts
        if kategoria and kategoria.strip():
            nowy_df.loc[maska, "kategoria"] = kategoria_czysta
        if termin_przydatnosci is not None:
            nowy_df.loc[maska, "termin_przydatnosci"] = termin_ts
    else:
        # Dodanie nowego towaru wyłącznie przez pd.concat(..., ignore_index=True)
        nowy_wiersz = pd.DataFrame(
            [
                {
                    "nazwa": nazwa_czysta,
                    "kategoria": kategoria_czysta,
                    "liczba": int(n),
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
    """Rejestruje wydanie n sztuk towaru z magazynu i aktualizuje datę wydania."""
    nazwa_czysta = nazwa.strip()
    if not nazwa_czysta:
        raise ValueError("Nazwa towaru nie może być pusta.")
    if n <= 0:
        raise ValueError("Liczba wydawanych sztuk musi być większa od zera.")

    wydanie_ts = (
        pd.Timestamp(data_wydania)
        if data_wydania is not None
        else pd.Timestamp(date.today())
    )

    nowy_df = df.copy()
    maska = nowy_df["nazwa"].str.lower() == nazwa_czysta.lower()

    if not maska.any():
        raise ValueError(f"Brak towaru '{nazwa_czysta}' w magazynie.")

    aktualny_stan = int(nowy_df.loc[maska, "liczba"].iloc[0])

    if aktualny_stan < n:
        raise ValueError(
            f"Niewystarczający stan towaru '{nazwa_czysta}'. "
            f"Dostępne: {aktualny_stan} szt., próba wydania: {n} szt."
        )

    # Aktualizacja stanu i daty wydania; przy stanie 0 wiersz pozostaje w tabeli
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

    # Dla tekstu sortujemy bez względu na wielkość liter poprzez pomocniczy klucz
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


def pobierz_niskie_stany(df: pd.DataFrame, prog: int = 10) -> pd.DataFrame:
    """Zwraca towary, których stan jest mniejszy lub równy progowi."""
    return df.loc[df["liczba"] <= prog].copy()
