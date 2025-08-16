#!/usr/bin/env python3
"""
Test script pentru a demonstra logica îmbunătățită de query enhancement.
"""

def demo_query_classification():
    """Demonstrează cum funcționează clasificarea întrebărilor."""
    
    test_cases = [
        # Întrebări detaliate - nu ar trebui să fie modificate
        ("Cum pot să îmbunătățesc comunicarea în clasă cu elevii mei care au dificultăți de învățare?", "DETAILED"),
        ("Care sunt metodele cele mai eficiente pentru gestionarea comportamentului disruptiv în mediul școlar?", "DETAILED"),
        
        # Întrebări scurte - candidați pentru enhancement
        ("mai multe detalii", "SHORT"),
        ("ce înseamnă asta?", "SHORT"),  
        ("spune-mi mai mult", "SHORT"),
        ("detaliază", "SHORT"),
        
        # Întrebări medii - depinde de context
        ("Cum să fac asta în clasă?", "MEDIUM"),
        ("Ce alte strategii pot folosi?", "MEDIUM"),
    ]
    
    print("🧪 DEMO: Clasificarea tipurilor de întrebări")
    print("=" * 60)
    
    for query, expected_type in test_cases:
        length = len(query)
        is_short = length <= 20
        
        print(f"Query: '{query}'")
        print(f"  - Lungime: {length} caractere")
        print(f"  - Tip clasificat: {expected_type}")
        print(f"  - Necesită enhancement: {'DA' if is_short else 'PROBABIL NU'}")
        print()

def demo_enhancement_logic():
    """Demonstrează fluxul de enhancement."""
    
    scenarios = [
        {
            "name": "Întrebare detaliată",
            "query": "Cum pot să îmbunătățesc comunicarea în clasă cu elevii mei?",
            "simulated_scores": [0.89, 0.82, 0.75],
            "expected_outcome": "Se folosește primul rezultat fără enhancement"
        },
        {
            "name": "Întrebare scurtă cu rezultate bune", 
            "query": "mai multe detalii",
            "simulated_scores": [0.85, 0.80, 0.77],
            "expected_outcome": "Se folosesc rezultatele fără enhancement (score bun)"
        },
        {
            "name": "Întrebare scurtă cu rezultate slabe",
            "query": "mai multe detalii", 
            "simulated_scores": [0.72, 0.69, 0.65],
            "expected_outcome": "Se încearcă enhancement pentru rezultate mai bune"
        },
        {
            "name": "Întrebare fără rezultate",
            "query": "concepte inexistente xyz123",
            "simulated_scores": [],
            "expected_outcome": "Se încearcă enhancement pentru orice rezultate"
        }
    ]
    
    print("🔄 DEMO: Fluxul de enhancement")
    print("=" * 60)
    
    for scenario in scenarios:
        print(f"Scenariu: {scenario['name']}")
        print(f"Query: '{scenario['query']}'")
        print(f"Lungime query: {len(scenario['query'])} caractere")
        
        if scenario['simulated_scores']:
            max_score = max(scenario['simulated_scores'])
            print(f"Score-uri simulate: {scenario['simulated_scores']}")
            print(f"Cel mai bun score: {max_score:.2f}")
            
            # Logica de decizie
            is_short = len(scenario['query']) <= 20
            has_low_scores = max_score < 0.80
            
            should_enhance = not scenario['simulated_scores'] or (is_short and has_low_scores)
            
            print(f"Necesită enhancement: {'DA' if should_enhance else 'NU'}")
        else:
            print("Score-uri simulate: (niciun rezultat)")
            print("Necesită enhancement: DA (niciun rezultat găsit)")
            
        print(f"Rezultat așteptat: {scenario['expected_outcome']}")
        print("-" * 40)

def demo_chat_context():
    """Demonstrează cum se folosește contextul conversației."""
    
    print("💬 DEMO: Contextul conversației pentru enhancement")
    print("=" * 60)
    
    conversation = [
        {"role": "user", "content": "Cum să gestionez comportamentul disruptiv în clasă?"},
        {"role": "assistant", "content": "Iată câteva strategii eficiente pentru gestionarea comportamentului disruptiv..."},
        {"role": "user", "content": "mai multe detalii"}  # <- Întrebare vagă care necesită context
    ]
    
    print("Conversație simulată:")
    for i, msg in enumerate(conversation, 1):
        role_display = "👤 User" if msg["role"] == "user" else "🤖 Assistant" 
        print(f"{i}. {role_display}: {msg['content'][:80]}{'...' if len(msg['content']) > 80 else ''}")
    
    print("\nProcesare query enhancement:")
    vague_query = conversation[-1]["content"]
    print(f"Query original: '{vague_query}'")
    print(f"Lungime: {len(vague_query)} caractere (scurt)")
    
    print("\nQuery îmbunătățit simulat:")
    enhanced_query = "strategii detaliate pentru gestionarea comportamentului disruptiv în clasă și implementarea lor în practică"
    print(f"Enhanced query: '{enhanced_query}'")
    print(f"Lungime: {len(enhanced_query)} caractere (mult mai specific)")
    
    print(f"\nBeneficii:")
    print("✅ Query-ul enhanced include context din conversația anterioară")
    print("✅ Mult mai specific și searchable") 
    print("✅ Rezultatele vor fi mai relevante pentru întrebarea reală")

if __name__ == "__main__":
    print("🚀 TESTARE LOGICĂ QUERY ENHANCEMENT ÎMBUNĂTĂȚITĂ")
    print("=" * 80)
    print()
    
    demo_query_classification()
    print()
    demo_enhancement_logic() 
    print()
    demo_chat_context()
    print()
    
    print("📊 REZUMAT:")
    print("- Întrebările detaliate rămân neschimbate pentru precizie maximă")
    print("- Întrebările scurte cu rezultate slabe sunt îmbunătățite cu contextul")
    print("- Se încearcă enhancement doar când e benefic")
    print("- Contextul conversației face enhancement-ul mult mai relevant")
