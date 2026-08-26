import pytest

from app.departments import Department
from app.routing import constrained_department

CLEAR_CASES = [
    ("Prosze o urlop wypoczynkowy od 2 do 6 wrzesnia.", Department.KADRY),
    ("Chce zlozyc wniosek o urlop na zadanie.", Department.KADRY),
    ("Przesylam L4 od lekarza.", Department.KADRY),
    ("Kiedy dostane PIT-11?", Department.KADRY),
    ("Potrzebuje zaswiadczenia o zatrudnieniu.", Department.KADRY),
    ("Kopia paska wynagrodzen za lipiec.", Department.KADRY),
    ("Rozliczenie delegacji do Krakowa.", Department.KADRY),
    ("Skladki ZUS z zeszlego miesiaca.", Department.KADRY),
    ("Nowy pracownik, trzeba przygotowac onboarding.", Department.HUMAN_RESOURCES),
    ("Chcialbym omowic aneks do umowy.", Department.HUMAN_RESOURCES),
    ("Zglaszam mobbing ze strony przelozonego.", Department.HUMAN_RESOURCES),
    ("Porozmawiajmy o podwyzce i awansie.", Department.HUMAN_RESOURCES),
    ("Chce zapisac sie na szkolenie.", Department.HUMAN_RESOURCES),
    ("Nie dziala mi komputer.", Department.HELP_DESK),
    ("Drukarka w 204 nie drukuje.", Department.HELP_DESK),
    ("Excel wywala blad.", Department.HELP_DESK),
    ("Zapomnialem hasla i konto jest zablokowane.", Department.HELP_DESK),
    ("Prosze o dostep do VPN.", Department.IT),
    ("Serwer bazy danych nie odpowiada.", Department.IT),
    ("Podejrzenie phishingu na skrzynce.", Department.IT),
    ("Mail z prosba o haslo, wyglada na oszustwo.", Department.IT),
    ("Klimatyzacja w sali nie dziala.", Department.OTHER),
    ("Cieknie kran w lazience.", Department.OTHER),
    ("Zepsul sie ekspres do kawy w kuchni.", Department.OTHER),
    ("Prosze o karte parkingowa.", Department.OTHER),
    ("Urlop szkoleniowy na przyszly tydzien.", Department.KADRY),
    ("Wniosek o zaswiadczenie o zatrudnieniu do banku.", Department.KADRY),
]

