/**
 * AI IT Support Agent — Frontend Application Logic (Phase 5B)
 * ==========================================================
 * Responsibilities:
 *  1. Send user messages to POST /api/chat with session_id
 *  2. Render rich AI responses:
 *     - Category & confidence pills
 *     - Follow-up prompts & badges
 *     - Knowledge-base RAG sources
 *     - Resolution success indicators
 *     - Interactive escalation panels & support tickets
 *  3. Manage in-browser session storage (sessionStorage)
 *  4. Ticket details modal & ticket listing drawer (GET /api/tickets)
 *  5. Health check polling & graceful error handling
 */

/* ── 1. Configuration & Constants ────────────────────────── */
const API_BASE         = window.APP_CONFIG?.API_BASE || "http://127.0.0.1:8000";
const CHAT_ENDPOINT    = `${API_BASE}/api/chat`;
const HEALTH_ENDPOINT  = `${API_BASE}/api/health`;
const TICKETS_ENDPOINT = `${API_BASE}/api/tickets`;
const CHAT_TIMEOUT_MS  = 240_000; // 240s timeout for local LLM generation
const SESSION_KEY      = "it_support_session_id";

/* ── 2. DOM References ───────────────────────────────────── */
const chatContainer     = document.getElementById("chatContainer");
const messagesList      = document.getElementById("messagesList");
const emptyState        = document.getElementById("emptyState");
const userInput         = document.getElementById("userInput");
const sendBtn           = document.getElementById("sendBtn");
const statusBadge       = document.getElementById("statusBadge");
const statusDot         = document.getElementById("statusDot");
const statusLabel       = document.getElementById("statusLabel");
const newChatBtn        = document.getElementById("newChatBtn");
const ticketsBtn        = document.getElementById("ticketsBtn");

// Ticket Details Modal
const ticketModal       = document.getElementById("ticketModal");
const modalCloseBtn     = document.getElementById("modalCloseBtn");
const modalDoneBtn      = document.getElementById("modalDoneBtn");
const modalCopyIdBtn    = document.getElementById("modalCopyIdBtn");
const modalTicketId     = document.getElementById("modalTicketId");
const modalStatus       = document.getElementById("modalStatus");
const modalCategory     = document.getElementById("modalCategory");
const modalCreatedAt    = document.getElementById("modalCreatedAt");
const modalDescription  = document.getElementById("modalDescription");
const modalAttemptsList = document.getElementById("modalAttemptsList");
const modalSummary      = document.getElementById("modalSummary");
const modalEscalationReason = document.getElementById("modalEscalationReason");
const modalPriorityBadge = document.getElementById("modalPriorityBadge");

// Tickets List Modal
const ticketsListModal    = document.getElementById("ticketsListModal");
const ticketsListCloseBtn = document.getElementById("ticketsListCloseBtn");
const ticketsListDoneBtn  = document.getElementById("ticketsListDoneBtn");
const ticketsContainer    = document.getElementById("ticketsContainer");

/* ── 3. Application State ────────────────────────────────── */
let isWaitingForReply = false;

/* ==========================================================
   Session Management
   ========================================================== */

function getSessionId() {
  let sId = sessionStorage.getItem(SESSION_KEY);
  if (!sId) {
    sId = "session_" + Math.random().toString(36).substring(2, 10) + "_" + Date.now();
    sessionStorage.setItem(SESSION_KEY, sId);
  }
  return sId;
}

function clearSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

/* ==========================================================
   Health Check
   ========================================================== */

async function checkHealth() {
  try {
    const res = await fetch(HEALTH_ENDPOINT, { signal: AbortSignal.timeout(4000) });
    if (res.ok) {
      setStatus("online", "Online");
    } else {
      setStatus("offline", "Degraded");
    }
  } catch {
    setStatus("offline", "Offline");
  }
}

function setStatus(state, label) {
  statusBadge.className = `status-badge ${state}`;
  statusLabel.textContent = label;
}

checkHealth();
setInterval(checkHealth, 10_000);

/* ==========================================================
   Suggestion Chips & New Conversation
   ========================================================== */

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const query = chip.dataset.query;
    if (query) {
      userInput.value = query;
      autoResize(userInput);
      updateSendButton();
      sendMessage();
    }
  });
});

