const state = {
  templates: [],
  proxies: [],
  accounts: [],
  webUsers: [],
  currentExtractTask: null,
  currentDmTask: null,
  taskPoller: null,
  currentUser: null,
};

const tabMeta = {
  dashboard: ["대시보드", "현재 데이터와 작업 상태를 한눈에 확인하세요."],
  accounts: ["계정 관리", "인스타 계정 추가와 로그인 상태 관리를 처리합니다."],
  extract: ["DB 추출", "기존 로직을 재사용해 백그라운드 추출 작업을 실행합니다."],
  users: ["DB 관리", "수집된 사용자 목록을 검색하고 정리합니다."],
  dm: ["DM 발송", "선택한 계정 1개로 보수적 속도의 DM 작업을 시작합니다."],
  history: ["발송 이력", "성공/실패 이력을 빠르게 조회합니다."],
  settings: ["설정", "템플릿, 프록시, 사내 사용자 관리를 설정합니다."],
};

function qs(selector) {
  return document.querySelector(selector);
}

function qsa(selector) {
  return [...document.querySelectorAll(selector)];
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...options,
  });

  const contentType = response.headers.get("Content-Type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : { ok: response.ok, data: await response.text() };

  if (!response.ok || !payload.ok) {
    const error = new Error(payload.error || "요청에 실패했습니다.");
    error.status = response.status;
    throw error;
  }

  return payload.data;
}

