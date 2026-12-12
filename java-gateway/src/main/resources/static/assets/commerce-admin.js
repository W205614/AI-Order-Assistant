import { api, state, run, accountSignal } from "./api.js";
import { node, button, money, labels, card, form, table } from "./commerce-ui.js";
import { createFulfillmentList } from "./fulfillment-list.js";
import { mediaControl } from "./integrations.js";
import { merchantOrderPanel, quickStockPanel } from "./merchant-orders.js";
import {
  loadCampaigns,
  createDeliveryRules,
  loadProducts,
  loadReservations,
} from "./commerce-settings.js";
import { loadPlatformDelivery } from "./platform-delivery.js";

export async function mountCommerce() {
  const platform = state.me.role === "PLATFORM_ADMIN",
    owner = state.me.role === "OWNER",
    base = platform ? "/platform" : "/admin";
  let root = document.querySelector("#commerceManagement");
  if (root) root.remove();
  root = node("section", undefined, { id: "commerceManagement" });
  root.append(node("h2", platform ? "校园平台运营" : "校园订单与配送"));
  const workspace = document.querySelector("#workspace");
  workspace.querySelector(":scope > .task-nav").after(root);
  const refresh = button("刷新校园业务", () => load());
  const newOrder = node("p", "", { role: "status" });
  root.append(refresh, newOrder);
  const contentHost = node("div", undefined, { class: "commerce-panels" });
  root.append(contentHost);
  let loadRevision = 0;
  const loadDeliveryRules = createDeliveryRules(load);
  const merchantOrders = createFulfillmentList(
    "/admin/commerce-orders",
    "商户订单",
  );
  const platformTasks = createFulfillmentList(
    "/platform/delivery-tasks",
    "平台配送任务",
  );
  const aftersales = createFulfillmentList(base + "/aftersales", "售后", {
    activeLabel: platform ? "待审核与待裁决" : "待审核",
  });
  const feedbacks = createFulfillmentList(base + "/feedback", "反馈", {
    activeLabel: "待回复",
  });
  function refundCard(a) {
    const c = card((labels[a.status] ?? a.status) + " · " + money(a.amount));
    c.append(node("p", a.reason));
    if (a.units) {
      const names = Map.groupBy(a.units, (u) => u.dish_name);
      c.append(
        node(
          "p",
          [...names].map(([n, u]) => n + " × " + u.length).join("、"),
        ),
      );
    }
    if (a.status === "PENDING" || (platform && a.status === "DISPUTED")) {
      const f = form(
        [["reason", "审核说明", "text", ""]],
        "同意退款",
        async (d) => {
          await api(base + "/aftersales/" + a.id + "/decision", {
            method: "POST",
            body: { approve: true, reason: d.reason },
          });
          await load();
        },
      );
      const reason = f.querySelector("input");
      f.append(
        button("驳回申请", async () => {
          if (!reason.value) throw Error("请填写审核说明");
          await api(base + "/aftersales/" + a.id + "/decision", {
            method: "POST",
            body: { approve: false, reason: reason.value },
          });
          await load();
        }),
      );
      c.append(f);
    } else c.append(node("p", a.decision_reason ?? ""));
    c.append(mediaControl("AFTERSALE", a.id));
    return c;
  }

  async function load() {
    const revision = ++loadRevision,
      content = node("div"),
      show = () => {
        if (revision !== loadRevision) return;
        for (const panel of [...content.children]) {
          const title = panel.querySelector(":scope > h3")?.textContent;
          if (
            [
              "经营金额与优惠成本",
              "跨店结算中的本店订单",
              "配送任务与改派",
              "待人工处理的异常",
            ].includes(title)
          )
            panel.classList.add("wide-panel");
          if (
            [
              "规格与库存",
              "固定套餐",
              "优惠券活动",
              "预约时段",
              "所属校区与跨校区配送",
            ].includes(title)
          ) {
            const details = node("details", undefined, {
              class: "commerce-panel-details",
            });
            details.append(node("summary", title));
            panel.replaceWith(details);
            details.append(panel);
          }
        }
        const openPanels = new Set(
          [...contentHost.querySelectorAll("details[open] > summary")].map(
            (s) => s.textContent,
          ),
        );
        for (const details of content.querySelectorAll("details"))
          details.open = openPanels.has(
            details.querySelector("summary").textContent,
          );
        contentHost.replaceChildren(...content.childNodes);
      };
    let skus;
    if (!platform) {
      const result = await merchantOrders.read();
      if (!result.isCurrent()) return;
      skus = await api("/admin/skus");
      content.append(
        merchantOrderPanel(merchantOrders, result, load),
        quickStockPanel(skus, load),
      );
    }
    const refundResult = await aftersales.read();
    if (!refundResult.isCurrent()) return;
    const refunds = refundResult.rows,
      after = card("售后审核");
    after.append(aftersales.controls(refundResult, load));
    for (const a of refunds) after.append(refundCard(a));
    if (!refunds.length)
      after.append(
        node(
          "p",
          refundResult.scope === "active"
            ? "暂无待处理售后。"
            : "本页暂无历史售后。",
          { class: "empty-state" },
        ),
      );
    content.append(after);
    const feedbackResult = await feedbacks.read();
    if (!feedbackResult.isCurrent()) return;
    const feedback = card("顾客反馈");
    feedback.append(feedbacks.controls(feedbackResult, load));
    for (const f of feedbackResult.rows) {
      const c = card(f.message);
      c.append(node("p", f.reply ?? "待回复"));
      c.append(
        form([["reply", "回复内容", "text", ""]], "回复", async (d) => {
          await api(base + "/feedback/" + f.id + "/reply", {
            method: "POST",
            body: d,
          });
          await load();
        }),
      );
      feedback.append(c);
    }
    if (!feedbackResult.rows.length)
      feedback.append(
        node(
          "p",
          feedbackResult.scope === "active"
            ? "暂无待回复反馈。"
            : "本页暂无历史反馈。",
          { class: "empty-state" },
        ),
      );
    content.append(feedback);
    const report = card("经营金额与优惠成本");
    report.append(
      table(await api(base + "/commerce-report"), [
        ["campus_id", "校区"],
        ["merchant_id", "店铺"],
        ["payment_mode", "支付模式"],
        ["order_count", "订单数"],
        ["paid_amount", "已支付"],
        ["refunded_amount", "已退款"],
        ["net_collected", "收款减退款（未扣渠道费用）"],
        ["completed_net", "完成净额"],
        ["merchant_promotion_cost", "店铺优惠成本"],
        ["platform_promotion_cost", "平台联合活动折扣（商户承担）"],
      ]),
    );
    report.append(
      table(await api(base + "/product-report"), [
        ["dish_name", "商品"],
        ["payment_mode", "支付模式"],
        ["sold_units", "售出份数"],
        ["refunded_units", "退款份数"],
        ["retained_amount", "留存金额"],
      ]),
    );
    content.append(report);
    if (!owner && !platform) {
      show();
      return;
    }
    await loadCampaigns(content, base, load);
    const campuses = await api(base + "/campus-options");
    if (platform) {
      await loadPlatformDelivery({ content, campuses, platformTasks, load, refundCard });
    } else {
      await loadDeliveryRules(content, campuses);
      await loadProducts(content, skus, load);
      await loadReservations(content, load);
    }
    show();
  }
  if (!platform) {
    let newOrderPending = false;
    function updateQueue() {
      if (!newOrderPending || contentHost.contains(document.activeElement)) return;
      newOrderPending = false;
      run(load);
    }
    document.addEventListener("commerce-new-order", () => {
      newOrder.textContent = "有新订单，请查看待接单。";
      newOrderPending = true;
      updateQueue();
    }, { signal: accountSignal() });
    contentHost.addEventListener("focusout", () => queueMicrotask(updateQueue));
  }
  await load();
  return load;
}
