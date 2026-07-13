const state = { dashboard: null, integrations: null, filter: "all", authMode: "register", user: null };
const $ = (selector) => document.querySelector(selector);
const categories = { electricity: "Electricity", driving: "Driving", flights: "Flights", diet: "Diet", waste: "Waste" };

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (response.status === 401 && !path.startsWith("/api/auth/")) showAuth();
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Request failed");
  }
  if (response.status === 204) return null;
  return response.json();
}

function toast(message) {
  const node = $("#toast");
  node.textContent = message;
  node.classList.add("show");
  setTimeout(() => node.classList.remove("show"), 3000);
}

function format(value, digits = 2) { return Number(value).toFixed(digits); }

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text ?? "");
  return div.innerHTML;
}

function showAuth() {
  const dialog = $("#auth-dialog");
  if (!dialog.open) dialog.showModal();
}

document.querySelectorAll("[data-close-dialog]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});

function setUser(user) {
  state.user = user;
  $("#user-name").textContent = user ? user.name : "";
  $("#logout-button").hidden = !user;
}

function renderFactorCatalog(catalog) {
  const selector = $("#factor-set");
  selector.innerHTML = catalog.available_sets.map((item) =>
    `<option value="${escapeHtml(item.id)}" ${item.id === catalog.selected_set ? "selected" : ""}>${escapeHtml(item.label)}</option>`
  ).join("");
  $("#factor-note").innerHTML = `${escapeHtml(catalog.selected_label)} grid factor selected. ${escapeHtml(catalog.disclaimer)}`;
  $("#factor-cards").innerHTML = Object.entries(catalog.factors).map(([key, factor]) => `
    <article class="factor-card">
      <div><span class="factor-tag">${escapeHtml(categories[key])}</span><strong>${format(factor.factor, factor.factor < 0.01 ? 5 : 3)}</strong><small>${escapeHtml(factor.unit)}</small></div>
      <p>${escapeHtml(factor.label)}</p>
      ${factor.source_url ? `<a href="${escapeHtml(factor.source_url)}" target="_blank" rel="noreferrer">${escapeHtml(factor.source_label)} ↗</a>` : `<span class="proxy-label">${escapeHtml(factor.source_label)}</span>`}
    </article>`).join("");
}

function renderDashboard(data) {
  state.dashboard = data;
  $("#total-emissions").textContent = format(data.emissions.total);
  $("#potential-reduction").textContent = format(data.progress.potential_reduction);
  $("#verified-reduction").textContent = format(data.progress.verified_reduction);
  $("#completed-count").textContent = data.progress.completed;
  $("#total-count").textContent = `/ ${data.progress.total}`;
  const completion = data.progress.total ? data.progress.completed / data.progress.total * 100 : 0;
  $("#completion-bar").style.width = `${completion}%`;
  $("#target-copy").textContent = `${data.profile.reduction_target}% reduction target by ${data.profile.target_year}`;

  renderIntegrationStatus(data.integrations);

  const max = Math.max(...Object.keys(categories).map((key) => data.emissions[key]), 0.01);
  $("#emission-bars").innerHTML = Object.entries(categories).map(([key, label]) => `
    <div><div class="bar-label"><span>${label}</span><span>${format(data.emissions[key])} t</span></div>
    <div class="bar-track"><i style="width:${data.emissions[key] / max * 100}%"></i></div></div>`).join("");

  const underway = data.actions.filter((a) => a.status === "in_progress").reduce((sum, a) => sum + a.reduction, 0);
  const focus = data.progress.potential_reduction ? Math.round(underway / data.progress.potential_reduction * 100) : 0;
  $("#focus-percent").textContent = `${focus}%`;
  $(".focus-ring").style.setProperty("--focus", `${focus}%`);
  $("#focus-list").innerHTML = data.actions.slice(0, 3).map((a) => `<div class="focus-item"><span>${escapeHtml(a.title)}</span><span>${format(a.reduction)} t</span></div>`).join("");
  renderFactorCatalog(data.factor_catalog);
  renderActions();
}

function renderIntegrationStatus(integration) {
  state.integrations = integration;
  const connections = integration.connections || {};
  const sheetsConnected = Boolean(connections.google_sheets);
  const slackConnected = Boolean(connections.slack);
  const pill = $("#sync-pill");
  const label = sheetsConnected || slackConnected ? "Connected apps ready" : integration.enabled ? "Connect apps" : "Local mode";
  pill.innerHTML = `<span></span>${label}`;
  pill.classList.toggle("connected", sheetsConnected || slackConnected);
  $("#export-sheets").textContent = sheetsConnected ? "Export to Sheets" : "Connect Google Sheets";
  $("#share-slack").textContent = slackConnected ? "Send update" : "Connect Slack";
  $("#slack-channel").disabled = !slackConnected;
}

function renderActions() {
  const actions = state.dashboard.actions.filter((a) => state.filter === "all" || a.status === state.filter);
  $("#actions-body").innerHTML = actions.map((a) => `
    <tr>
      <td><span class="category-dot"></span>${escapeHtml(a.title)}</td>
      <td class="impact">${format(a.reduction)} t</td>
      <td><span class="confidence"><i style="--confidence:${a.confidence}%"></i>${a.confidence}%</span></td>
      <td>${escapeHtml(a.owner)}</td><td>${escapeHtml(a.deadline || "—")}</td>
      <td><select class="status-select" data-id="${escapeHtml(a.id)}"><option value="planned" ${a.status === "planned" ? "selected" : ""}>Planned</option><option value="in_progress" ${a.status === "in_progress" ? "selected" : ""}>In progress</option><option value="done" ${a.status === "done" ? "selected" : ""}>Done</option></select></td>
    </tr>`).join("") || `<tr><td colspan="6">No actions match this filter.</td></tr>`;
  document.querySelectorAll(".status-select").forEach((select) => select.addEventListener("change", updateStatus));
}

async function updateStatus(event) {
  try {
    await api(`/api/actions/${event.target.dataset.id}`, { method: "PATCH", body: JSON.stringify({ status: event.target.value }) });
    await loadDashboard(); toast("Action updated");
  } catch (error) { toast(error.message); }
}

async function loadDashboard() {
  try {
    renderDashboard(await api("/api/dashboard"));
    renderIntegrationStatus(await api("/api/integrations"));
  }
  catch (error) { if (error.message !== "Authentication required") toast(error.message); }
}

async function connectIntegration(integration) {
  const result = await api(`/api/integrations/connect/${integration}`, { method: "POST", body: "{}" });
  if (result.connected) return loadDashboard();
  const target = new URL(result.redirect_url);
  if (target.protocol !== "https:") throw new Error("Invalid authorization URL");
  window.location.assign(target.href);
}

function configureAuthForm() {
  const registering = state.authMode === "register";
  $("#auth-title").textContent = registering ? "Create your account" : "Welcome back";
  $("#auth-copy").textContent = registering ? "Your baseline and actions stay separated from every other user." : "Sign in to continue your climate action plan.";
  $("#auth-name-label").hidden = !registering;
  $("#auth-form").elements.name.required = registering;
  $("#auth-form").elements.password.minLength = registering ? 10 : 1;
  $("#auth-form").elements.password.autocomplete = registering ? "new-password" : "current-password";
  $("#auth-submit").textContent = registering ? "Create account" : "Sign in";
  $("#auth-toggle").textContent = registering ? "Already have an account? Sign in" : "New to Terra? Create an account";
  $("#auth-error").textContent = "";
}

$("#auth-toggle").addEventListener("click", () => {
  state.authMode = state.authMode === "register" ? "login" : "register";
  configureAuthForm();
});

$("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.target).entries());
  const path = state.authMode === "register" ? "/api/auth/register" : "/api/auth/login";
  const payload = state.authMode === "register" ? form : { email: form.email, password: form.password };
  $("#auth-submit").disabled = true;
  try {
    const result = await api(path, { method: "POST", body: JSON.stringify(payload) });
    setUser(result.user);
    $("#auth-dialog").close();
    event.target.reset();
    await loadDashboard();
    toast(state.authMode === "register" ? "Workspace created" : "Signed in");
  } catch (error) { $("#auth-error").textContent = error.message; }
  finally { $("#auth-submit").disabled = false; }
});

