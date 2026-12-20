"""AI only names items; it never touches numbers or states."""

import unittest

from _loader import load

mods = load("const", "carriers", "orders", "ai_names")
orders, ai = mods["orders"], mods["ai_names"]


def upd(items=(), numbers=("1143392983396610",), state="shipped"):
    return orders.OrderUpdate(
        shop="lazada", order_numbers=list(numbers), state=state, source="mail", time="2026-12-20T10:00:00+07:00",
        items=[orders.OrderItem(name=n, name_original=n) for n in items], tracking_numbers=["TH65019FGMGW6H0"],
    )


class AiNamesTest(unittest.TestCase):
    def test_needs_ai_thai_name(self):
        self.assertTrue(ai.needs_ai(upd(["ถุงเท้า ข้อสั้น 5 คู่"])))
        self.assertTrue(ai.needs_ai(upd([])))
        self.assertFalse(ai.needs_ai(upd(["Cable sleeving 10 m, black"])))
        self.assertFalse(ai.needs_ai(upd(["Café crème filter"])))
        self.assertFalse(ai.needs_ai(upd(["ถุงเท้า"], numbers=())))

    def test_apply_ai_result_keeps_numbers_and_state(self):
        before = upd(["ถุงเท้า ข้อสั้น 5 คู่"])
        after = ai.apply_ai_result(before, '{"items": ["Ankle socks, 5 pairs"]}')
        self.assertEqual(after.items[0].name, "Ankle socks, 5 pairs")
        self.assertEqual(after.items[0].name_original, "ถุงเท้า ข้อสั้น 5 คู่")
        self.assertEqual(after.order_numbers, ["1143392983396610"])
        self.assertEqual(after.tracking_numbers, ["TH65019FGMGW6H0"])
        self.assertEqual(after.state, "shipped")
        self.assertEqual(before.items[0].name, "ถุงเท้า ข้อสั้น 5 คู่")

    def test_ai_fills_missing_items(self):
        after = ai.apply_ai_result(upd([]), '["Bridge rectifier RS607", "Heat sink"]')
        self.assertEqual([i.name for i in after.items], ["Bridge rectifier RS607", "Heat sink"])

    def test_ai_garbage_ignored(self):
        before = upd(["ถุงเท้า"])
        for junk in ("", "sorry, I cannot", '{"items": []}', '["a", "b"]', '{"items": [42]}', "[" * 5,
                     '{"items": ["Order 1143392983396610 delivered"]}', '{"items": ["' + "x" * 300 + '"]}'):
            self.assertEqual(ai.apply_ai_result(before, junk).items[0].name, "ถุงเท้า", junk)

    def test_prompt_lists_items_and_caps_text(self):
        prompt = ai.build_prompt([orders.OrderItem(name="ถุงเท้า", name_original="ถุงเท้า")], "x" * 20000)
        self.assertIn("ถุงเท้า", prompt)
        self.assertLess(len(prompt), 6000)


if __name__ == "__main__":
    unittest.main()


class NameRepairTest(unittest.TestCase):
    """Orders already in the book with Thai/Chinese names (import, app) get English names later."""

    def _book(self):
        book = orders.OrderBook()
        book.apply(orders.OrderUpdate(shop="lazada", order_numbers=["1138441960596610"], state="delivered", source="import",
                                      time="2026-12-10T08:00:00+07:00", items=[orders.OrderItem("Bosch เครื่องชาร์จแบตเตอรี่ รุ่น C70-B")]),
                   "2026-12-10T08:00:00+07:00")
        book.apply(orders.OrderUpdate(shop="lazada", order_numbers=["1134287220096610"], state="shipped", source="mail",
                                      time="2026-12-10T08:00:00+07:00", items=[orders.OrderItem("Nano Waterproof Box")]),
                   "2026-12-10T08:00:00+07:00")
        return book

    def test_naming_requests_only_for_unreadable_orders(self):
        reqs = ai.naming_requests(self._book().orders.values())
        self.assertEqual([r.order_numbers for r in reqs], [["1138441960596610"]])
        self.assertEqual(reqs[0].items[0].name_original, "Bosch เครื่องชาร์จแบตเตอรี่ รุ่น C70-B")
        self.assertEqual(reqs[0].state, "")
        self.assertEqual(reqs[0].source, "")

    def test_rename_items_changes_only_names(self):
        book = self._book()
        order = book.orders[orders.order_key("lazada", "1138441960596610")]
        before = (order.state, order.state_since, order.last_activity, list(order.sources), order.closed_at)
        req = ai.naming_requests(book.orders.values())[0]
        named = ai.apply_ai_result(req, '{"items": ["Bosch C70-B battery charger"]}')
        self.assertTrue(book.rename_items(named))
        self.assertEqual(order.items[0].name, "Bosch C70-B battery charger")
        self.assertEqual(order.items[0].name_original, "Bosch เครื่องชาร์จแบตเตอรี่ รุ่น C70-B")
        self.assertEqual((order.state, order.state_since, order.last_activity, list(order.sources), order.closed_at), before)
        self.assertEqual(ai.naming_requests(book.orders.values()), [])

    def test_rename_items_unchanged_answer_is_no_change(self):
        book = self._book()
        req = ai.naming_requests(book.orders.values())[0]
        self.assertFalse(book.rename_items(req))
