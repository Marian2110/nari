# Sistemul de Procesare Documente - O Poveste a Extragerii și Înțelegerii Cunoașterii

## 🚀 Călătoria unui Document în Sistemul Nostru

Când un document este încărcat în sistem, acesta pornește într-o aventură transformativă. Totul începe la endpoint-ul `/documents/upload`, unde sistemul primește unul sau mai multe fișiere. Acest moment marchează începutul unei procesări complexe dar elegante, concepută să transforme informația brută în cunoaștere structurată, accesibilă și căutabilă.

Sistemul nostru nu este doar un simplu mecanism de stocare - este o platformă sofisticată de înțelegere și interpretare a documentelor, care folosește tehnologii avansate pentru a extrage esența informațională a conținutului.

## 💪 Arhitectura Rezilientă: ResilientDocumentService

### Fundația Rezilienței

La baza sistemului nostru stă `ResilientDocumentService` - un serviciu care încapsulează procesarea documentelor într-o arhitectură robustă. Acest serviciu nu doar procesează documente, ci face acest lucru cu o reziliență remarcabilă:

- **Caching Inteligent**: Fiecare chunk procesat este salvat într-un cache persistent
- **Sistem de Cozi**: Operațiunile sunt organizate în cozi pentru a gestiona eșecurile
- **Dead Letter Queue**: Joburile care eșuează în mod repetat sunt mutate într-o coadă specială pentru analiză
- **Recuperare automată**: Sistemul poate continua procesarea de unde a rămas în cazul întreruperilor

Pentru fiecare document, ResilientDocumentService delegă procesarea efectivă către `DocumentProcessingService`, dar adaugă un strat de siguranță și stabilitate.

## 🧠 Alchimia Procesării: DocumentProcessingService

### Motorul Principal de Procesare

`DocumentProcessingService` este inima procesului de extragere și înțelegere a documentelor. Acest serviciu folosește biblioteca `Docling` pentru a analiza și extrage conținutul structurat din diverse formate de fișiere (PDF, DOCX, XLSX, PPTX). Procesul parcurge următorii pași cheie:

1. **Configurare Docling**: Serviciul configurează un convertor de documente optimizat pentru performanță, cu opțiuni specializate pentru analiză avansată de layout, extragere de tabele și formule matematice.

2. **Procesare Document**: Metoda `process_document(file_path)` transformă documentul brut în fragmente (chunks) de informație structurată, unde fiecare chunk conține:
   - Text extras
   - Metadata despre poziția în document
   - Informații despre tipul conținutului (text normal, tabel, formulă, figură, header)
   - Relații cu alte elemente din document

3. **Extragere Metadate**: Pentru fiecare chunk, sistemul extrage metadate bogate:
   - Numere de pagină
   - Structura ierarhică a titlurilor
   - Tipul elementelor (paragraf, tabel, listă, titlu)
   - Poziția în document

4. **Analiza Tipului de Conținut**: Fiecare chunk este clasificat în categorii precum:
   - `text` - conținut textual standard
   - `table` - structură tabelară
   - `formula` - ecuații și formule matematice
   - `figure` - diagrame, imagini sau ilustrații
   - `header` - elemente de titlu sau antet

5. **Construire Metadata Context**: Sistemul construiește un context bogat pentru fiecare chunk, care va fi utilizat ulterior pentru căutări avansate:
```python
def _build_chunk_metadata(self, chunk, file_path: Path, chunk_index: int) -> Dict[str, Any]:
    # Extrage metadata din chunk Docling
    docling_meta = self._extract_docling_metadata(chunk)
    
    # Analizează tipul conținutului (text, tabel, formulă, etc.)
    content_type = self._analyze_content_type(chunk)
    
    # Extrage numere de pagini și headere
    pages = self._extract_page_numbers(docling_meta)
    headings = self._extract_headings(docling_meta)
    
    # Construiește metadata finală pentru căutare vectorială
    return {
        "source": file_path.name,
        "chunk_index": chunk_index,
        "pages": pages,
        "page_numbers": self._format_page_list(list(pages)),
        "content_type": content_type,
        "headings": headings,
        "heading_path": " > ".join(headings) if headings else ""
    }
```

## 🔍 Magia Vectorizării și Căutării

### Transformarea în Vectori și Stocarea

Odată ce documentul este procesat și fragmentat, pașii următori pregătesc datele pentru căutare semantică:

1. **Vectorizare cu Azure OpenAI**: Fiecare chunk este trimis către API-ul de embeddings al Azure OpenAI pentru a fi transformat într-un vector numeric care captează esența semantică.

