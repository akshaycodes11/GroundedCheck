# GroundedCheck

GroundedCheck is a small, standard-library-only tool for evaluating whether an AI-generated answer is supported by a reference policy document. It splits an answer into deterministic sentence-level claims and returns a verdict, matching evidence, and an explanation for each claim.

## Run it

### File-based mode (single command)

```bash
python main.py --reference policy.txt --answer answer.txt
```

Input files are read as UTF-8. Both file arguments must be provided together. Missing or unreadable paths produce a friendly error and a non-zero exit code.

### Inline text mode (single command)

```bash
python main.py --reference-text "Staff may work remotely two days per week." --answer-text "Staff may work remotely two days per week."
```

### Built-in examples

Run without arguments (or run `examples.py` directly) to evaluate the built-in example cases in one command:

```bash
python main.py
python examples.py
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Scoring and verdicts

The checker normalizes lowercase word tokens, removes a small stopword list, and applies a light suffix normalization. Overlap is used only to retrieve candidate evidence. `SUPPORTED` requires at least three matching content terms, at least 80% coverage, no unmatched meaningful claim terms, and agreement on simple constraints. This last condition prevents an extra requirement such as “with a receipt” from being silently accepted because most of the claim matched. `PARTIALLY_SUPPORTED` requires meaningful overlap but has unmatched terms; low overlap is `NOT_SUPPORTED`.

`CONTRADICTED` takes priority when the closest evidence has opposite polarity, conflicting numbers/time constraints, or different modal verbs (`may`, `must`, `should`, `can`, `cannot`, `can't`, `shall`, or `will`). Negation is detected with regular expressions against the original text, including `not`, `without`, `prohibited`, `non-refundable`, and related forms. Modal comparison is only a heuristic and can produce false positives when a sentence contains multiple clauses or uses a modal in a non-policy sense.

Each result also exposes `analysis`: the normalized claim terms, matched terms, coverage, and detected conflicts. This makes the heuristic reproducible and reviewable rather than hiding a score behind a verdict. Numbers, weekdays, months, and common time units are compared literally; the checker does not infer conversions or paraphrases.

Example CLI output:

```text
GroundedCheck results
======================

1. [SUPPORTED] Staff may work remotely two days per week.
   Explanation: The combined evidence matches 6/6 content terms and its simple constraints agree.
   Analysis: 100% content-term coverage; matched=day, remot, staff, two, week, work
   Evidence:
   - Staff may work remotely two days per week.
```

The optional `missing_facts` field lists longer reference sentences with little overlap with the answer. It is a review aid, not a claim verdict: omitting a policy detail is not automatically an error.

## Limitations

This is a transparent, standard-library lexical heuristic, not a semantic language model:

- **Finite paraphrase coverage**: Normalization relies on suffix stripping, stopwords, and a fixed `_SYNONYM_GROUPS` table. Unseen phrasings (such as `"pay"` vs. `"are charged"` or `"qualify for"` vs. `"is available for"`) leave unmatched terms and are conservatively labeled `PARTIALLY_SUPPORTED` rather than `SUPPORTED`.
- **Qualitative and scope contradictions**: Conflict detection checks explicit negation (`not`, `without`, `prohibited`, `non-refundable`), opposing policy terms (`allow` vs. `prohibit`), modal force (`may`/`can` vs. `must`/`shall`), and literal numbers/time units. It does not detect scope or exclusivity conflicts (such as `"only in major cities"` vs. `"across the country"`), which fall back to `PARTIALLY_SUPPORTED`.
- **Tokenization of formatted numbers and currency**: `_TOKEN_RE` strips punctuation and currency symbols, so formatted amounts like `₹1,500` are tokenized as `1` and `500` rather than a single monetary value.
- **Sentence-level boundaries**: Sentence splitting uses punctuation and line breaks, and negation/modal checks evaluate the whole sentence rather than individual clauses.

## Future improvement

One improvement I would make in the future is a **two-stage hybrid verifier**: keep the current deterministic lexical and constraint layer as Stage 1 for fast candidate retrieval and strict numeric, date, and negation checks, and add a lightweight local **NLI (Natural Language Inference)** model as Stage 2 on the retrieved `(claim, top_evidence)` pairs. That would resolve unseen paraphrases (e.g. `"qualify for"` vs. `"is available for"`) and semantic or scope contradictions (e.g. `"only in major cities"` vs. `"across the country"`), while preserving the existing `verdict`, `evidence`, `explanation`, and `analysis` output schema.
