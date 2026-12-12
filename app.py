import streamlit as st
from magazyn import generuj_towary, przyjecie, wydanie, pobierz_niskie_stany

st.set_page_config(page_title="Magazyn Spożywczy", page_icon="📦", layout="centered")

st.title("📦 Magazyn Towarów Spożywczych")
st.caption("Etap 1: Zarządzanie stanami magazynowymi w pamięci sesji")

# Generujemy dane tylko raz na początku sesji użytkownika
if "towary" not in st.session_state:
    st.session_state["towary"] = generuj_towary(seed=42)

# Sekcja formularza przyjęcia i wydania towaru
st.subheader("Rejestracja ruchu magazynowego (Dostawa / Wydanie)")

with st.form("formularz_ruchu", clear_on_submit=False):
    col1, col2 = st.columns([2, 1])
    
    with col1:
        nazwa_towaru = st.text_input(
            "Towar",
            placeholder="Wpisz nazwę, np. Cukier biały kryształ (1 kg)",
        )
    with col2:
        ilosc = st.number_input("Ilość", min_value=1, step=1, value=1)

    operacja = st.radio(
        "Rodzaj operacji",
        options=["Przyjęcie (Dostawa)", "Wydanie"],
        horizontal=True,
    )

    zatwierdz = st.form_submit_button("Wykonaj operację", use_container_width=True)

# Obsługa zatwierdzenia formularza
if zatwierdz:
    try:
        if operacja == "Przyjęcie (Dostawa)":
            st.session_state["towary"] = przyjecie(
                st.session_state["towary"], nazwa_towaru, int(ilosc)
            )
            st.success(f"Przyjęto na magazyn: {nazwa_towaru.strip()} ({int(ilosc)} szt.).")
        else:
            st.session_state["towary"] = wydanie(
                st.session_state["towary"], nazwa_towaru, int(ilosc)
            )
            st.success(f"Wydano z magazynu: {nazwa_towaru.strip()} ({int(ilosc)} szt.).")
    except ValueError as blad:
        st.error(f"Błąd operacji: {blad}")

st.divider()

# Wyświetlanie głównej tabeli ze stanem magazynu
st.subheader("Aktualny stan magazynu")
df_aktualny = st.session_state["towary"]

# Szybkie metryki podsumowujące
m1, m2 = st.columns(2)
m1.metric("Liczba indeksów (SKU)", len(df_aktualny))
m2.metric("Łączna liczba sztuk", int(df_aktualny["liczba"].sum()))

st.dataframe(df_aktualny, use_container_width=True, hide_index=True)

# Dodatkowa funkcja: Raport niskich stanów (alert uzupełnienia zapasów)
st.divider()
st.subheader("⚠️ Kontrola stanów minimalnych (Alert zamówień)")
prog_minimalny = st.slider("Próg ostrzegawczy (szt.):", min_value=0, max_value=30, value=10)

df_niskie = pobierz_niskie_stany(df_aktualny, prog=prog_minimalny)

if df_niskie.empty:
    st.info("Wszystkie towary mają bezpieczny zapas powyżej wybranego progu.")
else:
    st.warning(f"Towary wymagające uzupełnienia (stan ≤ {prog_minimalny} szt.):")
    st.dataframe(df_niskie, use_container_width=True, hide_index=True)