# Same boundaries, different phrasing than the short examples above.
HARD_CASES = [
    ("Od jutra biore wolne, trzy dni wypoczynku.", Department.KADRY),
    ("Lekarz wystawil mi zwolnienie na caly tydzien.", Department.KADRY),
    ("Kiedy wplynie pensja za sierpien?", Department.KADRY),
    ("Bank prosi o potwierdzenie zatrudnienia i wysokosci wyplaty.", Department.KADRY),
    ("Chce rozliczyc wyjazd sluzbowy do Poznania.", Department.KADRY),
    ("Nie zgadza mi sie ewidencja godzin z zeszlego tygodnia.", Department.KADRY),
    ("Wniosek o urlop ojcowski od pazdziernika.", Department.KADRY),
    ("Nadgodziny z soboty nie weszly na liste plac.", Department.KADRY),
    ("Potrzebuje druku do ZUS, RP-7.", Department.KADRY),
    ("Kopia paska za czerwiec, ksiegowosc w banku tego chce.", Department.KADRY),
    ("Wysylam CV, chcialbym aplikowac na stanowisko juniora.", Department.HUMAN_RESOURCES),
    ("Chce zlozyc wypowiedzenie umowy o prace.", Department.HUMAN_RESOURCES),
    ("Dostalem oferte z rynku, porozmawiajmy o podwyzce.", Department.HUMAN_RESOURCES),
    ("Nowy kolega zaczyna w poniedzialek, trzeba go wdrozyc.", Department.HUMAN_RESOURCES),
    ("Zglaszam nierowne traktowanie przez przelozonego.", Department.HUMAN_RESOURCES),
    ("Chce skorzystac z karty multisport.", Department.HUMAN_RESOURCES),
    ("Prosze o aneks zmieniajacy etat na cztery piete.", Department.HUMAN_RESOURCES),
    ("Kiedy wychodzi ocena roczna w tym roku?", Department.HUMAN_RESOURCES),
    ("Odpalmy rekrutacje na zastępstwo w zespole.", Department.HUMAN_RESOURCES),
    ("Chce odejsc z firmy z koncem miesiaca.", Department.HUMAN_RESOURCES),
    ("Nie moge polaczyc sie z VPN z domu.", Department.IT),
    ("Prosze o konto w GitLabie do projektu billing.", Department.IT),
    ("Serwer poczty wewnetrznej nie odpowiada od godziny.", Department.IT),
    ("Ktos wyslal maila z linkiem do logowania, wyglada na oszustwo.", Department.IT),
    ("Potrzebuje uprawnien do Jiry i Confluence.", Department.IT),
    ("Firewall blokuje tunel do srodowiska klienta.", Department.IT),
    ("Baza produkcyjna zwraca timeout przy raporcie.", Department.IT),
    ("Chce kupic licencje JetBrains dla zespolu.", Department.IT),
    ("Wycieklo haslo do konta, to wyglada na phishing.", Department.IT),
    ("Prosze o uprawnienia do repozytorium Git.", Department.IT),
    ("Outlook nie pobiera nowej poczty od rana.", Department.HELP_DESK),
    ("Laptop sie nie wlacza, dioda tylko miga.", Department.HELP_DESK),
    ("Zablokowalo mi konto po kilku zlych haslach.", Department.HELP_DESK),
    ("Excel sypie sie przy otwieraniu makr.", Department.HELP_DESK),
    ("Drukarka na trzecim pietrze pluje zolta kartka.", Department.HELP_DESK),
    ("Teams nie widzi kamery na spotkaniu.", Department.HELP_DESK),
    ("Zapomnialem PINu do Windowsa na sluzbowym laptopie.", Department.HELP_DESK),
    ("Sluchawki sluzbowe milcza, na callu cisza.", Department.HELP_DESK),
    ("Monitor miga i gasnie co chwile.", Department.HELP_DESK),
    ("Nie moge sie zalogowac do komputera po urlopie.", Department.HELP_DESK),
    ("W sali B jest za goraco, klimatyzacja dmucha cieplem.", Department.OTHER),
    ("Woda cieknie spod kranu w lazienke na 2 pietrze.", Department.OTHER),
    ("Nie ma swiatla w kuchni, zarowka padla.", Department.OTHER),
    ("Zepsuty ekspres, nikt nie zrobi kawy w kuchni.", Department.OTHER),
    ("Prosze o karte parkingowa na podziemie.", Department.OTHER),
    ("Po zalaniu sufitu w open space trzeba wezwac ekiepe.", Department.OTHER),
    ("Faktura od cateringu za lunch nie zostala oplacona.", Department.OTHER),
    ("Recepcja nie moze znalezc klucza do sali 12.", Department.OTHER),
    ("Ktos zostawil meble na korytarzu, nie da sie przejsc.", Department.OTHER),
    ("Ksiegowosc pyta o fakture za taksowke, to nie IT.", Department.OTHER),
    (
        "Jade na dwa dni do klienta w Gdansku, jakie druki wypelnic przed wyjazdem.",
        Department.KADRY,
    ),
    ("Chce karte na silownie w pakiecie extra.", Department.HUMAN_RESOURCES),
    ("Chce zejsc na czesc etatu od listopada, kto przygotuje papiery.", Department.HUMAN_RESOURCES),
    (
        "Brakuje nam osoby w marketingu, kogo poprosic zeby ktos sie odezwal.",
        Department.HUMAN_RESOURCES,
    ),
    ("Wirtualka z srodowiskiem deweloperskim nie wstaje po restarcie.", Department.IT),
    ("Krzeslo przy biurku sie zlamalo, nie da sie na nim siedziec.", Department.OTHER),
]

