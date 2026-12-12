import { api, onForm, notice, accountSignal } from "./api.js";
import { node, button, money, card } from "./commerce-ui.js";

export function initCampusAssistant({
  $,
  context,
  requireSafetySaved,
  cartController,
  quoteController,
  loadCoupons,
  loadMenu,
}) {
  const { loadCart, addCombination, couponSelection } = cartController;
  const { invalidate, applyAssistantQuote } = quoteController;

  onForm("campusChat", async (d) => {
    requireSafetySaved();
    const lifetime = accountSignal();
    const el = $("#campusMessages"),
      revision = quoteController.revision;
    el.append(node("p", d.message, { class: "message message-user" }));
    const pending = node("p", "正在查询菜单与点餐信息…", {
      class: "message message-pending",
    });
    el.append(pending);
    el.setAttribute("aria-busy", "true");
    el.scrollTop = el.scrollHeight;
    try {
      const r = await api("/campus-assistant/chat", {
        method: "POST",
        body: { ...context(), message: d.message },
      });
      el.append(node("p", r.reply, { class: "message message-assistant" }));
      if (r.contextApplied)
        el.append(
          node("p", "已参考同一校区、地址与履约方式的近期对话。", {
            class: "conversation-context",
          }),
        );
      const changed = revision !== quoteController.revision;
      if (r.recommendation && !changed) {
        const results = node("div", undefined, { class: "message message-assistant" });
        renderRecommendations(results, r.recommendation);
        el.append(results);
      }
      invalidate();
      const responseRevision = quoteController.revision;
      await loadCoupons();
      await loadCart();
      await loadMenu();
      const written = (r.toolCalls ?? []).filter(
        (call) => call.tool === "prepare_campus_cart" && call.status === "ok",
      );
      if (written.length) {
        const prepared = cartController.items.filter((item) =>
          written.some(
            (call) =>
              call.item?.productType === item.product_type &&
              call.item?.productId === item.product_id,
          ),
        );
        const review = node("div", undefined, {
          class: "message message-assistant",
        });
        if (prepared.length)
          review.append(
            node(
              "p",
              "已同步购物车：" +
                prepared
                  .map(
                    (item) =>
                      item.merchant_name +
                      " · " +
                      item.product_name +
                      " × " +
                      item.quantity,
                  )
                  .join("；"),
            ),
          );
        review.append(
          node(
            "p",
            "请核对店铺、商品和目标总数量，再核对报价。创建订单与模拟支付仍需你亲自确认。",
          ),
        );
        review.append(
          button("核对购物车", () => {
            $("#cartSection").scrollIntoView({
              behavior: "smooth",
              block: "start",
            });
            $("#quoteButton").focus({ preventScroll: true });
          }),
        );
        el.append(review);
      }
      if (
        r.quote &&
        !changed &&
        responseRevision === quoteController.revision &&
        (await applyAssistantQuote(r.quote, responseRevision))
      )
        notice(
          "助手已准备实际报价，已同步所选店铺与优惠。请核对账单后自行确认。",
        );
      else if (r.quote)
        notice("购物车或收货条件已变化，助手报价未应用。请重新计算当前报价。");
    } catch (error) {
      if (lifetime.aborted) return;
      el.append(button("返回菜单继续选餐", () => {
        $("#browse").scrollIntoView({ block: "start" });
        $("#shop").focus({ preventScroll: true });
      }));
      // Java can record pending allergens before an unavailable Agent responds.
      // A failed chat must invalidate any earlier quote and synchronize that state.
      invalidate();
      const refreshed = await Promise.allSettled([loadCart(), loadMenu()]);
      if (refreshed.some((result) => result.status === "rejected"))
        throw Error(
          error.message +
            "。购物车或安全状态尚未确认，请刷新页面核对后继续，不要直接重复操作。",
        );
      throw Error(
        error.message +
          "。已同步购物车与安全状态，部分操作可能已完成，请核对后继续；若显示待确认，请逐店确认。",
      );
    } finally {
      pending.remove();
      if (!lifetime.aborted) {
        el.removeAttribute("aria-busy");
        el.scrollTop = el.scrollHeight;
      }
    }
  });
  onForm("recommendForm", async (d) => {
    const r = await api("/campus-assistant/recommend", {
      method: "POST",
      body: {
        ...context(),
        ...couponSelection(),
        budget: Number(d.budget),
        preferSameShop: d.preferSameShop === "on",
        preferFastest: d.preferFastest === "on",
        keywords: d.keywords
          .split(/[,，]/)
          .map((s) => s.trim())
          .filter(Boolean),
      },
    });
    renderRecommendations($("#recommendations"), r);
  });
  function renderRecommendations(el, result) {
    el.replaceChildren(node("p", result.message));
    const fastest = (q) => Math.max(...q.shops.map((shop) => shop.etaMax));
    const minimum = Math.min(...result.candidates.map((q) => Number(q.total)));
    const quickest = Math.min(...result.candidates.map(fastest));
    for (const q of result.candidates) {
      const summary = card("预计实付 " + money(q.total) + (q.shops.length === 1 ? " · 同一家店" : " · " + q.shops.length + " 家店"));
      if (result.candidates.length > 1) {
        const traits = [];
        if (Number(q.total) === minimum) traits.push("所列方案中实付最低");
        if (fastest(q) === quickest) traits.push("所列方案中预计最快");
        if (traits.length) summary.append(node("p", traits.join(" · "), { class: "muted" }));
      }
      for (const shop of q.shops) {
        summary.append(node("p", shop.merchantName + " · " + money(shop.payable) +
          " · 预计 " + shop.etaMin + "–" + shop.etaMax + " 分钟"));
        const items = node("ul");
        for (const line of shop.lines)
          items.append(node("li", line.product.name + " × " + line.quantity));
        summary.append(items);
      }
      summary.append(button("将本组合加入购物车", async () => {
        try {
          await addCombination(q);
        } catch (error) {
          if (!summary.querySelector("[data-retry-recommendation]")) {
            const adjust = button("重新搜索组合", () => $("#recommendForm [name=budget]").focus());
            adjust.dataset.retryRecommendation = "";
            summary.append(adjust);
          }
          throw error;
        }
      }));
      el.append(summary);
    }
    if (result.candidates.length) return;
    for (const issue of result.issues ?? []) el.append(node("p", issue, { class: "muted" }));
    for (const [label, selector] of [
      ["调整预算", "#recommendForm [name=budget]"],
      ["替换品类", "#recommendForm [name=keywords]"],
      ["调整履约条件", "#mode"],
    ])
      el.append(button(label, () => $(selector).focus()));
  }
}
