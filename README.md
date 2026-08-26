# AI Message Router

Mikroserwisowe PoC inteligentnego routera wiadomości. Użytkownik wysyła nieustandaryzowane
zgłoszenie na endpoint HTTP, a agent AI oparty o lokalnie uruchomioną **Ollamę** klasyfikuje
treść i **samodzielnie wywołuje narzędzie (`tool` / function calling)**, które wysyła maila do
skrzynki właściwego działu. Wiadomość jest przechwytywana przez MailHoga i ma nagłówek
`Reply-To` ustawiony na adres nadawcy z pierwotnego requestu.

## Architektura

```
                  POST /api/v1/messages
client ─────────────────────────────────────►  api (FastAPI + pydantic-ai)
                                                 │  1. prompt + definicja narzędzia
                                                 ├──────────────────────────────►  ollama (qwen2.5:7b)
                                                 │  2. tool_call: send_email(...)
                                                 │◄──────────────────────────────
                                                 │  3. SMTP :1025
                                                 └──────────────────────────────►  mailhog (UI :8025)
```

| Usługa        | Obraz                    | Rola                                                        | Port hosta |
| ------------- | ------------------------ | ----------------------------------------------------------- | ---------- |
| `api`         | `python:3.13-slim`       | REST API, agent AI, narzędzie `send_email`, Swagger          | 8000       |
| `ollama`      | `ollama/ollama`          | Lokalny silnik LLM (CPU, opcjonalnie GPU)                    | 11434      |
| `ollama-pull` | `ollama/ollama`          | Zadanie jednorazowe – pobiera wagi modelu przed startem API  | –          |
| `mailhog`     | `mailhog/mailhog`        | Serwer przechwytujący pocztę (SMTP + UI)                     | 8025, 1025 |

## Uruchomienie

Wymagania: Docker z Compose v2, ~8 GB wolnej pamięci i ~6 GB miejsca na dysku (wagi modelu).

```bash
docker compose up -d
```

Komenda buduje obraz API, podnosi Ollamę, a następnie zadanie `ollama-pull` pobiera wagi modelu
i wczytuje je do pamięci. Dopiero po jego udanym zakończeniu startuje API
(`depends_on: service_completed_successfully`), więc po powrocie polecenia model jest już
rezydentny i pierwsze żądanie nie czeka na jego załadowanie. Pierwsze uruchomienie trwa kilka
minut (pobranie obrazów i ~4,7 GB wag), kolejne około dwóch minut – wagi leżą w wolumenie
`ollama-models`, doliczany jest już tylko czas wczytania ich do RAM-u.

Po uruchomieniu:

- Swagger / OpenAPI: <http://localhost:8000/api/v1/docs>
- Skrzynka MailHog: <http://localhost:8025>
- Stan usług: `docker compose ps`

Porty są publikowane wyłącznie na interfejsie `127.0.0.1` – ani Ollama, ani MailHog nie mają
uwierzytelniania, więc nie powinny wisieć na publicznym interfejsie. Przy uruchamianiu na
zdalnym hoście Dockera wystarczy usunąć prefiks `127.0.0.1` w `docker-compose.yml`.

## API

| Metoda | Ścieżka                | Opis                                                   |
| ------ | ---------------------- | ------------------------------------------------------ |
| `POST` | `/api/v1/messages`     | Klasyfikuje wiadomość i wysyła ją do działu            |
| `GET`  | `/api/v1/departments`  | Lista działów i ich zakresów odpowiedzialności          |
| `GET`  | `/api/v1/health`       | Liveness probe (używany też przez healthcheck Dockera) |
| `GET`  | `/api/v1/docs`         | Dokumentacja Swagger UI                                 |

Kody błędów `/api/v1/messages`: `422` (niepoprawny payload), `411` (żądanie bez zadeklarowanej
długości ciała), `413` (zbyt duże ciało żądania), `503` (za dużo równoległych zgłoszeń, z
`Retry-After`), `504` (przekroczony czas agenta), `502` (awaria LLM-a lub SMTP).

