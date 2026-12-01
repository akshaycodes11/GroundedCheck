"""Command-line interface for GroundedCheck."""

import argparse
from collections import Counter
from pathlib import Path

from examples import CASES
from groundedness import check_groundedness


def _print_results(result: dict) -> None:
    print("\nGroundedCheck results")
    print("=" * 22)
    if not result["claims"]:
        print("No answer claims were found.")
    for number, item in enumerate(result["claims"], start=1):
        print(f"\n{number}. [{item['verdict']}] {item['claim']}")
        print(f"   Explanation: {item['explanation']}")
        analysis = item["analysis"]
        print(f"   Analysis: {analysis['coverage']:.0%} content-term coverage; matched={', '.join(analysis['matched_terms']) or '(none)'}")
        if analysis["conflicts"]:
            print(f"   Conflicts: {', '.join(analysis['conflicts'])}")
        if item["evidence"]:
            print("   Evidence:")
            for sentence in item["evidence"]:
                print(f"   - {sentence}")
        else:
            print("   Evidence: (none)")
    counts = Counter(item["verdict"] for item in result["claims"])
    print("\nVerdict summary")
    print("---------------")
    for verdict in ("SUPPORTED", "CONTRADICTED", "PARTIALLY_SUPPORTED", "NOT_SUPPORTED"):
        print(f"{verdict}: {counts.get(verdict, 0)}")
    if result["missing_facts"]:
        print("\nPotentially omitted reference facts (review, not errors):")
        for fact in result["missing_facts"]:
            print(f"- {fact}")


def _run_examples() -> int:
    print("GroundedCheck built-in examples (use --reference and --answer to check files):")
    for name, (reference, answer) in CASES.items():
        print(f"\n=== {name} ===")
        _print_results(check_groundedness(reference, answer))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check whether answer claims are grounded in a reference document."
    )
    parser.add_argument("--reference", help="Path to the reference text file")
    parser.add_argument("--answer", help="Path to the answer text file")
    parser.add_argument("--reference-text", help="Inline reference text")
    parser.add_argument("--answer-text", help="Inline answer text")
    args = parser.parse_args()

    has_files = args.reference is not None or args.answer is not None
    has_inline = args.reference_text is not None or args.answer_text is not None

    if has_files and has_inline:
        parser.error("Use either --reference/--answer or --reference-text/--answer-text, not both")

    if not has_files and not has_inline:
        return _run_examples()

    if has_files:
        if args.reference is None or args.answer is None:
            parser.error("--reference and --answer must be provided together")
        try:
            reference = Path(args.reference).read_text(encoding="utf-8")
            answer = Path(args.answer).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            print(f"Could not read input file: {exc}")
            return 2
    else:
        if args.reference_text is None or args.answer_text is None:
            parser.error("--reference-text and --answer-text must be provided together")
        reference = args.reference_text
        answer = args.answer_text

    _print_results(check_groundedness(reference, answer))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