# No distinctive stem: the agent classifies from the department descriptions.
UNKEYED_CASES = [
    (
        "Nie bedzie mnie w pracy od poniedzialku do srody, jak to zglosic zeby nie bylo "
        "absencji nieusprawiedliwionej."
    ),
    "Lekarz kazal lezec w domu do konca tygodnia, kogo powiadomic o nieobecnosci.",
    "Na konto wpadlo mniej niz zwykle za ten miesiac, kto to sprawdzi.",
    "Bank chce papier ze u was pracuje i od kiedy, bez tego nie dadza kredytu.",
    "W RCP nie mam wpisanej soboty, a bylem na hali.",
    "Urzad skarbowy pyta o moj przychod zeszly rok, macie jakis urzedowy druk.",
    "Chce wziac jutro dzien wolnego na sprawy urzedowe.",
    "Dziecko zostalo w domu chore, nie przyjde, czy to sie wlicza jak choroba opiekuncza.",
    "Chcialbym zobaczyc ile brutto i netto dostaje co miesiac, nie mam tego w mailu.",
    "Wysylam zycorys, chcialbym dolaczyc do zespolu sprzedazy.",
    "Chce zakonczyc wspolprace z koncem kwartalu, z kim to omowic.",
    "Dostalem oferte indziej, chcialbym tu zarabiac wiecej niz teraz.",
    "Tomek zaczyna w poniedzialek, kto mu pokaze firme i ludzi.",
    "Szef krzyczy na mnie przy ludziach, chce to zglosic formalnie.",
    "Chce isc na kurs wystapien publicznych, czy firma to pokryje.",
    "Chce omowic sciezke rozwoju na nastepny rok, nie stawke.",
    "Z domu nie moge wejsc na zdalny pulpit do sieci biurowej.",
    "Wrzuccie mnie do projektu w Bitbucket, nie widze branchy kolegow.",
    "Oracle na srodowisku testowym nie odpowiada od poludnia.",
    "Dostalem wiadomosc z prosba o potwierdzenie danych do logowania, wyglada sztucznie.",
    "Zespol potrzebuje IntelliJ, kto to zamawia.",
    "Wifi na calym trzecim pietrze padlo, nie tylko przy moim biurku.",
    "Webhook z Slacka do naszego CRM nie dochodzi.",
    "Ktos dzwonil podajac sie za infolinie i pytal o kod z SMS do konta firmowego.",
    "Potrzebujemy nowego certyfikatu na strone intranetowa, stary konczy sie w piatek.",
    "Word zawiesza sie przy zapisie duzego pliku.",
    "Poczta w przegladarce otwiera pusta strone zamiast skrzynki.",
    "Sluzbowy telefon nie laduje sie od wczoraj.",
    "Nie moge wejsc na swoje konto po weekendzie, pisze ze sesja wygasla.",
    "Touchpad w stacji roboczej nie reaguje na klikniecia.",
    "PowerPoint wyrzuca blad przy starcie prezentacji.",
    "Kursor sam ucieka na bok i nie da sie trafic w ikony.",
    "Glosniki w stacji dokujacej nic nie puszczaja.",
    "Skaner na pietrze nie chce zaciagnac kartki.",
    "Przegladarka co kilka minut wyrzuca mnie z intranetu.",
    "Woda nie splywa z zlewu w kuchni, stoi kaluza.",
    "Kaloryfer w sali B jest zimny od rana.",
    "Okno na korytarzu nie chce sie domknac, ciagnie wiatr.",
    "Rolety w sali konferencyjnej stoja w pol drogi i nie ida dalej.",
    "Winda miedzy pietrami dwa i trzy stoi i piszczy.",
    "Zgubilem identyfikator, nie przejde bramki przy wejsciu.",
    "W kuchni skonczyly sie kubki i talerzyki.",
    "Potrzebujemy krotkiej opinii prawnej do NDA z klientem.",
    "Dostawca kanapek nie przyjechal, nic nie ma na stole.",
]


@pytest.mark.parametrize(("message", "department"), CLEAR_CASES)
def test_clear_signals_pin_the_department(message: str, department: Department) -> None:
    assert constrained_department(message) is department


@pytest.mark.parametrize(("message", "department"), HARD_CASES)
def test_hard_and_novel_wording_is_still_pinned(message: str, department: Department) -> None:
    assert constrained_department(message) is department


def test_unrecognised_wording_is_left_to_the_model() -> None:
    assert constrained_department("Chcialbym zapytac o cos ogolnego.") is None


@pytest.mark.parametrize("message", UNKEYED_CASES)
def test_unkeyed_wording_is_left_to_the_model(message: str) -> None:
    assert constrained_department(message) is None


def test_routing_fixtures_are_unique() -> None:
    pinned = [message for message, _department in CLEAR_CASES + HARD_CASES]
    assert len(HARD_CASES) == 56
    assert len(UNKEYED_CASES) == 44
    assert len(set(pinned)) == len(pinned)
    assert len(set(UNKEYED_CASES)) == 44
    assert set(pinned).isdisjoint(UNKEYED_CASES)
