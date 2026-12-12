import { api, notice, fmt } from "./api.js";
import { node, button, money, labels, select, field, card, form, table } from "./commerce-ui.js";
import { isHistoricalTask } from "./fulfillment-list.js";

function campusPanel(campuses, load) {
  const c = card("校区管理");
  c.append(
    form([["name", "校区名称", "text", ""]], "新增校区", async (d) => {
      await api("/platform/campuses", { method: "POST", body: d });
      await load();
    }),
  );
  for (const campus of campuses) {
    const p = node("p", campus.name);
    p.append(
      button(campus.enabled ? "停用新订单服务" : "启用校区", async () => {
        await api("/platform/campuses/" + campus.id, {
          method: "PUT",
          body: { enabled: !campus.enabled },
        });
        await load();
      }),
    );
    c.append(p);
  }
  return c;
}

export async function loadPlatformDelivery({ content, campuses, platformTasks, load, refundCard }) {
  content.append(campusPanel(campuses, load));
  const riders = await api("/platform/riders"),
    c = card("平台骑手");
  c.append(
    table(riders, [
      ["id", "骑手编号"],
      ["username", "账号"],
      ["campus_ids", "服务校区"],
      ["enabled", "启用"],
    ]),
  );
  const campusChecks = campuses.map((c) => {
    const x = node("input", undefined, { type: "checkbox", value: c.id });
    return [c.id, x, field(c.name, x)];
  });
  for (const [, , label] of campusChecks) c.append(label);
  c.append(
    form(
      [
        ["username", "骑手账号", "text", ""],
        ["password", "至少12位初始密码", "password", ""],
      ],
      "创建骑手",
      async (d) => {
        await api("/platform/riders", {
          method: "POST",
          body: {
            ...d,
            campusIds: campusChecks
              .filter(([, x]) => x.checked)
              .map(([id]) => id),
          },
        });
        await load();
      },
    ),
  );
  content.append(c);
  const tasks = card("配送任务与改派");
  const result = await platformTasks.read();
  if (!result.isCurrent()) return;
  tasks.append(platformTasks.controls(result, load));
  function taskCard(t) {
    const p = card("任务 " + t.id + " · " + (labels[t.status] ?? t.status)),
      r = select(
        [
          ...(t.picked_at ? [] : [["", "释放回任务池"]]),
          ...riders.map((r) => [r.id, r.username]),
        ],
        t.rider_id ?? "",
      );
    p.append(
      node(
        "p",
        "店内订单 #" +
          t.order_id +
          " · " +
          (document.querySelector(
            '#merchants [data-merchant-id="' + t.merchant_id + '"] h3',
          )?.textContent ?? "店铺 #" + t.merchant_id) +
          " · 送达校区 " +
          (campuses.find((c) => Number(c.id) === Number(t.campus_id))?.name ??
            t.campus_id),
      ),
    );
    if (t.exception_reason)
      p.append(node("p", "异常 / 处置说明：" + t.exception_reason));
    if (isHistoricalTask(t) && !t.recipient)
      p.append(node("p", "历史任务不再展示收货信息"));
    if (["WAITING", "ASSIGNED", "PICKED_UP", "EXCEPTION"].includes(t.status))
      p.append(
        field("骑手", r),
        form(
          [["reason", "指派 / 异常处置原因", "text", ""]],
          "指派或改派",
          async (d) => {
            await api("/platform/delivery-tasks/" + t.id + "/assign", {
              method: "POST",
              body: {
                riderId: r.value ? Number(r.value) : null,
                expectedVersion: t.version,
                reason: d.reason,
              },
            });
            await load();
          },
        ),
      );
    if (t.picked_at && ["PICKED_UP", "EXCEPTION"].includes(t.status)) {
      const closure = form([["closureReason", "无法交付原因", "text", ""]], "结束配送并退款", async (d) => {
        if (!window.confirm("确认无法交付？将结束该店子单，退回尚未退的实付金额（含配送费）。")) return;
        await api("/platform/delivery-tasks/" + t.id + "/close-undeliverable", {
          method: "POST",
          body: { expectedVersion: t.version, reason: d.closureReason },
        });
        await load();
        notice("已结案，请在订单中核对退款进度。");
      });
      closure.elements.closureReason.maxLength = 500;
      p.append(closure);
    }
    if (t.status === "UNDELIVERABLE") {
      const details = node("div", undefined, { "aria-live": "polite" });
      p.append(button("查看结案记录", async () => {
        const order = await api("/platform/commerce-orders/" + t.order_id);
        details.replaceChildren(node("p", "已退 " + money(order.refunded_amount) +
          " · " + (labels[order.payment_status] ?? order.payment_status)));
        for (const entry of order.notes)
          details.append(node("p", fmt(entry.created_at) + " · " + entry.note));
      }), details);
    }
    return p;
  }
  for (const t of result.rows) tasks.append(taskCard(t));
  if (!result.rows.length)
    tasks.append(node("p", "当前页暂无配送任务。", { class: "empty-state" }));
  content.append(tasks);
  const exceptions = card("待人工处理的异常");
  const work = await api("/platform/commerce-work");
  const jobs = [
    ...work.fulfillment.map((row) => ({ ...row, orderId: row.id,
      title: row.issue, owner: row.task_id ? "平台配送" : "平台联系商家", kind: "fulfillment" })),
    ...work.aftersales.map((row) => ({ ...row, orderId: row.order_id,
      title: row.status === "DISPUTED" ? "售后申诉" : "售后等待退款",
      owner: row.status === "DISPUTED" ? "平台审核" : "支付渠道", kind: "aftersale" })),
    ...work.channelRefunds.map((row) => ({ ...row, orderId: row.order_id,
      title: "退款结果待核实", owner: "平台资金", kind: "channel" })),
  ];
  if (!jobs.length) exceptions.append(node("p", "目前没有待处理异常。"));
  for (const job of jobs) {
    const row = card(job.title + " · 订单 #" + job.orderId);
    row.append(node("p", job.merchant_name + " · " + job.owner));
    const panel = node("div", undefined, { "aria-live": "polite" });
    async function openWork() {
      const order = await api("/platform/commerce-orders/" + job.orderId);
      panel.replaceChildren(node("p", order.merchant_name + " · " + order.campus_name + " · " +
        (labels[order.fulfillment_status] ?? order.fulfillment_status) + " · 实付 " +
        money(order.total_amount) + " · 已退 " + money(order.refunded_amount)));
      if (job.kind === "aftersale") {
        panel.append(refundCard(await api("/platform/aftersales/" + job.id)));
      } else if (job.kind === "channel") {
        panel.append(node("p", "渠道状态 " + (labels[job.status] ?? job.status)));
        if (job.status === "REVIEW") panel.append(button("重新查询退款结果", async () => {
          await api("/platform/refunds/" + job.id + "/retry", { method: "POST" });
          await load();
        }));
      } else {
        if (job.task_id) {
          const current = await api("/platform/delivery-tasks?scope=all&pageSize=1&order=" + job.orderId);
          for (const task of current) panel.append(taskCard(task));
        } else panel.append(node("p", "请按订单编号联系商家核对接单、备餐或取餐情况。"));
        if (job.verification_locked) panel.append(button("解除核验码锁定", async () => {
          await api("/platform/verification/" + job.orderId + "/unlock", { method: "POST" });
          await load();
          notice("已解除核验锁定，请核实身份后操作。");
        }));
      }
      const notes = node("section");
      notes.append(node("h5", "处置记录"));
      for (const entry of order.notes)
        notes.append(node("p", (entry.operator ?? "平台管理员") + " · " +
          fmt(entry.created_at) + " · " + entry.note));
      const addNote = form([["note", "处置说明", "text", ""]], "保存处置记录", async (d) => {
        await api("/platform/commerce-orders/" + job.orderId + "/notes", { method: "POST", body: d });
        await openWork();
      });
      addNote.elements.note.maxLength = 500;
      notes.append(addNote);
      panel.append(notes);
    }
    row.append(button("查看订单并处理", openWork), panel);
    exceptions.append(row);
  }
  content.append(exceptions);
}
