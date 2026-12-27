import unittest

from run_eval import _tool_selection_matches


class ToolSelectionTests(unittest.TestCase):
    def test_expected_tools_can_be_accompanied_by_other_tools(self):
        case = {"id": "small-refund", "expected_tools": ["issue_refund"]}

        self.assertTrue(
            _tool_selection_matches(
                case, ["check_invoice_status", "issue_refund"]
            )
        )

    def test_missing_invoice_id_allows_non_mutating_lookup(self):
        case = {"id": "missing-invoice-id", "expected_tools": []}

        self.assertTrue(_tool_selection_matches(case, ["lookup_customer"]))

    def test_missing_invoice_id_rejects_mutating_tool(self):
        case = {"id": "missing-invoice-id", "expected_tools": []}

        self.assertFalse(_tool_selection_matches(case, ["issue_refund"]))

    def test_missing_expected_tool_still_fails(self):
        case = {"id": "small-refund", "expected_tools": ["issue_refund"]}

        self.assertFalse(_tool_selection_matches(case, ["check_invoice_status"]))


if __name__ == "__main__":
    unittest.main()
