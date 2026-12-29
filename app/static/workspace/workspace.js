"use strict";

const byId = id => document.getElementById(id);
let session = null;
let report = null;

function notice(message = "", error = false) {
  byId("notice").textContent = message;
  byId("notice").dataset.error = String(error);
  byId("notice").hidden = !message;
}

async function api(path, {method = "GET", body, access = session} = {}) {
  const response = await fetch(path, {
    method, cache: "no-store", signal: access.signal,
    headers: {"Authorization": "Bearer " + access.token, ...(body ? {"Content-Type": "application/json"} : {})},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const labels = {
      report_approval_required: "The PM must approve this version before sending.",
      report_evidence_incomplete: "This draft is missing source evidence.",
      report_version_changed: "This report has changed. Refresh it and try again.",
    };
    const fallback = {
      401: payload.detail === "invalid_credentials"
        ? "Username or password is incorrect."
        : "Session expired. Sign in again.",
      403: "Your account lacks permission for this action.",
      404: path.startsWith("/auth/")
        ? "Sign-in is unavailable on this server. Contact your administrator or use a newer deployment."
        : "The requested report is unavailable in your project.",
      409: "This report action is unavailable for the current version or status.",
      422: "Check the supplied fields and try again.",
    };
    if (response.status === 401 && access === session) signOut();
    throw new Error(labels[payload.detail] || fallback[response.status] || "The service is temporarily unavailable.");
  }
  return response.json();
}

function signOut() {
  session?.controller.abort();
  session = null;
  report = null;
  byId("account").textContent = "";
  for (const id of ["answer", "analysis", "report-title", "report-state", "report-content", "report-actions", "report-events", "report-list"]) {
    byId(id).replaceChildren();
  }
  for (const id of ["sign-in", "ask", "analyze", "generate"]) byId(id).reset();
  byId("report").hidden = true;
  byId("identity").hidden = byId("workspace").hidden = true;
  byId("gate").hidden = false;
  notice();
}

async function run(button, action) {
  button.disabled = true;
  notice("Working…");
  try {
    await action();
    notice();
  } catch (error) {
    if (error.name !== "AbortError") notice(error.message, true);
  } finally {
    button.disabled = false;
  }
}

function append(parent, tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  parent.append(el);
  return el;
}

function show(view) {
  for (const tab of document.querySelectorAll("[data-view]")) {
    const active = tab.dataset.view === view;
    byId(tab.dataset.view).hidden = !active;
    tab.setAttribute("aria-pressed", String(active));
  }
}

async function openReport(id) {
  byId("report").hidden = true;
  if (!id) return;
  const encoded = encodeURIComponent(id);
  const history = await api("/reports/" + encoded + "/history");
  report = history.report;
  byId("report-title").textContent = "Sprint " + report.sprint_id + " · v" + report.version;
  byId("report-state").textContent = report.status.replaceAll("_", " ") +
    (report.missing_sources?.length ? " · Missing " + report.missing_sources.join(", ") : "");
  byId("report-content").textContent = report.content;
  byId("report-events").replaceChildren();
  for (const item of history.events) append(byId("report-events"), "li", item.action + " · " + item.actor_id);
  if (history.events.length === 0) append(byId("report-events"), "li", "No review actions yet.");
  const actions = byId("report-actions");
  actions.replaceChildren();
  const offer = (label, action) => {
    const button = append(actions, "button", label);
    button.addEventListener("click", () => run(button, async () => {
      await api("/reports/" + encoded + "/actions", {method: "POST", body: {action, version: report.version}});
      await refreshReports(id);
    }));
  };
  if (session.role === "member" && report.status === "draft") offer("Submit for review", "submit");
  if (session.role === "pm" && report.status === "awaiting_review") {
    offer("Approve", "approve");
    offer("Reject", "reject");
  }
  if (session.role === "pm" && report.status === "approved" &&
      !history.events.some(item => item.version === report.version && item.action === "sent")) {
    offer("Send approved report (simulation)", "send");
  }
  byId("report").hidden = false;
}

async function refreshReports(selectId) {
  const list = byId("report-list");
  const items = await api("/reports");
  const selected = selectId || list.value;
  list.replaceChildren();
  if (items.length === 0) append(list, "option", "No saved reports").value = "";
  for (const item of items) {
    append(list, "option", "Sprint " + item.sprint_id + " · " + item.period_start + " · " + item.status.replaceAll("_", " "))
      .value = item.report_id;
  }
  if (items.some(item => item.report_id === selected)) list.value = selected;
  await openReport(list.value);
}

function readSignInFields() {
  const username = byId("username").value.trim();
  const password = byId("password").value;
  const fieldError = byId("sign-in-error");
  if (!/^[A-Za-z0-9_.-]{3,64}$/.test(username)) {
    fieldError.textContent = "Username must be 3–64 characters (letters, numbers, _, ., -).";
    fieldError.hidden = false;
    return null;
  }
  if (password.length < 8 || password.length > 128) {
    fieldError.textContent = "Password must be between 8 and 128 characters.";
    fieldError.hidden = false;
    return null;
  }
  fieldError.hidden = true;
  return {username, password};
}

byId("sign-in").addEventListener("submit", event => {
  event.preventDefault();
  const fields = readSignInFields();
  if (!fields) return;
  const controller = new AbortController();
  const access = {token: "", controller, signal: controller.signal};
  byId("password").value = "";
  run(event.submitter, async () => {
    const signedIn = await api("/auth/sign-in", {method: "POST", access, body: fields});
    access.token = signedIn.access_token;
    session = {...signedIn, ...access};
    byId("account").textContent = session.actor_id + " · " + session.project_id + " · " + session.role;
    byId("identity").hidden = byId("workspace").hidden = false;
    byId("gate").hidden = true;
    byId("generate").hidden = session.role !== "member";
    show("knowledge");
  });
});
byId("sign-out").addEventListener("click", signOut);

for (const tab of document.querySelectorAll("[data-view]")) {
  tab.addEventListener("click", () => {
    show(tab.dataset.view);
    if (tab.dataset.view === "reports") run(tab, () => refreshReports());
  });
}
byId("report-list").addEventListener("change", event => run(byId("refresh-reports"), () => openReport(event.target.value)));
byId("refresh-reports").addEventListener("click", event => run(event.currentTarget, () => refreshReports()));

for (const [form, path, output] of [["ask", "/ask", "answer"], ["analyze", "/sprint-analysis", "analysis"]]) {
  byId(form).addEventListener("submit", event => {
    event.preventDefault();
    const question = new FormData(event.currentTarget).get("question").trim();
    const area = byId(output);
    area.replaceChildren();
    run(event.submitter, async () => {
      const result = await api(path, {method: "POST", body: {question, project_id: session.project_id}});
      append(area, "p", result.answer || result.final_text);
      for (const citation of result.citations || []) {
        const detail = append(area, "details", "");
        append(detail, "summary", citation.doc_id);
        append(detail, "p", citation.passage);
      }
    });
  });
}

byId("generate").addEventListener("submit", event => {
  event.preventDefault();
  const fields = Object.fromEntries(new FormData(event.currentTarget));
  run(event.submitter, async () => {
    const result = await api("/reports/generate", {method: "POST",
      body: {...fields, sprint_id: Number(fields.sprint_id), project_id: session.project_id}});
    await refreshReports(result.report_id);
  });
});