$("#logout-button").addEventListener("click", async () => {
  await api("/api/auth/logout", { method: "POST", body: "{}" });
  setUser(null); showAuth();
});

$("#factor-set").addEventListener("change", async (event) => {
  try {
    renderDashboard(await api("/api/profile", { method: "PATCH", body: JSON.stringify({ factor_set: event.target.value }) }));
    toast("Electricity grid updated");
  } catch (error) { toast(error.message); }
});

$("#edit-baseline").addEventListener("click", () => {
  Object.entries(state.dashboard.inputs).forEach(([key, value]) => { $("#baseline-form").elements[key].value = value; });
  $("#baseline-dialog").showModal();
});

$("#baseline-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  const payload = Object.fromEntries([...form.entries()].map(([key, value]) => [key, Number(value)]));
  try {
    renderDashboard(await api("/api/inputs", { method: "PUT", body: JSON.stringify(payload) }));
    $("#baseline-dialog").close(); toast("Baseline recalculated");
  } catch (error) { toast(error.message); }
});

$("#add-action").addEventListener("click", () => $("#action-dialog").showModal());
$("#action-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  const payload = Object.fromEntries(form.entries());
  payload.reduction = Number(payload.reduction); payload.confidence = 70;
  try {
    await api("/api/actions", { method: "POST", body: JSON.stringify(payload) });
    event.target.reset(); $("#action-dialog").close(); await loadDashboard(); toast("Action added");
  } catch (error) { toast(error.message); }
});

