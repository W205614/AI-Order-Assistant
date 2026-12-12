for (const link of document.querySelectorAll(".role-nav a"))
  if (new URL(link.href).pathname === location.pathname)
    link.setAttribute("aria-current", "page");
import {
  api,
  state,
  onForm,
  notice,
  roleName,
  node,
  run,
  stopEvents,
  setAccount,
  accountSignal,
} from "./api.js";
import { installIntegrationPanels } from "./integrations.js";
function markCurrentTask() {
  const links = document.querySelectorAll(".task-nav a");
  const hash = ["#deliverySection", "#budgetPanel"].includes(location.hash)
    ? "#assistantSection" : location.hash;
  let selected = Array.from(links).find((link) => link.hash === hash);
  if (!selected && !location.hash) selected = links[0];
  for (const link of links) {
    if (link === selected) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}

export async function initAuth(onReady) {
  markCurrentTask();
  window.addEventListener("hashchange", markCurrentTask);
  const loginButton = document.querySelector("#login button"),
    registerButton = document.querySelector("#register button");
  loginButton.disabled = true;
  if (registerButton) registerButton.disabled = true;
  installIntegrationPanels().catch((error) => notice("接入能力读取失败：" + error.message, true));
  onForm("login", async (data) => {
    const account = await api(
      state.management ? "/admin/login" : "/auth/login",
      { method: "POST", body: data },
    );
    if (
      location.pathname.startsWith("/platform") &&
      account.role !== "PLATFORM_ADMIN"
    )
      throw new Error("请使用平台管理员账户");
    setAccount(account);
    await ready(onReady);
  });
  const register = document.querySelector("#register");
  if (register)
    onForm("register", async (data) => {
      setAccount(await api("/auth/register", { method: "POST", body: data }));
      await ready(onReady);
    });
  document.querySelector("#logout").addEventListener("click", async () => {
    setAccount(null);
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      location.reload();
    }
  });
  onForm("password", async (data) => {
    await api("/auth/password", { method: "POST", body: data });
    setAccount(null);
    location.reload();
  });
  try {
    setAccount(await api("/auth/me"));
    await ready(onReady);
    notice("已登录，可以开始操作");
  } catch (e) {
    notice(e.status === 401 ? "请先登录" : e.message, e.status !== 401);
  } finally {
    loginButton.disabled = false;
    if (registerButton) registerButton.disabled = false;
  }
}
async function ready(onReady) {
  stopEvents();
  const lifetime = accountSignal();
  const platform = location.pathname.startsWith("/platform");
  if (platform && state.me.role !== "PLATFORM_ADMIN")
    throw new Error("请使用平台管理员账户");
  if (location.pathname.startsWith("/rider") && state.me.role !== "RIDER")
    throw new Error("请使用骑手账户");
  if (
    !platform &&
    !location.pathname.startsWith("/rider") &&
    state.management &&
    !["OWNER", "STAFF"].includes(state.me.role)
  )
    throw new Error("请使用商户账户");
  const workspace = document.querySelector("#workspace");
  workspace.hidden = true;
  document.querySelector("#identity").textContent =
    state.me.username + " / " + roleName(state.me.role);
  document.querySelector("#auth").hidden = true;
  document.querySelector("#account").hidden = false;
  await installIntegrationPanels().catch((error) => notice("账号服务暂不可用：" + error.message, true));
  if (lifetime.aborted) return;
  let recovery = document.querySelector("#workspaceRecovery");
  if (!recovery) {
    recovery = node("section", undefined, { id: "workspaceRecovery" });
    const message = node("p", undefined, {
        class: "muted",
        "data-recovery-message": "",
      }),
      retry = node("button", "重新加载工作区", { type: "button" });
    recovery.append(node("h2", "已登录，工作区暂未加载完成"), message, retry);
    retry.addEventListener("click", () => run(() => ready(onReady), retry));
    workspace.before(recovery);
  }
  recovery.hidden = true;
  try {
    await onReady();
    if (lifetime.aborted) return;
    workspace.hidden = false;
  } catch (error) {
    if (lifetime.aborted) return;
    recovery.querySelector("[data-recovery-message]").textContent =
      error.message + "。请重新加载，或退出后更换账号。";
    recovery.hidden = false;
    throw error;
  }
}
