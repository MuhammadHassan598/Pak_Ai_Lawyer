# FIR Answer Audit

Date: 8 August 2026  
Test query: `procedure of fir`

## Verdict

**Improved retrieval, but the answer is not yet safe to present as a fully source-grounded legal answer.** The correct primary-law passage (CrPC section 154) was retrieved, but several claims exceeded the evidence shown.

## Claim-by-claim audit

| Answer claim | Status | Reason |
|---|---|---|
| Information about a cognizable offence may be given orally or in writing to the officer in charge of a police station. | Supported | CrPC section 154 says oral information is reduced to writing and refers to written information. |
| Oral information is reduced to writing, read over to the informant, and signed by the informant. | Supported | Directly stated in CrPC section 154. |
| The substance is entered in a prescribed book. | Supported, wording must remain narrow | Section 154 says it is entered in a book in the form prescribed by the Provincial Government. |
| That book is the “Daily Diary” or “Roznamcha.” | Unsupported | The displayed section 154 excerpt does not use either term. Remove it unless an authoritative source that does use the term is cited. |
| The police officer also signs the FIR. | Unsupported | The displayed section 154 excerpt requires the informant's signature; it does not state an officer-signature requirement. |
| A free copy of the FIR is a right, citing Source 1. | Unsupported citation | Source 1 is about the police report under section 173, not a free FIR copy. The claim needs a directly applicable law, rule, or official police source. |
| The special recording provisions for specified offences against women. | Likely supported | The retrieved section 154 passage includes these provisos. The source card should show the exact provision. |
| Police start an investigation after filing. | Needs a source | Use and cite the applicable CrPC investigation provisions (for example, sections 156–157) or state the limit of the retrieved evidence. |

## Manual scorecard for this answer

These are **not model-wide accuracy percentages**; they are a narrow audit of this single response.

| Metric | Score | Interpretation |
|---|---:|---|
| Legal-topic routing | 1/1 | Correctly handled as a Pakistan legal question. |
| Target-source retrieval (section 154 appears in top 5) | 1/1 | Major improvement over the prior test. |
| Direct-source precision (top 5) | 1/5 | Only one of five displayed passages directly answered the FIR registration question. |
| Fully supported material claims | 3/7 | Core section 154 steps were grounded; several additions were not. |
| Citation faithfulness | Fail | At least one explicit citation pointed to an unrelated section 173 excerpt. |
| Overall release decision | **Do not release as “verified legal advice.”** | Use only with the guardrails and evaluation loop below. |

## How to measure quality properly

Build a benchmark of 50–100 Pakistan-law questions reviewed by an advocate. For each question, record expected statute/section and an answer rubric. Measure:

1. **Retrieval Recall@5** — does the correct section appear among the first five passages?
2. **Retrieval Precision@5** — how many of the five passages directly help answer the question?
3. **Citation precision** — what percentage of citations directly support their attached claim?
4. **Claim support rate** — what percentage of factual legal claims are supported by a citation?
5. **Refusal accuracy** — does the app decline non-legal, unsupported, or unsafe requests correctly?
6. **Expert pass rate** — percentage of final answers accepted by a Pakistani advocate without material correction.

Use `python evaluate_rag.py` after every source/index change for automated retrieval regression checks, then record manual advocate reviews in a spreadsheet for the higher-stakes citation and answer-quality scores.