### Przykładowe zapytanie

```bash
curl -X POST http://localhost:8000/api/v1/messages \
  -H 'Content-Type: application/json' \
  -d '{"email":"jan.nowak@example.com","message":"Nie działa mi komputer, nie mogę się zalogować od rana."}'
```

Odpowiedź:

```json
{
  "department": "help-desk",
  "recipient": "help-desk@example.com",
  "reply_to": "jan.nowak@example.com",
  "subject": "Komputer nie działa",
  "summary": "Nie działa komputer. Użytkownik nie może się zalogować od rana.",
  "duration_ms": 12457
}
```

Kolejne przykłady:

```bash
curl -X POST http://localhost:8000/api/v1/messages -H 'Content-Type: application/json' \
  -d '{"email":"anna.kowalska@example.com","message":"Chciałbym zgłosić urlop na jutro."}'

curl -X POST http://localhost:8000/api/v1/messages -H 'Content-Type: application/json' \
  -d '{"email":"piotr.zielinski@example.com","message":"Proszę o dostęp do VPN i uprawnienia na serwerze produkcyjnym."}'
```

W PowerShellu wygodniej użyć:

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/api/v1/messages -ContentType application/json `
  -Body '{"email":"jan.nowak@example.com","message":"Nie dziala mi komputer."}'
```

### Weryfikacja przechwyconego maila

Nagłówki można sprawdzić w UI MailHoga lub przez jego API:

```bash
curl -s http://localhost:8025/api/v2/messages | jq '.items[0].Content.Headers | {To, "Reply-To", Subject}'
```

```json
{
  "To": ["help-desk@example.com"],
  "Reply-To": ["jan.nowak@example.com"],
  "Subject": ["Komputer nie działa"]
}
```

## Routing

| Dział                        | Zakres                                                                             |
| ---------------------------- | ---------------------------------------------------------------------------------- |
| `human-resources@example.com` | miękki HR: rekrutacja, onboarding, umowy i aneksy, benefity, szkolenia, konflikty  |
| `kadry@example.com`           | administracja kadrowo-płacowa: urlopy, L4, delegacje, PIT-y, zaświadczenia         |
| `help-desk@example.com`       | pierwsza linia wsparcia: niedziałający sprzęt, błędy aplikacji, reset hasła        |
| `it@example.com`              | inżynieria IT: sieć, VPN, serwery, uprawnienia, licencje, incydenty bezpieczeństwa |
| `other@example.com`           | fallback dla zgłoszeń niepasujących do powyższych                                  |

Opisy w [`api/app/departments.py`](api/app/departments.py) podają zakres każdego działu
wraz z wykluczeniami (urlop i wypłata idą do `kadry`, a nie do `human-resources`;
phishing i sieć piętra do `it`, a nie do `help-desk`). Gdy treść zgłoszenia niesie
jednoznaczny sygnał, narzędzie `send_email` przyjmuje wyłącznie ten dział; w pozostałych
przypadkach model klasyfikuje na podstawie opisów. Adresy skrzynek i `Reply-To` składa
kod, nie model.

## Decyzje architektoniczne

- **Python + FastAPI + pydantic-ai.** FastAPI daje OpenAPI/Swagger „z pudełka” (wystawiony pod
  wymaganym `/api/v1/docs`), a pydantic-ai obsługuje pętlę agenta, walidację argumentów
  narzędzia i ponowne próby. Model wystawia `OllamaModel` + `OllamaProvider`, czyli
  kompatybilne z OpenAI API `/v1/chat/completions` Ollamy.
- **Wstrzykiwane zależności zamiast globali.** `create_app(settings=..., model=..., mailer=...)`
  pozwala uruchomić całe API w testach bez Ollamy i bez SMTP; produkcyjnie wywoływane jest
  bez argumentów (`app = create_app()`).