newChatBtn.addEventListener("click", () => {
  clearSession();
  messagesList.innerHTML = "";
  emptyState.style.display = "flex";
  userInput.value = "";
  autoResize(userInput);
  updateSendButton();
});

/* ==========================================================
   Input Handling
   ========================================================== */

function updateSendButton() {
  sendBtn.disabled = userInput.value.trim() === "" || isWaitingForReply;
}

function autoResize(el) {
  el.style.height = "auto";
  el.style.height = `${el.scrollHeight}px`;
}

userInput.addEventListener("input", () => {
  autoResize(userInput);
  updateSendButton();
});

userInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!sendBtn.disabled) sendMessage();
  }
});

sendBtn.addEventListener("click", () => {
  if (!sendBtn.disabled) sendMessage();
});

/* ==========================================================
   Core Chat Pipeline: Send Message
   ========================================================== */

async function sendMessage() {
  const text = userInput.value.trim();
  if (!text || isWaitingForReply) return;

  hideEmptyState();

  // Render user message bubble
  appendMessage("user", text);

  // Clear input
  userInput.value = "";
  autoResize(userInput);
  updateSendButton();

  // Show typing indicator
  const typingEl = appendTypingIndicator();
  isWaitingForReply = true;
  updateSendButton();

  const currentSessionId = getSessionId();

  // AbortController timeout (120s)
  const controller = new AbortController();
  const timeoutId = setTimeout(() => {
    controller.abort(new DOMException("Request timed out", "TimeoutError"));
  }, CHAT_TIMEOUT_MS);

  try {
    const res = await fetch(CHAT_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        session_id: currentSessionId,
      }),
      signal: controller.signal,
    });

    clearTimeout(timeoutId);
    typingEl.remove();

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      const detail  = errData.detail || `Server error (${res.status})`;
      appendMessage("ai", `⚠️ ${detail}`, { isError: true });
      return;
    }

    const data = await res.json();

    // Preserve session_id if backend updated it
    if (data.session_id) {
      sessionStorage.setItem(SESSION_KEY, data.session_id);
    }

    // Render full structured response
    renderAgentResponse(data);

  } catch (err) {
    clearTimeout(timeoutId);
    typingEl.remove();

    if (err.name === "TimeoutError" || (err.name === "AbortError" && controller.signal.aborted)) {
      appendMessage("ai", "⏱️ The request timed out. The backend may be slow or unreachable.", { isError: true });
    } else if (err.name === "TypeError") {
      appendMessage("ai", "🔌 Unable to connect to the IT Support Agent. Please make sure the backend server is running.", { isError: true });
    } else {
      appendMessage("ai", `❌ An unexpected error occurred: ${err.message}`, { isError: true });
    }
  } finally {
    clearTimeout(timeoutId);
    isWaitingForReply = false;
    updateSendButton();
    scrollToBottom();
  }
}

/* ==========================================================
   Message Rendering
   ========================================================== */

/**
 * Format markdown-like text safely with linebreaks and bold text.
 */
