# Moduł RAG — graf wiedzy w Neo4j

RAG w PGVerse to **lokalny silnik wyszukiwania** nad materiałami użytkownika. Nie ma zewnętrznego API, nie ma kluczy, nie ma kont — cały retrieval dzieje się w jednej instancji Neo4j uruchomionej obok aplikacji.

## Idea

Retrieval-Augmented Generation w klasycznej postaci opiera się na dwóch filarach: **wyszukiwaniu pełnotekstowym** (rzadkie trafienia, słowa kluczowe) i **wyszukiwaniu wektorowym** (gęste trafienia, znaczenie). Tradycyjne implementacje rozkładają to na dwie osobne usługi (np. Elastic + Pinecone). PGVerse świadomie wybiera **grafową bazę danych**, bo materiał edukacyjny jest grafem z natury: tekst strony należy do rozdziału, rozdział do przedmiotu, wzór opisuje obrazek, obrazek pochodzi ze schematu, schemat ilustruje pojęcie w tekście. Neo4j obsługuje oba typy indeksów natywnie (fulltext Lucene + indeks wektorowy z cosine similarity), więc cały RAG mieści się w jednej bazie i jednym zapytaniu.

## Funkcjonalności

### 1. Dwupoziomowe wyszukiwanie

- **Fulltext** na węzłach z treścią — Lucene z tokenizacją obsługującą polskie diakrytyki, szeroki zbiór kandydatów.
- **Reranking lokalnym cross-encoderem** — model `mmarco-mMiniLMv2` (wielojęzyczny, w tym polski) ocenia parę pytanie–fragment i układa kandydatów od najbardziej trafnych. Działa na CPU albo GPU, bez zewnętrznego API.
- **Wektorowe** na węzłach wizualnych (obrazy, wzory) — natywny indeks wektorowy Neo4j, 768 wymiarów, metryka **cosine similarity** wbudowana w silnik (zapytanie `db.index.vector.queryNodes` zwraca `top-k` w jednym wywołaniu, bez pętli po stronie Pythona).
- Oba kanały zwracają wynik z metadanymi (ścieżka źródła, folder, typ), więc odpowiedź zawsze da się zweryfikować w materiale źródłowym — nie ma halucynacji, bo nie ma generatora.

### 2. Graf dokumentów zamiast płaskiej kolekcji

- Każdy zaimportowany plik tekstowy staje się węzłem `:Document`.
- Każdy obraz i każdy wzór to węzeł `:Visual` z osadzonym wektorem CLIP.
- Oba typy spina relacja `STORED_IN` z węzłem `:Folder`, dzięki czemu można pytać grafowo: „pokaż wszystkie wzory z folderu *sterowanie_analogowe*”.
- Wzór ma dodatkowo relację `DESCRIBED_BY` do swojego zapisu LaTeX — jedno trafienie wektorowe ciągnie za sobą czytelny podpis.
- Model łatwo rozszerzyć o `:Page`, `:Chapter`, `:Subject` bez migracji schematu.

### 3. Trzy rodzaje embeddingów — jeden wymiar

Wszystkie embeddingi mają ten sam wymiar (768), żeby żyły w jednym indeksie i można było je ze sobą porównywać:

- **Embedding obrazu** — CLIP ViT-L/14, L2-znormalizowany, zapisany bezpośrednio na węźle `:Visual`.
- **Embedding tekstu** — ten sam CLIP (gałąź tekstowa), używany m.in. do zapytań cross-modal „tekst → obraz”.
- **Embedding wzoru matematycznego** — autorska fuzja: LaTeX parsowany do drzewa wyrażeń (SymPy), drzewo zamieniane na graf AST, graf przepuszczany przez dwie warstwy message passing w PyTorch, wynik łączony z wektorem tekstowym CLIP tego samego wzoru przez warstwę fuzji. Dzięki temu w indeksie wektorowym `a/(b+c)` i `a/b + c` leżą w **różnych miejscach**, mimo że jako ciąg znaków są prawie identyczne.

### 4. Odpowiedź jako cytat, nie halucynacja

Warstwa odpowiedzi nie uruchamia żadnego LLM. Dla zadanego pytania pobiera najwyżej ocenione węzły z grafu, obcina ich treść do czytelnej długości, dodaje ścieżkę źródła i składa w jedną odpowiedź. Użytkownik dostaje **weryfikowalny materiał**, a nie wygenerowany tekst — to świadoma decyzja produktowa, szczególnie ważna dla pomocy naukowej.

### 5. Zarządzanie bazą

- Masowy import katalogu (z pominięciem `.git`, `node_modules`, `.venv`, pustych plików) z batchowaniem po 200 węzłów i callbackiem postępu.
- Import selektywny (pojedyncze pliki, pojedyncze obrazy) z deduplikacją po ścieżce — ponowny import nie generuje duplikatów.
- Statystyki (`documents`, `images`) liczone pojedynczym zapytaniem Cypher.
- Pełne czyszczenie bazy jednym kliknięciem.
- Schemat (ograniczenia unikalności, indeks fulltext, indeks wektorowy cosine) tworzy się **sam**, przy pierwszym połączeniu, w sposób idempotentny.

## Technologie

| Obszar | Wybór | Uzasadnienie |
|---|---|---|
| Baza | **Neo4j 5.26 Community** | natywny fulltext + natywny indeks wektorowy z cosine; model grafowy zgodny z naturą materiału edukacyjnego |
| Sterownik | **`neo4j` (official Python driver)** | async-ready, sesje transakcyjne, dobrze typowany |
| Embeddingi wizualne | **CLIP ViT-L/14** (`openai/clip-vit-large-patch14`) | ten sam wymiar dla obrazu i tekstu, uruchamiany lokalnie na CPU/GPU |
| Embeddingi strukturalne | **SymPy + PyTorch** (GNN z message passing) | pozwala uchwycić strukturę wzoru, której CLIP tekstowy nie widzi |
| Deployment | **Docker Compose** (`neo4j:5.26-community`) | healthcheck, trwały wolumen, Browser pod `localhost:7474` |

## Cykl życia zapytania

1. Pytanie → tokenizacja (`\w{3,}`), budowa klauzuli Lucene `OR`.
2. `db.index.fulltext.queryNodes('document_text', …)` → top-K węzłów `:Document` z score.
3. (Opcjonalnie) obraz zapytania → embedding CLIP → `db.index.vector.queryNodes('visual_embedding', k, embedding)` → top-K węzłów `:Visual` z cosine score.
4. Wyniki są składane w odpowiedź ze ścieżkami źródłowymi.
5. Baza i aplikacja zostają spójne — nie ma pamięci podręcznej do zsynchronizowania.

## Co to daje w praktyce

- **Zero zależności chmurowych** — projekt działa w pociągu i w samolocie.
- **Determinizm** — ten sam korpus i to samo pytanie zawsze dają ten sam zestaw cytatów.
- **Rozszerzalność** — dodanie nowego typu węzła (np. `:Exercise`, `:Lecture`) nie wymaga migracji; wystarczy nowa etykieta i nowa relacja.
- **Inspekcja** — graf można otworzyć w Neo4j Browser i zobaczyć zarówno topologię wiedzy, jak i wynik konkretnego zapytania.
