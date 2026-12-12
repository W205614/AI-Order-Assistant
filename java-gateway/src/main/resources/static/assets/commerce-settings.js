import { api, notice } from "./api.js";
import { node, button, select, field, card, form, table } from "./commerce-ui.js";

const numberFields = (x, keys) => {
  for (const k of keys) x[k] = Number(x[k]);
  return x;
};
const datetime = (s) => (s.length === 16 ? s + ":00" : s);

export async function loadCampaigns(content, base, load) {
  const campaigns = card("优惠券活动"),
    campaignRows = await api(base + "/coupons");
  for (const c of campaignRows)
    campaigns.append(
      button((c.enabled ? "停用" : "启用") + " " + c.name, async () => {
        await api(base + "/coupons/" + c.id + "/enabled", {
          method: "PUT",
          body: { enabled: !c.enabled },
        });
        await load();
      }),
    );
  campaigns.append(
    table(campaignRows, [
      ["name", "活动"],
      ["threshold_amount", "满额"],
      ["discount_amount", "减额"],
      ["total_count", "发行量"],
      ["claimed_count", "已领取"],
    ]),
  );
  campaigns.append(
    form(
      [
        ["name", "活动名称", "text", ""],
        ["thresholdAmount", "满额门槛", "number", "20"],
        ["discountAmount", "优惠金额", "number", "3"],
        ["totalCount", "发行数量", "number", "100"],
        ["claimStart", "开始领取", "datetime-local", ""],
        ["claimEnd", "结束领取", "datetime-local", ""],
        ["validStart", "开始使用", "datetime-local", ""],
        ["validEnd", "结束使用", "datetime-local", ""],
      ],
      "创建满减券",
      async (d) => {
        numberFields(d, ["thresholdAmount", "discountAmount", "totalCount"]);
        for (const k of ["claimStart", "claimEnd", "validStart", "validEnd"])
          d[k] = datetime(d[k]);
        await api(base + "/coupons", { method: "POST", body: d });
        await load();
      },
    ),
  );
  content.append(campaigns);
}

export function createDeliveryRules(load) {
  let selectedDeliveryCampus;
  return async function loadDeliveryRules(content, campuses) {
    const rules = await api("/admin/delivery-rules"),
      ruleCard = card("所属校区与跨校区配送");
    const homeCampus = await api("/admin/home-campus"),
      home = select(
        campuses.map((c) => [c.id, c.name]),
        homeCampus.campus_id,
      );
    ruleCard.append(
      field("店铺所在校区", home),
      button("保存店铺校区", async () => {
        await api("/admin/home-campus/" + home.value, { method: "PUT" });
        notice("所属校区已更新，请确认配送规则。");
      }),
    );
    ruleCard.append(
      table(rules, [
        ["campus_id", "校区"],
        ["enabled", "接单"],
        ["fee", "配送费"],
        ["minimum_amount", "起送金额"],
        ["pickup_minimum_amount", "自提最低消费"],
        ["eta_min", "最短分钟"],
        ["eta_max", "最长分钟"],
      ]),
    );
    const dest = select(
      campuses.map((c) => [c.id, c.name]),
      selectedDeliveryCampus,
    );
    ruleCard.append(field("目的校区", dest));
    const ruleForm = form(
      [
        ["fee", "配送费", "number", "0"],
        ["minimumAmount", "起送金额", "number", "0"],
        ["pickupMinimumAmount", "自提最低消费", "number", "0"],
        ["etaMin", "最短分钟", "number", "20"],
        ["etaMax", "最长分钟", "number", "60"],
        ["enabled", "开放该校区服务", "checkbox", "true"],
      ],
      "保存配送规则",
      async (d) => {
        numberFields(d, ["fee", "minimumAmount", "pickupMinimumAmount", "etaMin", "etaMax"]);
        d.enabled = d.enabled === "true";
        d.campusId = Number(dest.value);
        d.expectedVersion =
          rules.find((r) => r.campus_id === d.campusId)?.version ?? 0;
        await api("/admin/delivery-rules", { method: "PUT", body: d });
        await load();
      },
    );
    function fillRule() {
      const rule = rules.find(
        (r) => Number(r.campus_id) === Number(dest.value),
      );
      for (const [name, key, fallback] of [
        ["fee", "fee", 0],
        ["minimumAmount", "minimum_amount", 0],
        ["pickupMinimumAmount", "pickup_minimum_amount", 0],
        ["etaMin", "eta_min", 20],
        ["etaMax", "eta_max", 60],
      ])
        ruleForm.elements[name].value = rule?.[key] ?? fallback;
      ruleForm.elements.enabled.checked = Boolean(rule?.enabled);
    }
    dest.addEventListener("change", () => {
      selectedDeliveryCampus = dest.value;
      fillRule();
    });
    fillRule();
    ruleCard.append(ruleForm);
    const pickupForm = form(
      [["pickupPoint", "公开取餐点", "text", homeCampus.pickup_point ?? ""]],
      "保存公开取餐点",
      async (d) => {
        await api("/admin/pickup-point", { method: "PUT", body: d });
        notice("公开取餐点已保存");
      },
    );
    pickupForm.elements.pickupPoint.required = false;
    pickupForm.elements.pickupPoint.maxLength = 160;
    ruleCard.append(pickupForm,
      form([
        ["min", "预计最短备餐分钟", "number", homeCampus.preparation_min ?? 20],
        ["max", "预计最长备餐分钟", "number", homeCampus.preparation_max ?? 60],
      ], "保存备餐预计时间", async (d) => {
        await api("/admin/preparation-range", { method: "PUT", body: numberFields(d, ["min", "max"]) });
        notice("备餐预计时间已保存");
        await load();
      }),
      node("a", "调整营业和接单状态", { href: "#shopSettings" }));
    content.append(ruleCard);
  };
}

