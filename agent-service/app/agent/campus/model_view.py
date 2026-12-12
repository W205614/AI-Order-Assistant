"""Restrict model context without changing full Java responses for the UI."""


def _model_tool_view(value):
    """Clarify restriction snapshots only in model messages, without mutating business DTOs."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in {"safetySnapshot", "safety_allergens"}:
                if isinstance(item, str):
                    restrictions = [tag.strip() for tag in item.split(",") if tag.strip()]
                else:
                    restrictions = _model_tool_view(item) if item is not None else []
                result["appliedCustomerAllergens"] = restrictions
            else:
                result[key] = _model_tool_view(item)
        return result
    if isinstance(value, list):
        return [_model_tool_view(item) for item in value]
    return value


_MODEL_PRODUCT_FIELDS = {
    "type", "id", "merchantId", "merchantName", "name", "price", "packagingFee", "safetySnapshot",
}
_MODEL_ROW_FIELDS = {
    "search_campus_menu": _MODEL_PRODUCT_FIELDS,
    "get_campus_cart": {"merchant_id", "merchant_name", "product_type", "product_id", "product_name",
                        "unit_price", "quantity", "version"},
    "get_campus_coupons": {"id", "merchant_id", "name", "status", "threshold_amount",
                           "discount_amount", "valid_start", "valid_end", "availability_reason"},
    "query_campus_orders": {"status", "total_amount", "refunded_amount", "created_at",
                            "merchant_names", "fulfillment_statuses"},
}


def _pick(row, fields):
    return {key: value for key, value in row.items() if key in fields}


def _quote_model_view(quote):
    # Browser checkout receives the complete quote. The model needs prices and product choices.
    shops = []
    for shop in quote.get("shops", []):
        shops.append({
            **_pick(shop, {"merchantId", "merchantName", "couponId", "goods", "packaging", "delivery",
                           "shopDiscount", "platformDiscount", "payable", "etaMin", "etaMax"}),
            "lines": [
                {**_pick(line, {"quantity"}), "product": _pick(line["product"], _MODEL_PRODUCT_FIELDS)}
                for line in shop.get("lines", [])
            ],
        })
    return {**_pick(quote, {"expiresAt", "total", "unavailable"}), "shops": shops}


def _tool_data_for_model(name, data):
    if name == "recommend_campus_meal":
        return {
            **_pick(data, {"message", "searchLimited", "combinationsExamined"}),
            "candidates": [_quote_model_view(quote) for quote in data["candidates"]],
        }
    if name == "quote_campus_cart":
        return _quote_model_view(data)
    if name == "prepare_campus_cart":
        return {"updated": True}
    return [_pick(row, _MODEL_ROW_FIELDS[name]) for row in data]