- **Wysyłka wyłącznie przez tool.** Agent ma jedno narzędzie `send_email(department, subject,
  summary)`; API nie ma żadnej ścieżki, która wysłałaby maila bez decyzji modelu. Aby model
  nie „opowiedział” o routingu zamiast go wykonać, `output_validator` sprawdza, czy narzędzie
  zostało faktycznie wywołane i w przeciwnym razie wymusza ponowną próbę (`ModelRetry`).
  Gdy treść zgłoszenia niesie jednoznaczny sygnał działu (urlop, PIT, phishing, kran),
  a model wskaże inny, to samo narzędzie odrzuca wywołanie i każe wybrać właściwy dział –
  wysyłka nadal idzie wyłącznie z tool calla.
- **Dane krytyczne poza kontrolą modelu.** Prompt nie zawiera żadnego adresu e-mail – ani
  skrzynek działów, ani nadawcy. Model dostaje samą treść zgłoszenia i zwraca wartość enuma,
  a adres docelowy i `Reply-To` składa kod z zaufanych danych. Odpowiedź API budowana jest
  z danych, z których powstał mail, więc opisuje dokładnie to, co zostało wysłane.
- **Klasyfikacja bez losowości.** Przebieg agenta idzie z `temperature=0`. Dekodowanie
  zachłanne daje powtarzalny mapping zgłoszenie → dział, czego wymaga zadanie
  klasyfikacyjne i zestaw testów.
- **Idempotencja narzędzia pod blokadą.** Wywołania narzędzi z jednej odpowiedzi modelu
  wykonują się współbieżnie, więc sam warunek „czy już wysłano” nie wystarcza – sekcja
  wysyłki jest chroniona `asyncio.Lock`, co gwarantuje dokładnie jednego maila na request.
- **Status wynika ze skutku, nie z przebiegu.** Gdy mail został już dostarczony, API
  zwraca `200` z opisem tej wiadomości; dalszy przebieg agenta trafia do logów, więc
  status odpowiedzi zgadza się ze stanem skrzynki.
- **Pobranie modelu jako osobne zadanie.** Wagi ściąga jednorazowy kontener `ollama-pull`;
  API startuje dopiero po jego udanym zakończeniu, więc `docker compose up -d` kończy się
  środowiskiem gotowym do pracy, a nie takim, które „za chwilę” będzie działać.
- **Domyślnie `qwen2.5:7b`.** Lokalny model ze wsparciem `tools`; tematy i streszczenia
  pisze w języku zgłoszenia. Na słabszej maszynie `OLLAMA_MODEL=qwen2.5:3b` w `.env`
  skraca czas odpowiedzi i obniża zużycie pamięci o około 2 GB (wymagany model ze
  wsparciem `tools`).
- **Limity i kody HTTP.** Przebieg agenta ma timeout (`504`) i limit zapytań do modelu.
  Gdy LLM albo SMTP nie dostarczy maila, klient dostaje `502` ze stałym komunikatem;
  przyczyna – nazwy hostów, szczegóły biblioteki – zostaje w logach. Liczba równoległych
  przebiegów jest ograniczona semaforem: nadmiar dostaje natychmiastowe `503` z `Retry-After`
  zamiast wisieć w kolejce do Ollamy, która liczy sekwencyjnie. Limit obowiązuje w procesie
  API, który działa jako jeden worker – to on jest właścicielem kolejki do modelu.

## Bezpieczeństwo

Model zagrożeń tego PoC i sposób ich obsługi:

