(function () {
  "use strict";

  function showToast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => { el.hidden = true; }, 3200);
  }

  // -------- Kundali Form (Home Page) --------
  const form = document.getElementById("kundali-form");
  if (form) {
    const lang = form.dataset.lang || "mr";
    const editId = form.dataset.editId || "";
    const gateEnabled = form.dataset.gateEnabled === "true";

    const errBox = document.getElementById("form-error");
    const nameEl = document.getElementById("f-name");
    const genderEl = document.getElementById("f-gender");
    const dobEl = document.getElementById("f-dob");
    const timeUnknownEl = document.getElementById("f-time-unknown");
    const timeFields = document.getElementById("time-fields");
    const hourEl = document.getElementById("f-hour");
    const minEl = document.getElementById("f-minute");
    const secEl = document.getElementById("f-second");
    const placeEl = document.getElementById("f-place-search");
    const resultsBox = document.getElementById("place-results");
    const latEl = document.getElementById("f-lat");
    const lonEl = document.getElementById("f-lon");
    const tzEl = document.getElementById("f-tz");
    const confLat = document.getElementById("conf-lat");
    const confLon = document.getElementById("conf-lon");
    const confTz = document.getElementById("conf-tz");
    const confOffset = document.getElementById("conf-offset");
    const btnVerifyTz = document.getElementById("btn-verify-tz");
    const btnSubmit = document.getElementById("btn-submit");

    function showErr(msg) {
      errBox.textContent = msg;
      errBox.hidden = false;
      errBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    function clearErr() { errBox.hidden = true; errBox.textContent = ""; }

    function updateConfirmPreview() {
      const lat = parseFloat(latEl.value);
      const lon = parseFloat(lonEl.value);
      confLat.textContent = Number.isFinite(lat) ? lat.toFixed(4) : "—";
      confLon.textContent = Number.isFinite(lon) ? lon.toFixed(4) : "—";
      confTz.textContent = tzEl.value.trim() || "—";
    }

    async function verifyTzOffset() {
      updateConfirmPreview();
      const dob = dobEl.value;
      if (!dob) return;
      const [y, m, d] = dob.split("-").map(Number);
      const hr = timeUnknownEl.checked ? 12 : (parseInt(hourEl.value, 10) || 0);
      const mn = timeUnknownEl.checked ? 0 : (parseInt(minEl.value, 10) || 0);
      const sc = timeUnknownEl.checked ? 0 : (parseInt(secEl.value, 10) || 0);
      const tz = tzEl.value.trim() || "Asia/Kolkata";
      btnVerifyTz.disabled = true;
      try {
        const res = await fetch("/api/resolve-tz", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ year: y, month: m, day: d, hour: hr, minute: mn, second: sc, tz_name: tz }),
        });
        if (!res.ok) {
          const data = await res.json().catch(() => ({}));
          confOffset.textContent = "!";
          showErr(data.detail || form.dataset.msgGeneric);
          return;
        }
        const data = await res.json();
        confOffset.textContent = data.utc_offset_str;
        confTz.textContent = data.tz_name;
        clearErr();
      } catch (_) {
        showErr(form.dataset.msgGeneric);
      } finally {
        btnVerifyTz.disabled = false;
      }
    }

    timeUnknownEl.addEventListener("change", () => {
      timeFields.hidden = timeUnknownEl.checked;
      verifyTzOffset();
    });
    btnVerifyTz.addEventListener("click", verifyTzOffset);
    latEl.addEventListener("input", updateConfirmPreview);
    lonEl.addEventListener("input", updateConfirmPreview);
    tzEl.addEventListener("change", verifyTzOffset);
    dobEl.addEventListener("change", verifyTzOffset);

    // Offline place autocomplete
    let searchTimer = null;
    placeEl.addEventListener("input", () => {
      clearTimeout(searchTimer);
      const q = placeEl.value.trim();
      if (q.length < 2) {
        resultsBox.hidden = true;
        resultsBox.innerHTML = "";
        return;
      }
      searchTimer = setTimeout(async () => {
        resultsBox.hidden = false;
        resultsBox.innerHTML = `<div class="place-status">${form.dataset.msgSearching}</div>`;
        try {
          const res = await fetch(`/api/places?q=${encodeURIComponent(q)}&limit=12`);
          const data = await res.json();
          const items = data.results || [];
          if (!items.length) {
            resultsBox.innerHTML = `<div class="place-status">${form.dataset.msgNoResults}</div>`;
            return;
          }
          resultsBox.innerHTML = "";
          items.forEach((p) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "place-option";
            btn.setAttribute("role", "option");
            const title = document.createElement("span");
            title.textContent = `${p.name} (${p.country_code})`;
            const sub = document.createElement("span");
            sub.className = "place-option-sub";
            sub.textContent = `${p.lat.toFixed(4)}, ${p.lon.toFixed(4)} · ${p.timezone}` + (p.population ? ` · pop ${p.population.toLocaleString()}` : "");
            btn.appendChild(title);
            btn.appendChild(sub);
            btn.addEventListener("click", () => {
              placeEl.value = `${p.name}, ${p.country_code}`;
              latEl.value = p.lat.toFixed(4);
              lonEl.value = p.lon.toFixed(4);
              tzEl.value = p.timezone;
              resultsBox.hidden = true;
              verifyTzOffset();
            });
            resultsBox.appendChild(btn);
          });
        } catch (_) {
          resultsBox.innerHTML = `<div class="place-status">${form.dataset.msgGeneric}</div>`;
        }
      }, 180);
    });

    document.addEventListener("click", (e) => {
      if (!placeEl.contains(e.target) && !resultsBox.contains(e.target)) {
        resultsBox.hidden = true;
      }
    });

    // Quick-pick Maharashtra / India city chips
    document.querySelectorAll(".city-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        placeEl.value = chip.dataset.place || "";
        latEl.value = chip.dataset.lat || "";
        lonEl.value = chip.dataset.lon || "";
        tzEl.value = chip.dataset.tz || "Asia/Kolkata";
        resultsBox.hidden = true;
        verifyTzOffset();
      });
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      clearErr();
      if (!gateEnabled) return;

      const name = nameEl.value.trim();
      const dob = dobEl.value;
      const place = placeEl.value.trim();
      const lat = parseFloat(latEl.value);
      const lon = parseFloat(lonEl.value);
      const tz = tzEl.value.trim() || "Asia/Kolkata";

      if (!name || !dob) {
        showErr(form.dataset.msgRequired);
        return;
      }
      if (!place || !Number.isFinite(lat) || !Number.isFinite(lon)) {
        showErr(form.dataset.msgPlaceRequired);
        return;
      }

      const [year, month, day] = dob.split("-").map(Number);
      const timeUnknown = timeUnknownEl.checked;
      let hour = null, minute = null, second = 0;
      if (!timeUnknown) {
        hour = parseInt(hourEl.value, 10);
        minute = parseInt(minEl.value, 10);
        second = parseFloat(secEl.value) || 0;
        if (isNaN(hour) || hour < 0 || hour > 23 || isNaN(minute) || minute < 0 || minute > 59) {
          showErr(form.dataset.msgRequired);
          return;
        }
      }

      const payload = {
        name,
        gender: genderEl.value,
        year, month, day,
        hour, minute, second,
        time_unknown: timeUnknown,
        place_name: place,
        lat, lon,
        tz_name: tz,
      };

      btnSubmit.disabled = true;
      btnSubmit.textContent = form.dataset.msgCalculating;
      try {
        const url = editId ? `/api/kundali/${editId}` : "/api/kundali";
        const method = editId ? "PUT" : "POST";
        const res = await fetch(url, {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || form.dataset.msgGeneric);
          showErr(detail);
          return;
        }
        showToast(form.dataset.msgSaved);
        window.location.href = `/kundali/${data.id}?lang=${encodeURIComponent(lang)}`;
      } catch (_) {
        showErr(form.dataset.msgGeneric);
      } finally {
        btnSubmit.disabled = false;
        btnSubmit.textContent = form.dataset.btnLabel;
      }
    });
  }

  // -------- Delete Modal (Home Page) --------
  const deleteModal = document.getElementById("delete-modal");
  const deleteConfirmBtn = document.getElementById("delete-confirm-btn");
  const deleteCancelBtn = document.getElementById("delete-cancel-btn");
  let pendingDeleteId = null;

  document.querySelectorAll(".btn-delete-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      pendingDeleteId = btn.dataset.id;
      document.getElementById("delete-modal-text").textContent = btn.dataset.confirmMsg;
      deleteModal.hidden = false;
    });
  });
  if (deleteCancelBtn) {
    deleteCancelBtn.addEventListener("click", () => {
      pendingDeleteId = null;
      deleteModal.hidden = true;
    });
  }
  if (deleteConfirmBtn) {
    deleteConfirmBtn.addEventListener("click", async () => {
      if (!pendingDeleteId) return;
      deleteConfirmBtn.disabled = true;
      try {
        const res = await fetch(`/api/kundali/${pendingDeleteId}`, { method: "DELETE" });
        if (res.ok) {
          const row = document.querySelector(`.saved-item[data-record-id="${pendingDeleteId}"]`);
          if (row) row.remove();
          deleteModal.hidden = true;
          showToast(form ? form.dataset.msgDeleted : "Deleted.");
        }
      } finally {
        deleteConfirmBtn.disabled = false;
        pendingDeleteId = null;
      }
    });
  }

  // -------- Report Toolbar (Print & PDF Download) --------
  const btnPrint = document.getElementById("btn-print");
  if (btnPrint) {
    btnPrint.addEventListener("click", () => window.print());
  }

  // -------- Print Selected Pages Selector --------
  const pageCheckboxes = Array.from(document.querySelectorAll(".print-page-cb"));
  function applyPrintSelection() {
    pageCheckboxes.forEach((cb) => {
      const pageEl = document.getElementById(cb.dataset.printPage);
      if (pageEl) {
        pageEl.classList.toggle("print-skip", !cb.checked);
      }
    });
  }
  if (pageCheckboxes.length) {
    pageCheckboxes.forEach((cb) => cb.addEventListener("change", applyPrintSelection));
    const btnAll = document.getElementById("btn-print-all");
    const btnSummary = document.getElementById("btn-print-summary");
    if (btnAll) {
      btnAll.addEventListener("click", () => {
        pageCheckboxes.forEach((cb) => { cb.checked = true; });
        applyPrintSelection();
      });
    }
    if (btnSummary) {
      btnSummary.addEventListener("click", () => {
        pageCheckboxes.forEach((cb) => { cb.checked = (cb.dataset.printPage === "page-8"); });
        applyPrintSelection();
      });
    }
  }

  const btnPdf = document.getElementById("btn-download-pdf");
  if (btnPdf) {
    btnPdf.addEventListener("click", async () => {
      const pdfUrl = btnPdf.dataset.pdfUrl;
      btnPdf.disabled = true;
      btnPdf.textContent = btnPdf.dataset.loading;
      try {
        const res = await fetch(pdfUrl);
        if (!res.ok) {
          throw new Error("PDF error");
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        const disp = res.headers.get("Content-Disposition") || "";
        const m = disp.match(/filename="([^"]+)"/);
        a.download = m ? m[1] : "kundali.pdf";
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 5000);
      } catch (_) {
        showToast(
          (document.documentElement.lang === "en")
            ? "Opening browser Print — choose 'Save as PDF' (A4)."
            : "ब्राउझर प्रिंट उघडत आहे — 'Save as PDF' (A4) निवडा."
        );
        setTimeout(() => window.print(), 400);
      } finally {
        btnPdf.disabled = false;
        btnPdf.textContent = btnPdf.dataset.label;
      }
    });
  }
  // -------- Report vs Chat Tab Switcher (Phone/Tablet) --------
  const tabReport = document.getElementById("tab-btn-report");
  const tabChat = document.getElementById("tab-btn-chat");
  const reportCol = document.getElementById("report-tab-panel");
  const chatPanel = document.getElementById("chat-tab-panel");

  if (tabReport && tabChat && reportCol && chatPanel) {
    function setTab(mode) {
      const isChat = mode === "chat";
      tabReport.classList.toggle("active", !isChat);
      tabReport.setAttribute("aria-selected", String(!isChat));
      tabChat.classList.toggle("active", isChat);
      tabChat.setAttribute("aria-selected", String(isChat));
      reportCol.classList.toggle("tab-hidden", isChat);
      chatPanel.classList.toggle("tab-active", isChat);
    }
    tabReport.addEventListener("click", () => setTab("report"));
    tabChat.addEventListener("click", () => setTab("chat"));
  }

  // -------- Kundali Chatbot (PII-free, Verified, Retry-capable) --------
  if (chatPanel) {
    const chatForm = document.getElementById("chat-form");
    const chatInput = document.getElementById("chat-input");
    const chatMessages = document.getElementById("chat-messages");
    const chatSendBtn = document.getElementById("chat-send-btn");
    const chatRetryBtn = document.getElementById("chat-retry-btn");
    const chatUrl = chatPanel.dataset.chatUrl;
    const chatLang = chatPanel.dataset.lang || "mr";
    let lastQuestion = "";

    function appendMsg(role, text, metaText) {
      const emptyEl = chatMessages.querySelector(".chat-empty");
      if (emptyEl) emptyEl.remove();
      const div = document.createElement("div");
      div.className = "chat-msg " + (role === "user" ? "chat-msg-user" : "chat-msg-bot");
      div.textContent = text;
      if (metaText) {
        const meta = document.createElement("span");
        meta.className = "chat-msg-meta";
        meta.textContent = metaText;
        div.appendChild(meta);
      }
      chatMessages.appendChild(div);
      chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    async function sendQuestion(question, echoUser) {
      if (!question.trim()) return;
      lastQuestion = question.trim();
      if (echoUser) appendMsg("user", lastQuestion);
      chatSendBtn.disabled = true;
      chatRetryBtn.hidden = true;
      chatSendBtn.textContent = chatPanel.dataset.labelSending;
      try {
        const res = await fetch(chatUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: lastQuestion, lang: chatLang }),
        });
        if (!res.ok) throw new Error("HTTP " + res.status);
        const data = await res.json();
        const used = (data.used_entries || []).map((e) => e.id).join(", ");
        const parts = [];
        if (data.verified === false) parts.push(chatPanel.dataset.labelRejected);
        if (used) {
          parts.push(`${chatPanel.dataset.labelSources}: ${used}`);
        } else if (!data.refused) {
          parts.push(chatPanel.dataset.labelNoKb);
        }
        appendMsg("bot", data.answer || "", parts.join(" · "));
        if (data.offline) chatRetryBtn.hidden = false;
      } catch (_) {
        appendMsg("bot", chatLang === "mr" ? "संपर्क होऊ शकला नाही. कृपया पुन्हा प्रयत्न करा." : "Could not reach assistant. Please retry.");
        chatRetryBtn.hidden = false;
      } finally {
        chatSendBtn.disabled = false;
        chatSendBtn.textContent = chatPanel.dataset.labelSend;
      }
    }

    if (chatForm) {
      chatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const q = chatInput.value.trim();
        if (!q) return;
        chatInput.value = "";
        sendQuestion(q, true);
      });
    }
    if (chatRetryBtn) {
      chatRetryBtn.addEventListener("click", () => {
        if (lastQuestion) sendQuestion(lastQuestion, false);
      });
    }
    document.querySelectorAll(".chat-starter").forEach((chip) => {
      chip.addEventListener("click", () => {
        const q = (chip.dataset.q || "").trim();
        if (!q || chatSendBtn.disabled) return;
        sendQuestion(q, true);
      });
    });
  }

  // -------- Gun Milan Form Validation --------
  const gmForm = document.getElementById("gun-milan-form");
  if (gmForm) {
    const gmBride = document.getElementById("gm-bride");
    const gmGroom = document.getElementById("gm-groom");
    const gmErr = document.getElementById("gm-error");
    const gmSubmit = document.getElementById("gm-submit");
    gmForm.addEventListener("submit", (e) => {
      gmErr.hidden = true;
      if (!gmBride.value || !gmGroom.value) {
        e.preventDefault();
        gmErr.textContent = gmForm.dataset.msgSelect;
        gmErr.hidden = false;
        return;
      }
      if (gmBride.value === gmGroom.value) {
        e.preventDefault();
        gmErr.textContent = gmForm.dataset.msgSame;
        gmErr.hidden = false;
        return;
      }
      gmSubmit.disabled = true;
      gmSubmit.textContent = gmForm.dataset.msgComparing;
    });
  }
  // -------- 1-Click Approval Buttons (/knowledge) --------
  document.querySelectorAll(".btn-toggle-approval").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.dataset.key;
      const nextApproved = btn.dataset.nextApproved === "true";
      btn.disabled = true;
      try {
        const res = await fetch("/api/approvals", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ key, approved: nextApproved }),
        });
        if (!res.ok) throw new Error("Failed");
        const row = btn.closest("tr");
        const pill = row ? row.querySelector(".status-pill") : null;
        if (pill) {
          pill.textContent = nextApproved ? "APPROVED" : "DRAFT";
          pill.classList.toggle("badge-approved", nextApproved);
          pill.classList.toggle("badge-draft", !nextApproved);
        }
        btn.dataset.nextApproved = nextApproved ? "false" : "true";
        btn.textContent = nextApproved ? "Hide (Draft)" : "Approve";
        btn.classList.toggle("btn-secondary", nextApproved);
        btn.classList.toggle("btn-primary", !nextApproved);
        showToast(nextApproved ? "Approved." : "Moved back to Draft.");
      } catch (_) {
        showToast("Could not update approval.");
      } finally {
        btn.disabled = false;
      }
    });
  });
})();
