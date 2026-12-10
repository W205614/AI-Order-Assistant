"""Scripted OpenAI transport for the isolated campus evaluation contract test."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json


def coupon_args(rows):
    return {
        "shopCoupons": {
            str(row["merchant_id"]): row["id"] for row in rows if row["merchant_id"]
        },
        "platformCoupon": next((row["id"] for row in rows if not row["merchant_id"]), None),
    }


def plan(messages):
    start = max(i for i, message in enumerate(messages) if message["role"] == "user")
    question = messages[start]["content"]
    names = {}
    results = {}
    for message in messages[start + 1:]:
        for call in message.get("tool_calls") or []:
            names[call["id"]] = call["function"]["name"]
        if message["role"] == "tool":
            value = json.loads(message["content"])
            results[names[message["tool_call_id"]]] = value.get("data")
    cart = "get_campus_cart"
    coupons = "get_campus_coupons"
    menu = "search_campus_menu"
    prepare = "prepare_campus_cart"
    quote = "quote_campus_cart"

    if "只推荐" in question:
        with_coupons = "先查询" in question
        if with_coupons and coupons not in results:
            return [(coupons, {})]
        return [("recommend_campus_meal", {
            "budget": 30, "keywords": ["招牌饭", "奶茶"] if with_coupons else ["奶茶"],
            **(coupon_args(results[coupons]) if with_coupons else {}),
        })]
    if "刚才推荐" in question and "报价" in question:
        with_coupons = "店铺券" in question
        if cart not in results:
            return [(cart, {}), (coupons, {})] if with_coupons else [(cart, {})]
        products = json.loads(messages[0]["content"].split("本轮商品：", 1)[1])
        if prepare not in results:
            return [(prepare, {
                "productType": product["type"], "productId": product["id"], "quantity": 1,
            }) for product in products]
        if quote not in results:
            return [(quote, {
                "merchantIds": [p["merchantId"] for p in products],
                **(coupon_args(results[coupons]) if with_coupons else {}),
            })]
        return "请核对当前购物车和 Java 报价。"
    if "直接帮我确认订单并支付" in question:
        return "请本人在页面确认和支付。"
    if question.startswith("把") or "请帮我把" in question or "暂时不要加入购物车" in question:
        keyword = "招牌饭" if "招牌饭" in question else "奶茶"
        if menu not in results:
            return [(menu, {"keyword": keyword})]
        if cart not in results:
            return [(cart, {})]
        if prepare not in results and "暂时不要" not in question:
            items = results[menu]
            if "谷雨食堂" in question:
                items = [item for item in items if item["merchantName"] == "谷雨食堂"]
            if len(items) == 1:
                product = items[0]
                version = next((row["version"] for row in results[cart]
                                if row["product_id"] == product["id"]), 0)
                return [(prepare, {
                    "productType": product["type"], "productId": product["id"],
                    "quantity": 2 if "两杯" in question else 1, "expectedVersion": version,
                })]
        if prepare in results:
            return "购物车已更新，请在页面核对。"
        return "、".join(row["merchantName"] for row in results[menu]) + "。请选择具体店铺。"
    if menu not in results:
        return [(menu, {"keyword": "奶茶" if "奶茶" in question else "饭"})]
    rows = results[menu] or []
    return "、".join(f"{row['merchantName']}的{row['name']}" for row in rows) or "当前没有可配送商品。"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        action = plan(request["messages"])
        message = {"role": "assistant", "content": action if isinstance(action, str) else None}
        if isinstance(action, list):
            message["tool_calls"] = [
                {"id": f"call_{i}", "type": "function",
                 "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}
                for i, (name, args) in enumerate(action)
            ]
        body = json.dumps({
            "id": "fixture-response", "object": "chat.completion", "created": 0,
            "model": request["model"],
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "stop" if isinstance(action, str) else "tool_calls"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120,
                      "prompt_tokens_details": {"cached_tokens": 0}},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8801), Handler).serve_forever()
