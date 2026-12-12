"""Campus protocol and the seven tools exposed to the model."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ...schemas import IntegrationCapabilities


class CampusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    userId: int = Field(gt=0)
    merchantId: Literal[0] = 0
    campusId: int = Field(gt=0)
    addressId: int | None = Field(default=None, gt=0)
    fulfillmentMode: Literal["DELIVERY", "PICKUP"]
    message: str = Field(min_length=1, max_length=2000)
    jwtToken: str
    requestId: str
    deadlineEpochMs: int
    capabilities: IntegrationCapabilities | None = None


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SearchArgs(Args):
    keyword: str = Field(default="", max_length=100)


class RecommendArgs(Args):
    budget: Decimal = Field(gt=0, le=9999, decimal_places=2)
    keywords: list[str] = Field(min_length=1, max_length=3)
    preferSameShop: bool | None = None
    preferFastest: bool | None = None
    shopCoupons: dict[int, int] = Field(default_factory=dict)
    platformCoupon: int | None = Field(default=None, gt=0)


class CartArgs(Args):
    productType: Literal["SKU", "BUNDLE"]
    productId: int = Field(gt=0, description="使用本轮菜单返回的商品ID，不能使用dishId或购物车行ID")
    quantity: int = Field(ge=1, le=99)
    expectedVersion: int | None = Field(
        default=None,
        ge=0,
        description="新商品必须省略或0；已有商品必须使用本轮get_campus_cart中该商品行的version，不能复用别的商品或菜单version",
    )
    remark: str = Field(default="", max_length=255)


class QuoteArgs(Args):
    merchantIds: list[int] = Field(min_length=1, max_length=10)
    shopCoupons: dict[int, int] = Field(default_factory=dict)
    platformCoupon: int | None = Field(default=None, gt=0)


MODELS = {
    "search_campus_menu": SearchArgs,
    "recommend_campus_meal": RecommendArgs,
    "get_campus_cart": Args,
    "prepare_campus_cart": CartArgs,
    "quote_campus_cart": QuoteArgs,
    "get_campus_coupons": Args,
    "query_campus_orders": Args,
}
DESCRIPTIONS = {
    "search_campus_menu": "按关键词查找和列出可选商品，应用Java当前过敏约束，返回店铺、商品ID和价格。",
    "recommend_campus_meal": "顾客要求预算搭配或推荐组合时使用，按预算与1-3个关键词筛选并由Java核算配送、包装及优惠；无需预先搜索，不修改购物车。",
    "get_campus_cart": "查询本人跨店购物车及版本。",
    "prepare_campus_cart": "仅在用户明确要求时添加或修改购物车；先读取购物车。新增商品expectedVersion省略或0，已有商品逐行使用其最新version。quantity是目标总数量，不累加。只准备，不创建订单。",
    "quote_campus_cart": "获取所选店铺真实报价，不确认或支付，提示本人到页面核对。",
    "get_campus_coupons": "查询本人已领取优惠券、适用店铺与状态。",
    "query_campus_orders": "查询本人跨店结算记录，不读取地址和取餐码。",
}
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": DESCRIPTIONS[name],
            "parameters": model.model_json_schema(),
        },
    }
    for name, model in MODELS.items()
]
