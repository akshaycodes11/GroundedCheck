"""A small, deterministic and inspectable groundedness checker.

The checker uses lexical comparison only to find plausible evidence. It does
not claim to understand meaning: support is granted only when the wording is
very close and simple constraints (polarity, numbers, and time units) agree.
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Sequence, Set

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|[\r\n]+")
_CONSTRAINT_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"today|tomorrow|yesterday|daily|weekly|monthly|yearly|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|"
    r"march|april|may|june|july|august|september|october|november|december|"
    r"am|pm|days?|weeks?|months?|years?|hours?|minutes?)\b", re.IGNORECASE)
_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|without|cannot|can't|mustn't|shouldn't|prohibited|"
    r"forbidden|disallowed)\b|\bnon[- ]?(?:refundable|returnable)\b|"
    r"\bno refunds?\b|\bnot refundable\b", re.IGNORECASE)
_MODAL_RE = re.compile(r"\b(?:may|must|should|can|cannot|can't|shall|will)\b", re.IGNORECASE)
_MODAL_FORCES = {
    "may": "permission",
    "can": "permission",
    "must": "obligation",
    "shall": "obligation",
    "should": "recommendation",
    "cannot": "prohibition",
    "can't": "prohibition",
    "will": "certainty",
}
_STOPWORDS = {
    "a", "about", "across", "all", "also", "an", "and", "any", "are", "as",
    "at", "be", "been", "being", "but", "by", "can", "could", "did", "do",
    "does", "done", "during", "each", "every", "for", "from", "had", "has",
    "have", "having", "he", "her", "hers", "him", "his", "in", "into", "is",
    "it", "its", "may", "might", "must", "need", "of", "on", "once", "or",
    "our", "ours", "over", "per", "shall", "she", "should", "so", "some",
    "such", "than", "that", "the", "their", "theirs", "them", "then", "there",
    "these", "they", "this", "those", "through", "throughout", "to", "under",
    "up", "us", "was", "we", "were", "what", "when", "where", "which",
    "while", "who", "whom", "whose", "will", "with", "would", "you", "your",
    "yours",
}
_SYNONYM_GROUPS = (
    ("allow", "permit", "authorize", "enable"),
    ("prohibit", "forbid", "forbidden", "ban", "disallow"),
    ("include", "comprise", "come"),
    ("provide", "offer", "supply", "give"),
    ("receive", "get", "obtain", "earn", "gain"),
    ("refund", "reimburse", "credit", "repay"),
    ("purchase", "buy", "acquire", "order"),
    ("use", "usage", "utilize", "utilization"),
    ("retain", "keep", "hold", "save", "preserve"),
    ("submit", "file", "send", "lodge"),
    ("notify", "inform", "alert"),
    ("annual", "yearly"),
    ("eligible", "qualify", "entitled"),
    ("initiate", "start", "begin", "commence"),
    ("limit", "cap", "maximum", "max"),
    ("employee", "staff", "worker", "personnel"),
    ("customer", "client", "buyer"),
    ("product", "item", "merchandise"),
)
_NUMBER_WORDS = {"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"}
_OPPOSITES = {("allow", "prohibit"), ("require", "optional"),
              ("include", "exclude"), ("available", "unavailable")}


def split_sentences(text: str) -> List[str]:
    """Split on sentence punctuation and line breaks, preserving punctuation."""
    if not text or not text.strip():
        return []
    return [part.strip() for part in _SENTENCE_RE.split(text.strip()) if part.strip()]


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith(("ied", "ies")):
        return word[:-3] + "y"
    for suffix in ("ing", "ed"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            stem = word[:-len(suffix)]
            if len(stem) >= 4 and stem[-1] == stem[-2] and stem[-1] not in ("s", "l", "f"):
                stem = stem[:-1]
            return stem
    for suffix in ("es", "s"):
        min_len = len(suffix) + 2 if suffix == "s" else len(suffix) + 3
        if len(word) > min_len and word.endswith(suffix) and not word.endswith(("ss", "us", "is")):
            stem = word[:-len(suffix)]
            if stem.endswith("e") and len(stem) > 4 and not stem.endswith(("ee", "oe", "ye")):
                stem = stem[:-1]
            return stem
    if word.endswith("e") and len(word) > 4 and not word.endswith(("ee", "oe", "ye")):
        return word[:-1]
    return word


_SYNONYMS = {
    _stem(alias): _stem(group[0])
    for group in _SYNONYM_GROUPS
    for alias in group
}


def _words(text: str, meaningful: bool = True) -> Set[str]:
    words = set(_TOKEN_RE.findall(text.lower()))
    if meaningful:
        words -= _STOPWORDS
    return {_SYNONYMS.get(_stem(word), _stem(word)) for word in words}


def _negated(text: str) -> bool:
    """Detect polarity from the original text, before stemming/normalization."""
    return bool(_NEGATION_RE.search(text))


def _constraints(text: str) -> Set[str]:
    return {match.lower() for match in _CONSTRAINT_RE.findall(text)}


def _conflicts(claim: str, evidence: str, shared: Set[str]) -> List[str]:
    conflicts: List[str] = []
    if len(shared) >= 2 and _negated(claim) != _negated(evidence):
        conflicts.append("negation/polarity differs")
    claim_modals = {_MODAL_FORCES.get(modal.lower(), modal.lower()) for modal in _MODAL_RE.findall(claim)}
    evidence_modals = {_MODAL_FORCES.get(modal.lower(), modal.lower()) for modal in _MODAL_RE.findall(evidence)}
    if len(shared) >= 2 and claim_modals and evidence_modals and not (claim_modals & evidence_modals):
        conflicts.append("modal requirement differs")
    if (re.search(r"\bwithout\b.{0,50}\b(?:contact|support)\b", claim.lower())
            and re.search(r"\b(?:contact|support)\b", evidence.lower())
            and re.search(r"\b(?:to initiate|before|must|required|need)\b", evidence.lower())):
        conflicts.append("support-contact requirement differs")
    claim_words = _words(claim)
    evidence_words = _words(evidence)
    if len(shared) >= 2 and any((left in claim_words and right in evidence_words) or
                                (right in claim_words and left in evidence_words)
                                for left, right in _OPPOSITES):
        conflicts.append("opposing policy term differs")
    claim_constraints = _constraints(claim)
    evidence_constraints = _constraints(evidence)
    claim_numbers = {word for word in claim_constraints if re.fullmatch(r"\d+(?:\.\d+)?", word) or word in _NUMBER_WORDS}
    evidence_numbers = {word for word in evidence_constraints if re.fullmatch(r"\d+(?:\.\d+)?", word) or word in _NUMBER_WORDS}
    if claim_numbers and evidence_numbers and claim_numbers != evidence_numbers and len(shared) >= 2:
        conflicts.append(
            f"numeric constraint differs (claim: {', '.join(sorted(claim_numbers))}; "
            f"evidence: {', '.join(sorted(evidence_numbers))})"
        )
    if claim_constraints and evidence_constraints and not (claim_constraints & evidence_constraints) and len(shared) >= 2:
        conflicts.append("time/day constraint differs")
    return conflicts


def _term_weights(reference_sentences: Sequence[str]) -> Dict[str, float]:
    """Compute IDF-style weights so distinctive policy terms outrank generic ones."""
    doc_freq: Dict[str, int] = {}
    for sentence in reference_sentences:
        for word in _words(sentence):
            doc_freq[word] = doc_freq.get(word, 0) + 1
    total = len(reference_sentences)
    return {
        word: math.log((total + 1) / (freq + 1)) + 1.0
        for word, freq in doc_freq.items()
    }


def _classify(
    claim: str,
    reference_sentences: Sequence[str],
    weights: Dict[str, float],
    reference_words: Set[str],
) -> Dict[str, object]:
    claim_words = _words(claim)
    base_analysis = {"matched_terms": [], "claim_terms": sorted(claim_words), "coverage": 0.0, "conflicts": []}
    if not claim_words:
        return {"claim": claim, "verdict": "NOT_SUPPORTED", "evidence": [],
                "explanation": "There are no meaningful content terms to compare.", "analysis": base_analysis}

    ranked = []
    for index, sentence in enumerate(reference_sentences):
        shared = claim_words & _words(sentence)
        if shared:
            score = round(sum(weights.get(word, 1.0) for word in shared), 4)
            ranked.append((len(shared), score, index, shared, sentence))
    ranked.sort(key=lambda item: (-item[1], -item[0], item[2]))
    if not ranked:
        return {"claim": claim, "verdict": "NOT_SUPPORTED", "evidence": [],
                "explanation": "No meaningful content-term overlap was found.", "analysis": base_analysis}

    # Combine up to two sentences that each match at least two claim terms.
    # Only pull in a second sentence when the top sentence has no conflicts,
    # leaves uncovered terms, and the second sentence adds uncovered terms without conflicting.
    contributing = []
    if ranked[0][0] >= 2:
        contributing.append(ranked[0])
        covered = set(ranked[0][3])
        top_conflicts = _conflicts(claim, ranked[0][4], ranked[0][3])
        if not top_conflicts and (claim_words - covered):
            for item in ranked[1:]:
                if item[0] >= 2 and (item[3] - covered) and not _conflicts(claim, item[4], item[3]):
                    contributing.append(item)
                    break
    shared = set().union(*(item[3] for item in contributing))
    coverage = round(len(shared) / len(claim_words), 2)
    unsupported_terms = claim_words - shared
    conflicts = []
    for _, _, _, sentence_shared, sentence in contributing:
        for conflict in _conflicts(claim, sentence, sentence_shared):
            if conflict not in conflicts:
                conflicts.append(conflict)
    evidence = [item[4] for item in contributing] if contributing else [item[4] for item in ranked[:2]]
    if conflicts:
        verdict = "CONTRADICTED"
        explanation = "The closest evidence matches the topic but conflicts: " + "; ".join(conflicts) + "."
    elif len(shared) >= 3 and coverage >= 0.80 and not unsupported_terms:
        verdict = "SUPPORTED"
        explanation = f"The evidence matches {len(shared)}/{len(claim_words)} content terms and its simple constraints agree."
    elif (
        len(shared) >= 3
        and coverage >= 0.70
        and len(unsupported_terms) <= 2
        and unsupported_terms.issubset(reference_words)
    ):
        verdict = "SUPPORTED"
        explanation = (
            f"The evidence matches {len(shared)}/{len(claim_words)} content terms with agreeing constraints, "
            f"and the remaining context terms ({', '.join(sorted(unsupported_terms))}) appear in the reference."
        )
    elif len(shared) >= 2 and coverage >= 0.35:
        verdict = "PARTIALLY_SUPPORTED"
        explanation = f"The evidence matches {len(shared)}/{len(claim_words)} content terms, but the claim contains unsupported terms ({', '.join(sorted(unsupported_terms))})."
    else:
        verdict = "NOT_SUPPORTED"
        explanation = "The overlap is too small to count as evidence for the full claim."
    return {"claim": claim, "verdict": verdict, "evidence": evidence, "explanation": explanation,
            "analysis": {"matched_terms": sorted(shared), "claim_terms": sorted(claim_words),
                         "coverage": coverage, "conflicts": conflicts}}


def _missing_facts(reference_sentences: Sequence[str], claims: Sequence[str]) -> List[str]:
    answer_words = _words(" ".join(claims))
    missing = []
    for sentence in reference_sentences:
        sentence_words = _words(sentence)
        if len(sentence_words) >= 4 and (not answer_words or len(sentence_words & answer_words) / len(sentence_words) < 0.45):
            missing.append(sentence)
    return missing


def check_groundedness(reference: str, answer: str) -> dict:
    """Return JSON-compatible claim verdicts and a separate missing-facts aid."""
    reference = reference if isinstance(reference, str) else ""
    answer = answer if isinstance(answer, str) else ""
    reference_sentences = split_sentences(reference)
    weights = _term_weights(reference_sentences)
    reference_words = _words(reference)
    claims = split_sentences(answer)
    return {"claims": [_classify(claim, reference_sentences, weights, reference_words) for claim in claims],
            "missing_facts": _missing_facts(reference_sentences, claims)}
