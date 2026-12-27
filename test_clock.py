import tempfile, unittest, os, time
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


class Clock(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.dict(os.environ, DB=str(Path(tmp.name) / "blank.db")):
            import commerce as c
        self.c = c
        override = patch.object(c, "dbpath", str(Path(tmp.name) / "data.db"))
        override.start()
        self.addCleanup(override.stop)
        c.initialize()
        with c.transaction() as db:
            key = db.execute(
                "insert into users(profile) values(?) RETURNING id",
                (c.Profile(diet="veg", city="Bengaluru").model_dump_json(),),
            ).fetchone()[0]
        self.key = key
        self.addCleanup(c.uid.reset, c.uid.set(key))
        c.add_to_cart("D0001")

    def test_expiry(self):
        ticket = self.c.preview_order()
        with (
            patch("time.time", return_value=ticket.expires_at + 1),
            self.assertRaises(ValueError),
        ):
            self.c.place_order(ticket.confirmation_id)

    def test_clock(self):
        c = self.c
        with patch("time.time", return_value=1000):
            o = c.place_order(c.preview_order().confirmation_id)
        for i, state in enumerate(
            ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
        ):
            with patch("time.time", return_value=1000 + i * 15):
                self.assertEqual(c.track_order(o.order_id).status, state)

    def test_feedback(self):
        c = self.c
        o = c.place_order(c.preview_order().confirmation_id)
        with self.assertRaises(ValueError):
            c.rate_meal(o.order_id, 5)
        with patch("time.time", return_value=time.time() + 61):
            c.rate_meal(o.order_id, 4)
            with c.transaction() as db:
                self.assertEqual(c.extra(db, "rating/" + o.order_id, 0), 4)
            self.assertEqual(c.track_order(o.order_id).cart, o.cart)
            token = c.uid.set(self.key + 1)
            try:
                with self.assertRaises(ValueError):
                    c.rate_meal(o.order_id, 5)
            finally:
                c.uid.reset(token)

    def test_race(self):
        c = self.c
        ticket = c.preview_order()

        def try_place(_):
            c.uid.set(self.key)
            try:
                return c.place_order(ticket.confirmation_id).status
            except ValueError:
                return "blocked"

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(try_place, range(2)), ["PLACED", "blocked"])


if __name__ == "__main__":
    unittest.main()
