"""Customer instructions, target quantities and ambiguous menu choices."""

import re

from pydantic import ValidationError

from ..cart_router import _parse_quantity
from .schemas import CartArgs

# A write verb appearing somewhere in a question or quotation is not authorization.
# Accept only complete imperative clauses and a small set of harmless qualifiers;
# every clause must fit the grammar. Unrecognized or mixed wording fails closed.
_COMMAND_LEAD = (
    r"(?:(?:现在|直接|先|就|只))?(?:请(?:你)?(?:帮我)?|麻烦(?:你)?(?:帮我)?|帮我)?(?:只|直接)?"
)
_CART_ACTION = r"(?:(?:加入|添加到|加到|加|放入|准备|更新|修改)(?:我的)?购物车|加购)"
_CART_TARGET = r"[\u4e00-\u9fffA-Za-z0-9（）()/·\-、]{1,80}"
_RECOMMENDATION = (
    r"(?:(?:你)?(?:刚才|刚刚|上轮|上一轮|上次|之前|上面)(?:的)?(?:推荐|建议)?(?:的)?"
    r"|(?:你)?(?:推荐|建议)(?:的)?)(?:最便宜(?:的)?)?(?:跨店)?(?:组合|搭配|方案)?"
)
_WRITE_CLAUSE = re.compile(
    _COMMAND_LEAD
    + r"(?:"
    + r"(?:把|将)"
    + _CART_TARGET
    + _CART_ACTION
    + r"|按"
    + _RECOMMENDATION
    + _CART_ACTION
    + r"|"
    + _CART_ACTION
    + r"|加购"
    + _CART_TARGET
    + r"|添加"
    + _CART_TARGET
    + r"到(?:我的)?购物车)"
)
_REFERENCE_CLAUSE = re.compile(_COMMAND_LEAD + r"按" + _RECOMMENDATION)
_REFERENCE_WRITE_CLAUSE = re.compile(
    _COMMAND_LEAD + r"(?:按|把|将)" + _RECOMMENDATION + _CART_ACTION
)
_ORDER_VERB = r"(?:来|要|点|我要|我想要|给我)"
_ORDER_CLAUSE = re.compile(_COMMAND_LEAD + _ORDER_VERB + _CART_TARGET)
_CART_NEGATION = re.compile(
    r"不要|不需要|不想|暂不|不必|没(?:有)?(?:让|要求)|不能|禁止|不是|并非|不让"
    r"|(?:不|别|勿)(?:帮我|替我|真的|实际|自动)?" + _CART_ACTION
)
_QUANTITY_CLAUSE = re.compile(
    r"(?:每(?:样|种)|各)?(?P<quantity>[1-9]\d?|[一二两三四五六七八九十])(?:份|杯|个|碗|瓶|盒|袋)"
)
# Quantities may lead an order target or follow a list separator. Do not
# search arbitrary substrings of dish names (in particular 三杯鸡).
_INLINE_QUANTITY = re.compile(
    r"(?:^" + _COMMAND_LEAD + r"(?:" + _ORDER_VERB + r"|把|将|加购|添加)|[、和及])"
    r"(?!三杯鸡)(?P<quantity>[0-9一二两三四五六七八九十百零]+)(?:份|杯|个|碗|瓶|盒|袋)"
)
_NO_TRANSACTION_CLAUSE = re.compile(
    r"(?:也|先)?(?:不要|别|无需|暂不|不)(?:自动)?(?:(?:确认)?下单(?:(?:或|和|及|、|也不)?支付)?|支付|创建订单)"
)
_QUOTE_CLAUSE = re.compile(
    r"(?:并|然后|再)?(?:请|帮我)?(?:重新)?(?:计算|核算)?(?:含优惠的?)?报价"
    r"|(?:并)?(?:用|使用)(?:刚才查询到的|刚才的|已领取的|可用的)?"
    r"(?:店铺券(?:和|与)平台券|店铺券|平台券)(?:重新)?报价"
)
# These contexts can embed a grammatical imperative as data. Reject them even
# when the surrounding clause happens to look like a product or recommendation.
_NON_COMMAND_CONTEXT = re.compile(
    r"[?？\"'“”‘’`<>]|假如|假设|如果|举例|示例|例子|例如|比如|引用|转述|原话|这句话"
    r"|什么意思|代表什么|解释|说明|告诉|询问|咨询|请问|能否|可否|是否|能不能|可不可以"
    r"|怎么|如何|为什么|模拟|演示|(?:吗|呢|么)(?:[。！!]|$)"
    r"|哪里|哪儿|哪种|多少|哪些|先问我|先确认|确认后|再决定"
)
_CART_AUTHORIZATION_MESSAGE = (
    "本轮没有可执行的明确购物车指令。请直接发送：把刚才的组合加入购物车，每样一份。"
    "也可以发送：把奶茶加入购物车，两杯。请说明店铺、商品和目标总数量；提问、引用和否定不会修改购物车。"
)


