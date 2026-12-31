# kategoryzator.py

# Nasz główny słownik z regexami / słowami kluczowymi
CATEGORIES = {
    # Dodano: letniskow
    "mieszkalne": ["mieszkaln", "mieszk", "wielorodzinn", "wielor", "jednorodzinn", "jednor", "bliźniacz", "szeregow", "dom", "letniskow"],
    # Dodano: silos
    "gospodarcze": ["gospodarcz", "garaż", "inwentarsk", "stodoł", "wiat", "chlewn", "obor", "kurnik", "silos"],
    # Dodano: dróg, kanał, oczyszczaln, ściek, zbiornik, sanitarn
    "infrastruktura": ["sieć", "sieci", "przyłącz", "wodociąg", "kanalizac", "gaz", "energetyczn", "stacj", "lini", "kabel", "drog", "dróg", "ulic", "oświetlen", "wod.-kan.", "instal", "kanał", "oczyszczaln", "ściek", "zbiornik", "sanitarn"],
    # Dodano: parking, szkoł, centrum, rekreacj
    "uslugowe": ["usługow", "handlow", "produkcyjn", "magazyn", "biurow", "przemysłow", "zakład", "hal", "pawilon", "sklep", "warsztat", "lok", "parking", "szkoł", "centrum", "rekreacj"],
    "oze": ["fotowolta", "farma", "słoneczn", "wiatrow"],
}


def categorize_investment(rodzaj, szczegoly):
    text_to_search = f"{str(rodzaj)} {str(szczegoly)}".lower()

    # --- TARCZA NA URZĘDNICZĄ LOGIKĘ ---
    # Wycinamy ten konkretny zwrot, żeby nie wyzwalał fałszywych alarmów dla mieszkaniówki
    text_to_search = text_to_search.replace("inny niż budynek mieszkalny jednorodzinny", "inny_obiekt")
    text_to_search = text_to_search.replace("inny niz budynek mieszkalny", "inny_obiekt")

    for category_id, keywords in CATEGORIES.items():
        if any(keyword in text_to_search for keyword in keywords):
            return category_id

    return "inne"