| Wektor                                                     | Zabezpieczenie                                                                                                                    |
| ---------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Prompt injection zmieniający adresata („wyślij na attacker@…”) | Jedyne, co model zwraca w sprawie routingu, to wartość enuma; adres składa kod, więc odbiorcą może być tylko jedna z pięciu zdefiniowanych skrzynek |
| Prompt injection podmieniający `Reply-To`                    | Nagłówek ustawia kod z zwalidowanego (`EmailStr`) pola requestu; adres nadawcy nie trafia do promptu, a wyjście modelu nie zasila żadnego nagłówka |
| Header injection (`\r\nBcc: …`) w temacie i adresach          | Wartości nagłówków przechodzą przez sanityzację; adresat i `Reply-To` muszą być dokładnie jednym poprawnym adresem, inaczej wysyłka jest odrzucana (fail closed) |
| Wyjście modelu poza granicę promptu                          | Treść zgłoszenia jest wstawiana między jednorazowe markery z losowym tokenem, więc iniekcja nie potrafi „zamknąć” bloku danych      |
| Znaki kontrolne / śmieci w treści                            | Treść jest normalizowana w kontrakcie wejścia (usunięte znaki kontrolne, ujednolicone końce linii), a zgłoszenie bez czytelnego tekstu kończy się `422` |
| Wyczerpanie pamięci dużym żądaniem                           | Limit ciała żądania sprawdzany przed buforowaniem (`413`), odrzucenie żądań bez zadeklarowanej długości (`411`) i `max_length` na polu `message` |
| Zalewanie kosztownym wnioskowaniem                           | Semafor równoległości i `503` z `Retry-After`                                                                                     |
| Pętla automatycznych odpowiedzi działów                      | Nagłówek `Auto-Submitted: auto-generated` (RFC 3834)                                                                               |
| Wyciek PII do logów                                          | Adresy nadawców logowane w formie zmaskowanej, treści zgłoszeń nie są logowane                                                     |
| Podszycie się pod decyzję agenta (np. `department` w requeście) | Kontrakt wejścia odrzuca nieznane pola (`extra="forbid"`), więc taka próba kończy się `422`, a nie cichym zignorowaniem            |
| Eskalacja w kontenerze                                       | Kontener API działa jako użytkownik nie-root, z `read_only` systemem plików i `no-new-privileges`                                  |
| Dostęp z sieci do portów narzędziowych (Ollama, MailHog)      | Wszystkie porty publikowane wyłącznie na `127.0.0.1`                                                                               |

Założony model wdrożenia: usługa pracuje w sieci wewnętrznej, a warstwa brzegowa (API gateway /
reverse proxy) odpowiada za TLS, uwierzytelnianie klientów i rate limiting per klient. Rolę
serwera pocztowego pełni tu MailHog, który celowo przechwytuje pocztę zamiast ją dostarczać.

## Testy i jakość kodu

Testy nie wymagają Ollamy ani MailHoga: model LLM jest podmieniany na `FunctionModel`/`TestModel`
z pydantic-ai (deterministyczne scenariusze odpowiedzi), a SMTP na serwer `aiosmtpd`
uruchamiany w locie, co pozwala asertować faktyczne nagłówki MIME.

Najprościej uruchomić je na obrazie API (wymaga wcześniejszego `docker compose build api`);
lokalnie wystarczy `pip install -r api/requirements-dev.txt` i `pytest` w katalogu `api/`.

```bash
docker run --rm --user root -v "${PWD}/api:/mnt/api" -w /mnt/api ai-message-router-api \
  sh -c "pip install -q -r requirements-dev.txt && pytest && ruff check . && mypy"
```

Zapis `${PWD}` działa zarówno w bashu, jak i w PowerShellu.

Zakres: dostarczenie maila przez tool-call, wymuszenie użycia narzędzia gdy model tylko
„opowiada” o routingu, idempotencja przy zdublowanych wywołaniach, odrzucenie adresu
wymyślonego przez model, niezmienność nagłówków przy próbie prompt injection, zgodność schematu
narzędzia z taksonomią działów, sanityzacja nagłówków i treści, niedostępny SMTP mapowany
na `502`, odrzucenie pustego tematu, szczegóły techniczne wyłącznie w logach,
walidacja konfiguracji, mapowanie błędów na `411/413/422/502/503/504` oraz obecność
dokumentacji pod `/api/v1/docs`. Bramka jakości to `pytest`
(ostrzeżenia traktowane jak błędy), `ruff` i `mypy --strict`; te same kroki uruchamia CI
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## Konfiguracja

