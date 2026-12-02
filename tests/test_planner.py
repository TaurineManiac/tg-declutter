import unittest

from tg_declutter.models import DialogEntry
from tg_declutter.planner import PlanRules, build_plan, parse_number_tokens


def entry(index, **overrides):
    values = {
        "index": index,
        "kind": "channel",
        "title": f"item {index}",
        "entity_id": str(1000 + index),
        "marked_id": -(1000 + index),
        "peer_type": "channel",
    }
    values.update(overrides)
    return DialogEntry(**values)


class NumberParsingTests(unittest.TestCase):
    def test_parse_numbers_and_ranges(self):
        self.assertEqual(parse_number_tokens("1, 3-5 8"), {1, 3, 4, 5, 8})

    def test_parse_reversed_range(self):
        self.assertEqual(parse_number_tokens("5-3"), {3, 4, 5})


class PlannerTests(unittest.TestCase):
    def test_manual_exclusion_keeps_entry(self):
        planned = build_plan([entry(1)], PlanRules(manual_exclusions={1}))
        self.assertEqual(planned[0]["decision"], "keep")
        self.assertIn("manual exclusion", planned[0]["reasons"])

    def test_default_protections(self):
        rows = [
            entry(1, folder_names=["Work"]),
            entry(2, is_pinned=True),
            entry(3, is_creator=True),
            entry(4, is_admin=True),
            entry(5),
        ]
        planned = build_plan(rows, PlanRules())
        self.assertEqual([item["decision"] for item in planned], ["keep", "keep", "keep", "keep", "leave"])

    def test_privileged_can_be_allowed(self):
        planned = build_plan([entry(1, is_admin=True)], PlanRules(keep_privileged=False))
        self.assertEqual(planned[0]["decision"], "leave")

    def test_keyword_is_case_insensitive(self):
        planned = build_plan([entry(1, title="7 ЭТАЖ")], PlanRules(keep_keywords=["этаж"]))
        self.assertEqual(planned[0]["decision"], "keep")
        self.assertIn("keyword: этаж", planned[0]["reasons"])

    def test_archive_is_not_protected_by_default(self):
        planned = build_plan([entry(1, is_archived=True)], PlanRules())
        self.assertEqual(planned[0]["decision"], "leave")

    def test_archive_can_be_protected(self):
        planned = build_plan([entry(1, is_archived=True)], PlanRules(keep_archived=True))
        self.assertEqual(planned[0]["decision"], "keep")
        self.assertIn("archived", planned[0]["reasons"])

    def test_already_left_is_never_a_cleanup_candidate(self):
        planned = build_plan([entry(1, is_left=True)], PlanRules())
        self.assertEqual(planned[0]["decision"], "keep")
        self.assertIn("already left", planned[0]["reasons"])

    def test_invalid_manual_index_fails(self):
        with self.assertRaises(ValueError):
            build_plan([entry(1)], PlanRules(manual_exclusions={99}))


if __name__ == "__main__":
    unittest.main()