def _clauses(message: str) -> list[str]:
    return [clause for clause in re.split(r"[，,；;。！!]+", re.sub(r"\s+", "", message)) if clause]


def _authorizes_cart_write(message: str) -> bool:
    text = re.sub(r"\s+", "", message)
    if _NON_COMMAND_CONTEXT.search(text):
        return False
    clauses = _clauses(text)
    if not clauses or len(clauses) > 8:
        return False
    has_write = False
    for clause in clauses:
        if _WRITE_CLAUSE.fullmatch(clause):
            if _CART_NEGATION.search(clause):
                return False
            has_write = True
        elif _ORDER_CLAUSE.fullmatch(clause):
            if _CART_NEGATION.search(clause):
                return False
        elif not any(
            pattern.fullmatch(clause)
            for pattern in (
                _REFERENCE_CLAUSE,
                _QUANTITY_CLAUSE,
                _NO_TRANSACTION_CLAUSE,
                _QUOTE_CLAUSE,
            )
        ):
            return False
    return has_write


def _matches_quantity(message: str, quantity: int) -> bool:
    for clause in _clauses(message):
        standalone = _QUANTITY_CLAUSE.fullmatch(clause)
        matches = [standalone] if standalone else _INLINE_QUANTITY.finditer(clause)
        if any(_parse_quantity(match["quantity"]) != quantity for match in matches):
            return False
    return True


def _references_recommendation(message: str) -> bool:
    clauses = _clauses(message)
    return (
        _authorizes_cart_write(message)
        and sum(bool(_WRITE_CLAUSE.fullmatch(clause)) for clause in clauses) == 1
        and any(_REFERENCE_CLAUSE.fullmatch(clause) or _REFERENCE_WRITE_CLAUSE.fullmatch(clause)
                for clause in clauses)
    )


def _clarify_menu_choice(message: str, raw: str, searched: dict, selected_ids=frozenset()) -> str | None:
    if not (searched or selected_ids) or not _authorizes_cart_write(message):
        return None
    try:
        requested = CartArgs.model_validate_json(raw)
    except ValidationError:
        return None
    key = (requested.productType, requested.productId)
    if selected_ids:
        if key not in selected_ids:
            return "待加购商品与上一轮推荐组合不符，请在页面核对组合。"
        return None
    target = searched.get(key)
    if target is None:
        return None
    dish = target["name"].partition(" / ")[0]
    choices = [product for product in searched.values() if product["name"].partition(" / ")[0] == dish]
    if len(choices) < 2:
        return None
    mentioned_shops = {p["merchantName"] for p in choices if p["merchantName"] and p["merchantName"] in message}
    mentioned_specs = {
        spec for p in choices
        if (spec := p["name"].partition(" / ")[2]) and spec in message
    }
    matched = [
        p for p in choices
        if (not mentioned_shops or p["merchantName"] in mentioned_shops)
        and (not mentioned_specs or p["name"].partition(" / ")[2] in mentioned_specs)
    ]
    if len(matched) == 1 and matched[0] == target:
        return None
    names = "、".join(f"{p['merchantName']} · {p['name']}" for p in (matched or choices)[:5])
    return f"这道餐品有多个店铺或规格，请先选定：{names}。该商品未修改。"
