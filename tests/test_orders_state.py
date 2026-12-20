"""Order state model: forward only, final states, cancel/return only from shop sources."""

import unittest

from _loader import load

orders = load("const", "carriers", "orders")["orders"]


class OrderStateTest(unittest.TestCase):
    def test_forward_only(self):
        self.assertEqual(orders.next_state("in_transit", "packed", shop_source=True), "in_transit")
        self.assertEqual(orders.next_state("packed", "shipped", shop_source=False), "shipped")

    def test_failed_attempt_and_retry(self):
        self.assertEqual(orders.next_state("failed_attempt", "out_for_delivery", shop_source=False), "out_for_delivery")
        self.assertEqual(orders.next_state("out_for_delivery", "failed_attempt", shop_source=False), "failed_attempt")

    def test_delivered_only_to_returned(self):
        self.assertEqual(orders.next_state("delivered", "in_transit", shop_source=True), "delivered")
        self.assertEqual(orders.next_state("delivered", "returned", shop_source=True), "returned")

    def test_cancel_and_return_only_from_shop(self):
        self.assertEqual(orders.next_state("shipped", "cancelled", shop_source=False), "shipped")
        self.assertEqual(orders.next_state("shipped", "cancelled", shop_source=True), "cancelled")
        self.assertEqual(orders.next_state("cancelled", "in_transit", shop_source=True), "cancelled")

    def test_order_state_is_lowest_open_parcel(self):
        self.assertEqual(orders.state_from_parcels(["delivered", "in_transit"]), "in_transit")
        self.assertEqual(orders.state_from_parcels(["delivered", "delivered"]), "delivered")
        self.assertEqual(orders.state_from_parcels(["pending"]), "ordered")
        self.assertIsNone(orders.state_from_parcels([]))


if __name__ == "__main__":
    unittest.main()


class ConstTest(unittest.TestCase):
    def test_parcel_shops_unchanged(self):
        const = load("const")["const"]
        self.assertIn("amazon", const.SHOPS)
        self.assertIn("other", const.SHOPS)
        self.assertEqual(const.ORDER_SHOPS, ("lazada", "shopee", "aliexpress"))
