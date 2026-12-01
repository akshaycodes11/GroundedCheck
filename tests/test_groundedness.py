import unittest

from examples import CASES
from groundedness import check_groundedness, split_sentences


class GroundednessTests(unittest.TestCase):
    def test_supported_claim_includes_evidence(self):
        result = check_groundedness(
            "Staff may work remotely two days per week.",
            "Staff may work remotely two days per week.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "SUPPORTED")
        self.assertTrue(result["claims"][0]["evidence"])

    def test_contradiction_is_detected(self):
        result = check_groundedness(
            "Visitors must sign in at reception.",
            "Visitors must not sign in at reception.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_off_topic_is_not_supported(self):
        result = check_groundedness("Badges are required inside the office.", "The ocean is blue.")
        self.assertEqual(result["claims"][0]["verdict"], "NOT_SUPPORTED")

    def test_topic_overlap_alone_is_not_support(self):
        result = check_groundedness("The office has a cafeteria.", "The office closes at midnight.")
        self.assertEqual(result["claims"][0]["verdict"], "NOT_SUPPORTED")

    def test_number_change_is_a_contradiction(self):
        result = check_groundedness(
            "Employees may work remotely two days per week.",
            "Employees may work remotely three days per week.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_partial_claim_is_not_called_fully_supported(self):
        result = check_groundedness(
            "Employees may work remotely two days per week.",
            "Employees may work remotely two days per week with manager approval.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "PARTIALLY_SUPPORTED")

    def test_weekday_change_is_a_contradiction(self):
        result = check_groundedness("Reports are due Monday.", "Reports are due Friday.")
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_written_example_cases(self):
        expected = {
            "Fully supported": ["SUPPORTED", "SUPPORTED"],
            "Unsupported": ["NOT_SUPPORTED"],
            "Mixed": ["SUPPORTED", "PARTIALLY_SUPPORTED"],
        }
        for name, (reference, answer) in CASES.items():
            if name not in expected:
                continue
            actual = [item["verdict"] for item in check_groundedness(reference, answer)["claims"]]
            self.assertEqual(actual, expected[name], name)

    def test_non_refundable_policy_conflicts(self):
        result = check_groundedness(
            "Shipping charges are non-refundable. Sale items are non-refundable.",
            "Shipping charges are refunded. Sale items can be refunded.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")
        self.assertEqual(result["claims"][1]["verdict"], "CONTRADICTED")

    def test_required_support_contact_conflicts_with_without(self):
        result = check_groundedness(
            "To initiate a return, contact support.",
            "Returns can be initiated without contacting support.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_support_can_be_combined_from_two_relevant_sentences(self):
        result = check_groundedness(
            "Returns are allowed within 30 days. Products must be unused.",
            "Returns are allowed within 30 days for unused products.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "SUPPORTED")

    def test_empty_answer_and_deterministic_segmentation(self):
        self.assertEqual(check_groundedness("A fact is here.", "")["claims"], [])
        self.assertEqual(split_sentences("One. Two!\nThree?"), ["One.", "Two!", "Three?"])

    def test_modal_differences_are_flagged(self):
        result = check_groundedness("Employees may work remotely.", "Employees must work remotely.")
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_prohibited_wording_is_flagged(self):
        result = check_groundedness("Personal devices are prohibited.", "Personal devices are allowed.")
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_extra_unsupported_condition_prevents_support(self):
        result = check_groundedness(
            "Customers may return unused products within 30 days.",
            "Customers may return unused products within 30 days with a receipt.",
        )
        self.assertEqual(result["claims"][0]["verdict"], "PARTIALLY_SUPPORTED")

    def test_non_refundable_wording_is_flagged(self):
        result = check_groundedness("Sale items are non-refundable.", "Sale items are refundable.")
        self.assertEqual(result["claims"][0]["verdict"], "CONTRADICTED")

    def test_multi_rule_policy_does_not_create_false_contradictions(self):
        reference = (
            "Refund & Return Policy\n\n"
            "1. Customers can return unused products within 30 days of purchase.\n"
            "2. Products must be returned in their original packaging.\n"
            "3. Refunds are processed within 5–7 business days after the returned product is approved.\n"
            "4. Refunds are issued to the original payment method.\n"
            "5. Shipping charges are non-refundable.\n"
            "6. Sale items are not eligible for refunds.\n"
            "7. Customers must contact support to initiate a return."
        )
        answer = (
            "Customers can return unused products within 30 days of purchase.\n"
            "Products must be returned in their original packaging.\n"
            "Once approved, refunds are processed within 5–7 business days and credited to the original payment method.\n"
            "Shipping charges are also refunded.\n"
            "Sale items can be returned for a refund.\n"
            "Customers can initiate returns directly without contacting support."
        )
        verdicts = [item["verdict"] for item in check_groundedness(reference, answer)["claims"]]
        self.assertEqual(
            verdicts,
            [
                "SUPPORTED",
                "SUPPORTED",
                "SUPPORTED",
                "CONTRADICTED",
                "CONTRADICTED",
                "CONTRADICTED",
            ],
        )

    def test_employee_leave_policy_verdicts(self):
        reference = (
            "Full-time employees receive 18 days of paid annual leave.\n"
            "Employees must request leave at least 3 days in advance.\n"
            "Unused annual leave can be carried forward up to 5 days.\n"
            "Sick leave is limited to 10 days per calendar year.\n"
            "Leave requests are subject to manager approval."
        )
        answer = (
            "Full-time employees receive 20 days of paid annual leave.\n"
            "Leave must be requested 3 days in advance.\n"
            "Employees can carry forward 5 unused leave days.\n"
            "Employees receive 10 days of sick leave every year.\n"
            "Leave requests do not require manager approval."
        )
        claims = check_groundedness(reference, answer)["claims"]
        self.assertEqual(
            [item["verdict"] for item in claims],
            [
                "CONTRADICTED",
                "SUPPORTED",
                "SUPPORTED",
                "SUPPORTED",
                "CONTRADICTED",
            ],
        )
        self.assertEqual(claims[2]["evidence"], ["Unused annual leave can be carried forward up to 5 days."])
        self.assertEqual(claims[3]["evidence"], ["Sick leave is limited to 10 days per calendar year."])

    def test_unrelated_policy_numbers_do_not_cause_false_contradiction(self):
        reference = (
            "Full-time employees receive 18 days of paid annual leave.\n"
            "Employees receive 10 days of sick leave per year.\n"
            "Expense reports must be submitted within 14 days."
        )
        answer = "Employees receive 10 days of sick leave per year."
        result = check_groundedness(reference, answer)
        self.assertEqual(result["claims"][0]["verdict"], "SUPPORTED")
        self.assertEqual(result["claims"][0]["evidence"], ["Employees receive 10 days of sick leave per year."])

    def test_warranty_policy_paraphrases_and_contradiction(self):
        reference = (
            "All laptops come with a 2-year manufacturer warranty.\n"
            "The warranty covers hardware defects under normal usage.\n"
            "Accidental damage is not covered under the standard warranty.\n"
            "Customers must retain proof of purchase to claim warranty service.\n"
            "Warranty claims can be submitted through the official support portal."
        )
        answer = (
            "Laptops include a 2-year warranty.\n"
            "The warranty covers hardware defects during normal use.\n"
            "Accidental damage is covered under the standard warranty.\n"
            "Customers need proof of purchase for warranty claims.\n"
            "Warranty claims can be submitted through the support portal."
        )
        verdicts = [item["verdict"] for item in check_groundedness(reference, answer)["claims"]]
        self.assertEqual(
            verdicts,
            [
                "SUPPORTED",
                "SUPPORTED",
                "CONTRADICTED",
                "SUPPORTED",
                "SUPPORTED",
            ],
        )

    def test_general_paraphrases_and_synonym_normalization(self):
        reference = (
            "Staff may submit travel expenses within 14 days.\n"
            "Employees must keep original receipts for all purchases.\n"
            "Sharing passwords is forbidden under company policy."
        )
        answer = (
            "Employees can file travel expenses within 14 days.\n"
            "Workers must retain original receipts for all buys.\n"
            "Sharing passwords is prohibited under company policy.\n"
            "Employees can file travel expenses within 14 days with director signoff."
        )
        verdicts = [item["verdict"] for item in check_groundedness(reference, answer)["claims"]]
        self.assertEqual(
            verdicts,
            [
                "SUPPORTED",
                "SUPPORTED",
                "SUPPORTED",
                "PARTIALLY_SUPPORTED",
            ],
        )


if __name__ == "__main__":
    unittest.main()

