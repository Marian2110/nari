# Sistemul de Chat și RAG - O Poveste a Fluxului de Informații

## 🔄 Călătoria Întrebării Utilizatorului

Când un utilizator adresează o întrebare, aceasta pornește într-o călătorie fascinantă prin sistemul nostru. Întrebarea ajunge mai întâi la endpoint-ul `/chat`, unde sistemul identifică rapid dacă este vorba despre o conversație nouă sau continuarea uneia existente. În același timp, sistemul detectează personalizarea solicitată - dacă utilizatorul este elev, profesor sau părinte - pentru a adapta răspunsul la nevoile specifice.

Pentru conversațiile existente, sistemul extrage istoricul dialogului anterior, limitându-se la ultimele 8-10 mesaje pentru a menține contextul fără a depăși limitele de procesare. Acest context conversațional este esențial pentru a oferi răspunsuri coerente și relevante în cadrul unei discuții în desfășurare.

Inima procesului este funcția `_handle_rag_logic()` care orchestrează întreaga prelucrare a întrebării. Aici, sistemul decide dacă are suficiente informații în baza de cunoștințe pentru a oferi un răspuns de calitate sau dacă trebuie să recunoască limitele cunoașterii sale.

## 🧠 Alchimia Procesării Interogărilor

### Multilingvismul Inteligent

Sistemul nostru folosește un serviciu Cross-Lingual sofisticat care identifică automat limba în care utilizatorul a formulat întrebarea. Acesta poate recunoaște română, engleză sau chiar un mix al ambelor limbi, folosind indicatori lingvistici specifici fiecărui idiom.

Pentru fiecare întrebare, sistemul creează inteligent mai multe variante de interogare:
- Varianta originală primește întotdeauna prioritate maximă (greutate 1.0)
- O versiune tradusă (română în engleză sau invers) cu o greutate ușor mai mică (0.95) 
- Pentru limbaj mixt, ambele traduceri sunt generate cu greutăți adaptate (0.85)

Sistemul ajustează pragurile de similaritate pentru a compensa diferențele lingvistice: un prag standard de 0.55 pentru rezultate în aceeași limbă, dar unul mai permisiv de 0.45 pentru rezultate cross-linguale. Rezultatele cu încredere înaltă (peste 0.75) sunt prioritizate special.

### Căutarea de Context Relevantă

Pentru fiecare interogare, RAGService efectuează o prelucrare avansată. Întrebarea este îmbogățită prin expansiune cu sinonime educaționale și adaptare la contextul specific personei utilizatorului. Un elev va primi informații adaptate pentru înțelegere simplă, în timp ce un profesor va primi detalii metodologice.

Căutarea combinată hibridă folosește atât similaritatea semantică (vectorială) cât și potrivirile exacte de cuvinte cheie. Rezultatele sunt fuzionate folosind formula:
`rezultate_finale = 0.7 * rezultate_vector + 0.3 * rezultate_keyword`

Când sistemul găsește rezultate în ambele limbi, acestea sunt unificate și deduplicate inteligent. Potrivirile în aceeași limbă cu întrebarea primesc un bonus de 1.1, în timp ce variantele simplificate primesc o penalizare de 0.9, asigurând astfel relevanța maximă.

### Rafinarea Rezultatelor

Pentru a evita ambiguitățile, sistemul aplică "regula marjei" - verificând dacă există o diferență semnificativă (minimum 0.02) între scorurile primelor rezultate. Dacă diferența este prea mică, ambele rezultate sunt considerate relevante, asigurând o acoperire completă.

Conținutul găsit este filtrat și reordonat în funcție de multiple criterii: scorurile de similaritate, potriviri exacte de termeni și actualitatea informației. Apoi, contextul este truncat inteligent la maximum 3000 de tokeni, prioritizând paragrafele cu scoruri mari și păstrând coerența contextului.

## 🔍 Calea Către Răspunsuri Când Informația Lipsește

Când sistemul nu găsește informații relevante în prima încercare, acesta nu renunță imediat. Verificăm codul pentru a confirma că implementarea include într-adevăr o reîncercare cu query reformulat:

