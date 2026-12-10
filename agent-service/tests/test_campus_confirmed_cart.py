import unittest

from app.agent.campus import _confirmed_cart_reply


class ConfirmedCartCompletionTest(unittest.TestCase):
    def setUp(self):
        self.searched = {
            ("SKU", 21): {"merchantName": "茶间", "name": "奶茶 / 标准份"},
            ("SKU", 22): {"merchantName": "另一间店", "name": "奶茶 / 标准份"},
        }
        self.calls = [
            {"tool": "search_campus_menu", "status": "ok"},
            {"tool": "get_campus_cart", "status": "ok"},
            {"tool": "prepare_campus_cart", "status": "ok",
             "item": {"productType": "SKU", "productId": 21, "quantity": 2}},
        ]

    def test_only_confirms_the_exact_completed_cart_write(self):
        reply = _confirmed_cart_reply("把刚才茶间的奶茶加入购物车，两杯。", self.calls, self.searched)
        self.assertIn("茶间的奶茶", reply)
        self.assertIn("数量 2", reply)
        for message in (
            "把另一间店的奶茶加入购物车，两杯。",
            "把茶间的奶茶加入购物车，一杯。",
            "把茶间的奶茶加入购物车，两杯，并报价。",
            "把茶间的奶茶和布丁加入购物车，两杯。",
        ):
            with self.subTest(message=message):
                self.assertIsNone(_confirmed_cart_reply(message, self.calls, self.searched))

    def test_a_failed_or_ambiguous_write_has_no_success_reply(self):
        message = "把茶间的奶茶加入购物车，两杯。"
        self.calls[-1]["status"] = "error"
        self.assertIsNone(_confirmed_cart_reply(message, self.calls, self.searched))
        self.calls[-1]["status"] = "ok"
        self.searched[("SKU", 23)] = {"merchantName": "茶间", "name": "奶茶 / 大杯"}
        self.assertIsNone(_confirmed_cart_reply(message, self.calls, self.searched))
