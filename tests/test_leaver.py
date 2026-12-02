import unittest

from tg_declutter.leaver import item_key, runtime_block_reason


class LeaverSafetyTests(unittest.TestCase):
    def test_item_key(self):
        self.assertEqual(item_key({"peer_type": "channel", "entity_id": "123"}), "channel:123")

    def test_owner_is_blocked_by_default(self):
        reason = runtime_block_reason({"is_creator": True}, allow_admin=True, allow_created=False)
        self.assertEqual(reason, "owner protection")

    def test_admin_is_blocked_by_default(self):
        reason = runtime_block_reason({"is_admin": True}, allow_admin=False, allow_created=True)
        self.assertEqual(reason, "admin protection")

    def test_explicit_flags_allow_privileged_cleanup(self):
        reason = runtime_block_reason({"is_admin": True, "is_creator": True}, allow_admin=True, allow_created=True)
        self.assertEqual(reason, "")


if __name__ == "__main__":
    unittest.main()