În `_try_context_enhancement()`, când nu sunt găsite documente relevante (`if not filtered_docs and not is_retry`), sistemul apelează `_retry_with_enhanced_query()` - o funcție care folosește un QueryRewriter pentru a reformula întrebarea bazându-se pe istoricul conversației și citațiile anterioare.

Această funcție de reformulare analizează întrebarea inițială și încearcă să o îmbunătățească, adăugând context sau clarificând intenția. De exemplu, o întrebare scurtă precum "Ce înseamnă?" poate fi transformată în "Ce înseamnă [conceptul din întrebarea anterioară]?" folosind istoricul conversației.

Dacă query-ul reformulat reușește să găsească rezultate relevante, acestea sunt folosite. În caz contrar, sistemul recunoaște limitele și returnează un mesaj explicit că nu are suficiente informații, evitând astfel halucinațiile și menținând încrederea utilizatorului.

## 🚀 Magia Generării Răspunsului

### Construcția Promptului Inteligent

Construcția promptului pentru modelul LLM este o artă rafinată în sistemul nostru. Promptul combină trei elemente esențiale:
1. Un prompt de bază personalizat conform profilului utilizatorului (elev, profesor, părinte)
2. Contextul relevant extras din documentele găsite prin RAG
3. Istoricul conversației pentru continuitate și coerență

Promptul include instrucțiuni stricte pentru model să folosească EXCLUSIV informațiile furnizate și să citeze sursa pentru fiecare afirmație, asigurând astfel veridicitatea răspunsurilor și trasabilitatea informației.

### Serviciile LLM în Acțiune

Arhitectura serviciilor LLM este structurată în straturi pentru flexibilitate și extensibilitate:
- OpenAIService acționează ca un adaptor de compatibilitate
- AzureOpenAILLMService implementează concret integrarea cu Azure OpenAI

Optimizările pentru performanță includ streaming asincron pentru răspunsuri în timp real, configurarea timeout-urilor și connection pooling pentru reziliență, precum și mecanisme automate de reîncercare în caz de erori temporare.

### Experiența de Răspuns și Continuitate

Răspunsul este livrat utilizatorului prin streaming asincron, oferind feedback imediat și experiență în timp real. Fiecare chunk este transmis imediat ce este generat, în format event-stream.

La fiecare răspuns, sistemul atașează metadate importante: sursele utilizate pentru informații, persona folosită pentru adaptare și ID-ul sesiunii pentru continuitate. Toate acestea sunt apoi salvate în baza de date, permițând conversații naturale care se pot întinde pe mai multe sesiuni.

## 💎 Esența Deciziilor Strategice

Sistemul nostru de chat se bazează pe câteva principii fundamentale care îi definesc identitatea:

1. **Răspunsuri bazate strict pe cunoaștere verificată** - Modelul răspunde doar pe baza informațiilor din documentele furnizate, recunoscând deschis când nu are suficiente informații.

2. **Multilingvism nativ și fluid** - Utilizatorii pot interacționa natural în română, engleză sau ambele, sistemul adaptându-se automat și oferind aceeași calitate a răspunsurilor indiferent de limba folosită.

3. **Personalizare contextuală profundă** - Experiența este adaptată nu doar la întrebare, ci și la profilul utilizatorului, oferind un nivel de personalizare care transformă interacțiunea într-una cu adevărat relevantă.

4. **Performanță și scalabilitate** - Prin caching strategic, streaming asincron și o arhitectură modulară cu injecție de dependențe, sistemul este pregătit pentru volume mari de utilizare.

5. **Transparență și explicabilitate totală** - Fiecare răspuns include sursele sale, oferind utilizatorilor încredere în acuratețea informațiilor și posibilitatea de a explora mai departe subiectele de interes.

Aceste decizii strategice fac din sistemul nostru de chat nu doar un instrument de informare, ci un partener de încredere în procesul educațional, capabil să se adapteze nevoilor diverse ale elevilor, profesorilor și părinților deopotrivă.
