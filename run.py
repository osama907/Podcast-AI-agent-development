# cli_run.py
from persona_engine import PersonaInteractionEngine

def choose_from_list(options):
    for i, o in enumerate(options):
        print(f"{i+1}. {o}")
    sel = input("Choose number (or 0 to cancel): ").strip()
    try:
        si = int(sel)
        if si == 0:
            return None
        return options[si-1]
    except:
        return None

if __name__ == "__main__":
    engine = PersonaInteractionEngine()
    print("Loaded personas:", len(engine.list_personas()))
    while True:
        print("\nOptions:")
        print("1) Ask a question (auto persona)")
        print("2) Ask a question for a specific podcast")
        print("3) Multi-persona debate")
        print("4) Create blog for a specific podcast")
        print("5) Create social posts for a podcast")
        print("6) Create interview questions for a podcast")
        print("0) Exit")
        choice = input("Select: ").strip()

        if choice == "0":
            break
        if choice == "1":
            q = input("Enter question: ").strip()
            out = engine.single_persona_mode(q)
            print("\n=== SINGLE PERSONA ANSWER ===")
            print(out)
        elif choice == "2":
            print("Available podcasts:")
            p = choose_from_list(engine.list_personas())
            if not p:
                continue
            q = input(f"Question for '{p}': ").strip()
            res = engine.answer_question_for_podcast(p, q, require_context=False)
            print("\n=== ANSWER (podcast grounded) ===")
            print("Persona:", res.get("persona"))
            print("Answer:\n", res.get("answer"))
            print("Sources:", res.get("sources"))
        elif choice == "3":
            q = input("Enter debate question: ").strip()
            res = engine.multi_persona_debate(q, top_k=3)
            print("\n=== MULTI PERSONA SUMMARY ===")
            print(res["summary"])
            print("\n--- Individual responses ---")
            for name, data in res["individual_responses"].items():
                print(f"\n{name} (sim):\n{data[:600] if isinstance(data, str) else data}")
        elif choice == "4":
            p = choose_from_list(engine.list_personas())
            if not p:
                continue
            topic = input("Blog topic: ").strip()
            blog, persona_used = engine.create_blog_for_podcast(p, topic)
            print(f"\n=== BLOG (persona: {persona_used}) ===\n")
            print(blog[:3000])
        elif choice == "5":
            p = choose_from_list(engine.list_personas())
            if not p:
                continue
            theme = input("Social theme/episode: ").strip()
            social, persona_used = engine.create_social_for_podcast(p, theme)
            print(f"\n=== SOCIAL (persona: {persona_used}) ===\n")
            print(social[:2000])
        elif choice == "6":
            p = choose_from_list(engine.list_personas())
            if not p:
                continue
            guest = input("Guest profile: ").strip()
            focus = input("Focus (optional): ").strip() or None
            qs, persona_used = engine.create_interview_questions_for_podcast(p, guest, focus)
            print(f"\n=== INTERVIEW Qs (persona: {persona_used}) ===\n")
            print(qs[:2000])
        else:
            print("Unknown option.")
