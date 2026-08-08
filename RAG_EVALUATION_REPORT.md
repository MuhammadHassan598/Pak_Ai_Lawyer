# Pak AI Lawyer — RAG Evaluation Report

Date: 8 August 2026  
Scope: FIR procedure answer supplied during manual testing.

## Overall finding

**Result: fail — the answer sounded plausible, but its displayed evidence did not support its legal claims.** It should not be treated as reliable legal information in its current form.

## Evidence review

| Area | Assessment | Evidence |
|---|---|---|
| Topic detection | Pass | The question was correctly treated as Pakistan legal information. |
| Retrieval relevance | Fail | The cited CRPC excerpt was about section 510 / Chemical Examiner material, not FIR procedure. |
| Citation faithfulness | Fail | The answer asserted FIR steps, a police duty not to refuse registration, a copy right, and a charge-sheet/final-report step without excerpts directly supporting all of them. |
| Source quality | Partial | `crpc.pdf` is an appropriate primary-law source, but the retrieved passage must be the actual section 154 text (and relevant related provisions), not a table of contents or unrelated provision. |
| User safety | Partial | The legal-information disclaimer and emergency direction are appropriate; unsupported procedural detail is not. |

## Root cause

The stored knowledge base was created with BGE-M3 vectors, then the application changed to the E5-small model. Embeddings from different models cannot be compared. The earlier code silently compared only part of vectors of unequal sizes, producing meaningless ranking. A permissive retrieval threshold then allowed unrelated passages into the answer context.

## Fixes applied

1. Every indexed passage now records its embedding-model identifier.
2. The app refuses to retrieve from an index built with a different embedding model and tells the administrator to rebuild it.
3. FIR queries expand to include `section 154`, `information in cognizable cases`, and related primary-law terminology.
4. The system prompt now explicitly prohibits citations based only on a similar heading, table of contents, or document title.
5. `evaluate_rag.py` provides repeatable retrieval checks for FIR registration and non-registration.

## Required validation steps

1. Rebuild the index after the embedding-model change:

   ```powershell
   python ingest_sources.py
   ```

2. Run the retrieval tests:

   ```powershell
   python evaluate_rag.py
   ```

3. Ask: `What is the procedure of FIR?`
4. Confirm the displayed sources contain the actual text of CrPC section 154, such as the requirement that oral information about a cognizable offence be reduced to writing, read over, and signed.
5. Manually check every legal claim against the displayed source excerpt. If the source does not support it, reject the answer.

## Acceptance criteria

- `evaluate_rag.py` passes 2/2 checks.
- No answer cites an unrelated passage.
- Every section number or procedural rule appears in a displayed source excerpt.
- Where the source is incomplete, the answer says it cannot verify the point rather than filling gaps from model knowledge.

## Recommended next improvement

Add a separate reranking stage after vector retrieval and a curated source registry with law title, section, jurisdiction, effective date, and official URL. This is especially valuable for legislation that has been amended.
