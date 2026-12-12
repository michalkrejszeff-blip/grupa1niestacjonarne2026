import random
import pandas as pd


def generuj_towary(seed: int = 42) -> pd.DataFrame:
    """Generuje początkowy stan magazynu spożywczego z powtarzalnymi liczbami."""
    rng = random.Random(seed)
    
    # 7 przykładowych towarów dla magazynu spożywczego
    produkty = [
        "Mąka pszenna typ 500 (1 kg)",
        "Cukier biały kryształ (1 kg)",
        "Olej rzepakowy (1 l)",
        "Makaron świderki (500 g)",
        "Ryż biały długoziarnisty (1 kg)",
        "Kawa mielona (500 g)",
        "Mleko UHT 3,2% (1 l)",
    ]
    
    # Losujemy początkową liczbę sztuk (od 5 do 50) dla każdego towaru
    dane = [
        {"nazwa": produkt, "liczba": rng.randint(5, 50)}
        for produkt in produkty
    ]
    
    df = pd.DataFrame(dane)
    df["nazwa"] = df["nazwa"].astype(str)
    df["liczba"] = df["liczba"].astype(int)
    return df


def przyjecie(df: pd.DataFrame, nazwa: str, n: int) -> pd.DataFrame:
    """Rejestruje dostawę (przyjęcie) n sztuk towaru do magazynu."""
    nazwa_czysta = nazwa.strip()
    if not nazwa_czysta:
        raise ValueError("Nazwa towaru nie może być pusta.")
    if n <= 0:
        raise ValueError("Liczba przyjmowanych sztuk musi być większa od zera.")

    # Pracujemy na kopii DataFrame (wymaganie 3)
    nowy_df = df.copy()

    # Sprawdzamy, czy towar istnieje już w magazynie (bez rozróżniania wielkości liter)
    maska = nowy_df["nazwa"].str.lower() == nazwa_czysta.lower()

    if maska.any():
        # Aktualizacja stanu istniejącego towaru (bezpiecznie dla pandas 3.x)
        nowy_df.loc[maska, "liczba"] = nowy_df.loc[maska, "liczba"] + int(n)
    else:
        # Dodanie nowego towaru za pomocą pd.concat (wymaganie 3)
        nowy_wiersz = pd.DataFrame([{"nazwa": nazwa_czysta, "liczba": int(n)}])
        nowy_df = pd.concat([nowy_df, nowy_wiersz], ignore_index=True)

    return nowy_df


def wydanie(df: pd.DataFrame, nazwa: str, n: int) -> pd.DataFrame:
    """Rejestruje wydanie n sztuk towaru z magazynu."""
    nazwa_czysta = nazwa.strip()
    if not nazwa_czysta:
        raise ValueError("Nazwa towaru nie może być pusta.")
    if n <= 0:
        raise ValueError("Liczba wydawanych sztuk musi być większa od zera.")

    nowy_df = df.copy()
    maska = nowy_df["nazwa"].str.lower() == nazwa_czysta.lower()

    # Sprawdzenie, czy towar w ogóle istnieje w kartotece
    if not maska.any():
        raise ValueError(f"Brak towaru '{nazwa_czysta}' w magazynie.")

    aktualny_stan = int(nowy_df.loc[maska, "liczba"].iloc[0])

    # Sprawdzenie, czy na stanie jest wystarczająca liczba sztuk
    if aktualny_stan < n:
        raise ValueError(
            f"Niewystarczający stan towaru '{nazwa_czysta}'. "
            f"Dostępne: {aktualny_stan} szt., próba wydania: {n} szt."
        )

    # Odjęcie wydanej liczby sztuk (jeśli wyjdzie 0, wiersz zostaje w tabeli)
    nowy_df.loc[maska, "liczba"] = aktualny_stan - int(n)
    return nowy_df


def pobierz_niskie_stany(df: pd.DataFrame, prog: int = 10) -> pd.DataFrame:
    """Dodatkowa funkcja: zwraca towary, których stan jest mniejszy lub równy progowi."""
    return df.loc[df["liczba"] <= prog].copy()
