import { api, notice } from "./api.js";
import { node, button, money, labels, field, card, form } from "./commerce-ui.js";

export function merchantOrderPanel(merchantOrders, result, load) {
  const orders = result.rows;
  const section = card("跨店结算中的本店订单");
  section.append(merchantOrders.controls(result, load));
  const groups = new Map([
    ["待接单", node("section")],
    ["可开始备餐与制作中", node("section")],
    ["待取餐", node("section")],
    ["预约尚未到备餐时间", node("section")],
    ["其他订单", node("section")],
  ]);
  for (const [title, group] of groups) group.append(node("h4", title));
  for (const o of orders) {
    const c = card(
      "订单 #" +
        o.id +
        " / 顾客订单 " +
        o.user_seq +
        " · " +
        (labels[o.fulfillment_status] ?? o.fulfillment_status),
    );
    if (
      !o.ready_for_preparation &&
      ["PENDING_ACCEPTANCE", "ACCEPTED"].includes(o.fulfillment_status)
    )
      c.append(node("p", "预约订单尚未到备餐时间"));
    c.append(
      node(
        "p",
        (o.items ?? [])
          .map(
            (i) =>
              i.dish_name +
              " × " +
              i.quantity +
              (i.refunded_quantity
                ? "（已退" + i.refunded_quantity + "份）"
                : "") +
              (i.remark ? "（" + i.remark + "）" : ""),
          )
          .join("、"),
      ),
    );
    if (o.reservation_starts_at)
      c.append(
        node(
          "p",
          "预约 " +
            o.reservation_starts_at +
            " 至 " +
            o.reservation_ends_at,
        ),
      );
    c.append(
      node(
        "p",
        "实付" +
          money(o.total_amount) +
          " · 退款" +
          money(o.refunded_amount) +
          " · " +
          (o.fulfillment_mode === "PICKUP" ? "自提" : "配送"),
      ),
    );
    const states = {
      PENDING_ACCEPTANCE: ["ACCEPT", "确认接单"],
      ACCEPTED: ["START", "开始制作"],
      PREPARING: ["READY", "备餐完成"],
    };
    if (
      states[o.fulfillment_status] &&
      (o.fulfillment_status !== "ACCEPTED" || o.ready_for_preparation)
    ) {
      const [action, title] = states[o.fulfillment_status];
      c.append(
        button(title, async () => {
          await api("/admin/commerce-orders/" + o.id + "/transition", {
            method: "POST",
            body: { action },
          });
          await load();
        }),
      );
    }
    if (["PENDING_ACCEPTANCE", "ACCEPTED"].includes(o.fulfillment_status))
      c.append(
        button("拒单并按订单支付方式退款", async () => {
          await api("/admin/commerce-orders/" + o.id + "/cancel", {
            method: "POST",
          });
          await load();
        }),
      );
    if (o.fulfillment_status === "READY" && o.fulfillment_mode === "PICKUP")
      c.append(
        form(
          [["code", "顾客取餐码", "text", ""]],
          "核验自提",
          async (d) => {
            await api("/admin/commerce-orders/" + o.id + "/transition", {
              method: "POST",
              body: { action: "PICKUP", code: d.code },
            });
            await load();
          },
        ),
      );
    const group =
      o.fulfillment_status === "PENDING_ACCEPTANCE" ? "待接单"
      : o.fulfillment_status === "PREPARING" ||
        (o.fulfillment_status === "ACCEPTED" && o.ready_for_preparation) ? "可开始备餐与制作中"
      : o.fulfillment_status === "READY" ? "待取餐"
      : o.fulfillment_status === "ACCEPTED" && !o.ready_for_preparation ? "预约尚未到备餐时间"
      : "其他订单";
    groups.get(group).append(c);
  }
  for (const group of groups.values())
    if (group.childElementCount > 1) section.append(group);
  if (!orders.length) section.append(node("p", "暂无校园订单。"));
  return section;
}

export function quickStockPanel(skus, load) {
  const quickStock = card("校园临时售罄");
  const search = node("input", undefined, { type: "search" });
  const choices = node("select");
  const mark = button("标记售罄", async () => {
    const sku = skus.find((s) => String(s.id) === choices.value);
    const soldOut = !sku.temporarily_sold_out;
    await api("/admin/skus/" + sku.id + "/campus-availability", {
      method: "PUT", body: { expectedVersion: sku.version, soldOut },
    });
    notice(soldOut ? "已标记校园售罄" : "已恢复校园可售状态");
    await load();
  });
  function stockAction() {
    const sku = skus.find((s) => String(s.id) === choices.value);
    mark.disabled = !sku;
    mark.textContent = sku?.temporarily_sold_out ? "恢复可售" : "标记售罄";
  }
  function filterStock() {
    const keyword = search.value.trim().toLowerCase();
    choices.replaceChildren(...skus.filter((sku) => sku.enabled
      && (sku.dish_name + " " + sku.name).toLowerCase().includes(keyword)).map((sku) =>
      node("option", sku.dish_name + " / " + sku.name +
        (sku.temporarily_sold_out ? " · 已售罄" : ""), { value: sku.id })));
    stockAction();
  }
  search.addEventListener("input", filterStock);
  choices.addEventListener("change", stockAction);
  filterStock();
  quickStock.append(field("搜索常用规格", search), field("商品规格", choices), mark);
  return quickStock;
}