function formatText(text) {
  if (!text) return "";
  let clean = escapeHtml(text);

  // Bold **text**
  clean = clean.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  // Code `text`
  clean = clean.replace(/`([^`]+)`/g, "<code>$1</code>");
  // Bullet lists
  clean = clean.replace(/^[•\-\*]\s+(.*)$/gm, "<li>$1</li>");
  clean = clean.replace(/(<li>.*<\/li>)/s, "<ul>$1</ul>");
  // Linebreaks
  clean = clean.replace(/\n\n/g, "<br><br>").replace(/\n/g, "<br>");

  return clean;
}

/**
 * Render user message bubble.
 */
function appendMessage(role, text, options = {}) {
  const isUser   = role === "user";
  const avatarChar = isUser ? "U" : "AI";
  const timeStr    = formatTime(new Date());

  const msgEl = document.createElement("div");
  msgEl.className = `message ${role}`;
  msgEl.setAttribute("role", "article");

  msgEl.innerHTML = `
    <div class="msg-avatar" aria-hidden="true">${avatarChar}</div>
    <div class="msg-content-wrapper">
      <div class="msg-bubble${options.isError ? " error" : ""}">${formatText(text)}</div>
      <p class="msg-timestamp">${timeStr}</p>
    </div>
  `;

  messagesList.appendChild(msgEl);
  scrollToBottom();
  return msgEl;
}

/**
 * Render structured Agent response with metadata tags, sources, and escalation card.
 */
function renderAgentResponse(data) {
  const timeStr = formatTime(new Date());
  const msgEl = document.createElement("div");
  msgEl.className = "message ai";
  msgEl.setAttribute("role", "article");

  let tagsHtml = "";

  // 1. Category & Confidence Tag
  if (data.category && data.category !== "Unknown") {
    let confStr = "";
    if (typeof data.confidence === "number") {
      confStr = ` · ${Math.round(data.confidence * 100)}%`;
    }
    tagsHtml += `<span class="tag-pill category">📁 ${escapeHtml(data.category)}${confStr}</span>`;
  }

  // 2. Follow-Up Needed Tag
  if (data.needs_followup) {
    tagsHtml += `<span class="tag-pill followup">❓ Need more information</span>`;
  }

  // 3. Resolution Status Tag
  if (data.resolution_status === "RESOLVED") {
    tagsHtml += `<span class="tag-pill resolved">✓ Issue Resolved</span>`;
  }

  // 4. RAG Sources list
  let sourcesHtml = "";
  if (data.sources && data.sources.length > 0 && !data.escalation_recommended && !data.needs_followup) {
    const sourceItems = data.sources
      .map((s) => `<li class="source-item">${escapeHtml(s.source || s.title || "Knowledge Article")} ${s.section ? "› " + escapeHtml(s.section) : ""}</li>`)
      .join("");

    sourcesHtml = `
      <div class="sources-container">
        <button class="sources-toggle" onclick="toggleSources(this)" aria-expanded="false">
          <span>📚 Knowledge Base Sources (${data.sources.length})</span>
          <span>▾</span>
        </button>
        <ul class="sources-list" style="display: none;">
          ${sourceItems}
        </ul>
      </div>
    `;
  }

  // 5. Escalation Panel Card
  let escalationHtml = "";
  if (data.escalation_recommended || data.ticket_id) {
    const ticketId = data.ticket_id || "IT-2026-000001";
    const prio = data.ticket_priority || "HIGH";
    const status = data.ticket_status || "OPEN";
    const summary = data.escalation_summary || "Issue unresolved after troubleshooting attempts.";

    const prioClass = prio === "HIGH" ? "prio-high" : prio === "MEDIUM" ? "prio-med" : "prio-low";

    escalationHtml = `
      <div class="escalation-card">
        <div class="escalation-header">
          <span class="escalation-title">⚠️ IT Support Escalation</span>
        </div>
        <div class="escalation-grid">
          <div class="esc-col">
            <span class="esc-label">Ticket ID</span>
            <span class="esc-val font-mono">${escapeHtml(ticketId)}</span>
          </div>
          <div class="esc-col">
            <span class="esc-label">Priority</span>
            <span class="esc-val ${prioClass}">${escapeHtml(prio)}</span>
          </div>
          <div class="esc-col">
            <span class="esc-label">Status</span>
            <span class="esc-val">${escapeHtml(status)}</span>
          </div>
        </div>
        <p class="escalation-summary-text">${escapeHtml(summary)}</p>
        <button class="view-ticket-btn" onclick="openTicketModal('${escapeHtml(ticketId)}')">
          View Ticket Details →
        </button>
      </div>
    `;
  }

  msgEl.innerHTML = `
    <div class="msg-avatar" aria-hidden="true">AI</div>
    <div class="msg-content-wrapper">
      ${tagsHtml ? `<div class="msg-tag-bar">${tagsHtml}</div>` : ""}
      <div class="msg-bubble">${formatText(data.reply || "")}</div>
      ${sourcesHtml}
      ${escalationHtml}
      <p class="msg-timestamp">${timeStr}</p>
    </div>
  `;

  messagesList.appendChild(msgEl);
  scrollToBottom();
}

/**
 * Toggle RAG sources visibility.
 */
window.toggleSources = function(btn) {
  const list = btn.nextElementSibling;
  const isExpanded = list.style.display !== "none";
  list.style.display = isExpanded ? "none" : "flex";
  btn.setAttribute("aria-expanded", !isExpanded);
  btn.querySelector("span:last-child").textContent = isExpanded ? "▾" : "▴";
};

/**
 * Append animated typing indicator.
 */
function appendTypingIndicator() {
  const msgEl = document.createElement("div");
  msgEl.className = "message ai";
  msgEl.setAttribute("aria-label", "AI Support Agent is typing");
  msgEl.setAttribute("aria-live", "polite");

  msgEl.innerHTML = `
    <div class="msg-avatar" aria-hidden="true">AI</div>
    <div class="msg-content-wrapper">
      <div class="msg-bubble">
        <div class="typing-indicator" aria-hidden="true">
          <span class="typing-dot"></span>
          <span class="typing-dot"></span>
          <span class="typing-dot"></span>
        </div>
      </div>
    </div>
  `;

  messagesList.appendChild(msgEl);
  scrollToBottom();
  return msgEl;
}

/* ==========================================================
   Ticket Details Modal (GET /api/tickets/{ticket_id})
   ========================================================== */

window.openTicketModal = async function(ticketId) {
  // Set placeholders and show loading state
  modalTicketId.textContent = ticketId;
  modalStatus.textContent = "Loading ticket details...";
  modalCategory.textContent = "Loading...";
  modalCreatedAt.textContent = "Loading...";
  modalDescription.textContent = "Loading...";
  modalSummary.textContent = "Loading...";
  modalEscalationReason.textContent = "Loading...";
  modalPriorityBadge.textContent = "Loading...";
  modalAttemptsList.innerHTML = "<li>Loading...</li>";

  ticketModal.classList.add("open");

  try {
    const res = await fetch(`${TICKETS_ENDPOINT}/${ticketId}`);
    if (!res.ok) {
      modalStatus.textContent = "Error";
      modalDescription.textContent = "Unable to load ticket details. Please try again.";
      modalCategory.textContent = "--";
      modalCreatedAt.textContent = "--";
      modalSummary.textContent = "--";
      modalEscalationReason.textContent = "--";
      modalPriorityBadge.textContent = "--";
      modalAttemptsList.innerHTML = "<li>--</li>";
      return;
    }
    const ticket = await res.json();

    modalTicketId.textContent = ticket.ticket_id;
    modalStatus.textContent = ticket.status;
    modalCategory.textContent = ticket.category;
    modalCreatedAt.textContent = ticket.created_at ? new Date(ticket.created_at).toLocaleString() : "--";
    modalDescription.textContent = ticket.description || "--";
    modalSummary.textContent = ticket.conversation_summary || "--";
    modalEscalationReason.textContent = ticket.escalation_reason || "--";

    modalPriorityBadge.textContent = ticket.priority;
    modalPriorityBadge.style.color = ticket.priority === "HIGH" ? "var(--clr-prio-high)" : ticket.priority === "MEDIUM" ? "var(--clr-prio-med)" : "var(--clr-prio-low)";

    modalAttemptsList.innerHTML = "";
    if (ticket.troubleshooting_attempts && ticket.troubleshooting_attempts.length > 0) {
      ticket.troubleshooting_attempts.forEach((att) => {
        const li = document.createElement("li");
        li.textContent = att;
        modalAttemptsList.appendChild(li);
      });
    } else {
      const li = document.createElement("li");
      li.textContent = "None confirmed";
      modalAttemptsList.appendChild(li);
    }

    modalCopyIdBtn.onclick = () => {
      navigator.clipboard.writeText(ticket.ticket_id);
      modalCopyIdBtn.textContent = "Copied!";
      setTimeout(() => { modalCopyIdBtn.textContent = "Copy Ticket ID"; }, 2000);
    };
  } catch (err) {
    console.error("Error opening ticket modal:", err);
    modalStatus.textContent = "Error";
    modalDescription.textContent = "Unable to load ticket details. Please try again.";
    modalCategory.textContent = "--";
    modalCreatedAt.textContent = "--";
    modalSummary.textContent = "--";
    modalEscalationReason.textContent = "--";
    modalPriorityBadge.textContent = "--";
    modalAttemptsList.innerHTML = "<li>--</li>";
  }
};

modalCloseBtn.addEventListener("click", () => ticketModal.classList.remove("open"));
modalDoneBtn.addEventListener("click", () => ticketModal.classList.remove("open"));
ticketModal.addEventListener("click", (e) => {
  if (e.target === ticketModal) ticketModal.classList.remove("open");
});

/* ==========================================================
   Tickets Listing Modal (GET /api/tickets)
   ========================================================== */

ticketsBtn.addEventListener("click", async () => {
  try {
    const res = await fetch(TICKETS_ENDPOINT);
    if (!res.ok) {
      alert("Could not load tickets list.");
      return;
    }
    const tickets = await res.json();

    ticketsContainer.innerHTML = "";
    if (!tickets || tickets.length === 0) {
      ticketsContainer.innerHTML = `<p class="empty-tickets">No tickets created yet.</p>`;
    } else {
      tickets.forEach((t) => {
        const card = document.createElement("div");
        card.className = "ticket-list-card";
        const prioColor = t.priority === "HIGH" ? "var(--clr-prio-high)" : t.priority === "MEDIUM" ? "var(--clr-prio-med)" : "var(--clr-prio-low)";

        card.innerHTML = `
          <div class="ticket-card-left">
            <span class="ticket-card-id">${escapeHtml(t.ticket_id)}</span>
            <span class="ticket-card-title">${escapeHtml(t.title || t.category)}</span>
          </div>
          <div class="ticket-card-right">
            <span class="tag-pill" style="color: ${prioColor}">${escapeHtml(t.priority)}</span>
            <span class="tag-pill">${escapeHtml(t.status)}</span>
          </div>
        `;
        card.onclick = () => {
          ticketsListModal.classList.remove("open");
          openTicketModal(t.ticket_id);
        };
        ticketsContainer.appendChild(card);
      });
    }

    ticketsListModal.classList.add("open");
  } catch (err) {
    console.error("Error loading tickets list:", err);
  }
});

ticketsListCloseBtn.addEventListener("click", () => ticketsListModal.classList.remove("open"));
ticketsListDoneBtn.addEventListener("click", () => ticketsListModal.classList.remove("open"));
ticketsListModal.addEventListener("click", (e) => {
  if (e.target === ticketsListModal) ticketsListModal.classList.remove("open");
});

// Escape key to close modals
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    ticketModal.classList.remove("open");
    ticketsListModal.classList.remove("open");
  }
});

/* ==========================================================
   Utilities
   ========================================================== */

function hideEmptyState() {
  if (emptyState) {
    emptyState.style.display = "none";
  }
}

function scrollToBottom() {
  chatContainer.scrollTo({ top: chatContainer.scrollHeight, behavior: "smooth" });
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatTime(date) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

/* ==========================================================
   Dashboard & Analytics (Phase 6B & 6C)
   ========================================================== */

// DOM References
const navChatBtn = document.getElementById("navChatBtn");
const navDashboardBtn = document.getElementById("navDashboardBtn");
const dashboardContainer = document.getElementById("dashboardContainer");
const dbRefreshBtn = document.getElementById("dbRefreshBtn");
const dbErrorState = document.getElementById("dbErrorState");
const dbRetryBtn = document.getElementById("dbRetryBtn");
const dbEmptyState = document.getElementById("dbEmptyState");
const dbContentGrid = document.getElementById("dbContentGrid");
const dbTimestamp = document.getElementById("dbTimestamp");

const statTotal = document.getElementById("statTotal");
const statOpen = document.getElementById("statOpen");
const statInProgress = document.getElementById("statInProgress");
const statClosed = document.getElementById("statClosed");
const statHigh = document.getElementById("statHigh");
const statMedium = document.getElementById("statMedium");
const statLow = document.getElementById("statLow");

const distCategoriesList = document.getElementById("distCategoriesList");
const distPrioritiesList = document.getElementById("distPrioritiesList");
const distStatusesList = document.getElementById("distStatusesList");
const recentTicketsTableBody = document.getElementById("recentTicketsTableBody");

// Phase 6C Filter Elements
const filterCategory = document.getElementById("filterCategory");
const filterPriority = document.getElementById("filterPriority");
const filterStatus = document.getElementById("filterStatus");
const filterSearch = document.getElementById("filterSearch");
const dbClearFiltersBtn = document.getElementById("dbClearFiltersBtn");
const dbMatchCount = document.getElementById("dbMatchCount");

let globalTotalTicketsCount = 0;

// Navigation Handler
function switchView(view) {
  if (view === "chat") {
    chatContainer.style.display = "flex";
    const inputBar = document.querySelector(".input-bar");
    if (inputBar) inputBar.style.display = "block";
    dashboardContainer.style.display = "none";
    navChatBtn.classList.add("active");
    navChatBtn.setAttribute("aria-selected", "true");
    navDashboardBtn.classList.remove("active");
    navDashboardBtn.setAttribute("aria-selected", "false");
  } else if (view === "dashboard") {
    chatContainer.style.display = "none";
    const inputBar = document.querySelector(".input-bar");
    if (inputBar) inputBar.style.display = "none";
    dashboardContainer.style.display = "flex";
    navChatBtn.classList.remove("active");
    navChatBtn.setAttribute("aria-selected", "false");
    navDashboardBtn.classList.add("active");
    navDashboardBtn.setAttribute("aria-selected", "true");
    loadDashboardData();
  }
}

navChatBtn.addEventListener("click", () => switchView("chat"));
navDashboardBtn.addEventListener("click", () => switchView("dashboard"));

// Debounce helper
function debounce(func, wait) {
  let timeout;
  return function executedFunction(...args) {
    const later = () => {
      clearTimeout(timeout);
      func(...args);
    };
    clearTimeout(timeout);
    timeout = setTimeout(later, wait);
  };
}

// Check if any filter is active, update Clear button state
function updateClearFiltersBtnState() {
  if (!filterCategory || !filterPriority || !filterStatus || !filterSearch || !dbClearFiltersBtn) return;
  const cat = filterCategory.value;
  const prio = filterPriority.value;
  const status = filterStatus.value;
  const search = filterSearch.value.trim();
  
  dbClearFiltersBtn.disabled = (cat === "ALL" && prio === "ALL" && status === "ALL" && !search);
}

// Clear all filters
function clearTicketFilters() {
  if (filterCategory) filterCategory.value = "ALL";
  if (filterPriority) filterPriority.value = "ALL";
  if (filterStatus) filterStatus.value = "ALL";
  if (filterSearch) filterSearch.value = "";
  
  loadFilteredTickets();
}

// Fetch and render filtered tickets
async function loadFilteredTickets() {
  if (!filterCategory || !filterPriority || !filterStatus || !filterSearch) return;
  const cat = filterCategory.value;
  const prio = filterPriority.value;
  const status = filterStatus.value;
  const search = filterSearch.value.trim();
  
  updateClearFiltersBtnState();
  
  if (dbMatchCount) {
    dbMatchCount.textContent = "Loading tickets...";
  }
  
  const params = new URLSearchParams();
  params.append("limit", 10);
  if (cat !== "ALL") params.append("category", cat);
  if (prio !== "ALL") params.append("priority", prio);
  if (status !== "ALL") params.append("status", status);
  if (search) params.append("search", search);
  
  try {
    const res = await fetch(`${API_BASE}/api/dashboard/recent-tickets?${params.toString()}`);
    if (!res.ok) throw new Error("Failed to load filtered tickets");
    
    const data = await res.json();
    const tickets = data.tickets || [];
    const totalMatching = data.total_matching !== undefined ? data.total_matching : tickets.length;
    
    renderRecentTickets(tickets);
    
    // Update matching count label
    if (dbMatchCount) {
      if (cat === "ALL" && prio === "ALL" && status === "ALL" && !search) {
        dbMatchCount.textContent = `Showing ${tickets.length} of ${globalTotalTicketsCount} tickets`;
      } else {
        dbMatchCount.textContent = `${totalMatching} matching ticket${totalMatching === 1 ? "" : "s"} found`;
      }
    }
    
    // Handle empty state inside the table
    if (tickets.length === 0) {
      recentTicketsTableBody.innerHTML = `
        <tr>
          <td colspan="7" class="db-empty-filter-state">
            <p>No tickets match the selected filters.</p>
          </td>
        </tr>
      `;
    }
  } catch (err) {
    console.error("[DASHBOARD] Error loading filtered tickets:", err);
    if (dbMatchCount) {
      dbMatchCount.textContent = "Error loading tickets";
    }
    recentTicketsTableBody.innerHTML = `
      <tr>
        <td colspan="7" class="db-empty-filter-state">
          <p style="color: var(--clr-error);">Unable to load tickets. Please try again.</p>
        </td>
      </tr>
    `;
  }
}

// Populate Category dropdown dynamically
function renderCategoryFilter(categories) {
  if (!filterCategory) return;
  const currentVal = filterCategory.value;
  
  filterCategory.innerHTML = '<option value="ALL">All Categories</option>';
  Object.keys(categories).forEach(cat => {
    const option = document.createElement("option");
    option.value = cat;
    option.textContent = cat;
    filterCategory.appendChild(option);
  });
  
  if (currentVal && filterCategory.querySelector(`option[value="${currentVal}"]`)) {
    filterCategory.value = currentVal;
  } else {
    filterCategory.value = "ALL";
  }
}

// Metrics Loader
async function loadDashboardData() {
  dbTimestamp.textContent = "Loading stats...";
  dbErrorState.style.display = "none";
  dbEmptyState.style.display = "none";
  dbContentGrid.style.opacity = "0.5";
  dbRefreshBtn.disabled = true;

  try {
    const [statsRes, recentRes] = await Promise.all([
      fetch(`${API_BASE}/api/dashboard/stats`),
      fetch(`${API_BASE}/api/dashboard/recent-tickets?limit=10`)
    ]);

    if (!statsRes.ok || !recentRes.ok) {
      throw new Error("API responded with an error");
    }

    const stats = await statsRes.json();
    const recent = await recentRes.json();

    dbContentGrid.style.opacity = "1";
    dbRefreshBtn.disabled = false;
    
    globalTotalTicketsCount = stats.total_tickets;

    if (stats.total_tickets === 0) {
      dbEmptyState.style.display = "block";
      dbContentGrid.style.display = "none";
      renderStats(stats);
    } else {
      dbContentGrid.style.display = "block";
      renderStats(stats);
      renderCharts(stats);
      renderCategoryFilter(stats.categories || {});
      
      const tickets = recent.tickets || [];
      const totalMatching = recent.total_matching !== undefined ? recent.total_matching : tickets.length;
      renderRecentTickets(tickets);
      
      if (dbMatchCount) {
        dbMatchCount.textContent = `Showing ${tickets.length} of ${globalTotalTicketsCount} tickets`;
      }
      updateClearFiltersBtnState();
    }

    const now = new Date();
    dbTimestamp.textContent = "Last updated: " + now.toLocaleTimeString();

  } catch (err) {
    console.error("[DASHBOARD] Error loading data:", err);
    dbContentGrid.style.opacity = "1";
    dbRefreshBtn.disabled = false;
    dbContentGrid.style.display = "none";
    dbErrorState.style.display = "flex";
    dbTimestamp.textContent = "Error loading stats";
  }
}

// Stats Card Renderer
function renderStats(stats) {
  statTotal.textContent = stats.total_tickets;
  statOpen.textContent = stats.open_tickets;
  statInProgress.textContent = stats.in_progress_tickets;
  statClosed.textContent = stats.closed_tickets;
  statHigh.textContent = stats.high_priority;
  statMedium.textContent = stats.medium_priority;
  statLow.textContent = stats.low_priority;
}

// CSS Progress Bar Chart Renderer
function renderCharts(stats) {
  const total = stats.total_tickets || 1;

  // 1. Categories (Sorted count descending from API)
  distCategoriesList.innerHTML = "";
  const catEntries = Object.entries(stats.categories || {});
  if (catEntries.length === 0) {
    distCategoriesList.innerHTML = `<p class="empty-tickets">No categories found.</p>`;
  } else {
    catEntries.forEach(([cat, count]) => {
      const pct = Math.round((count / total) * 100);
      const group = document.createElement("div");
      group.className = "dist-bar-group";
      group.innerHTML = `
        <div class="dist-bar-header">
          <span class="dist-bar-label">${escapeHtml(cat)}</span>
          <span class="dist-bar-val">${count} (${pct}%)</span>
        </div>
        <div class="dist-bar-track">
          <div class="dist-bar-fill" style="width: ${pct}%"></div>
        </div>
      `;
      distCategoriesList.appendChild(group);
    });
  }

  // 2. Priorities
  distPrioritiesList.innerHTML = "";
  const priorityColors = { HIGH: "red", MEDIUM: "orange", LOW: "blue" };
  Object.entries(stats.priorities || {}).forEach(([prio, count]) => {
    const pct = Math.round((count / total) * 100);
    const colorClass = priorityColors[prio] || "gray";
    const group = document.createElement("div");
    group.className = "dist-bar-group";
    group.innerHTML = `
      <div class="dist-bar-header">
        <span class="dist-bar-label">${escapeHtml(prio)}</span>
        <span class="dist-bar-val">${count} (${pct}%)</span>
      </div>
      <div class="dist-bar-track">
        <div class="dist-bar-fill ${colorClass}" style="width: ${pct}%"></div>
      </div>
    `;
    distPrioritiesList.appendChild(group);
  });

  // 3. Statuses
  distStatusesList.innerHTML = "";
  const statusColors = { OPEN: "green", IN_PROGRESS: "orange", CLOSED: "gray" };
  Object.entries(stats.statuses || {}).forEach(([stat, count]) => {
    const pct = Math.round((count / total) * 100);
    const colorClass = statusColors[stat] || "gray";
    const group = document.createElement("div");
    group.className = "dist-bar-group";
    group.innerHTML = `
      <div class="dist-bar-header">
        <span class="dist-bar-label">${escapeHtml(stat.replace("_", " "))}</span>
        <span class="dist-bar-val">${count} (${pct}%)</span>
      </div>
      <div class="dist-bar-track">
        <div class="dist-bar-fill ${colorClass}" style="width: ${pct}%"></div>
      </div>
    `;
    distStatusesList.appendChild(group);
  });
}

// Recent Tickets Table Renderer
function renderRecentTickets(tickets) {
  recentTicketsTableBody.innerHTML = "";
  if (tickets.length === 0) {
    recentTicketsTableBody.innerHTML = `
      <tr>
        <td colspan="7" class="empty-tickets">No tickets displayed.</td>
      </tr>
    `;
    return;
  }

  tickets.forEach((t) => {
    const row = document.createElement("tr");

    // Format Date string nicely
    let dateStr = t.created_at;
    try {
      const d = new Date(t.created_at);
      dateStr = d.toLocaleDateString() + " " + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch (err) {}

    const prioClass = (t.priority || "").toLowerCase();
    const statusClass = (t.status || "").toLowerCase();

    row.innerHTML = `
      <td class="font-mono" style="font-weight: 600;">${escapeHtml(t.ticket_id)}</td>
      <td>${escapeHtml(t.category)}</td>
      <td style="max-width: 250px; overflow: hidden; text-overflow: ellipsis;">${escapeHtml(t.title || "--")}</td>
      <td><span class="prio-badge ${prioClass}">${escapeHtml(t.priority)}</span></td>
      <td>
        <span class="status-badge ${statusClass}">
          <span class="status-dot"></span>
          ${escapeHtml(t.status.replace("_", " "))}
        </span>
      </td>
      <td>${escapeHtml(dateStr)}</td>
      <td>
        <button class="btn-view" data-id="${escapeHtml(t.ticket_id)}">View</button>
      </td>
    `;

    row.querySelector(".btn-view").addEventListener("click", () => {
      if (typeof window.openTicketModal === "function") {
        window.openTicketModal(t.ticket_id);
      }
    });

    recentTicketsTableBody.appendChild(row);
  });
}

// Bind Actions
dbRefreshBtn.addEventListener("click", () => loadDashboardData());
dbRetryBtn.addEventListener("click", () => loadDashboardData());

// Filter Event Listeners
if (filterCategory) filterCategory.addEventListener("change", loadFilteredTickets);
if (filterPriority) filterPriority.addEventListener("change", loadFilteredTickets);
if (filterStatus) filterStatus.addEventListener("change", loadFilteredTickets);
if (filterSearch) filterSearch.addEventListener("input", debounce(loadFilteredTickets, 300));
if (dbClearFiltersBtn) dbClearFiltersBtn.addEventListener("click", clearTicketFilters);