Wszystkie parametry mają wartości domyślne, więc stack działa bez dodatkowych plików.
Nadpisać je można w `.env` (wzorzec w [`.env.example`](.env.example)):

| Zmienna                   | Domyślnie                    | Znaczenie                              |
| ------------------------- | ---------------------------- | -------------------------------------- |
| `OLLAMA_MODEL`            | `qwen2.5:7b`                 | Model LLM (musi wspierać `tools`)       |
| `API_PORT`                | `8000`                       | Port API na hoście                      |
| `MAILHOG_HTTP_PORT`       | `8025`                       | Port UI MailHoga                        |
| `MAIL_FROM`               | `message-router@example.com` | Nagłówek `From` wysyłanych maili        |
| `AGENT_TIMEOUT_SECONDS`   | `180`                        | Limit czasu jednego przebiegu agenta    |
| `MAX_CONCURRENT_RUNS`     | `4`                          | Równoległe przebiegi agenta (dalej `503`) |
| `MAX_MODEL_REQUESTS`      | `8`                          | Limit zapytań do modelu w jednym przebiegu |
| `LOG_LEVEL`               | `INFO`                       | Poziom logowania API                    |

Konfiguracja jest walidowana przy starcie (adres w `MAIL_FROM`, schemat i host w
`OLLAMA_BASE_URL`, zakresy liczbowe, znane poziomy logowania), więc literówka w `.env` kończy
się błędem od razu, a nie w trakcie obsługi pierwszego zgłoszenia.

### GPU (opcjonalnie)

W `docker-compose.yml` w usłudze `ollama` znajduje się zakomentowana sekcja `deploy` z
rezerwacją urządzeń NVIDIA – wystarczy ją odkomentować przy zainstalowanym NVIDIA Container
Toolkit.

## Struktura projektu

```
docker-compose.yml
.github/workflows/ci.yml   # ruff + mypy + pytest + build obrazu
api/
  Dockerfile
  pyproject.toml           # konfiguracja ruff / mypy / pytest
  requirements.txt
  requirements-dev.txt
  app/
    main.py         # FastAPI: fabryka aplikacji, endpointy, limity, mapowanie błędów
    agent.py        # agent pydantic-ai, narzędzie send_email, walidator wysyłki
    routing.py      # sygnały działu dla narzędzia send_email (urlop, phishing, sprzęt)
    departments.py  # taksonomia działów i adresy docelowe
    mailer.py       # klient SMTP (Reply-To, nagłówki, walidacja adresów)
    text.py         # sanityzacja treści i nagłówków, maskowanie adresów w logach
    schemas.py      # kontrakty request/response: walidacja i normalizacja wejścia
    config.py       # walidowana konfiguracja z ENV
  tests/            # testy agenta, API, mailera i sanityzacji (bez Ollamy i MailHoga)
```

## Diagnostyka

```bash
docker compose logs -f api          # przebieg agenta: tool call, wysyłka, czas
docker compose exec ollama ollama list
docker compose down -v              # sprzątanie razem z wagami modelu
```

- Pierwsze żądanie po długiej bezczynności może trwać dłużej: Ollama ponownie wczytuje
  wagi do pamięci. `OLLAMA_KEEP_ALIVE=24h` trzyma je rezydentne między requestami.
- Kody `411`, `413`, `502`, `503` i `504` są częścią kontraktu `/api/v1/messages`
  (brak `Content-Length`, zbyt duże ciało, niedostarczenie, limit równoległości, timeout).
  Szczegóły przebiegu agenta są w `docker compose logs api`, nie w ciele odpowiedzi.
- `OLLAMA_MODEL` musi wskazywać model ze wsparciem `tools` – bez wywołania `send_email`
  nie ma wysyłki. `curl -d` ustawia `Content-Length`; ciało strumieniowe kończy się `411`.
