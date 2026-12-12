import { api, onForm, notice, accountSignal } from "./api.js";
import { node, button, money, card } from "./commerce-ui.js";

const examples = [
  ["预算搭配", "30 元以内，帮我搭配一份饭和一杯茶，算上包装和配送费。"],
  ["找点吃的", "帮我看看校区里有哪些正在售卖的面食。"],
  ["看看优惠", "我有哪些可以使用的优惠券？"],
];

const toolLabels = new Map([
  ["search_campus_menu", "查询菜单"],
  ["recommend_campus_meal", "比较搭配"],
  ["get_campus_cart", "查看购物车"],
  ["prepare_campus_cart", "更新购物车"],
  ["quote_campus_cart", "核算报价"],
  ["get_campus_coupons", "查询优惠"],
  ["query_campus_orders", "查看订单"],
]);

function installExamples($) {
  const prompt = $("#campusPrompt");
  for (const group of document.querySelectorAll(".prompt-picks")) {
    const guest = group.closest(".welcome");
    for (const [title, message] of examples) {
      const pick = node("button", title, { type: "button", title: message });
      pick.addEventListener("click", () => {
        prompt.value = message;
        if (guest) {
          $("#guestChoice").textContent = message + "（登录后编辑）";
          $("#login input").focus();
        } else prompt.focus();
      });
      group.append(pick);
    }
  }
  prompt.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.isComposing || !(event.ctrlKey || event.metaKey)) return;
    event.preventDefault();
    const send = $("#campusChat button");
    if (!send.disabled) send.form.requestSubmit(send);
  });
}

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

  installExamples($);
  function reviewCart() {
    $("#cartSection").scrollIntoView({ block: "start" });
    $("#quoteButton").focus({ preventScroll: true });
  }

  onForm("campusChat", async (d) => {
    if (!d.message.trim()) throw Error("请先输入想吃的菜或预算。");
    requireSafetySaved();
    const lifetime = accountSignal();
    const el = $("#campusMessages"),
      revision = quoteController.revision;
    el.append(node("p", d.message, { class: "message message-user" }));
    const pending = node("p", "正在处理你的点餐需求…", {
      class: "message message-pending",
    });
    el.append(pending);
    el.setAttribute("aria-busy", "true");
    el.scrollTop = el.scrollHeight;
    let firstResult;
    try {
      const r = await api("/campus-assistant/chat", {
        method: "POST",
        body: { ...context(), message: d.message },
      });
      const prompt = $("#campusPrompt");
      if (prompt.value === d.message) prompt.value = "";
      const completed = new Set();
      for (const { tool, status } of r.toolCalls ?? []) {
        if (status === "ok" && toolLabels.has(tool)) completed.add(toolLabels.get(tool));
      }
      if (completed.size) {
        firstResult = node("p", "已完成 · " + [...completed].join(" · "), { class: "assistant-steps" });
        el.append(firstResult);
      }
      const reply = node("p", r.reply, { class: "message message-assistant" });
      firstResult ??= reply;
      el.append(reply);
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
            "请核对店铺、商品和目标总数量，再核对报价。创建订单与付款仍需你亲自确认。",
          ),
        );
        review.append(button("核对购物车", reviewCart));
        el.append(review);
      }
      if (
        r.quote &&
        !changed &&
        responseRevision === quoteController.revision &&
        (await applyAssistantQuote(r.quote, responseRevision))
      ) {
        if (!written.length) el.append(button("查看本次报价", reviewCart));
        notice(
          "助手已准备实际报价，已同步所选店铺与优惠。请核对账单后自行确认。",
        );
      } else if (r.quote)
        notice("购物车或收货条件已变化，助手报价未应用。请重新计算当前报价。");
    } catch (error) {
      if (lifetime.aborted) return;
      firstResult = undefined;
      el.append(node("p", error.message + "。请先核对购物车，避免重复加购。", { class: "message error" }));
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
        // Show the first option in long comparisons, and recovery actions after failures.
        if (firstResult)
          el.scrollTop += firstResult.getBoundingClientRect().top - el.getBoundingClientRect().top - 10;
        else el.scrollTop = el.scrollHeight;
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
    renderRecommendations($("#recommendations"), r, Number(d.budget));
  });
  function renderRecommendations(el, result, budget) {
    el.replaceChildren(node("p", result.message));
    const fastest = (q) => Math.max(...q.shops.map((shop) => shop.etaMax));
    const minimum = Math.min(...result.candidates.map((q) => Number(q.total)));
    const quickest = Math.min(...result.candidates.map(fastest));
    for (const q of result.candidates) {
      const summary = card("预计实付 " + money(q.total) + (q.shops.length === 1 ? " · 同一家店" : " · " + q.shops.length + " 家店"));
      summary.classList.add("meal-option");
      if (budget !== undefined) {
        const left = Math.round(budget * 100) - Math.round(Number(q.total) * 100);
        summary.append(node("p", (left >= 0 ? "预算剩余 " : "超出预算 ") + money(Math.abs(left) / 100),
          { class: "budget-balance" }));
      }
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
          if (!summary.querySelector("a")) {
            const link = node("a", "已加入，核对购物车 →", { href: "#cartSection" });
            summary.append(link);
            link.focus();
          }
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
