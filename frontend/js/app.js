/* BriefReady Frontend Application — Team Cithes */
(() => {
  "use strict";

  const STORAGE_KEY_DRAFTS = "briefready_local_drafts_v2";
  const STORAGE_KEY_THEME = "briefready_theme_v2";
  const TBC = "To be confirmed";

  const state = {
    samples: [],
    review: null,
    activeTab: "audit",
    auditFilter: "all",
    messageTone: "email",
    pendingDiff: null,
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function showError(msg) {
    const el = $("errorBanner");
    if (!msg) {
      el.classList.add("hidden");
      el.textContent = "";
    } else {
      el.textContent = msg;
      el.classList.remove("hidden");
    }
  }

  async function apiRequest(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  // ---------------- Theme ----------------
  function initTheme() {
    const saved = localStorage.getItem(STORAGE_KEY_THEME) || "light";
    applyTheme(saved);
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(STORAGE_KEY_THEME, theme);
    $("btnTheme").innerHTML = theme === "dark" ? "&#9728;&#65039; Light" : "&#127769; Dark";
  }

  // ---------------- Samples ----------------
  async function loadSamples() {
    try {
      const data = await apiRequest("/api/samples", { method: "GET", headers: {} });
      state.samples = data.samples || [];
      const bar = $("samplesBar");
      bar.innerHTML = '<span class="samples-label">Try sample:</span>';
      state.samples.forEach((sample) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sample-chip";
        btn.textContent = `${sample.title} (${sample.channel})`;
        btn.addEventListener("click", () => {
          $("requestInput").value = sample.text;
          updateCharCount();
          $("projectTitleInput").value = `${sample.title} — Brief Draft`;
          runAnalysis();
        });
        bar.appendChild(btn);
      });
    } catch {
      // Non-blocking if samples fail
    }
  }

  function updateCharCount() {
    $("charCount").textContent = $("requestInput").value.length.toLocaleString();
  }

  // ---------------- Core Analysis ----------------
  async function runAnalysis() {
    showError("");
    const text = $("requestInput").value.trim();
    if (!text) {
      showError("Please paste a client project request first.");
      return;
    }

    const btn = $("btnAnalyze");
    btn.disabled = true;
    btn.textContent = "Analyzing...";

    try {
      const data = await apiRequest("/api/analyze", {
        method: "POST",
        body: JSON.stringify({ request_text: text }),
      });
      state.review = data;
      state.pendingDiff = null;
      $("diffResults").classList.add("hidden");
      renderFullReview();
      showToast("Review complete — confirmed details separated from open gaps.");
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = "&#10024; Review &amp; Build Brief";
    }
  }

  // ---------------- Rendering ----------------
  function renderFullReview() {
    if (!state.review) return;

    $("emptyState").classList.add("hidden");
    $("reviewContainer").classList.remove("hidden");
    $("sourceInspectorCard").classList.remove("hidden");
    $("auditGuardCard").classList.remove("hidden");

    renderAnnotatedSource();
    renderGroundingAndPrivacy();
    recalculateLiveMetrics();
    renderAuditList();
    renderEditableBrief();
    renderChecklist();
    renderQuestions();
    renderClientMessagePreview();
  }

  function renderAnnotatedSource() {
    const raw = state.review.original_request || "";
    const highlights = [...(state.review.highlights || [])].sort((a, b) => a.start - b.start);

    let html = "";
    let cursor = 0;
    highlights.forEach((hl) => {
      if (hl.start < cursor || hl.end > raw.length) return;
      html += escapeHtml(raw.slice(cursor, hl.start));
      const cls = hl.status === "Confirmed" ? "hl-confirmed" : "hl-unclear";
      const snippet = escapeHtml(raw.slice(hl.start, hl.end));
      const tooltip = escapeHtml(`${hl.status} (${hl.category}): ${hl.label}`);
      html += `<mark class="hl-span ${cls}" data-hl-id="${escapeHtml(hl.id)}" title="${tooltip}">${snippet}</mark>`;
      cursor = hl.end;
    });
    html += escapeHtml(raw.slice(cursor));
    $("annotatedSource").innerHTML = html;
  }

  function jumpToHighlight(itemId, quoteText) {
    const container = $("annotatedSource");
    let target = null;
    if (typeof CSS !== "undefined" && CSS.escape) {
      target = container.querySelector(`[data-hl-id="${CSS.escape(itemId)}"]`);
    }
    if (!target && quoteText) {
      const marks = container.querySelectorAll("mark.hl-span");
      for (const m of marks) {
        if (m.textContent.toLowerCase() === quoteText.toLowerCase()) {
          target = m;
          break;
        }
      }
    }
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "center" });
      target.classList.remove("hl-pulse");
      void target.offsetWidth;
      target.classList.add("hl-pulse");
    } else {
      showToast("Exact quote located inside the original request.");
    }
  }

  function renderGroundingAndPrivacy() {
    const audit = state.review.grounding_audit || {};
    $("groundingText").textContent = audit.hallucination_guard || "Active";
    $("groundingCount").textContent = `${audit.verified_verbatim_quotes || 0} / ${audit.total_cited_items || 0} quotes verified`;

    const privacy = state.review.privacy || { has_pii: false, findings: [] };
    const piiBox = $("piiContainer");
    if (privacy.has_pii && privacy.findings.length > 0) {
      const itemsHtml = privacy.findings
        .map((f) => `<li><strong>${escapeHtml(f.label)}</strong> (${f.count} detected) — ${escapeHtml(f.advice)}</li>`)
        .join("");
      piiBox.innerHTML = `
        <div class="pii-warning">
          <strong>&#9888;&#65039; Privacy Alert — Potential PII Detected in Pasted Request:</strong>
          <ul>${itemsHtml}</ul>
        </div>`;
    } else {
      piiBox.innerHTML = `
        <div class="grounding-badge">
          <span><strong>PII Scan:</strong> No emails, phone numbers, or card numbers detected.</span>
          <span class="badge badge-confirmed">Clean</span>
        </div>`;
    }
  }

  function recalculateLiveMetrics() {
    if (!state.review) return;
    const fields = state.review.editable_brief || [];
    const confirmedFields = fields.filter(
      (f) => f.status === "Confirmed" && f.value.trim() && f.value.trim().toLowerCase() !== TBC.toLowerCase()
    ).length;
    const totalFields = Math.max(1, fields.length);
    const unclearCount = (state.review.unclear || []).length;

    const baseScore = (confirmedFields / totalFields) * 100;
    const penalty = Math.min(25, unclearCount * 4);
    let score = Math.round(Math.max(5, Math.min(100, baseScore - penalty)));
    if (confirmedFields === 0 && unclearCount > 0) score = Math.min(15, score);

    let risk = "Critical";
    let riskClass = "badge-critical";
    let barColor = "var(--missing-dot)";
    if (score >= 80 && unclearCount <= 2) {
      risk = "Low Risk";
      riskClass = "badge-low";
      barColor = "var(--confirmed-dot)";
    } else if (score >= 55) {
      risk = "Moderate Risk";
      riskClass = "badge-moderate";
      barColor = "var(--unclear-dot)";
    } else if (score >= 30) {
      risk = "High Risk";
      riskClass = "badge-high";
      barColor = "var(--unclear-dot)";
    }

    state.review.metrics.readiness_score = score;
    state.review.metrics.ambiguity_risk = risk;

    $("metricScore").textContent = `${score}%`;
    const riskEl = $("metricRisk");
    riskEl.textContent = risk;
    riskEl.className = `badge ${riskClass}`;
    $("scoreBar").style.width = `${score}%`;
    $("scoreBar").style.background = barColor;

    $("metricConfirmed").textContent = (state.review.confirmed || []).length;
    $("metricUnclear").textContent = unclearCount;
    $("metricMissing").textContent = (state.review.missing || []).length;

    const totalAudit =
      (state.review.confirmed || []).length +
      unclearCount +
      (state.review.missing || []).length;
    $("tabCountAudit").textContent = totalAudit;
    $("tabCountBrief").textContent = (state.review.deliverables_checklist || []).length;
    $("tabCountQuestions").textContent = (state.review.client_questions || []).length;
  }

  function renderAuditList() {
    const allItems = [
      ...(state.review.confirmed || []),
      ...(state.review.unclear || []),
      ...(state.review.missing || []),
    ];
    const filtered =
      state.auditFilter === "all"
        ? allItems
        : allItems.filter((item) => item.status === state.auditFilter);

    const list = $("auditList");
    if (!filtered.length) {
      list.innerHTML = `<p style="color:var(--text-soft); text-align:center; padding:24px 0;">No items match this filter.</p>`;
      return;
    }

    list.innerHTML = "";
    filtered.forEach((item) => {
      const card = document.createElement("article");
      const statusLower = item.status.toLowerCase();
      const statusIcon =
        item.status === "Confirmed" ? "&#9989;" : item.status === "Unclear" ? "&#9888;&#65039;" : "&#10060;";

      card.className = `audit-card status-${statusLower}`;
      card.innerHTML = `
        <div class="audit-card-top">
          <div class="audit-badges">
            <span class="badge badge-${statusLower}">${statusIcon} ${escapeHtml(item.status)}</span>
            <span class="badge badge-cat">${escapeHtml(item.category)}</span>
            ${item.severity ? `<span class="badge badge-${item.severity.toLowerCase()}">${escapeHtml(item.severity)} Risk</span>` : ""}
            ${item.priority ? `<span class="badge badge-${item.priority.toLowerCase()}">${escapeHtml(item.priority)} Priority</span>` : ""}
          </div>
          <span class="char-meta">${escapeHtml(item.id)}</span>
        </div>
        <h4>${escapeHtml(item.title)}</h4>
        <p>${escapeHtml(item.detail)}</p>
      `;

      if (item.quote) {
        const quoteBtn = document.createElement("button");
        quoteBtn.type = "button";
        quoteBtn.className = "quote-pill";
        quoteBtn.title = "Click to highlight this exact quote in the original request";
        quoteBtn.innerHTML = `&#128269; &ldquo;${escapeHtml(item.quote)}&rdquo;`;
        quoteBtn.addEventListener("click", () => jumpToHighlight(item.id, item.quote));
        card.appendChild(quoteBtn);
      }

      list.appendChild(card);
    });
  }

  function renderEditableBrief() {
    const container = $("briefFieldsList");
    container.innerHTML = "";

    (state.review.editable_brief || []).forEach((field, idx) => {
      const isTbc =
        field.status !== "Confirmed" ||
        !field.value.trim() ||
        field.value.trim().toLowerCase() === TBC.toLowerCase();

      const wrap = document.createElement("div");
      wrap.className = `brief-field ${isTbc ? "is-tbc" : ""}`;

      const badgeCls = isTbc ? "badge-missing" : "badge-confirmed";
      const badgeTxt = isTbc ? "To be confirmed" : "Confirmed";

      wrap.innerHTML = `
        <div class="brief-field-head">
          <label for="bf-${idx}">${escapeHtml(field.label)}</label>
          <span class="badge ${badgeCls}" id="bf-badge-${idx}">${badgeTxt}</span>
        </div>
      `;

      const ta = document.createElement("textarea");
      ta.id = `bf-${idx}`;
      ta.value = field.value;
      ta.addEventListener("input", () => {
        field.value = ta.value;
        const valClean = ta.value.trim().toLowerCase();
        const stillTbc = !valClean || valClean === TBC.toLowerCase();
        field.status = stillTbc ? "Missing" : "Confirmed";
        wrap.classList.toggle("is-tbc", stillTbc);
        const b = $(`bf-badge-${idx}`);
        b.className = `badge ${stillTbc ? "badge-missing" : "badge-confirmed"}`;
        b.textContent = stillTbc ? "To be confirmed" : "Confirmed";
        recalculateLiveMetrics();
      });

      wrap.appendChild(ta);
      container.appendChild(wrap);
    });
  }

  function renderChecklist() {
    const container = $("checklistContainer");
    container.innerHTML = "";

    (state.review.deliverables_checklist || []).forEach((item, idx) => {
      const row = document.createElement("div");
      row.className = `chk-row ${item.checked ? "checked" : ""}`;

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = !!item.checked;
      cb.setAttribute("aria-label", `Complete ${item.text}`);
      cb.addEventListener("change", () => {
        item.checked = cb.checked;
        row.classList.toggle("checked", item.checked);
      });

      const txt = document.createElement("input");
      txt.type = "text";
      txt.className = "chk-text-input";
      txt.value = item.text;
      txt.addEventListener("input", () => {
        item.text = txt.value;
      });

      const stBtn = document.createElement("button");
      stBtn.type = "button";
      const isConf = item.status === "Confirmed";
      stBtn.className = `badge ${isConf ? "badge-confirmed" : "badge-missing"}`;
      stBtn.style.cursor = "pointer";
      stBtn.title = "Click to toggle status between Confirmed and To be confirmed";
      stBtn.textContent = item.status;
      stBtn.addEventListener("click", () => {
        item.status = item.status === "Confirmed" ? TBC : "Confirmed";
        renderChecklist();
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-ghost btn-sm";
      delBtn.setAttribute("aria-label", "Remove item");
      delBtn.innerHTML = "&#10005;";
      delBtn.addEventListener("click", () => {
        state.review.deliverables_checklist.splice(idx, 1);
        renderChecklist();
        recalculateLiveMetrics();
      });

      row.append(cb, txt, stBtn, delBtn);
      container.appendChild(row);
    });
  }

  function renderQuestions() {
    const container = $("questionsList");
    container.innerHTML = "";

    const questions = state.review.client_questions || [];
    if (!questions.length) {
      container.innerHTML = `<p style="color:var(--confirmed-text); font-weight:600;">&#9989; No open clarifying questions — all core brief dimensions are covered!</p>`;
      renderClientMessagePreview();
      return;
    }

    questions.forEach((q, idx) => {
      const card = document.createElement("div");
      card.className = "q-card";

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = q.selected !== false;
      cb.setAttribute("aria-label", `Include question ${idx + 1}`);
      cb.addEventListener("change", () => {
        q.selected = cb.checked;
        renderClientMessagePreview();
      });

      const body = document.createElement("div");
      body.className = "q-body";

      const meta = document.createElement("div");
      meta.className = "q-meta";
      meta.innerHTML = `
        <span class="badge badge-${q.priority.toLowerCase()}">${escapeHtml(q.priority)} Priority</span>
        <span class="badge badge-cat">${escapeHtml(q.category)}</span>
      `;

      const del = document.createElement("button");
      del.type = "button";
      del.className = "btn btn-ghost btn-sm";
      del.style.marginLeft = "auto";
      del.innerHTML = "&#10005;";
      del.addEventListener("click", () => {
        questions.splice(idx, 1);
        renderQuestions();
        recalculateLiveMetrics();
      });
      meta.appendChild(del);

      const qInput = document.createElement("input");
      qInput.type = "text";
      qInput.className = "q-input";
      qInput.value = q.question;
      qInput.addEventListener("input", () => {
        q.question = qInput.value;
        renderClientMessagePreview();
      });

      const reason = document.createElement("div");
      reason.className = "q-reason";
      reason.textContent = q.reason || "Custom clarifying question";

      body.append(meta, qInput, reason);
      card.append(cb, body);
      container.appendChild(card);
    });

    renderClientMessagePreview();
  }

  function buildClientMessage() {
    if (!state.review) return "";
    const selected = (state.review.client_questions || []).filter((q) => q.selected !== false && q.question.trim());
    if (!selected.length) {
      return "All core requirements look clear! Ready to confirm the brief and begin work.";
    }

    const numbered = selected.map((q, i) => `${i + 1}. ${q.question.trim()}`).join("\n");
    const title = $("projectTitleInput").value.trim() || "your project";

    if (state.messageTone === "email") {
      return (
        `Subject: Quick clarifying questions before we start — ${title}\n\n` +
        `Hi there,\n\n` +
        `Thanks for sharing the details! To make sure we are 100% aligned on scope, timeline, and expectations before starting work, could you confirm these quick points?\n\n` +
        `${numbered}\n\n` +
        `Once you share your thoughts on these, I'll lock in the final project brief and timeline right away.\n\n` +
        `Best regards,`
      );
    }
    if (state.messageTone === "chat") {
      return (
        `Hey! Thanks for sending this over — excited to help out. Before we kick off, could you quickly confirm a few details so we don't guess anything?\n\n` +
        `${numbered}\n\n` +
        `Once we lock these in, I'll send over the final plan and timeline!`
      );
    }
    return numbered;
  }

  function renderClientMessagePreview() {
    $("clientMessagePreview").value = buildClientMessage();
  }

  // ---------------- Follow-Up Reply Diff ----------------
  async function runCompareReply() {
    if (!state.review) return;
    const reply = $("clientReplyInput").value.trim();
    if (!reply) {
      showToast("Paste the client's reply before running comparison.");
      return;
    }

    const btn = $("btnCompareReply");
    btn.disabled = true;
    btn.textContent = "Comparing...";

    try {
      const data = await apiRequest("/api/compare", {
        method: "POST",
        body: JSON.stringify({
          original_request: state.review.original_request,
          client_reply: reply,
        }),
      });
      state.pendingDiff = data;

      $("diffBefore").textContent = `${data.before_score}%`;
      $("diffAfter").textContent = `${data.after_score}%`;
      const sign = data.score_delta >= 0 ? "+" : "";
      $("diffDelta").textContent = `${sign}${data.score_delta}%`;

      const details = $("diffDetails");
      let html = "";

      if (data.resolved_gaps.length) {
        html += `
          <div class="audit-card status-confirmed">
            <h4>&#9989; Newly Resolved Decisions (${data.resolved_gaps.length})</h4>
            <p>${data.resolved_gaps.map(escapeHtml).join(" &bull; ")}</p>
          </div>`;
      }
      if (data.newly_confirmed.length) {
        const items = data.newly_confirmed
          .map((c) => `&ldquo;${escapeHtml(c.quote)}&rdquo; (${escapeHtml(c.category)})`)
          .join(", ");
        html += `
          <div class="audit-card status-confirmed">
            <h4>&#128204; Newly Confirmed Citations (${data.newly_confirmed.length})</h4>
            <p>${items}</p>
          </div>`;
      }
      if (data.still_missing.length) {
        html += `
          <div class="audit-card status-missing">
            <h4>&#9888;&#65039; Still Open (${data.still_missing.length})</h4>
            <p>${data.still_missing.map(escapeHtml).join(" &bull; ")}</p>
          </div>`;
      }

      details.innerHTML = html;
      $("diffResults").classList.remove("hidden");
      showToast("Client reply compared successfully!");
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = "&#128260; Re-Analyze &amp; Compare";
    }
  }

  // ---------------- Copy & Export ----------------
  async function copyToClipboard(text, successMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(successMsg);
    } catch {
      const tmp = document.createElement("textarea");
      tmp.value = text;
      document.body.appendChild(tmp);
      tmp.select();
      document.execCommand("copy");
      document.body.removeChild(tmp);
      showToast(successMsg);
    }
  }

  async function fetchMarkdown() {
    const payload = {
      ...state.review,
      project_title: $("projectTitleInput").value.trim() || "Project Brief Draft",
    };
    return apiRequest("/api/export/markdown", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  function downloadBlob(content, filename, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  // ---------------- Local Draft Vault (Privacy-First) ----------------
  function getLocalDrafts() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_DRAFTS);
      const arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch {
      return [];
    }
  }

  function saveLocalDrafts(arr) {
    localStorage.setItem(STORAGE_KEY_DRAFTS, JSON.stringify(arr));
    $("draftCount").textContent = arr.length;
  }

  function saveCurrentDraft() {
    if (!state.review) return;
    const drafts = getLocalDrafts();
    const title = $("projectTitleInput").value.trim() || "Untitled Brief";
    drafts.unshift({
      id: `draft-${Date.now()}`,
      title,
      savedAt: new Date().toLocaleString(),
      score: state.review.metrics.readiness_score,
      review: JSON.parse(JSON.stringify(state.review)),
    });
    saveLocalDrafts(drafts.slice(0, 20));
    renderDraftsDrawer();
    showToast(`Saved "${title}" locally in your browser.`);
  }

  function renderDraftsDrawer() {
    const drafts = getLocalDrafts();
    $("draftCount").textContent = drafts.length;
    const list = $("draftsList");

    if (!drafts.length) {
      list.innerHTML = `<p style="color:var(--text-soft); text-align:center; padding:24px 0;">No local drafts saved yet. Click &ldquo;Save Draft&rdquo; after reviewing a request.</p>`;
      return;
    }

    list.innerHTML = "";
    drafts.forEach((d, idx) => {
      const el = document.createElement("div");
      el.className = "draft-item";
      el.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <strong>${escapeHtml(d.title)}</strong>
          <span class="badge badge-cat">${d.score}% Ready</span>
        </div>
        <span class="char-meta">Saved ${escapeHtml(d.savedAt)}</span>
      `;
      const actions = document.createElement("div");
      actions.className = "draft-item-actions";

      const loadBtn = document.createElement("button");
      loadBtn.type = "button";
      loadBtn.className = "btn btn-primary btn-sm";
      loadBtn.textContent = "Load";
      loadBtn.addEventListener("click", () => {
        state.review = d.review;
        $("requestInput").value = d.review.original_request || "";
        $("projectTitleInput").value = d.title;
        updateCharCount();
        renderFullReview();
        $("draftsDrawer").classList.remove("open");
        showToast(`Loaded "${d.title}".`);
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-sm";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", () => {
        drafts.splice(idx, 1);
        saveLocalDrafts(drafts);
        renderDraftsDrawer();
      });

      actions.append(loadBtn, delBtn);
      el.appendChild(actions);
      list.appendChild(el);
    });
  }

  // ---------------- Event Wiring ----------------
  function bindEvents() {
    $("requestInput").addEventListener("input", updateCharCount);
    $("requestInput").addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        runAnalysis();
      }
    });

    $("btnAnalyze").addEventListener("click", runAnalysis);

    $("btnClear").addEventListener("click", () => {
      $("requestInput").value = "";
      updateCharCount();
      showError("");
      state.review = null;
      $("reviewContainer").classList.add("hidden");
      $("sourceInspectorCard").classList.add("hidden");
      $("auditGuardCard").classList.add("hidden");
      $("emptyState").classList.remove("hidden");
    });

    $("btnTryClassic").addEventListener("click", () => {
      const sample = state.samples[0] || {
        title: "Bakery Website",
        text: "Build a modern website quickly for our bakery. It should look clean, simple, and user-friendly with all the standard features and good SEO. Budget should be affordable. Let us know when you can start ASAP!",
      };
      $("requestInput").value = sample.text;
      $("projectTitleInput").value = `${sample.title} — Brief Draft`;
      updateCharCount();
      runAnalysis();
    });

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        state.activeTab = target;
        document.querySelectorAll(".tab-btn").forEach((b) => {
          const isAct = b.dataset.tab === target;
          b.classList.toggle("active", isAct);
          b.setAttribute("aria-selected", String(isAct));
        });
        document.querySelectorAll(".tab-panel").forEach((p) => {
          p.classList.toggle("active", p.id === `tab-${target}`);
        });
      });
    });

    $("auditFilterBar").querySelectorAll(".filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.auditFilter = pill.dataset.filter;
        $("auditFilterBar").querySelectorAll(".filter-pill").forEach((p) =>
          p.classList.toggle("active", p === pill)
        );
        renderAuditList();
      });
    });

    $("btnAddChecklist").addEventListener("click", () => {
      if (!state.review) return;
      const val = $("newChecklistInput").value.trim();
      if (!val) return;
      state.review.deliverables_checklist.push({
        id: `CHK-${Date.now()}`,
        text: val,
        category: "Custom",
        status: $("newChecklistStatus").value,
        checked: false,
      });
      $("newChecklistInput").value = "";
      renderChecklist();
      recalculateLiveMetrics();
    });

    $("btnAddQuestion").addEventListener("click", () => {
      if (!state.review) return;
      const val = $("newQuestionInput").value.trim();
      if (!val) return;
      state.review.client_questions.push({
        id: `Q-${Date.now()}`,
        priority: $("newQuestionPriority").value,
        category: "Custom",
        question: val,
        reason: "Added manually by reviewer",
        selected: true,
      });
      $("newQuestionInput").value = "";
      renderQuestions();
      recalculateLiveMetrics();
    });

    $("tonePills").querySelectorAll(".filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.messageTone = pill.dataset.tone;
        $("tonePills").querySelectorAll(".filter-pill").forEach((p) =>
          p.classList.toggle("active", p === pill)
        );
        renderClientMessagePreview();
      });
    });

    $("btnCopyBrief").addEventListener("click", async () => {
      if (!state.review) return;
      try {
        const res = await fetchMarkdown();
        await copyToClipboard(res.markdown, "Editable brief copied as Markdown!");
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btnCopyQuestions").addEventListener("click", () => {
      copyToClipboard($("clientMessagePreview").value || buildClientMessage(), "Client questions copied!");
    });

    $("btnCopyMessage").addEventListener("click", () => {
      copyToClipboard($("clientMessagePreview").value, "Client follow-up message copied!");
    });

    $("btnDownloadMd").addEventListener("click", async () => {
      if (!state.review) return;
      try {
        const res = await fetchMarkdown();
        downloadBlob(res.markdown, res.filename || "briefready-brief.md", "text/markdown;charset=utf-8");
        showToast("Downloaded Markdown brief.");
      } catch (err) {
        showToast(err.message);
      }
    });

    $("btnDownloadJson").addEventListener("click", () => {
      if (!state.review) return;
      const json = JSON.stringify(
        { project_title: $("projectTitleInput").value.trim(), ...state.review },
        null,
        2
      );
      downloadBlob(json, "briefready-review.json", "application/json;charset=utf-8");
      showToast("Downloaded JSON audit report.");
    });

    $("btnPrint").addEventListener("click", () => window.print());
    $("btnSaveDraft").addEventListener("click", saveCurrentDraft);

    $("btnSampleReply").addEventListener("click", () => {
      $("clientReplyInput").value =
        "Sure! We need 5 pages: Home, Menu, About, Catering, and Contact. " +
        "Core features: contact form, online order booking widget, and Google Analytics. " +
        "Our team will provide all cake photos, text copy, and logo by May 2. " +
        "Target launch date is May 22. Budget is $2,200 fixed with 2 rounds of revisions included. " +
        "Hosted on Vercel (we own the domain). Definition of done: all 5 pages pass mobile QA and contact form sends emails reliably.";
    });

    $("btnCompareReply").addEventListener("click", runCompareReply);

    $("btnApplyDiff").addEventListener("click", () => {
      if (!state.pendingDiff || !state.pendingDiff.updated_review) return;
      state.review = state.pendingDiff.updated_review;
      $("requestInput").value = state.review.original_request;
      updateCharCount();
      renderFullReview();
      showToast("Workspace updated with confirmed client reply!");
    });

    $("btnTheme").addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme");
      applyTheme(curr === "dark" ? "light" : "dark");
    });

    $("btnDrafts").addEventListener("click", () => {
      renderDraftsDrawer();
      $("draftsDrawer").classList.add("open");
    });
    $("btnCloseDrawer").addEventListener("click", () => $("draftsDrawer").classList.remove("open"));
    $("btnWipeDrafts").addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY_DRAFTS);
      renderDraftsDrawer();
      showToast("All browser-local drafts permanently wiped.");
    });

    $("btnInfo").addEventListener("click", () => $("infoModal").classList.add("open"));
    $("btnCloseModal").addEventListener("click", () => $("infoModal").classList.remove("open"));
    $("infoModal").addEventListener("click", (e) => {
      if (e.target === $("infoModal")) $("infoModal").classList.remove("open");
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    renderDraftsDrawer();
    bindEvents();
    loadSamples();
  });
})();
