const loginForm = document.querySelector("#admin-login");
const loginButton = document.querySelector("#login-button");
const adminMessage = document.querySelector("#admin-message");
const adminList = document.querySelector("#admin-list");
const reportList = document.querySelector("#report-list");

let adminAuthorization;

function showAdminMessage(message, kind = "") {
  adminMessage.textContent = message;
  adminMessage.className = `message${kind ? ` message-${kind}` : ""}`;
}

async function adminRequest(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      Authorization: adminAuthorization,
      ...(options.headers || {}),
    },
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    if (response.status === 401) adminAuthorization = undefined;
    throw new Error(data?.detail || "The moderator request could not be completed.");
  }
  return data;
}

function makePendingCard(confession) {
  const card = document.createElement("article");
  card.className = "admin-card";

  const category = document.createElement("span");
  category.className = "category-tag";
  category.textContent = confession.category;

  const text = document.createElement("p");
  text.className = "confession-text";
  text.textContent = confession.text;

  const date = document.createElement("time");
  date.className = "admin-date";
  date.dateTime = confession.created_at;
  date.textContent = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" })
    .format(new Date(confession.created_at));

  const checklistLabel = document.createElement("label");
  checklistLabel.className = "guideline-check";
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  const checklistText = document.createElement("span");
  checklistText.textContent = "I checked for personal details, targeting, bullying, threats, and harassment.";
  checklistLabel.append(checkbox, checklistText);

  const actions = document.createElement("div");
  actions.className = "admin-actions";
  const approve = document.createElement("button");
  approve.className = "button button-primary";
  approve.type = "button";
  approve.textContent = "Approve";
  approve.addEventListener("click", async () => {
    if (!checkbox.checked) {
      showAdminMessage("Confirm the moderation checklist before approving.", "error");
      return;
    }
    await moderate(confession.id, "approve");
  });

  const reject = document.createElement("button");
  reject.className = "button button-quiet";
  reject.type = "button";
  reject.textContent = "Reject";
  reject.addEventListener("click", () => moderate(confession.id, "reject"));
  actions.append(approve, reject);

  card.append(category, text, date, checklistLabel, actions);
  return card;
}

function makeReportCard(report) {
  const card = document.createElement("article");
  card.className = "admin-card";

  const category = document.createElement("span");
  category.className = "category-tag";
  category.textContent = `${report.category} · ${report.reason.replaceAll("_", " ")}`;

  const text = document.createElement("p");
  text.className = "confession-text";
  text.textContent = report.confession_text;

  const actions = document.createElement("div");
  actions.className = "admin-actions";
  for (const [label, removeConfession] of [["Keep on wall", false], ["Remove from wall", true]]) {
    const button = document.createElement("button");
    button.className = removeConfession ? "button button-quiet" : "button button-primary";
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", () => resolveReport(report.id, removeConfession));
    actions.append(button);
  }

  card.append(category, text, actions);
  return card;
}

async function loadPending() {
  showAdminMessage("Loading pending submissions…");
  try {
    const [items, reports] = await Promise.all([
      adminRequest("/admin/confessions"),
      adminRequest("/admin/reports"),
    ]);
    adminList.replaceChildren(...items.map(makePendingCard));
    reportList.replaceChildren(...reports.map(makeReportCard));
    showAdminMessage(
      `${items.length} pending submission${items.length === 1 ? "" : "s"} · ${reports.length} unreviewed report${reports.length === 1 ? "" : "s"}.`,
    );
    return true;
  } catch (error) {
    adminList.replaceChildren();
    reportList.replaceChildren();
    adminAuthorization = undefined;
    showAdminMessage(error.message, "error");
    return false;
  }
}

async function resolveReport(reportId, removeConfession) {
  try {
    showAdminMessage("Saving your report decision…");
    await adminRequest(`/admin/reports/${encodeURIComponent(reportId)}/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ remove_confession: removeConfession }),
    });
    await loadPending();
  } catch (error) {
    showAdminMessage(error.message, "error");
  }
}

async function moderate(id, action) {
  try {
    showAdminMessage("Saving your decision…");
    const options = action === "approve"
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ checklist_confirmed: true }) }
      : { method: "POST" };
    await adminRequest(`/admin/confessions/${encodeURIComponent(id)}/${action}`, options);
    await loadPending();
  } catch (error) {
    showAdminMessage(error.message, "error");
  }
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginButton.disabled = true;
  showAdminMessage("Signing in…");
  const username = document.querySelector("#admin-username").value;
  const password = document.querySelector("#admin-password").value;
  adminAuthorization = `Basic ${btoa(`${username}:${password}`)}`;
  document.querySelector("#admin-password").value = "";

  try {
    if (await loadPending()) loginForm.hidden = true;
    else showAdminMessage("Sign-in failed or the moderator service is unavailable.", "error");
  } catch (error) {
    adminAuthorization = undefined;
    showAdminMessage(error.message, "error");
  } finally {
    loginButton.disabled = false;
  }
});
