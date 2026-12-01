"""Self-written examples covering the expected verdict categories."""

from groundedness import check_groundedness


CASES = {
    "Fully supported": (
        "Employees may work remotely up to two days per week. Remote work requires manager approval.",
        "Employees may work remotely up to two days per week. Remote work requires manager approval.",
    ),
    "Unsupported": (
        "Employees may work remotely up to two days per week.",
        "Employees receive a company car and unlimited paid leave.",
    ),
    "Mixed": (
        "The office is open from 8am to 6pm. Visitors must sign in at reception.",
        "The office is open from 8am to 6pm. Visitors must sign in at reception and can bring a guest.",
    ),
    "Contradiction": (
        "Personal devices are prohibited for handling confidential data.",
        "Personal devices are allowed for handling confidential data.",
    ),
    "Off-topic": (
        "Employees must wear their identification badge inside the office.",
        "The best pasta recipe uses tomatoes and basil.",
    ),
}


if __name__ == "__main__":
    for name, (reference, answer) in CASES.items():
        print(f"\n{name}")
        for claim in check_groundedness(reference, answer)["claims"]:
            print(f"  {claim['verdict']}: {claim['claim']}")

