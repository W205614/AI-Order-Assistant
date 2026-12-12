"""Deterministic replies after Java confirms recommendations, carts or quotes."""

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from ..cart_router import _parse_quantity
from .authorization import _authorizes_cart_write, _clauses, _QUANTITY_CLAUSE, _QUOTE_CLAUSE
from .schemas import CampusRequest


def _quoted_cart_reply(
    req: CampusRequest, calls: list[dict], quote: dict | None, selected_ids=frozenset()
) -> str | None:
    """A strict prepare-and-quote task is complete when Java supplied its final quote.

    This runs before another model request, never as an upgrade of a timeout or
    failed tool. General questions and incomplete/stale quotes still use the
    existing model/failure path. The browser receives the unchanged full DTO.
    """
    clauses = _clauses(req.message)
    if (
        not _authorizes_cart_write(req.message)
        or not any(_QUOTE_CLAUSE.fullmatch(part) for part in clauses)
        or not calls
        or any(call.get("status") != "ok" for call in calls)
        or not isinstance(quote, dict)
        or quote.get("unavailable") != {}
    ):
        return None
    writes = [call.get("item") for call in calls if call.get("tool") == "prepare_campus_cart"]
    if not writes or not any(call.get("tool") == "quote_campus_cart" for call in calls):
        return None
    try:
        request = quote["request"]
        if (
            not isinstance(quote["id"], str)
            or not quote["id"]
            or type(quote["version"]) is not int
            or quote["version"] <= 0
            or request["campusId"] != req.campusId
            or request["fulfillmentMode"] != req.fulfillmentMode
            or (req.fulfillmentMode == "DELIVERY" and request["addressId"] != req.addressId)
        ):
            return None
        expires = datetime.fromisoformat(quote["expiresAt"])
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone(timedelta(hours=8)))
        if expires <= datetime.now(timezone.utc):
            return None
        total = Decimal(str(quote["total"]))
        if not total.is_finite() or total < 0:
            return None
        amounts = Decimal(0)
        lines = {}
        merchants = set()
        paragraphs = ["已更新购物车，并核验本次报价。"]
        for shop in quote["shops"]:
            if (
                not shop["lines"]
                or not isinstance(shop["merchantName"], str)
                or not shop["merchantName"]
            ):
                return None
            merchant = shop["merchantId"]
            if type(merchant) is not int or merchant <= 0 or merchant in merchants:
                return None
            merchants.add(merchant)
            fees = {
                key: Decimal(str(shop[key]))
                for key in (
                    "goods",
                    "packaging",
                    "delivery",
                    "shopDiscount",
                    "platformDiscount",
                    "payable",
                )
            }
            if any(not amount.is_finite() or amount < 0 for amount in fees.values()):
                return None
            if (
                fees["payable"]
                != fees["goods"]
                + fees["packaging"]
                + fees["delivery"]
                - fees["shopDiscount"]
                - fees["platformDiscount"]
            ):
                return None
            items = []
            for line in shop["lines"]:
                product = line["product"]
                key = (product["type"], product["id"])
                if (
                    product["merchantId"] != merchant
                    or product["type"] not in {"SKU", "BUNDLE"}
                    or type(product["id"]) is not int
                    or product["id"] <= 0
                    or type(line["quantity"]) is not int
                    or not 1 <= line["quantity"] <= 99
                    or not isinstance(product["name"], str)
                    or not product["name"]
                    or key in lines
                ):
                    return None
                lines[key] = line["quantity"]
                items.append(product["name"] + " × " + str(line["quantity"]))
            amounts += fees["payable"]
            paragraphs.append(
                shop["merchantName"]
                + "："
                + "、".join(items)
                + f"。商品 {fees['goods']:.2f} 元，包装 {fees['packaging']:.2f} 元，配送 {fees['delivery']:.2f} 元，"
                + f"店铺优惠 {fees['shopDiscount']:.2f} 元，平台优惠 {fees['platformDiscount']:.2f} 元，应付 {fees['payable']:.2f} 元。"
            )
        expected = {(item["productType"], item["productId"]): item["quantity"] for item in writes}
        if (
            not merchants
            or set(request["merchantIds"]) != merchants
            or amounts != total
            or (selected_ids and expected.keys() != selected_ids)
            or any(lines.get(key) != quantity for key, quantity in expected.items())
        ):
            return None
        paragraphs.append(
            f"合计 {total:.2f} 元。尚未创建订单或支付，请本人在页面核对商品、费用、优惠和有效期后点击确认。"
        )
        paragraphs.append(
            "报价未锁定库存；菜单核验不能替代商家对实际食材和后厨交叉接触风险的确认。"
        )
        return "\n\n".join(paragraphs)
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None


def _confirmed_cart_reply(message: str, calls: list[dict], searched: dict) -> str | None:
    """Describe a completed single-item write before spending another model round."""
    clauses = _clauses(message)
    if len(clauses) != 2:
        return None
    quantity = _QUANTITY_CLAUSE.fullmatch(clauses[1])
    if quantity is None or any(call["status"] != "ok" for call in calls):
        return None
    if any(call["tool"] not in {"search_campus_menu", "get_campus_cart", "prepare_campus_cart"}
           for call in calls):
        return None
    writes = [call["item"] for call in calls if call["tool"] == "prepare_campus_cart"]
    if len(writes) != 1:
        return None
    item = writes[0]
    key = (item["productType"], item["productId"])
    product = searched.get(key)
    if product is None or item["quantity"] != _parse_quantity(quantity["quantity"]):
        return None
    merchant = re.sub(r"\s+", "", product["merchantName"])
    title = re.sub(r"\s+", "", product["name"])
    base_name = re.sub(r"\s+", "", product["name"].split(" / ", 1)[0])
    target = clauses[0].removeprefix("把").removeprefix("刚才").removesuffix("加入购物车")
    if clauses[0] not in {f"把{target}加入购物车", f"把刚才{target}加入购物车"}:
        return None
    if target not in {f"{merchant}的{title}", f"{merchant}的{base_name}"}:
        return None
    if target == f"{merchant}的{base_name}" and any(
        other_key != key and other["merchantName"] == product["merchantName"]
        and other["name"].split(" / ", 1)[0] == product["name"].split(" / ", 1)[0]
        for other_key, other in searched.items()
    ):
        return None
    return (
        f"购物车已更新：{product['merchantName']}的{product['name']}，数量 {item['quantity']}。"
        "请在购物车核对。"
    )