export async function loadProducts(content, skus, load) {
  const skuCard = card("规格与库存");
  skuCard.append(
    table(skus, [
      ["id", "规格编号"],
      ["dish_name", "菜品"],
      ["name", "规格"],
      ["price", "规格价格"],
      ["packaging_fee", "包装费"],
      ["available_stock", "库存"],
    ]),
  );
  const dishSelect = select(
    [...new Map(skus.map((s) => [s.dish_id, s.dish_name]))].map(([id, n]) => [
      id,
      n,
    ]),
  );
  skuCard.append(field("菜品", dishSelect));
  skuCard.append(
    form(
      [
        ["name", "规格名（加料也可作为独立规格商品）", "text", ""],
        ["price", "价格", "number", "10"],
        ["packagingFee", "包装费", "number", "0"],
        ["stock", "初始库存", "number", "10"],
      ],
      "新增规格",
      async (d) => {
        numberFields(d, ["price", "packagingFee", "stock"]);
        await api("/admin/skus", {
          method: "POST",
          body: { ...d, dishId: Number(dishSelect.value), enabled: true },
        });
        await load();
      },
    ),
  );
  for (const s of skus) {
    const detail = card(s.dish_name + " / " + s.name);
    detail.append(
      form(
        [
          ["name", "规格名称", "text", s.name],
          ["price", "规格价格（默认规格在菜单编辑）", "number", s.price],
          ["packagingFee", "每份包装费", "number", s.packaging_fee],
          ["enabled", "规格上架", "checkbox", String(s.enabled)],
        ],
        "保存规格",
        async (d) => {
          numberFields(d, ["price", "packagingFee"]);
          await api("/admin/skus/" + s.id, {
            method: "PUT",
            body: {
              ...d,
              enabled: d.enabled === "true",
              dishId: s.dish_id,
              stock: 0,
              expectedVersion: s.version,
            },
          });
          await load();
        },
      ),
    );
    detail.append(
      form(
        [["delta", "库存增减量", "number", "1"]],
        "调整库存",
        async (d) => {
          await api("/admin/skus/" + s.id + "/stock", {
            method: "POST",
            body: {
              delta: Number(d.delta),
              expectedVersion: s.version,
              requestKey: crypto.randomUUID(),
            },
          });
          await load();
        },
      ),
    );
    skuCard.append(detail);
  }
  content.append(skuCard);
  const bundles = await api("/admin/bundles"),
    bundleCard = card("固定套餐");
  bundleCard.append(
    table(bundles, [
      ["name", "套餐"],
      ["price", "售价"],
      ["packaging_fee", "包装费"],
      ["enabled", "上架"],
    ]),
  );
  const components = node("div"),
    chosen = [];
  for (const s of skus) {
    const quantity = node("input", undefined, {
      type: "number",
      min: "0",
      max: "99",
      value: "0",
    });
    chosen.push([s.id, quantity]);
    components.append(
      field(s.dish_name + " / " + s.name + " 份数", quantity),
    );
  }
  bundleCard.append(
    components,
    form(
      [
        ["name", "套餐名称", "text", ""],
        ["price", "套餐售价", "number", "20"],
        ["packagingFee", "每份套餐包装费", "number", "0"],
      ],
      "创建套餐",
      async (d) => {
        numberFields(d, ["price", "packagingFee"]);
        await api("/admin/bundles", {
          method: "POST",
          body: {
            ...d,
            enabled: true,
            components: chosen
              .map(([skuId, q]) => ({ skuId, quantity: Number(q.value) }))
              .filter((c) => c.quantity > 0),
          },
        });
        await load();
      },
    ),
  );
  for (const b of bundles)
    bundleCard.append(
      button((b.enabled ? "停售" : "上架") + " " + b.name, async () => {
        await api("/admin/bundles/" + b.id, {
          method: "PUT",
          body: {
            name: b.name,
            price: b.price,
            packagingFee: b.packaging_fee,
            enabled: !b.enabled,
            components: b.components.map((c) => ({
              skuId: c.sku_id,
              quantity: c.quantity,
            })),
            expectedVersion: b.version,
          },
        });
        await load();
      }),
    );
  content.append(bundleCard);
}

export async function loadReservations(content, load) {
  const reservations = card("预约时段");
  reservations.append(
    form(
      [
        ["startsAt", "预计送达 / 自提开始", "datetime-local", ""],
        ["endsAt", "结束", "datetime-local", ""],
        ["cutoffAt", "最晚下单时间", "datetime-local", ""],
        ["prepareMinutes", "提前备餐分钟", "number", "30"],
        ["capacity", "订单容量", "number", "10"],
      ],
      "开放预约时段",
      async (d) => {
        numberFields(d, ["prepareMinutes", "capacity"]);
        for (const k of ["startsAt", "endsAt", "cutoffAt"])
          d[k] = datetime(d[k]);
        await api("/admin/reservations", { method: "POST", body: d });
        await load();
      },
    ),
  );
  for (const s of await api("/admin/reservation-slots")) {
    const p = node(
      "p",
      s.starts_at +
        " 至 " +
        s.ends_at +
        " · 占用" +
        s.reserved_count +
        "/" +
        s.capacity,
    );
    p.append(
      button("停止新预约", async () => {
        await api("/admin/reservations/" + s.id, { method: "DELETE" });
        await load();
      }),
    );
    reservations.append(p);
  }
  content.append(reservations);
}
