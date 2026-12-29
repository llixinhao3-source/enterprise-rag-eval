import json, unittest
from pathlib import Path
from scoped import passages


class Scope(unittest.TestCase):
    def test_boundary(self):
        data = json.loads(Path("business/policies.json").read_text())
        for team, day, ids in [
            ("hr", "2025-12-31", ["hr-old", "hr-room"]),
            ("hr", "2026-01-01", ["hr-new", "hr-room"]),
            ("it", "2026-01-01", ["it-course", "it-device"]),
            ("other", "2026-01-01", []),
        ]:
            self.assertEqual([p["id"] for p in passages(data["docs"], team, day)], ids)
