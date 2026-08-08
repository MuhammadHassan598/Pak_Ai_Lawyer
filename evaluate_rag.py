"""Quick retrieval regression checks. Run after `python ingest_sources.py`."""
from app import retrieve

TESTS = [
    {
        "question": "What is the procedure of FIR?",
        "must_contain": ("154. Information in cognizable cases", "reduced to writing"),
    },
    {
        "question": "What can I do if police do not register my FIR?",
        "must_contain": ("non-registration of a criminal case",),
    },
]


def main():
    passed = 0
    for test in TESTS:
        sources = retrieve(test["question"])
        combined = "\n".join(source["text"] for source in sources).lower()
        ok = all(term.lower() in combined for term in test["must_contain"])
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} — {test['question']}")
        for index, source in enumerate(sources, start=1):
            print(f"  [{index}] {source['document']}: {source['text'][:170]}…")
    print(f"\nResult: {passed}/{len(TESTS)} retrieval checks passed.")


if __name__ == "__main__":
    main()