2. **Stocare în PostgresVectorStore**: Vectorii, împreună cu textul și metadatele asociate, sunt stocați în baza de date PostgreSQL folosind extensia `pgvector`, care permite căutări rapide pe bază de similaritate.

3. **Indexare pentru Căutare Rapidă**: Se creează indexuri specializate pentru a optimiza căutările vectoriale.

```python
def add_document_to_vector_store(self, file_path: str) -> Dict[str, Any]:
    # Procesează documentul în chunks
    chunks = self.process_document(file_path)
    
    # Adaugă fiecare chunk în vector store cu metadata sa
    for chunk in chunks:
        self.vector_store.add_texts(
            texts=[chunk["text"]],
            metadatas=[chunk["metadata"]]
        )
    
    # Returnează statistici despre procesare
    return {
        "document": Path(file_path).name,
        "chunks_processed": len(chunks),
        "vector_store": "PostgreSQL pgvector"
    }
```

### Căutarea Inteligentă în Documente

Când un utilizator caută informații, sistemul folosește metoda `search_documents()` care:

1. Trimite query-ul către Azure OpenAI pentru a obține un vector de embeddings
2. Folosește acest vector pentru a căuta cele mai similare chunks în baza de date
3. Filtrează rezultatele pe baza tipului de conținut (dacă s-a specificat)
4. Adaugă contexte îmbogățite la rezultate, cum ar fi numărul paginilor și calea titlurilor

```python
def search_documents(self, query: str, k: int = 5, filter_content_type: Optional[str] = None):
    # Caută documentele cele mai relevante
    results = self.vector_store.similarity_search(
        query=query,
        k=k,
        filter={"content_type": filter_content_type} if filter_content_type else None
    )
    
    # Adaugă contextul pentru fiecare rezultat
    for doc in results:
        doc.metadata["context"] = self._build_context_string(doc.metadata)
    
    return results
```

## 🌐 Integrarea cu Azure Blob Storage

### Persistență și Scalabilitate

Pentru o stocare durabilă și scalabilă, sistemul folosește Azure Blob Storage:

1. **Upload în Blob Storage**: Documentele originale sunt încărcate în Blob Storage pentru păstrare pe termen lung.
2. **Download pentru Procesare**: Când este nevoie, documentele sunt descărcate temporar pentru procesare.
3. **Management de Blob-uri**: Serviciul oferă funcționalități de sincronizare, ștergere și management al documentelor stocate în cloud.

## 🛠️ Managementul Resilient al Erorilor

### Gestionarea Eșecurilor

Sistemul este proiectat să gestioneze elegant eșecurile:

1. **Job Tracking**: Fiecare job de procesare este urmărit printr-un ID unic
2. **Retry Mechanism**: Joburile eșuate sunt automat reprogramate pentru reîncercări
3. **Dead Letter Queue**: După multiple eșecuri, joburile sunt mutate în DLQ pentru analiză manuală
4. **Monitorizare**: Interfața admin oferă vizibilitate asupra stării procesării

## 📊 Dashboard de Monitorizare și Administrare

Pentru administratori, sistemul oferă un dashboard comprehensiv care expune:

1. **Statistici de Procesare**: Număr de documente, chunks, eșecuri
2. **Starea Cozilor**: Jobs în așteptare, în procesare, eșuate
3. **Utilizarea Cache-ului**: Dimensiune, hit rate, eficiență
4. **Acțiuni Administrative**: Curățare cache, reîncercarea joburilor eșuate

Toate aceste informații sunt disponibile prin endpoint-ul `/documents/admin/dashboard`.

## 📈 Fluxul Complet - De la Upload la Căutare

Să urmărim călătoria completă a unui document:

1. **Upload**: Utilizatorul încarcă un document prin UI sau API
2. **Job Creation**: Se creează un job de procesare cu ID unic
3. **Background Processing**: Documentul este procesat asincron
4. **Chunking & Extraction**: Documentul este împărțit în fragmente semantice
5. **Vectorization**: Fiecare fragment este transformat în vector
6. **Storage**: Vectorii și metadatele sunt stocate în PostgreSQL
7. **Blob Storage**: Documentul original este stocat în Azure Blob
8. **Completion**: Jobul este marcat ca finalizat
9. **Search Ready**: Documentul este acum disponibil pentru căutare

Când un utilizator caută informații, RAGService poate acum să găsească cele mai relevante fragmente din document și să le folosească pentru a îmbogăți răspunsurile LLM.