function showToast(message) {
  const toast = qs("#toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.add("hidden"), 2600);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function switchTab(tab) {
  qsa(".nav-link").forEach((button) => {
    if (button.classList.contains("hidden-by-role")) return;
    button.classList.toggle("active", button.dataset.tab === tab);
  });
  qsa(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tab}`);
  });
  qs("#page-title").textContent = tabMeta[tab][0];
  qs("#page-subtitle").textContent = tabMeta[tab][1];
}

function renderTable(columns, rows, options = {}) {
  const head = columns.map((item) => `<th>${item}</th>`).join("");
  const body = rows.length
    ? rows.map((row) => `<tr>${row.map((cell) => `<td>${cell ?? ""}</td>`).join("")}</tr>`).join("")
    : `<tr><td colspan="${columns.length}" class="empty">${options.emptyMessage || "데이터가 없습니다."}</td></tr>`;
  return `<div class="table-shell"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function setProgress(barSelector, current, total) {
  const bar = qs(barSelector);
  const ratio = total ? Math.min((current / total) * 100, 100) : 0;
  bar.style.width = `${ratio}%`;
}

function applyRoleVisibility() {
  const isAdmin = state.currentUser?.role === "admin";
  const adminTabs = new Set(["accounts", "settings"]);
  qsa(".nav-link").forEach((button) => {
    const hidden = !isAdmin && adminTabs.has(button.dataset.tab);
    button.classList.toggle("hidden-by-role", hidden);
  });
  if (!isAdmin && ["accounts", "settings"].includes(getActiveTab())) {
    switchTab("dashboard");
  }
}

function getActiveTab() {
  return qsa(".nav-link").find((item) => item.classList.contains("active"))?.dataset.tab || "dashboard";
}

function setAuthenticated(user) {
  state.currentUser = user;
  document.body.classList.toggle("auth-required", !user);
  qs("#current-user-name").textContent = user?.display_name || "-";
  qs("#current-user-role").textContent = user ? `${user.role} · ${user.username}` : "-";
  applyRoleVisibility();
}

async function loadSession() {
  try {
    const data = await api("/api/auth/me");
    setAuthenticated(data.user);
    return true;
  } catch (error) {
    if (error.status === 401) {
      setAuthenticated(null);
      return false;
    }
    throw error;
  }
}

async function loadOverview() {
  const data = await api("/api/overview");
  const cards = [
    ["계정", data.accounts],
    ["활성 계정", data.active_accounts],
    ["수집 사용자", data.users],
    ["템플릿", data.templates],
    ["프록시", data.proxies],
    ["발송 이력", data.history],
    ["웹 사용자", data.web_users],
  ];
  qs("#overview-cards").innerHTML = cards
    .map(([label, value]) => `<div class="stat-card"><span>${label}</span><strong>${value}</strong></div>`)
    .join("");
}

async function loadAccounts() {
  state.accounts = await api("/api/accounts");
  const isAdmin = state.currentUser?.role === "admin";
  const rows = state.accounts.map((account) => [
    account.id,
    escapeHtml(account.username),
    account.daily_limit,
    account.proxy_id || "-",
    `<span class="pill ${account.status}">${account.status}</span>`,
    account.session_data ? "있음" : "-",
    isAdmin
      ? `<div class="button-stack">
          <button class="ghost-button mini" data-account-login="${account.id}">로그인</button>
          <button class="ghost-button mini" data-account-logout="${account.id}">로그아웃</button>
          <button class="danger-button mini" data-account-delete="${account.id}">삭제</button>
        </div>`
      : "-",
  ]);
  qs("#accounts-table").innerHTML = renderTable(
    ["ID", "아이디", "일일 한도", "프록시", "상태", "세션", "작업"],
    rows,
    { emptyMessage: "등록된 계정이 없습니다." }
  );

  const activeOptions = state.accounts
    .filter((item) => item.status === "active")
    .map((item) => `<option value="${item.id}">${escapeHtml(item.username)} (${item.daily_limit}/일)</option>`)
    .join("");
  const accountSelectHtml = activeOptions || `<option value="">로그인된 계정 없음</option>`;
  qs("#extract-account-select").innerHTML = accountSelectHtml;
  qs("#dm-account-select").innerHTML = accountSelectHtml;
}

async function loadProxies() {
  state.proxies = await api("/api/proxies");
  const options = ['<option value="">프록시 없음</option>']
    .concat(state.proxies.map((proxy) => `<option value="${proxy.id}">${escapeHtml(proxy.host)}:${proxy.port}</option>`));
  qs("#account-proxy-select").innerHTML = options.join("");
  const isAdmin = state.currentUser?.role === "admin";
  const rows = state.proxies.map((proxy) => [
    proxy.id,
    escapeHtml(proxy.host),
    proxy.port,
    proxy.protocol,
    proxy.username ? "있음" : "없음",
    isAdmin ? `<button class="danger-button mini" data-proxy-delete="${proxy.id}">삭제</button>` : "-",
  ]);
  qs("#proxies-table").innerHTML = renderTable(
    ["ID", "호스트", "포트", "프로토콜", "인증", "작업"],
    rows,
    { emptyMessage: "등록된 프록시가 없습니다." }
  );
}

async function loadTemplates() {
  state.templates = await api("/api/templates");
  const isAdmin = state.currentUser?.role === "admin";
  const rows = state.templates.map((template) => [
    template.id,
    escapeHtml(template.name),
    escapeHtml(template.content.slice(0, 80)),
    isAdmin ? `<button class="ghost-button mini" data-template-edit="${template.id}">편집</button>` : "-",
  ]);
  qs("#templates-table").innerHTML = renderTable(
    ["ID", "이름", "내용", "작업"],
    rows,
    { emptyMessage: "등록된 템플릿이 없습니다." }
  );

  const options = state.templates.length
    ? state.templates.map((template) => `<option value="${template.id}">${escapeHtml(template.name)}</option>`).join("")
    : `<option value="">템플릿 없음</option>`;
  qs("#dm-template-select").innerHTML = options;
  updateTemplatePreview();
}

async function loadWebUsers() {
  if (state.currentUser?.role !== "admin") {
    qs("#web-users-table").innerHTML = renderTable(["안내"], [["관리자만 접근 가능합니다."]]);
    return;
  }
  state.webUsers = await api("/api/admin/users");
  const rows = state.webUsers.map((user) => [
    user.id,
    escapeHtml(user.username),
    escapeHtml(user.display_name || ""),
    user.role,
    user.is_active ? "활성" : "비활성",
    `<button class="ghost-button mini" data-web-user-edit="${user.id}">편집</button>`,
  ]);
  qs("#web-users-table").innerHTML = renderTable(
    ["ID", "아이디", "표시 이름", "권한", "상태", "작업"],
    rows,
    { emptyMessage: "등록된 웹 사용자가 없습니다." }
  );
}

async function loadUsers() {
  const search = encodeURIComponent(qs("#users-search").value.trim());
  const notSent = qs("#users-not-sent").checked ? "1" : "0";
  const data = await api(`/api/users?search=${search}&not_sent=${notSent}&limit=500`);
  const rows = data.items.map((user) => [
    state.currentUser?.role === "admin" ? `<input type="checkbox" data-user-id="${user.id}">` : "-",
    escapeHtml(user.instagram_id),
    escapeHtml(user.nickname || ""),
    user.followers ?? 0,
    user.following ?? 0,
    user.post_count ?? 0,
    escapeHtml(user.category || ""),
    user.is_private ? "비공개" : "공개",
    escapeHtml(user.source_keyword || ""),
    escapeHtml((user.collected_at || "").slice(0, 16)),
  ]);
  qs("#users-table").innerHTML = renderTable(
    ["", "아이디", "닉네임", "팔로워", "팔로잉", "게시물", "카테고리", "공개 여부", "키워드", "수집일시"],
    rows,
    { emptyMessage: "조건에 맞는 사용자가 없습니다." }
  );
  qs("#users-count").textContent = `총 ${data.total}명 중 ${data.items.length}명 표시`;
}

async function loadHistory() {
  const search = encodeURIComponent(qs("#history-search").value.trim());
  const status = qs("#history-status").value;
  const items = await api(`/api/history?search=${search}&status=${status}`);
  const rows = items.map((item) => [
    escapeHtml(item.instagram_id || ""),
    escapeHtml(item.account_name || "-"),
    escapeHtml(item.template_name || "-"),
    `<span class="pill ${item.status}">${item.status}</span>`,
    escapeHtml((item.sent_at || "").slice(0, 16)),
    escapeHtml(item.error_msg || ""),
  ]);
  qs("#history-table").innerHTML = renderTable(
    ["아이디", "발송 계정", "템플릿", "상태", "발송일시", "오류 메시지"],
    rows,
    { emptyMessage: "표시할 발송 이력이 없습니다." }
  );
}

async function loadTasks() {
  const tasks = await api("/api/tasks");
  if (!tasks.length) {
    qs("#task-monitor").classList.add("empty");
    qs("#task-monitor").textContent = "실행 중인 작업이 없습니다.";
    return;
  }
  qs("#task-monitor").classList.remove("empty");
  qs("#task-monitor").innerHTML = tasks
    .map((task) => `
      <div class="task-item">
        <strong>${task.kind === "extract" ? "DB 추출" : "DM 발송"} · ${task.status}</strong>
        <span>${escapeHtml(task.message || "-")}</span>
        <span>진행: ${task.progress.current}/${task.progress.total || 0}</span>
      </div>
    `)
    .join("");
}

function updateTemplatePreview() {
  const templateId = Number(qs("#dm-template-select").value || 0);
  const template = state.templates.find((item) => item.id === templateId);
  if (!template) {
    qs("#dm-template-preview").textContent = "템플릿을 선택하면 미리보기가 표시됩니다.";
    return;
  }
  qs("#dm-template-preview").textContent = template.content
    .replaceAll("{username}", "@example_user")
    .replaceAll("{nickname}", "홍길동");
}

async function monitorTask(taskId, type) {
  const data = await api(`/api/tasks/${taskId}`);
  const statusSelector = type === "extract" ? "#extract-task-status" : "#dm-task-status";
  const logSelector = type === "extract" ? "#extract-log" : "#dm-log";
  const barSelector = type === "extract" ? "#extract-progress-bar" : "#dm-progress-bar";
  qs(statusSelector).textContent = `${data.status} · ${data.message || ""}`;
  qs(logSelector).textContent = data.logs.join("\n");
  setProgress(barSelector, data.progress.current, data.progress.total);

  if (data.status === "completed" || data.status === "failed") {
    if (type === "extract") state.currentExtractTask = null;
    if (type === "dm") state.currentDmTask = null;
    showToast(type === "extract" ? "추출 작업이 끝났습니다." : "DM 작업이 끝났습니다.");
    await Promise.all([loadOverview(), loadUsers(), loadHistory(), loadAccounts(), loadTasks()]);
  }
}

function ensureTaskPolling() {
  if (state.taskPoller) return;
  state.taskPoller = setInterval(async () => {
    try {
      if (!state.currentUser) return;
      if (state.currentExtractTask) await monitorTask(state.currentExtractTask, "extract");
      if (state.currentDmTask) await monitorTask(state.currentDmTask, "dm");
      if (!state.currentExtractTask && !state.currentDmTask) await loadTasks();
    } catch (error) {
      if (error.status === 401) {
        setAuthenticated(null);
      }
    }
  }, 1500);
}

async function handleAccountActions(event) {
  const loginId = event.target.dataset.accountLogin;
  const logoutId = event.target.dataset.accountLogout;
  const deleteId = event.target.dataset.accountDelete;
  if (loginId) {
    await api(`/api/accounts/${loginId}/login`, { method: "POST", body: "{}" });
    showToast("로그인 요청을 처리했습니다.");
    return Promise.all([loadAccounts(), loadOverview()]);
  }
  if (logoutId) {
    await api(`/api/accounts/${logoutId}/logout`, { method: "POST", body: "{}" });
    showToast("로그아웃했습니다.");
    return Promise.all([loadAccounts(), loadOverview()]);
  }
  if (deleteId) {
    if (!confirm("이 계정을 삭제할까요?")) return;
    await api(`/api/accounts/${deleteId}`, { method: "DELETE", body: "{}" });
    showToast("계정을 삭제했습니다.");
    return Promise.all([loadAccounts(), loadOverview()]);
  }
}

async function handleProxyActions(event) {
  const deleteId = event.target.dataset.proxyDelete;
  if (!deleteId) return;
  if (!confirm("이 프록시를 삭제할까요?")) return;
  await api(`/api/proxies/${deleteId}`, { method: "DELETE", body: "{}" });
  showToast("프록시를 삭제했습니다.");
  await loadProxies();
}

function fillTemplateForm(id) {
  const template = state.templates.find((item) => item.id === id);
  if (!template) return;
  const form = qs("#template-form");
  form.elements.namedItem("id").value = template.id;
  form.elements.namedItem("name").value = template.name;
  form.elements.namedItem("content").value = template.content;
}

function fillWebUserForm(id) {
  const user = state.webUsers.find((item) => item.id === id);
  if (!user) return;
  const form = qs("#web-user-form");
  form.elements.namedItem("id").value = user.id;
  form.elements.namedItem("username").value = user.username;
  form.elements.namedItem("display_name").value = user.display_name || "";
  form.elements.namedItem("role").value = user.role;
  form.elements.namedItem("is_active").value = String(Boolean(user.is_active));
  form.elements.namedItem("password").value = "";
}

async function loadAllData() {
  await Promise.all([
    loadOverview(),
    loadAccounts(),
    loadProxies(),
    loadTemplates(),
    loadUsers(),
    loadHistory(),
    loadTasks(),
    loadWebUsers(),
  ]);
}

function resetAuthForms() {
  qs("#login-form").reset();
  qs("#change-password-form").reset();
  qs("#web-user-form").reset();
}

async function bootstrap() {
  document.body.classList.add("auth-required");
  qsa(".nav-link").forEach((button) => {
    button.addEventListener("click", () => switchTab(button.dataset.tab));
  });

  qs("#login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    const data = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setAuthenticated(data.user);
    resetAuthForms();
    await loadAllData();
    ensureTaskPolling();
    switchTab("dashboard");
    showToast("로그인되었습니다.");
  });

  qs("#logout-button").addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST", body: "{}" });
    setAuthenticated(null);
    resetAuthForms();
    showToast("로그아웃했습니다.");
  });

  qs("#refresh-all").addEventListener("click", async () => {
    await loadAllData();
    showToast("데이터를 새로고침했습니다.");
  });

  qs("#account-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    await api("/api/accounts", {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(form.entries())),
    });
    event.target.reset();
    event.target.daily_limit.value = 10;
    showToast("계정을 저장했습니다.");
    await Promise.all([loadAccounts(), loadOverview()]);
  });
  qs("#accounts-table").addEventListener("click", (event) => {
    handleAccountActions(event).catch((error) => showToast(error.message));
  });

  qs("#extract-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    const result = await api("/api/extract/start", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.currentExtractTask = result.task_id;
    qs("#extract-log").textContent = "";
    qs("#extract-task-status").textContent = "작업을 시작했습니다.";
    showToast("추출 작업을 시작했습니다.");
    ensureTaskPolling();
  });

  qs("#users-refresh").addEventListener("click", () => loadUsers().catch((error) => showToast(error.message)));
  qs("#delete-users").addEventListener("click", async () => {
    const ids = qsa("[data-user-id]:checked").map((node) => Number(node.dataset.userId));
    if (!ids.length) {
      showToast("삭제할 사용자를 선택해주세요.");
      return;
    }
    if (!confirm(`${ids.length}명을 삭제할까요?`)) return;
    await api("/api/users", {
      method: "DELETE",
      body: JSON.stringify({ ids }),
    });
    showToast("선택한 사용자를 삭제했습니다.");
    await Promise.all([loadUsers(), loadOverview()]);
  });

  qs("#dm-template-select").addEventListener("change", updateTemplatePreview);
  qs("#dm-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    payload.skip_sent = qs('#dm-form input[name="skip_sent"]').checked;
    const result = await api("/api/dm/start", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.currentDmTask = result.task_id;
    qs("#dm-log").textContent = "";
    qs("#dm-task-status").textContent = "작업을 시작했습니다.";
    showToast("DM 작업을 시작했습니다.");
    ensureTaskPolling();
  });

  qs("#history-refresh").addEventListener("click", () => loadHistory().catch((error) => showToast(error.message)));

  qs("#template-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    await api("/api/templates", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    showToast("템플릿을 저장했습니다.");
    event.target.reset();
    await Promise.all([loadTemplates(), loadOverview()]);
  });
  qs("#template-reset").addEventListener("click", () => qs("#template-form").reset());
  qs("#template-delete").addEventListener("click", async () => {
    const id = qs("#template-form input[name='id']").value;
    if (!id) {
      showToast("삭제할 템플릿을 먼저 선택해주세요.");
      return;
    }
    if (!confirm("이 템플릿을 삭제할까요?")) return;
    await api(`/api/templates/${id}`, { method: "DELETE", body: "{}" });
    qs("#template-form").reset();
    showToast("템플릿을 삭제했습니다.");
    await Promise.all([loadTemplates(), loadOverview()]);
  });
  qs("#templates-table").addEventListener("click", (event) => {
    const editId = event.target.dataset.templateEdit;
    if (editId) fillTemplateForm(Number(editId));
  });

  qs("#proxy-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    await api("/api/proxies", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    event.target.reset();
    event.target.port.value = 8080;
    event.target.protocol.value = "http";
    showToast("프록시를 추가했습니다.");
    await Promise.all([loadProxies(), loadOverview()]);
  });
  qs("#proxies-table").addEventListener("click", (event) => {
    handleProxyActions(event).catch((error) => showToast(error.message));
  });

  qs("#web-user-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    await api("/api/admin/users", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    event.target.reset();
    showToast("웹 사용자를 저장했습니다.");
    await Promise.all([loadWebUsers(), loadOverview()]);
  });
  qs("#web-users-table").addEventListener("click", (event) => {
    const editId = event.target.dataset.webUserEdit;
    if (editId) fillWebUserForm(Number(editId));
  });
  qs("#web-user-reset").addEventListener("click", () => qs("#web-user-form").reset());
  qs("#web-user-delete").addEventListener("click", async () => {
    const id = qs("#web-user-form input[name='id']").value;
    if (!id) {
      showToast("삭제할 웹 사용자를 먼저 선택해주세요.");
      return;
    }
    if (!confirm("이 웹 사용자를 삭제할까요?")) return;
    await api(`/api/admin/users/${id}`, { method: "DELETE", body: "{}" });
    qs("#web-user-form").reset();
    showToast("웹 사용자를 삭제했습니다.");
    await Promise.all([loadWebUsers(), loadOverview()]);
  });

  qs("#change-password-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.target).entries());
    await api("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    event.target.reset();
    showToast("비밀번호를 변경했습니다.");
  });

  try {
    const ok = await loadSession();
    if (ok) {
      await loadAllData();
      ensureTaskPolling();
    }
  } catch (error) {
    console.error(error);
    showToast(error.message);
  }
}

bootstrap().catch((error) => {
  console.error(error);
  showToast(error.message);
});