$("#action-filter").addEventListener("change", (event) => { state.filter = event.target.value; renderActions(); });

$("#plan-button").addEventListener("click", async () => {
  const button = $("#plan-button"); const output = $("#plan-output");
  button.disabled = true; button.textContent = "Planning…"; output.innerHTML = "<p>Terra is reviewing your baseline and action register…</p>";
  try {
    const result = await api("/api/ai/plan", { method: "POST", body: "{}" });
    output.textContent = result.plan;
  } catch (error) { output.innerHTML = `<p>${escapeHtml(error.message)}</p>`; }
  finally { button.disabled = false; button.innerHTML = "<span>✦</span> Generate 90-day plan"; }
});

$("#export-sheets").addEventListener("click", async () => {
  if (!state.integrations?.connections?.google_sheets) {
    const button = $("#export-sheets"); button.disabled = true; button.textContent = "Connecting…";
    try { await connectIntegration("google-sheets"); }
    catch (error) { toast(error.message); button.disabled = false; button.textContent = "Connect Google Sheets"; }
    return;
  }
  if (!confirm("Create a new Google Sheet containing this tracker data?")) return;
  const button = $("#export-sheets"); button.disabled = true; button.textContent = "Exporting…";
  try {
    const result = await api("/api/integrations/google-sheets", { method: "POST", body: JSON.stringify({ confirmed: true }) });
    toast(result.result);
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; button.textContent = "Export to Sheets"; }
});

$("#share-slack").addEventListener("click", async () => {
  if (!state.integrations?.connections?.slack) {
    const button = $("#share-slack"); button.disabled = true; button.textContent = "Connecting…";
    try { await connectIntegration("slack"); }
    catch (error) { toast(error.message); button.disabled = false; button.textContent = "Connect Slack"; }
    return;
  }
  const channel = $("#slack-channel").value.trim();
  if (!channel) return toast("Enter a Slack channel");
  if (!confirm(`Post one climate progress update to ${channel}?`)) return;
  const button = $("#share-slack"); button.disabled = true; button.textContent = "Sending…";
  try {
    const result = await api("/api/integrations/slack", { method: "POST", body: JSON.stringify({ channel, confirmed: true }) });
    toast(result.result);
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; button.textContent = "Send update"; }
});

async function init() {
  configureAuthForm();
  const callback = new URLSearchParams(window.location.search);
  try {
    const auth = await api("/api/auth/status");
    if (auth.authenticated) { setUser(auth.user); await loadDashboard(); }
    else showAuth();
  } catch (error) { toast(error.message); }
  if (callback.get("status") === "success") toast("Connected account ready");
  if (callback.get("status") === "failed") toast("Account connection failed");
  if (callback.has("status")) window.history.replaceState({}, "", `${window.location.pathname}${window.location.hash}`);
}

init();
