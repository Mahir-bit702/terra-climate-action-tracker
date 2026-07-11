const state = { dashboard: null, filter: "all" };
const $ = (selector) => document.querySelector(selector);
const categories = { electricity: "Electricity", driving: "Driving", flights: "Flights", diet: "Diet", waste: "Waste" };

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Request failed");
  }
  return response.json();
}

function toast(message) {
  const node = $("#toast");
  node.textContent = message;
  node.classList.add("show");
  setTimeout(() => node.classList.remove("show"), 2600);
}

function format(value, digits = 2) { return Number(value).toFixed(digits); }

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

  const integration = data.integrations;
  const pill = $("#sync-pill");
  pill.innerHTML = `<span></span>${integration.enabled ? "Composio connected" : "Local mode"}`;
  pill.classList.toggle("connected", integration.enabled);

  const max = Math.max(...Object.keys(categories).map((key) => data.emissions[key]), 0.01);
  $("#emission-bars").innerHTML = Object.entries(categories).map(([key, label]) => `
    <div><div class="bar-label"><span>${label}</span><span>${format(data.emissions[key])} t</span></div>
    <div class="bar-track"><i style="width:${data.emissions[key] / max * 100}%"></i></div></div>`).join("");

  const underway = data.actions.filter((a) => a.status === "in_progress").reduce((sum, a) => sum + a.reduction, 0);
  const focus = data.progress.potential_reduction ? Math.round(underway / data.progress.potential_reduction * 100) : 0;
  $("#focus-percent").textContent = `${focus}%`;
  $(".focus-ring").style.setProperty("--focus", `${focus}%`);
  $("#focus-list").innerHTML = data.actions.slice(0, 3).map((a) => `<div class="focus-item"><span>${a.title}</span><span>${format(a.reduction)} t</span></div>`).join("");
  renderActions();
}

function renderActions() {
  const actions = state.dashboard.actions.filter((a) => state.filter === "all" || a.status === state.filter);
  $("#actions-body").innerHTML = actions.map((a) => `
    <tr>
      <td><span class="category-dot"></span>${escapeHtml(a.title)}</td>
      <td class="impact">${format(a.reduction)} t</td>
      <td><span class="confidence"><i style="--confidence:${a.confidence}%"></i>${a.confidence}%</span></td>
      <td>${escapeHtml(a.owner)}</td><td>${a.deadline || "—"}</td>
      <td><select class="status-select" data-id="${a.id}"><option value="planned" ${a.status === "planned" ? "selected" : ""}>Planned</option><option value="in_progress" ${a.status === "in_progress" ? "selected" : ""}>In progress</option><option value="done" ${a.status === "done" ? "selected" : ""}>Done</option></select></td>
    </tr>`).join("") || `<tr><td colspan="6">No actions match this filter.</td></tr>`;
  document.querySelectorAll(".status-select").forEach((select) => select.addEventListener("change", updateStatus));
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

async function updateStatus(event) {
  try {
    await api(`/api/actions/${event.target.dataset.id}`, { method: "PATCH", body: JSON.stringify({ status: event.target.value }) });
    await loadDashboard(); toast("Action updated");
  } catch (error) { toast(error.message); }
}

async function loadDashboard() {
  try { renderDashboard(await api("/api/dashboard")); }
  catch (error) { toast(error.message); }
}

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

loadDashboard();
