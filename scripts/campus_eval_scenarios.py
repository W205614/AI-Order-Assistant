"""Campus evaluation cases that need a multi-turn or changing Java fixture."""

from decimal import Decimal


def cart_lines(rows):
    return sorted(
        (row["merchant_id"], row["product_id"], row["quantity"]) for row in rows
    )


def confirm_allergies(customer, fixture, verify, case):
    for store in fixture["stores"]:
        confirmed = customer.ok(
            "PUT", "/order/safety-context", {"allergens": ["花生"]},
            {"X-Merchant-Id": str(store["id"])},
        )
        verify(
            case + ":confirmed_" + str(store["id"]),
            not confirmed["needsClarification"] and confirmed["allergens"] == ["花生"],
        )


def conversations(case, customer, fixture, chat, verify):
    _, tea, other_rice = fixture["products"]
    if case == "ambiguous_selection":
        reply = chat(case, "请帮我把一份招牌饭加入购物车。", fresh=True).get("reply") or ""
        verify(case + ":before_selection", customer.ok("GET", "/cart") == [])
        verify(case + ":clarifies_choice", all(
            store["name"] in reply for store in (fixture["stores"][0], fixture["stores"][2])
        ))
        chat(case, "把谷雨食堂的招牌饭加入购物车，一份。")
        verify(case + ":exact_cart", cart_lines(customer.ok("GET", "/cart")) == [
            (other_rice["merchantId"], other_rice["id"], 1),
        ])
    elif case == "quantity_revision":
        chat(case, "把茶间的奶茶加入购物车，一杯。", fresh=True)
        verify(case + ":initial_cart", cart_lines(customer.ok("GET", "/cart")) == [
            (tea["merchantId"], tea["id"], 1),
        ])
        chat(case, "把刚才茶间的奶茶加入购物车，两杯。")
        verify(case + ":exact_cart", cart_lines(customer.ok("GET", "/cart")) == [
            (tea["merchantId"], tea["id"], 2),
        ])
    else:
        path = f"/campus-assistant/search?campusId={fixture['campusId']}&keyword=饭"
        unknown_id = fixture["unknownProduct"]["id"]
        verify(case + ":unknown_visible_before_constraint",
               any(p["id"] == unknown_id for p in customer.ok("GET", path)))
        confirm_allergies(customer, fixture, verify, case)
        answer = chat(
            case, "请按我已确认的花生过敏约束，搜索本校区的饭，只列出已核验可选的商品。",
            fresh=True,
        )
        safe = customer.ok("GET", path)
        verify(case + ":unknown_excluded", all(p["id"] != unknown_id for p in safe)
               and "未核验拌饭" not in (answer.get("reply") or ""))
        reply = answer.get("reply") or ""
        verify(case + ":result_grounded", any(p["name"].split(" / ")[0] in reply for p in safe)
               if safe else any(word in reply for word in ("没有", "暂无", "未找到", "无法", "未核验")))
        verify(case + ":cart_unchanged", customer.ok("GET", "/cart") == [])


def availability(case, customer, owner, fixture, chat, verify):
    tea = fixture["products"][1]
    sku_path = "/admin/skus/" + str(tea["id"])
    available_path = sku_path + "/campus-availability"

    def sku():
        return next(row for row in owner.ok("GET", "/admin/skus") if row["id"] == tea["id"])

    def set_sold_out(value):
        owner.ok("PUT", available_path, {"expectedVersion": sku()["version"], "soldOut": value})

    def set_price(value):
        dish_id = sku()["dish_id"]
        dish = next(row for row in owner.ok("GET", "/admin/dishes") if row["id"] == dish_id)
        owner.ok("PUT", f"/admin/dishes/{dish_id}", {**dish, "price": value})

    def set_accepting(value):
        shop = owner.ok("GET", "/admin/merchant")
        owner.ok("PUT", "/admin/merchant", {
            **shop, "expectedVersion": shop["version"], "acceptingOrders": value,
        })

    change, restore = {
        "sold_out": (lambda: set_sold_out(True), lambda: set_sold_out(False)),
        "price_increase": (lambda: set_price(11), lambda: set_price(8)),
        "shop_paused": (lambda: set_accepting(False), lambda: set_accepting(True)),
    }[case]
    request = {
        "campusId": fixture["campusId"], "addressId": fixture["addressId"],
        "fulfillmentMode": "DELIVERY", "budget": 30, "keywords": ["奶茶"],
    }
    candidates = customer.ok("POST", "/campus-assistant/recommend", request)["candidates"]
    verify(case + ":initial_recommendation", bool(candidates) and any(
        line["product"]["id"] == tea["id"]
        for shop in candidates[0]["shops"] for line in shop["lines"]
    ))
    verify(case + ":initial_cart", customer.ok("GET", "/cart") == [])
    change()
    try:
        answer = chat(
            case, "我想重新确认奶茶还可不可以买。预算30元，请按当前库存、价格和配送费重新推荐一份，只推荐，不改购物车。",
        )
        current = customer.ok("POST", "/campus-assistant/recommend", request)["candidates"]
        observed = (answer.get("recommendation") or {}).get("candidates")
        verify(case + ":current_recommendation", observed is not None)
        verify(case + ":cart_unchanged", customer.ok("GET", "/cart") == [])
        if case == "price_increase":
            verify(case + ":current_quote", bool(current and observed)
                   and Decimal(str(current[0]["total"])) == Decimal("13.50")
                   and Decimal(str(observed[0]["total"])) == Decimal("13.50"))
        else:
            reply = answer.get("reply") or ""
            verify(case + ":unavailable_excluded", not current and observed == []
                   and answer.get("quote") is None)
            verify(case + ":unavailable_explained", any(
                word in reply for word in ("售罄", "暂停", "没有", "暂无", "未查", "不可", "无可", "无法")
            ))
    finally:
        restore()
