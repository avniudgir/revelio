const confessionForm = document.querySelector("#confession-form");
const confessionText = document.querySelector("#confession-text");
const categoryFilter = document.querySelector("#category-filter");
const searchInput = document.querySelector("#search-input");
const confessionList = document.querySelector("#confession-list");
const feedMessage = document.querySelector("#feed-message");
const formMessage = document.querySelector("#form-message");
const submitButton = document.querySelector("#submit-button");
const reportDialog = document.querySelector("#report-dialog");
const reportForm = document.querySelector("#report-form");
const reportMessage = document.querySelector("#report-message");
const reportButton = document.querySelector("#send-report");

let searchTimer;
let reportConfessionId;

function showMessage(element, message, kind = "") {
  element.textContent = message;
  element.className = `message${kind ? ` message-${kind}` : ""}`;
}

function makeConfessionCard(confession) {
  const article = document.createElement("article");
  article.className = "confession-card";

  const category = document.createElement("span");
  category.className = "category-tag";
  category.textContent = confession.category;

  const text = document.createElement("p");
  text.className = "confession-text";
  text.textContent = confession.text;

  const footer = document.createElement("div");
  footer.className = "card-footer";

  const date = document.createElement("time");
  date.dateTime = confession.created_at;
  date.textContent = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" })
    .format(new Date(confession.created_at));

  const reportButton = document.createElement("button");
  reportButton.className = "report-button";
  reportButton.type = "button";
  reportButton.dataset.reportId = confession.id;
  reportButton.textContent = "Report";
  reportButton.setAttribute("aria-label", `Report this ${confession.category.toLowerCase()} confession`);

  footer.append(date, reportButton);
  article.append(category, text, footer);
  return article;
}

async function loadConfessions() {
  showMessage(feedMessage, "Loading approved confessions…");
  const params = new URLSearchParams();
  if (categoryFilter.value) params.set("category", categoryFilter.value);
  if (searchInput.value.trim()) params.set("search", searchInput.value.trim());

  try {
    const response = await fetch(`/confessions?${params.toString()}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "The confession wall could not be loaded.");

    confessionList.replaceChildren(...data.map(makeConfessionCard));
    showMessage(
      feedMessage,
      data.length ? `${data.length} approved confession${data.length === 1 ? "" : "s"} on the wall.` : "Nothing here just yet. Check back after a confession is approved.",
    );
  } catch (error) {
    confessionList.replaceChildren();
    showMessage(feedMessage, error.message || "The wall is unavailable right now.", "error");
  }
}

confessionText.addEventListener("input", () => {
  document.querySelector("#character-count").textContent = `${confessionText.value.length} / 500`;
});

categoryFilter.addEventListener("change", loadConfessions);
searchInput.addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(loadConfessions, 250);
});

confessionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(formMessage, "");
  submitButton.disabled = true;
  submitButton.textContent = "Sending for review…";

  try {
    const response = await fetch("/confessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: confessionText.value,
        category: document.querySelector("#confession-category").value,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Your confession could not be sent.");

    confessionForm.reset();
    document.querySelector("#character-count").textContent = "0 / 500";
    showMessage(formMessage, "Received for review. It won't appear unless a moderator approves it.", "success");
  } catch (error) {
    showMessage(formMessage, error.message || "Please try again in a moment.", "error");
  } finally {
    submitButton.disabled = false;
    submitButton.innerHTML = 'Send for review <span aria-hidden="true">✦</span>';
  }
});

confessionList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-report-id]");
  if (!button) return;
  reportConfessionId = button.dataset.reportId;
  reportForm.reset();
  showMessage(reportMessage, "");
  reportDialog.showModal();
});

function closeReportDialog() {
  reportDialog.close();
  reportConfessionId = undefined;
}

document.querySelector("#close-report").addEventListener("click", closeReportDialog);
document.querySelector("#cancel-report").addEventListener("click", closeReportDialog);

reportForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!reportConfessionId) return;
  reportButton.disabled = true;
  showMessage(reportMessage, "Sending your report…");

  try {
    const response = await fetch(`/confessions/${encodeURIComponent(reportConfessionId)}/report`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: document.querySelector("#report-reason").value }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Your report could not be sent.");
    showMessage(reportMessage, "Thank you. A moderator will review it.", "success");
    window.setTimeout(closeReportDialog, 900);
  } catch (error) {
    showMessage(reportMessage, error.message || "Please try again in a moment.", "error");
  } finally {
    reportButton.disabled = false;
  }
});

loadConfessions();
