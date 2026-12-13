(function () {
  "use strict";

  var state = {
    workflowId: null,
    salesColumns: [],
    inventoryColumns: [],
    proposals: null,
    pollTimer: null,
    busy: false,
    useSamples: false,
    brief: null,
    schedule: null,
    watches: [],
    notifications: [],
    pendingWatch: null,
    quietOpen: false,
    askToken: 0,
    latestVerifiedId: null,
    latestAsOf: null,
    goalText: "",
    enableManual: false,
    enableFor: null,
    enablePrefilled: null,
    viewRunId: null,
    delivery: null,
    blockedAttempt: null,
    liveTimer: null,
    liveSig: "",
    liveBusy: false,
    scheduleManual: false,
    approving: false,
    asking: false,
    askRunId: null,
  };

  var SAMPLE_FIXTURES = { "2026-03-07": { fixture: "D", label: "Mar 8" }, "2026-03-08": { fixture: "E", label: "Mar 9" } };

  function clearAskPanel() {
    state.askToken += 1;
    var ans = $("shift-ask-answer");
    if (ans) ans.textContent = "";
    var tools = $("shift-ask-tools");
    if (tools) clearChildren(tools);
    var prop = $("shift-ask-proposal");
    if (prop) {
      prop.classList.add("d-none");
      clearChildren(prop);
    }
  }

  function $(id) {
    return document.getElementById(id);
  }

  function text(el, value) {
    if (el) el.textContent = value == null ? "" : String(value);
  }

  function clearChildren(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function el(tag, props, children) {
    var node = document.createElement(tag);
    if (props) {
      Object.keys(props).forEach(function (key) {
        if (key === "className") node.className = props[key];
        else if (key === "text") node.textContent = props[key];
        else if (key === "html") node.innerHTML = props[key];
        else if (key.slice(0, 2) === "on" && typeof props[key] === "function") {
          node.addEventListener(key.slice(2).toLowerCase(), props[key]);
        } else if (key === "dataset") {
          Object.keys(props.dataset).forEach(function (d) {
            node.dataset[d] = props.dataset[d];
          });
        } else if (props[key] !== undefined && props[key] !== null) {
          node.setAttribute(key, props[key]);
        }
      });
    }
    (children || []).forEach(function (child) {
      if (child == null) return;
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    });
    return node;
  }

  function showAlert(message, kind) {
    if (state.quietOpen && kind === "info") return;
    var box = $("shift-alert");
    if (!box) return;
    clearChildren(box);
    var alert = el("div", {
      className: "alert alert-" + (kind || "info") + " alert-dismissible fade show",
      role: "alert",
    });
    alert.appendChild(document.createTextNode(message || ""));
    alert.appendChild(
      el("button", {
        type: "button",
        className: "btn-close",
        "data-bs-dismiss": "alert",
        "aria-label": "Close",
      })
    );
    box.appendChild(alert);
  }

  function setBusy(busy, title, detail) {
    state.busy = !!busy;
    var bar = $("shift-progress");
    if (bar) bar.classList.toggle("is-active", !!busy);
    text($("shift-progress-title"), title || "Working…");
    text($("shift-progress-detail"), detail || "");
  }

  function showView(name) {
    document.querySelectorAll(".shift-view").forEach(function (node) {
      node.classList.toggle("is-active", node.id === "shift-view-" + name);
    });
    if ($("shift-open-setup")) $("shift-open-setup").classList.toggle("d-none", name !== "workspace");
  }

  function showStep(id) {
    showView("setup");
    document.querySelectorAll(".shift-step").forEach(function (node) {
      node.classList.toggle("is-active", node.id === id);
    });
  }

  function scheduleMode() {
    var daily = $("shift-sched-daily");
    if (daily && daily.checked) return "cron_daily";
    return "interval";
  }

  function syncScheduleModeUi() {
    var mode = scheduleMode();
    if ($("shift-daily-fields")) $("shift-daily-fields").classList.toggle("d-none", mode !== "cron_daily");
    if ($("shift-interval-fields")) $("shift-interval-fields").classList.toggle("d-none", mode !== "interval");
  }

  function formatNextRun(iso, tz) {
    if (!iso) return "—";
    try {
      return new Date(iso).toLocaleString("en-IN", {
        timeZone: tz || "Asia/Kolkata",
        weekday: "short",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch (e) {
      return iso;
    }
  }

  function safeHref(url, fallback) {
    if (!url || typeof url !== "string") return fallback || "#";
    if (url.charAt(0) === "/" && url.indexOf("//") !== 0) return url;
    return fallback || "#";
  }

  async function api(path, options) {
    var opts = options || {};
    var headers = Object.assign({}, opts.headers || {});
    var body = opts.body;
    if (body && !(body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    var response = await fetch(path, {
      credentials: "same-origin",
      headers: headers,
      method: opts.method || "GET",
      body: body,
    });
    var raw = await response.text();
    var data = null;
    try {
      data = raw ? JSON.parse(raw) : null;
    } catch (e) {
      data = { detail: raw };
    }
    if (!response.ok) {
      var detail = (data && data.detail) || response.statusText;
      if (typeof detail !== "string") detail = JSON.stringify(detail);
      throw new Error(detail);
    }
    return data;
  }

  function fillSelect(select, datasets, selected, includeBlankLabel) {
    if (!select) return;
    clearChildren(select);
    select.appendChild(el("option", { value: "", text: includeBlankLabel || "Choose…" }));
    (datasets || []).forEach(function (ds) {
      var opt = el("option", { value: ds.path, text: ds.name });
      if (selected && selected === ds.path) opt.selected = true;
      select.appendChild(opt);
    });
  }

  async function refreshDatasets(preferSales, preferInv) {
    var data = await api("/api/shift/datasets");
    fillSelect($("shift-sales"), data.datasets, preferSales);
    fillSelect($("shift-inventory"), data.datasets, preferInv);
    return data.datasets;
  }

  function renderHorizontalChart(brief) {
    var box = $("shift-chart");
    if (!box) return;
    clearChildren(box);
    var rows = (brief && brief.rows) || [];
    var riskDays = Number((brief && brief.risk_days) || 7);
    var maxDays = Math.max(riskDays * 1.5, 1);
    rows.forEach(function (row) {
      if (row.days_remaining != null) maxDays = Math.max(maxDays, Number(row.days_remaining));
    });
    maxDays = Math.ceil(maxDays);
    var scale = el("div", { className: "shift-hbar-scale" });
    scale.appendChild(el("span", { text: "0" }));
    var markerPct = Math.min(100, (riskDays / maxDays) * 100);
    scale.appendChild(
      el("span", {
        style: "position:absolute;left:" + markerPct + "%;transform:translateX(-50%);color:#b54708;",
        text: riskDays + "d risk",
      })
    );
    scale.appendChild(el("span", { style: "float:right;", text: maxDays + "d" }));
    box.appendChild(scale);

    rows.forEach(function (row) {
      var rowEl = el("div", { className: "shift-hbar-row" });
      rowEl.appendChild(el("div", { text: row.product_id }));
      var track = el("div", { className: "shift-hbar-track" });
      track.appendChild(el("div", { className: "shift-hbar-marker", style: "left:" + markerPct + "%" }));
      var days = row.days_remaining;
      var width = days == null ? 8 : Math.max(2, Math.min(100, (Number(days) / maxDays) * 100));
      var fillClass = "shift-hbar-fill";
      if (row.incomplete) fillClass += " incomplete";
      else if (row.at_risk) fillClass += " at-risk";
      else fillClass += " ok";
      track.appendChild(el("div", { className: fillClass, style: "width:" + width + "%" }));
      rowEl.appendChild(track);
      var label =
        days == null
          ? row.sales_status === "missing"
            ? "missing sales"
            : row.sales_status === "zero"
              ? "zero sales"
              : "incomplete"
          : Number(days).toFixed(1) + "d";
      rowEl.appendChild(el("div", { className: row.at_risk ? "shift-risk" : "", text: label }));
      box.appendChild(rowEl);
    });
  }

  function renderBriefTable(brief) {
    var body = $("shift-brief-body");
    if (!body) return;
    clearChildren(body);
    (brief.rows || []).forEach(function (row) {
      var tr = el("tr");
      var note = row.explanation || "";
      if (row.incomplete) {
        if (row.sales_status === "missing") note = "Missing sales (not zero)";
        else if (row.sales_status === "zero") note = "Recorded zero sales";
      }
      tr.appendChild(el("td", { className: row.at_risk ? "shift-risk" : row.incomplete ? "shift-incomplete" : "", text: row.product_id }));
      tr.appendChild(el("td", { text: row.stock_on_hand == null ? "—" : String(row.stock_on_hand) }));
      tr.appendChild(el("td", { text: row.sales_rate == null ? "—" : String(row.sales_rate) }));
      tr.appendChild(el("td", { text: row.days_remaining == null ? "—" : String(row.days_remaining) }));
      tr.appendChild(el("td", { className: "shift-meta", text: note }));
      body.appendChild(tr);
    });
  }

  function summarizeBrief(brief) {
    var atRisk = (brief.rows || []).filter(function (r) {
      return r.at_risk;
    });
    var headline =
      atRisk.length === 1
        ? "1 product at risk"
        : atRisk.length + " products at risk";
    var lede = "No products below the " + (brief.risk_days || 7) + "-day threshold.";
    if (atRisk.length) {
      lede = atRisk
        .map(function (r) {
          return r.product_id + " has " + (r.days_remaining != null ? Number(r.days_remaining).toFixed(1) : "?") + " days of cover";
        })
        .join(". ");
      if (atRisk.length === 1) lede = atRisk[0].product_id + " has " + Number(atRisk[0].days_remaining).toFixed(1) + " days of cover.";
      else if (atRisk.length === 2) {
        lede =
          atRisk[0].product_id +
          " and " +
          atRisk[1].product_id +
          " have " +
          Number(atRisk[0].days_remaining).toFixed(1) +
          (Number(atRisk[0].days_remaining) === Number(atRisk[1].days_remaining)
            ? " days of cover."
            : " and " + Number(atRisk[1].days_remaining).toFixed(1) + " days of cover.");
      }
    }
    var change = "No new risks since the previous brief.";
    if (brief.is_first_brief) {
      change = "First brief. This sets your baseline; Shift will show what changed after the next delivery.";
    } else if (brief.diff) {
      var parts = [];
      (brief.diff.newly_at_risk || []).forEach(function (p) {
        parts.push(p + " newly at risk");
      });
      (brief.diff.cleared_risk || []).forEach(function (p) {
        parts.push(p + " cleared");
      });
      if (parts.length) change = parts.join(" · ");
    }
    return { headline: headline, lede: lede, change: change };
  }

  // Prefill "Set up daily checks" from the time the user asked for, unless they have edited it.
  async function prefillEnableForm() {
    var hint = $("shift-enable-hint");
    if (state.enableManual || !state.goalText || state.schedule) return;
    var forWorkflow = state.workflowId;
    var key = forWorkflow + "|" + state.goalText;
    if (state.enablePrefilled === key) return;
    state.enablePrefilled = key;
    try {
      var r = await api("/api/shift/agent/interpret", {
        method: "POST",
        body: JSON.stringify({
          instruction: state.goalText,
          sales_path: ($("shift-sales") && $("shift-sales").value) || "uploads/preview.csv",
          inventory_path: ($("shift-inventory") && $("shift-inventory").value) || "uploads/preview.csv",
        }),
      });
      if (state.enableManual || forWorkflow !== state.workflowId) return;
      var sch = r.schedule || {};
      if (sch.hour != null && $("shift-enable-hour")) $("shift-enable-hour").value = sch.hour;
      if (sch.minute != null && $("shift-enable-minute")) $("shift-enable-minute").value = sch.minute;
      if (sch.timezone && $("shift-enable-tz")) $("shift-enable-tz").value = sch.timezone;
      if (hint) {
        hint.textContent =
          sch.time_source === "instruction"
            ? "Time taken from your instruction: " + pad2(sch.hour) + ":" + pad2(sch.minute) + " " + (sch.timezone || "") + ". Change it if you like."
            : "Your instruction named no time, so this starts at the default " + pad2(sch.hour != null ? sch.hour : 9) + ":" + pad2(sch.minute || 0) + ".";
      }
    } catch (err) {
      state.enablePrefilled = null; // keep the defaults already in the form; retry next time
    }
  }

  function scheduleActive(schedule) {
    return !!(schedule && schedule.enabled && !schedule.paused);
  }

  function renderSchedule(schedule) {
    var box = $("shift-schedule-panel");
    state.schedule = schedule || null;
    var enableBox = $("shift-enable-box");
    var controls = $("shift-sched-controls");
    var banner = $("shift-oneoff-banner");
    if (banner) banner.classList.toggle("d-none", !!schedule);
    if (enableBox) enableBox.classList.toggle("d-none", !!schedule);
    if (!schedule) prefillEnableForm();
    if (controls) controls.classList.toggle("d-none", !schedule);
    if (!box) return;
    clearChildren(box);
    if (!schedule) {
      box.appendChild(el("div", { text: "One-time result. No schedule is set, so Shift will not check again on its own." }));
      return;
    }
    var active = scheduleActive(schedule);
    var pause = $("shift-pause");
    var resume = $("shift-resume-sched");
    if (pause) pause.disabled = !active;
    if (resume) resume.disabled = active;
    var mode = schedule.schedule_type === "cron_daily" ? "Daily" : "Demo interval";
    var local =
      schedule.local_time ||
      (schedule.hour != null
        ? String(schedule.hour).padStart(2, "0") + ":" + String(schedule.minute || 0).padStart(2, "0")
        : null);
    box.appendChild(
      el("div", {
        text:
          (active ? "Active" : "Paused") +
          " · " +
          mode +
          (local && schedule.schedule_type === "cron_daily" ? " at " + local : "") +
          " · " +
          (schedule.timezone || "Asia/Kolkata"),
      })
    );
    if (schedule.schedule_type === "interval") {
      box.appendChild(el("div", { text: "Every " + schedule.interval_seconds + "s" }));
    }
    if (active && schedule.next_run_at) {
      box.appendChild(el("div", { text: "Next check: " + formatNextRun(schedule.next_run_at, schedule.timezone) }));
    } else if (!active) {
      box.appendChild(el("div", { text: "No check is scheduled while paused. Resume to schedule the next one." }));
    }
  }

  function renderDelivery(delivery) {
    state.delivery = delivery || null;
    var box = $("shift-delivery-panel");
    if (!box) return;
    clearChildren(box);
    if (!delivery || delivery.status === "idle") {
      box.appendChild(el("div", { text: "No batch queued." }));
      return;
    }
    box.appendChild(
      el("div", {
        text:
          "Status: " +
          delivery.status +
          (delivery.batch_id ? " · batch " + delivery.batch_id : "") +
          (delivery.message ? " — " + friendlyReason(delivery.message) : ""),
      })
    );
  }

  // Server messages can mention inbox paths; users get a short explanation instead.
  function friendlyReason(reason, kind) {
    if (kind === "missing_delivery" || /inbox missing|no ready batch/i.test(reason || "")) {
      return "Shift checked, but no new sales and inventory files were waiting. Deliver both files together to publish the next brief.";
    }
    return String(reason || "").replace(/(?:uploads|output)\/[^\s,;)]+/g, "your delivery inbox");
  }

  function openDeliverDrawer() {
    var drawer = $("shift-deliver-drawer");
    if (drawer) drawer.classList.remove("d-none");
    var target = $("shift-deliver-sales") || $("shift-deliver-sample");
    if (target) {
      target.scrollIntoView({ block: "center" });
      target.focus();
    }
  }

  function renderBlocker(blocked, brief) {
    state.blockedAttempt = blocked || null;
    var box = $("shift-blocker");
    if (!box) return;
    if (!blocked || !blocked.reason) {
      box.classList.add("d-none");
      clearChildren(box);
      return;
    }
    box.classList.remove("d-none");
    clearChildren(box);
    box.appendChild(el("strong", { text: "No new brief yet" }));
    box.appendChild(el("div", { className: "mt-1", text: friendlyReason(blocked.reason, blocked.kind) }));
    // Two different dates: the newest verified brief, and the one on screen.
    var latest = state.latestAsOf || (brief && brief.as_of_date);
    var viewing = brief && brief.as_of_date;
    if (latest) {
      var line = "Latest verified brief: " + latest + ".";
      if (viewing && viewing !== latest) line += " You are viewing the brief for " + viewing + ".";
      box.appendChild(el("div", { className: "shift-meta mt-1", text: line }));
    }
    var action = el("button", { type: "button", className: "btn btn-sm btn-primary mt-2", text: "Deliver data" });
    action.addEventListener("click", openDeliverDrawer);
    box.appendChild(action);
  }

  function renderNotifications(notes) {
    var box = $("shift-notifications");
    if (!box) return;
    clearChildren(box);
    (notes || [])
      .slice()
      .reverse()
      .slice(0, 5)
      .forEach(function (n) {
        var card = el("div", { className: "shift-notif" });
        card.appendChild(el("div", { text: n.message || "Watch notification" }));
        card.appendChild(
          el("div", {
            className: "shift-meta",
            text:
              (n.as_of_date ? "As-of " + n.as_of_date + " · " : "") +
              "prev " +
              (n.previous == null ? "—" : n.previous) +
              " → " +
              (n.current == null ? "—" : n.current) +
              (n.brief_run_id ? " · brief " + n.brief_run_id.slice(0, 8) : ""),
          })
        );
        box.appendChild(card);
      });
  }

  function renderWatches(watches) {
    var box = $("shift-watches");
    if (!box) return;
    clearChildren(box);
    state.watches = watches || [];
    if (!watches || !watches.length) {
      box.appendChild(el("div", { text: "No watches yet." }));
      return;
    }
    watches.forEach(function (w) {
      var row = el("div", { className: "d-flex justify-content-between gap-2 align-items-center mb-2" });
      row.appendChild(
        el("div", {
          text:
            w.product_id +
            " ≥ " +
            w.threshold_days +
            "d · " +
            (w.status || "active") +
            (w.paused ? " (paused)" : ""),
        })
      );
      var btn = el("button", {
        type: "button",
        className: "btn btn-sm btn-outline-secondary",
        text: w.paused || w.status === "paused" ? "Resume" : "Pause",
      });
      btn.addEventListener("click", function () {
        api("/api/shift/workflows/" + state.workflowId + "/watches/" + w.watch_id, {
          method: "POST",
          body: JSON.stringify({ paused: !(w.paused || w.status === "paused") }),
        })
          .then(function () {
            return openWorkflow(state.workflowId, { quiet: true });
          })
          .catch(function (err) {
            showAlert(err.message, "danger");
          });
      });
      row.appendChild(btn);
      box.appendChild(row);
    });
  }

  function renderEvidence(brief) {
    var box = $("shift-evidence");
    if (!box) return;
    clearChildren(box);
    var ev = brief.evidence || {};
    box.appendChild(el("div", { className: "shift-meta", text: "Sales: " + (ev.sales_path || "—") }));
    box.appendChild(el("div", { className: "shift-meta", text: "Inventory: " + (ev.inventory_path || "—") }));
    box.appendChild(
      el("div", {
        className: "shift-meta",
        text:
          "Window: " +
          (brief.lookback_start || "?") +
          " → " +
          (brief.lookback_end || brief.as_of_date || "?"),
      })
    );
    if (brief.job_id) box.appendChild(el("div", { className: "shift-meta", text: "Job: " + brief.job_id }));
    if (ev.triggered_by || ev.batch_id) {
      box.appendChild(
        el("div", {
          className: "shift-meta",
          text: "Trigger: " + (ev.triggered_by || "—") + (ev.batch_id ? " · batch " + ev.batch_id : ""),
        })
      );
    }
    var filesGone = ev.artifact_status === "unavailable" && !!ev.brief_csv;
    box.appendChild(
      el("div", {
        className: "shift-meta",
        text: filesGone
          ? "Brief CSV: saved file unavailable for this run."
          : ev.brief_csv
          ? "Brief CSV: " + ev.brief_csv
          : "Brief CSV: not available for this run (it is created when a run succeeds).",
      })
    );
    if (ev.artifact_message && ev.artifact_status !== "available") {
      box.appendChild(
        el("div", {
          className: "shift-meta" + (filesGone ? " text-danger" : ""),
          role: "status",
          text: ev.artifact_message,
        })
      );
    }
    if (ev.quality_artifact) box.appendChild(el("div", { className: "shift-meta", text: "Quality report: " + ev.quality_artifact }));
    var links = el("div", { className: "mt-2 d-flex flex-wrap gap-2" });
    links.appendChild(el("a", { className: "btn btn-sm btn-outline-secondary", href: safeHref(ev.jobs_url || (brief.job_id ? "/tools/jobs?job_id=" + brief.job_id : "/tools/jobs")), text: "Job" }));
    links.appendChild(el("a", { className: "btn btn-sm btn-outline-secondary", href: safeHref(ev.lineage_url || "/tools/lineage"), text: "Lineage" }));
    var explore = el("a", {
      className: "btn btn-sm btn-outline-secondary" + (ev.brief_csv && !filesGone ? "" : " disabled"),
      href: safeHref(ev.brief_csv ? ev.explore_url || "/tools/eda" : "/tools/eda"),
      text: "Explore brief CSV",
    });
    if (!ev.brief_csv || filesGone) explore.setAttribute("aria-disabled", "true");
    links.appendChild(explore);
    box.appendChild(links);
    box.appendChild(
      el("div", {
        className: "shift-meta mt-1",
        text:
          "Explore opens the brief CSV for this run. Lineage shows a graph only when the lineage service has recorded this run; otherwise it says so.",
      })
    );
  }

  function renderTimeline(timeline, forceOpen) {
    var box = $("shift-timeline");
    var details = $("shift-activity-details");
    var live = $("shift-live-stage");
    if (!box) return;
    clearChildren(box);
    var running = (timeline || []).find(function (s) {
      return s.status === "running";
    });
    var allDone =
      timeline &&
      timeline.length &&
      timeline.every(function (s) {
        return s.status === "completed" || s.status === "blocked" || s.status === "failed";
      });
    if (live) {
      if (running) {
        live.classList.remove("d-none");
        text(live, "In progress: " + (running.label || running.id));
      } else {
        live.classList.add("d-none");
      }
    }
    if (details) {
      if (forceOpen || running || !allDone) details.open = true;
      else details.open = false;
    }
    box.appendChild(el("strong", { text: "Timeline" }));
    (timeline || []).forEach(function (step) {
      var row = el("div", { className: "shift-timeline-step" });
      row.appendChild(el("div", { className: "shift-dot " + (step.status || "waiting") }));
      var body = el("div");
      body.appendChild(el("div", { text: (step.label || step.id) + " · " + (step.status || "") }));
      if (step.detail) body.appendChild(el("div", { className: "shift-meta", text: step.detail }));
      row.appendChild(body);
      box.appendChild(row);
    });
  }

  function renderToolCalls(toolCalls, targetId) {
    var box = $(targetId || "shift-tool-calls");
    if (!box) return;
    clearChildren(box);
    if (!toolCalls || !toolCalls.length) return;
    box.appendChild(el("strong", { text: "Tool calls" }));
    toolCalls.forEach(function (call) {
      var row = el("div", { className: "shift-timeline-step" });
      row.appendChild(el("div", { className: "shift-dot " + (call.status || "completed") }));
      var body = el("div");
      body.appendChild(el("div", { text: (call.tool || "tool") + " · " + (call.status || "") }));
      if (call.explanation) body.appendChild(el("div", { className: "shift-meta", text: call.explanation }));
      row.appendChild(body);
      box.appendChild(row);
    });
  }

  function renderMeta(brief, schedule) {
    var meta = $("shift-meta-row");
    if (!meta || !brief) return;
    clearChildren(meta);
    meta.appendChild(el("span", { html: "Data date <strong>" + escapeHtml(brief.as_of_date || "—") + "</strong>" }));
    if (schedule) {
      var active = scheduleActive(schedule);
      meta.appendChild(el("span", { html: "Schedule <strong>" + (active ? "active" : "paused") + "</strong>" }));
      if (active && schedule.next_run_at) {
        meta.appendChild(
          el("span", {
            html: "Next check <strong>" + escapeHtml(formatNextRun(schedule.next_run_at, schedule.timezone)) + "</strong>",
          })
        );
      }
    } else {
      meta.appendChild(el("span", { html: "Schedule <strong>none (one-time)</strong>" }));
    }
    if (brief.job_id) meta.appendChild(el("span", { html: "Job <strong>" + escapeHtml(brief.job_id.slice(0, 8)) + "</strong>" }));
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function nextSample() {
    // Based on the newest verified brief, even while an older one is on screen.
    var asOf = state.latestAsOf || (state.brief && state.brief.as_of_date);
    return (asOf && SAMPLE_FIXTURES[asOf]) || null;
  }

  function updateSampleButton() {
    var btn = $("shift-deliver-sample");
    if (!btn) return;
    var next = nextSample();
    var waiting = !!(state.delivery && (state.delivery.status === "queued" || state.delivery.status === "processing"));
    btn.disabled = !next || waiting;
    btn.textContent = !next
      ? "No further samples"
      : waiting
      ? "Batch waiting for the next check"
      : "Load next-day sample (" + next.label + ")";
  }

  function updateAskSuggestions(brief) {
    var first = !!(brief && brief.is_first_brief);
    var why = document.querySelector("[data-ask-why]");
    var input = $("shift-ask-input");
    if (why) {
      var q = first ? "Which products are at risk?" : "Why did P2 become newly at risk?";
      why.textContent = first ? "At-risk products" : "Why P2?";
      why.setAttribute("data-ask", q);
    }
    if (input) input.placeholder = first ? "Which products are at risk?" : "Why did P2 become newly at risk?";
  }

  function renderWorkspace(brief, extras) {
    extras = extras || {};
    state.brief = brief;
    showView("workspace");
    var summary = summarizeBrief(brief);
    text($("shift-headline"), summary.headline);
    text($("shift-lede"), summary.lede);
    text($("shift-change"), summary.change);
    var schedule = "schedule" in extras ? extras.schedule : state.schedule;
    renderMeta(brief, schedule);
    renderHorizontalChart(brief);
    renderBriefTable(brief);
    renderEvidence(brief);
    renderTimeline(brief.timeline || extras.timeline || [], !!extras.forceTimeline);
    renderToolCalls(brief.tool_calls || extras.tool_calls || []);
    renderSchedule(schedule);
    renderDelivery("delivery" in extras ? extras.delivery : state.delivery);
    renderBlocker("blocked_attempt" in extras ? extras.blocked_attempt : state.blockedAttempt, brief);
    renderNotifications(extras.notifications || state.notifications);
    renderWatches(extras.watches || state.watches);
    updateSampleButton();
    updateAskSuggestions(brief);
  }

  async function loadRunHistory(selectedRunId) {
    if (!state.workflowId) return;
    var runs = await api("/api/shift/workflows/" + state.workflowId + "/runs");
    var select = $("shift-run-select");
    if (!select) return;
    clearChildren(select);
    runs.forEach(function (run) {
      var label =
        (run.brief_json && run.brief_json.as_of_date ? run.brief_json.as_of_date : run.status) +
        " · " +
        run.run_id.slice(0, 8);
      var opt = el("option", { value: run.run_id, text: label });
      if (selectedRunId && run.run_id === selectedRunId) opt.selected = true;
      select.appendChild(opt);
    });
  }

  async function loadPicker(selectedId) {
    var rows = await api("/api/shift/workflows");
    var select = $("shift-workflow-picker");
    if (!select) return rows;
    clearChildren(select);
    select.appendChild(el("option", { value: "", text: "Choose a workflow…" }));
    rows.forEach(function (wf) {
      var opt = el("option", {
        value: wf.workflow_id,
        text:
          (wf.goal || "Stockout").slice(0, 48) +
          " · " +
          ((wf.last_verified_brief && wf.last_verified_brief.as_of_date) || wf.as_of_date || wf.status),
      });
      if (selectedId && wf.workflow_id === selectedId) opt.selected = true;
      select.appendChild(opt);
    });
    return rows;
  }

  function shortId(id) {
    return String(id || "").slice(0, 8);
  }

  // Keep the address bar reproducible: a pinned (historical or linked) brief keeps its run id.
  function syncUrl(workflowId, runId, mode) {
    var url = "/tools/shift?workflow_id=" + encodeURIComponent(workflowId);
    if (runId) url += "&run_id=" + encodeURIComponent(runId);
    if (mode === "none") return;
    if (mode === "push") history.pushState({ workflowId: workflowId, runId: runId || null }, "", url);
    else history.replaceState({ workflowId: workflowId, runId: runId || null }, "", url);
  }

  function hideNewBriefNotice() {
    var box = $("shift-new-brief");
    if (box) box.classList.add("d-none");
  }

  function showNewBriefNotice(asOf) {
    var box = $("shift-new-brief");
    if (!box) return;
    text(
      $("shift-new-brief-text"),
      "A new brief" + (asOf ? " (data date " + asOf + ")" : "") + " was published. You are viewing an earlier brief."
    );
    box.classList.remove("d-none");
  }

  // Load one run's brief + evidence. Throws with a readable message when it cannot be loaded.
  async function fetchRun(workflowId, runId) {
    var q = "?run_id=" + encodeURIComponent(runId);
    var brief = await api("/api/shift/workflows/" + workflowId + "/brief" + q);
    var ev = await api("/api/shift/workflows/" + workflowId + "/evidence" + q);
    brief.evidence = ev;
    return brief;
  }

  async function showRun(runId, opts) {
    opts = opts || {};
    if (!state.workflowId || !runId) return;
    var workflowId = state.workflowId;
    try {
      var brief = await fetchRun(workflowId, runId);
      if (workflowId !== state.workflowId) return;
      clearAskPanel();
      var pinned = runId !== state.latestVerifiedId;
      state.viewRunId = pinned ? runId : null;
      renderWorkspace(brief, { schedule: state.schedule });
      await loadRunHistory(brief.run_id);
      if (!opts.noUrl) syncUrl(workflowId, state.viewRunId, "push");
      if (!pinned) hideNewBriefNotice();
    } catch (err) {
      showAlert("That brief could not be loaded: " + err.message, "danger");
      var select = $("shift-run-select");
      if (select && state.brief) select.value = state.brief.run_id;
    }
  }

  async function openWorkflow(workflowId, opts) {
    opts = opts || {};
    state.quietOpen = !!opts.quiet;
    if (!opts.quiet || state.workflowId !== workflowId) clearAskPanel();
    setBusy(true, "Opening brief…", workflowId);
    try {
      var resume = await api("/api/shift/workflows/" + workflowId + "/resume");
      var wf = resume.workflow;
      if (state.enableFor !== wf.workflow_id) {
        state.enableManual = false;
        state.enableFor = wf.workflow_id;
        var eh = $("shift-enable-hint");
        if (eh) eh.textContent = "";
      }
      state.goalText = wf.goal || "";
      state.workflowId = wf.workflow_id;
      state.latestVerifiedId = wf.last_verified_run_id || null;
      state.viewRunId = null;
      await loadPicker(wf.workflow_id);
      $("shift-goal").value = wf.goal || $("shift-goal").value;
      await refreshDatasets(wf.sales_path, wf.inventory_path);
      state.schedule = resume.schedule || null;
      state.delivery = resume.delivery || null;
      state.blockedAttempt = resume.blocked_attempt || null;
      state.watches = resume.watches || [];
      state.notifications = resume.notifications || [];
      applyScheduleToForm(state.schedule);
      hideNewBriefNotice();
      var renderedBrief = null;
      var pinnedNote = null;

      state.latestAsOf = (resume.brief && resume.brief.as_of_date) || null;
      if (resume.brief && !opts.forceMap) {
        var brief = resume.brief;
        brief.evidence = resume.evidence || brief.evidence || {};
        if ((!brief.timeline || !brief.timeline.length) && resume.timeline) brief.timeline = resume.timeline;
        // A deep link names a specific run: load that run's own brief and evidence.
        if (opts.runId && opts.runId !== brief.run_id) {
          try {
            brief = await fetchRun(wf.workflow_id, opts.runId);
            state.viewRunId = opts.runId;
          } catch (err) {
            pinnedNote =
              "The linked brief (run " + shortId(opts.runId) + ") could not be loaded: " + err.message +
              " Showing the latest verified brief instead.";
          }
        } else if (opts.runId && opts.runId === brief.run_id) {
          state.viewRunId = opts.runId;
        }
        renderWorkspace(brief, {
          schedule: state.schedule,
          delivery: resume.delivery,
          blocked_attempt: resume.blocked_attempt,
          timeline: resume.timeline,
          tool_calls: resume.tool_calls,
          watches: state.watches,
          notifications: state.notifications,
        });
        renderedBrief = brief;
        await loadRunHistory(brief.run_id);
        if (state.viewRunId && state.viewRunId !== state.latestVerifiedId) {
          // Pinned to a past brief: say so if a newer one already exists.
          showNewBriefNotice(resume.brief && resume.brief.as_of_date);
        }
      } else if (wf.sales_path && wf.inventory_path) {
        showStep("shift-step-map");
        var salesSchema = await api("/api/shift/inspect?file_path=" + encodeURIComponent(wf.sales_path));
        var invSchema = await api("/api/shift/inspect?file_path=" + encodeURIComponent(wf.inventory_path));
        state.salesColumns = salesSchema.columns;
        state.inventoryColumns = invSchema.columns;
        var proposals =
          resume.proposals ||
          (await api("/api/shift/workflows/" + workflowId + "/propose-mappings", { method: "POST", body: "{}" }));
        state.proposals = proposals;
        renderPlan(proposals.plan);
        renderMappingEditors(proposals);
        renderAsOfBanner(proposals.as_of, proposals.coverage);
      } else {
        showStep("shift-step-goal");
      }
      syncUrl(wf.workflow_id, state.viewRunId, opts.noUrl ? "none" : "replace");
      if (renderedBrief && $("shift-alert")) clearChildren($("shift-alert"));
      if (pinnedNote) showAlert(pinnedNote, "warning");
      else if (!opts.quiet && renderedBrief && renderedBrief.status === "succeeded") {
        showAlert(
          state.viewRunId
            ? "Opened the brief for " + (renderedBrief.as_of_date || "that date") + "."
            : "Opened latest verified brief.",
          "success"
        );
      } else if (!opts.quiet && !renderedBrief) {
        showAlert("Opened workflow. No verified brief exists yet; finish the steps to publish your first one.", "info");
      }
      if (renderedBrief) startLive();
      else stopLive();
    } finally {
      state.quietOpen = false;
      setBusy(false);
    }
  }

  // ---- Live workspace: keep an open tab current without a reload -------------------------

  function stopLive() {
    if (state.liveTimer) clearInterval(state.liveTimer);
    state.liveTimer = null;
  }

  function startLive() {
    stopLive();
    state.liveSig = "";
    state.liveTimer = setInterval(pollLive, 4000);
  }

  async function pollLive() {
    if (state.liveBusy || !state.workflowId || document.hidden || state.busy || state.asking) return;
    var view = $("shift-view-workspace");
    if (!view || !view.classList.contains("is-active")) return;
    var workflowId = state.workflowId;
    state.liveBusy = true;
    try {
      var live = await api("/api/shift/workflows/" + workflowId + "/live");
      if (workflowId !== state.workflowId || state.busy || state.asking) return;
      await applyLive(live);
    } catch (err) {
      // transient network or auth errors: try again on the next tick
    } finally {
      state.liveBusy = false;
    }
  }

  async function applyLive(live) {
    var sig = JSON.stringify([live.schedule, live.delivery, live.blocked_attempt, live.watches, live.notifications]);
    if (sig !== state.liveSig) {
      state.liveSig = sig;
      state.notifications = live.notifications || [];
      state.watches = live.watches || [];
      renderSchedule(live.schedule || null);
      renderDelivery(live.delivery);
      renderBlocker(live.blocked_attempt, state.brief);
      renderNotifications(state.notifications);
      renderWatches(state.watches);
      if (state.brief) renderMeta(state.brief, live.schedule || null);
      updateSampleButton();
    }
    var latest = live.last_verified_run_id;
    if (!latest || latest === state.latestVerifiedId) return;
    state.latestVerifiedId = latest;
    state.latestAsOf = live.verified_as_of_date || state.latestAsOf;
    updateSampleButton();
    // The workflow picker shows the newest verified date, so refresh it on every publication.
    loadPicker(state.workflowId).catch(function () {});
    if (state.brief) renderBlocker(live.blocked_attempt, state.brief);
    if (state.viewRunId) {
      // Reviewing history: keep the selection and say a newer brief exists.
      showNewBriefNotice(live.verified_as_of_date);
      if (state.brief) await loadRunHistory(state.brief.run_id);
      return;
    }
    await refreshLatestBrief();
  }

  async function refreshLatestBrief() {
    var workflowId = state.workflowId;
    var resume = await api("/api/shift/workflows/" + workflowId + "/resume");
    if (workflowId !== state.workflowId || !resume.brief) return;
    var brief = resume.brief;
    brief.evidence = resume.evidence || brief.evidence || {};
    if ((!brief.timeline || !brief.timeline.length) && resume.timeline) brief.timeline = resume.timeline;
    state.latestVerifiedId = resume.workflow.last_verified_run_id || state.latestVerifiedId;
    state.latestAsOf = brief.as_of_date || state.latestAsOf;
    state.viewRunId = null;
    state.schedule = resume.schedule || null;
    state.watches = resume.watches || [];
    state.notifications = resume.notifications || [];
    renderWorkspace(brief, {
      schedule: state.schedule,
      delivery: resume.delivery,
      blocked_attempt: resume.blocked_attempt,
      timeline: resume.timeline,
      tool_calls: resume.tool_calls,
      watches: state.watches,
      notifications: state.notifications,
    });
    await loadRunHistory(brief.run_id);
    loadPicker(workflowId).catch(function () {});
    syncUrl(workflowId, null, "replace");
    hideNewBriefNotice();
    // A previous Ask answer belongs to the earlier brief: label it instead of clearing it.
    var ans = $("shift-ask-answer");
    if (ans && ans.textContent && state.askRunId && state.askRunId !== brief.run_id && !ans.querySelector(".shift-ask-stale")) {
      ans.appendChild(el("div", { className: "shift-meta shift-ask-stale mt-1", text: "This answer used an earlier brief." }));
    }
    showAlert("Updated with the new brief for " + (brief.as_of_date || "the latest data date") + ".", "success");
  }

  function renderPlan(plan) {
    var box = $("shift-plan");
    if (!box) return;
    clearChildren(box);
    if (!plan) return;
    box.appendChild(el("div", { text: plan.summary || "Stockout plan" }));
  }

  function renderAsOfBanner(asOf, coverage) {
    var box = $("shift-asof-banner");
    if (!box) return;
    clearChildren(box);
    if (asOf) box.appendChild(el("div", { text: "As-of " + (asOf.as_of_date || "") + (asOf.reason ? " — " + asOf.reason : "") }));
    if (coverage) box.appendChild(el("div", { className: "shift-meta", text: coverage.message || coverage.status || "" }));
  }

  function renderMappingEditors(proposals) {
    function fill(containerId, items, columns) {
      var box = $(containerId);
      if (!box) return;
      clearChildren(box);
      (items || []).forEach(function (p) {
        var row = el("div", { className: "shift-map-row" });
        row.appendChild(el("div", { className: "shift-map-label", text: p.label || p.canonical }));
        var select = el("select", { className: "form-select form-select-sm", dataset: { canonical: p.canonical, dataset: p.dataset } });
        select.appendChild(el("option", { value: "", text: "—" }));
        (columns || []).forEach(function (c) {
          var opt = el("option", { value: c, text: c });
          if (p.source_column === c) opt.selected = true;
          select.appendChild(opt);
        });
        row.appendChild(select);
        row.appendChild(el("div", { className: "shift-confidence", text: Math.round((p.confidence || 0) * 100) + "%" }));
        box.appendChild(row);
      });
    }
    fill("shift-map-sales", proposals.sales, state.salesColumns);
    fill("shift-map-inventory", proposals.inventory, state.inventoryColumns);
  }

  function collectMappings() {
    function read(containerId) {
      var map = {};
      var box = $(containerId);
      if (!box) return map;
      box.querySelectorAll("select").forEach(function (sel) {
        if (sel.value) map[sel.dataset.canonical] = sel.value;
      });
      return map;
    }
    return { sales: read("shift-map-sales"), inventory: read("shift-map-inventory") };
  }

  function readInt(id, fallback) {
    var node = $(id);
    if (!node || node.value === "" || node.value == null) return fallback;
    var n = Number(node.value);
    return isFinite(n) ? n : fallback;
  }

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  // The schedule exactly as it would be submitted right now.
  function effectiveSchedule() {
    var mode = scheduleMode();
    return {
      mode: mode,
      hour: readInt("shift-schedule-hour", 9),
      minute: readInt("shift-schedule-minute", 0),
      timezone: ($("shift-tz") && $("shift-tz").value.trim()) || "Asia/Kolkata",
      interval: readInt("shift-interval", 20),
    };
  }

  function updateSchedulePreview(source) {
    var box = $("shift-interpret-preview");
    if (!box) return;
    var sch = effectiveSchedule();
    var origin = state.scheduleManual
      ? "set by you"
      : source === "instruction"
      ? "from your instruction"
      : source === "default"
      ? "default time, none found in your instruction"
      : "";
    if (sch.mode === "interval") {
      box.textContent = "Shift will check every " + sch.interval + " seconds (demo interval).";
    } else {
      box.textContent =
        "Shift will check daily at " + pad2(sch.hour) + ":" + pad2(sch.minute) + " " + sch.timezone + (origin ? " · " + origin : "");
    }
    var reset = $("shift-schedule-reset");
    if (reset) reset.classList.toggle("d-none", !state.scheduleManual);
  }

  function applyScheduleToForm(schedule) {
    if (!schedule || !schedule.schedule_type) return;
    var daily = $("shift-sched-daily");
    var interval = $("shift-sched-interval");
    if (daily) daily.checked = schedule.schedule_type === "cron_daily";
    if (interval) interval.checked = schedule.schedule_type !== "cron_daily";
    syncScheduleModeUi();
    if (schedule.hour != null && $("shift-schedule-hour")) $("shift-schedule-hour").value = schedule.hour;
    if (schedule.minute != null && $("shift-schedule-minute")) $("shift-schedule-minute").value = schedule.minute;
    if (schedule.timezone && $("shift-tz")) $("shift-tz").value = schedule.timezone;
    if (schedule.interval_seconds && $("shift-interval")) $("shift-interval").value = schedule.interval_seconds;
    // What is saved is authoritative; never let a later review overwrite it silently.
    state.scheduleManual = true;
    updateSchedulePreview();
  }

  async function reviewInstruction() {
    var result = await api("/api/shift/agent/interpret", {
      method: "POST",
      body: JSON.stringify({
        instruction: $("shift-goal").value.trim(),
        sales_path: ($("shift-sales") && $("shift-sales").value) || "uploads/preview.csv",
        inventory_path: ($("shift-inventory") && $("shift-inventory").value) || "uploads/preview.csv",
      }),
    });
    var s = result.schedule || {};
    // Inferred time fills the form only until the user edits it themselves.
    if (!state.scheduleManual) {
      if ($("shift-schedule-hour") && s.hour != null) $("shift-schedule-hour").value = s.hour;
      if ($("shift-schedule-minute") && s.minute != null) $("shift-schedule-minute").value = s.minute;
    }
    state.interpretedSource = s.time_source || null;
    updateSchedulePreview(state.interpretedSource);
    var box = $("shift-interpret-preview");
    if (box && result.clarification) box.textContent = result.clarification;
    renderDiagnostics("Instruction", result);
    return result;
  }

  async function activateContinuous() {
    var sales = $("shift-sales").value;
    var inv = $("shift-inventory").value;
    if (!sales || !inv) {
      showAlert("Select sales and inventory first.", "warning");
      return;
    }
    setBusy(true, "Activating…", "Inspect → Map → Quality → Calculate → Verify → Publish");
    try {
      await reviewInstruction();
      var sch = effectiveSchedule();
      var result = await api("/api/shift/agent/activate", {
        method: "POST",
        body: JSON.stringify({
          instruction: $("shift-goal").value.trim(),
          sales_path: sales,
          inventory_path: inv,
          timezone: sch.timezone,
          schedule_type: sch.mode,
          interval_seconds: sch.interval,
          hour: sch.hour,
          minute: sch.minute,
          run_now: true,
          run_async: true,
        }),
      });
      state.workflowId = result.workflow_id;
      history.replaceState({}, "", "/tools/shift?workflow_id=" + encodeURIComponent(result.workflow_id));
      showStep("shift-step-agent");
      renderToolCalls(result.tool_calls || [], "shift-setup-tool-calls");
      renderTimelineInto($("shift-setup-timeline"), result.timeline || []);
      if (result.status === "activating") {
        await pollActivation(result.workflow_id);
      }
      await openWorkflow(result.workflow_id, { quiet: true });
      showAlert("Continuous workflow activated.", "success");
    } catch (err) {
      showAlert(err.message, "danger");
    } finally {
      setBusy(false);
    }
  }

  function renderTimelineInto(box, timeline) {
    if (!box) return;
    clearChildren(box);
    (timeline || []).forEach(function (step) {
      var row = el("div", { className: "shift-timeline-step" });
      row.appendChild(el("div", { className: "shift-dot " + (step.status || "waiting") }));
      var body = el("div");
      body.appendChild(el("div", { text: (step.label || step.id) + " · " + (step.status || "") }));
      if (step.detail) body.appendChild(el("div", { className: "shift-meta", text: step.detail }));
      row.appendChild(body);
      box.appendChild(row);
    });
  }

  async function pollActivation(workflowId) {
    for (var i = 0; i < 90; i++) {
      var resume = await api("/api/shift/workflows/" + workflowId + "/resume");
      var agent = (resume.workflow.rules && resume.workflow.rules.agent) || {};
      renderToolCalls(resume.tool_calls || agent.tool_calls || [], "shift-setup-tool-calls");
      renderTimelineInto($("shift-setup-timeline"), resume.timeline || agent.timeline || []);
      if (resume.brief && (agent.status_note === "active" || resume.brief.status === "succeeded")) return resume;
      if (agent.status_note === "needs_decisions" || agent.status_note === "blocked_quality" || agent.status_note === "failed") {
        return resume;
      }
      await new Promise(function (r) {
        setTimeout(r, 700);
      });
    }
    throw new Error("Activation timed out");
  }

  async function startGuided(useSamples) {
    var payload = {
      goal: $("shift-goal").value.trim(),
      sales_path: $("shift-sales").value || null,
      inventory_path: $("shift-inventory").value || null,
      use_samples: !!useSamples,
      lookback_days: Number($("shift-lookback").value || 7),
      risk_days: Number($("shift-risk").value || 7),
    };
    if (!useSamples && (!payload.sales_path || !payload.inventory_path)) {
      showAlert("Select sales and inventory, or use samples.", "warning");
      return;
    }
    setBusy(true, "Starting…");
    try {
      if (useSamples) {
        var samples = await api("/api/shift/samples?fixture=A", { method: "POST", body: "{}" });
        payload.sales_path = samples.sales_path;
        payload.inventory_path = samples.inventory_path;
        await refreshDatasets(samples.sales_path, samples.inventory_path);
      }
      var wf = await api("/api/shift/workflows", { method: "POST", body: JSON.stringify(payload) });
      await openWorkflow(wf.workflow_id, { forceMap: true });
    } finally {
      setBusy(false);
    }
  }

  // Technical diagnostics live under "Run activity", never in the answer text.
  function renderDiagnostics(label, result) {
    var box = $("shift-interpreter-meta");
    if (!box || !result) return;
    var m = result.interpreter_meta || {};
    state.diag = state.diag || {};
    var parts = [
      "Interpreter: " + (m.used_model ? "model" : "rules"),
      m.provider ? "provider " + m.provider : null,
      m.model ? "model " + m.model : null,
      m.selected_tool ? "tool " + m.selected_tool : null,
      m.result ? "result " + m.result : null,
      m.latency_ms != null ? "latency " + m.latency_ms + " ms" : null,
      m.reasoning_effort ? "reasoning " + m.reasoning_effort : null,
      m.total_tokens != null ? "tokens " + m.total_tokens : null,
      m.cost_usd != null ? "cost $" + Number(m.cost_usd).toFixed(6) : null,
      m.fallback_reason ? "fallback: " + m.fallback_reason : null,
      m.authorization_attempt_blocked ? "model approval attempt ignored" : null,
    ].filter(Boolean);
    state.diag[label] = label + " · " + parts.join(" · ");
    if (result.llm_usage && result.llm_usage.total) {
      var t = result.llm_usage.total;
      state.diag["Workflow usage"] =
        "Workflow usage · " + t.model_used + " model answers · " + t.fallbacks + " rules answers · " +
        t.total_tokens + " tokens · " + t.latency_ms + " ms model time · $" + Number(t.cost_usd).toFixed(6) +
        (result.llm_usage.cost_is_complete ? "" : " (some costs unknown)") + " · scheduled runs: 0 model calls";
    }
    clearChildren(box);
    Object.keys(state.diag).forEach(function (k) {
      box.appendChild(el("div", { text: state.diag[k] }));
    });
  }

  function toolStatusLabel(status) {
    return status === "needs_approval" ? "waiting for your approval" : status;
  }

  function renderAskTools(box, calls) {
    clearChildren(box);
    calls.forEach(function (c) {
      box.appendChild(el("div", { text: c.tool + " · " + toolStatusLabel(c.status) }));
    });
  }

  async function askShift(question) {
    if (!state.workflowId) {
      showAlert("Open a workflow first.", "warning");
      return;
    }
    var q = (question || ($("shift-ask-input") && $("shift-ask-input").value) || "").trim();
    if (!q) return;
    var runId =
      (state.brief && state.brief.run_id) ||
      ($("shift-run-select") && $("shift-run-select").value) ||
      null;
    var token = ++state.askToken;
    state.asking = true;
    state.askRunId = runId;
    setBusy(true, "Asking Shift…");
    try {
      var payload = { question: q };
      if (runId) payload.run_id = runId;
      var result = await api("/api/shift/workflows/" + state.workflowId + "/ask", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (token !== state.askToken) return;
      var ans = $("shift-ask-answer");
      if (ans) {
        var body = result.answer || "";
        if (result.brief_url) {
          clearChildren(ans);
          ans.appendChild(document.createTextNode(body + "\n\n"));
          var link = el("a", { href: result.brief_url, text: "Open brief (" + (result.as_of_date || "verified") + ")" });
          ans.appendChild(link);
        } else {
          ans.textContent = body;
        }
      }
      var tools = $("shift-ask-tools");
      if (tools) {
        clearChildren(tools);
        renderAskTools(tools, result.tool_calls || []);
      }
      renderDiagnostics("Ask Shift", result);
      var prop = $("shift-ask-proposal");
      if (result.proposal && prop) {
        prop.classList.remove("d-none");
        clearChildren(prop);
        prop.appendChild(el("div", { text: result.proposal.summary || "Approve watch?" }));
        var approve = el("button", { type: "button", className: "btn btn-sm btn-primary mt-2", text: "Approve watch" });
        approve.addEventListener("click", function () {
          // One approval per proposal: ignore repeats while a request is pending.
          if (state.approving || approve.disabled) return;
          state.approving = true;
          approve.disabled = true;
          approve.textContent = "Saving…";
          api("/api/shift/workflows/" + state.workflowId + "/ask", {
            method: "POST",
            body: JSON.stringify({
              question: q,
              run_id: runId,
              approve_watch: true,
              proposal_id: result.proposal.proposal_id,
              watch_product_id: result.proposal.product_id,
              watch_threshold_days: result.proposal.threshold_days,
            }),
          })
            .then(function (r) {
              // The proposal is done: clear it so it cannot be approved again.
              prop.classList.add("d-none");
              clearChildren(prop);
              // The answer above must stop asking for approval now that it is done.
              var answerBox = $("shift-ask-answer");
              if (answerBox) answerBox.textContent = r.answer || "Watch saved.";
              var toolsBox = $("shift-ask-tools");
              if (toolsBox) renderAskTools(toolsBox, r.tool_calls && r.tool_calls.length ? r.tool_calls : [{ tool: "create_cover_watch", status: "ok" }]);
              showAlert(r.answer || "Watch saved.", "success");
              if (r.watches) renderWatches(r.watches);
              if (r.notifications) renderNotifications(r.notifications);
            })
            .catch(function (err) {
              approve.disabled = false;
              approve.textContent = "Approve watch";
              showAlert(err.message, "danger");
            })
            .then(function () {
              state.approving = false;
            });
        });
        prop.appendChild(approve);
      } else if (prop) {
        prop.classList.add("d-none");
      }
      if (result.watches) renderWatches(result.watches);
      if (result.notifications) renderNotifications(result.notifications);
    } catch (err) {
      if (token !== state.askToken) return;
      showAlert(err.message, "danger");
    } finally {
      if (token === state.askToken) {
        state.asking = false;
        setBusy(false);
      }
    }
  }

  async function patchSchedule(payload) {
    if (!state.workflowId) return;
    var result = await api("/api/shift/workflows/" + state.workflowId + "/schedule", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderSchedule(result.schedule || null);
    if (state.brief) renderMeta(state.brief, result.schedule || null);
    if (payload.run_now) await openWorkflow(state.workflowId, { quiet: true });
    return result;
  }

  async function deliverPair() {
    if (!state.workflowId) return;
    var salesInput = $("shift-deliver-sales");
    var invInput = $("shift-deliver-inventory");
    if (!salesInput.files[0] || !invInput.files[0]) {
      showAlert("Choose both sales and inventory files.", "warning");
      return;
    }
    var form = new FormData();
    form.append("sales", salesInput.files[0]);
    form.append("inventory", invInput.files[0]);
    var delivery = await api("/api/shift/workflows/" + state.workflowId + "/deliver", {
      method: "POST",
      body: form,
      headers: {},
    });
    renderDelivery(delivery);
    showAlert("Batch " + (delivery.batch_id || "") + " queued for the next check.", "success");
  }

  async function deliverSample() {
    if (!state.workflowId) return;
    var next = nextSample();
    if (!next) {
      showAlert("There are no further sample deliveries after this data date.", "info");
      return;
    }
    if (state.delivery && (state.delivery.status === "queued" || state.delivery.status === "processing")) {
      showAlert("A batch is already waiting for the next check. Wait for it to publish before loading another.", "warning");
      return;
    }
    var delivery = await api(
      "/api/shift/workflows/" + state.workflowId + "/deliver-sample?fixture=" + encodeURIComponent(next.fixture),
      { method: "POST", body: "{}" }
    );
    renderDelivery(delivery);
    state.liveSig = "";
    showAlert("Sample batch " + (delivery.batch_id || "") + " queued for " + next.label + ".", "success");
  }

  async function uploadFile(fileInput, role) {
    var file = fileInput.files && fileInput.files[0];
    if (!file) return;
    var form = new FormData();
    form.append("file", file);
    var result = await api("/api/ingestion/upload-file", { method: "POST", body: form, headers: {} });
    var path = result.file_path || result.path;
    await refreshDatasets(role === "sales" ? path : null, role === "inventory" ? path : null);
    if (role === "sales") $("shift-sales").value = path;
    if (role === "inventory") $("shift-inventory").value = path;
  }

  function wireUpload(btnId, inputId, role) {
    var btn = $(btnId);
    var input = $(inputId);
    if (!btn || !input) return;
    btn.addEventListener("click", function () {
      input.click();
    });
    input.addEventListener("change", function () {
      uploadFile(input, role).catch(function (err) {
        showAlert(err.message, "danger");
      });
    });
  }

  // Events
  $("shift-new") &&
    $("shift-new").addEventListener("click", function () {
      stopLive();
      state.workflowId = null;
      state.viewRunId = null;
      state.latestVerifiedId = null;
      state.scheduleManual = false;
      hideNewBriefNotice();
      updateSchedulePreview();
      history.replaceState({}, "", "/tools/shift");
      showStep("shift-step-goal");
    });
  $("shift-open-setup") &&
    $("shift-open-setup").addEventListener("click", function () {
      showStep("shift-step-goal");
    });
  $("shift-workflow-picker") &&
    $("shift-workflow-picker").addEventListener("change", function (e) {
      if (e.target.value) openWorkflow(e.target.value).catch(function (err) {
        showAlert(err.message, "danger");
      });
    });
  $("shift-run-select") &&
    $("shift-run-select").addEventListener("change", function (e) {
      if (!state.workflowId || !e.target.value) return;
      showRun(e.target.value);
    });
  $("shift-new-brief-view") &&
    $("shift-new-brief-view").addEventListener("click", function () {
      if (!state.workflowId) return;
      state.viewRunId = null;
      hideNewBriefNotice();
      refreshLatestBrief().catch(function (err) {
        showAlert(err.message, "danger");
      });
    });
  window.addEventListener("popstate", function () {
    var p = new URLSearchParams(window.location.search);
    var wf = p.get("workflow_id");
    var run = p.get("run_id");
    if (!wf) {
      stopLive();
      state.workflowId = null;
      showStep("shift-step-goal");
      return;
    }
    if (wf === state.workflowId && state.brief) {
      showRun(run || state.latestVerifiedId, { noUrl: true });
    } else {
      openWorkflow(wf, { quiet: true, runId: run, noUrl: true }).catch(function (err) {
        showAlert(err.message, "danger");
      });
    }
  });
  $("shift-toggle-deliver") &&
    $("shift-toggle-deliver").addEventListener("click", function () {
      $("shift-deliver-drawer").classList.toggle("d-none");
    });
  $("shift-toggle-schedule") &&
    $("shift-toggle-schedule").addEventListener("click", function () {
      $("shift-schedule-drawer").classList.toggle("d-none");
    });
  $("shift-activate") && $("shift-activate").addEventListener("click", function () { activateContinuous(); });
  $("shift-review") && $("shift-review").addEventListener("click", function () { reviewInstruction().catch(function (e) { showAlert(e.message, "danger"); }); });
  $("shift-use-samples") && $("shift-use-samples").addEventListener("click", function () { startGuided(true); });
  $("shift-start") && $("shift-start").addEventListener("click", function () { startGuided(false); });
  $("shift-pause") && $("shift-pause").addEventListener("click", function () { patchSchedule({ paused: true }).catch(function (e) { showAlert(e.message, "danger"); }); });
  $("shift-resume-sched") && $("shift-resume-sched").addEventListener("click", function () { patchSchedule({ paused: false }).catch(function (e) { showAlert(e.message, "danger"); }); });
  $("shift-run-now") && $("shift-run-now").addEventListener("click", function () { patchSchedule({ run_now: true, run_async: true }).catch(function (e) { showAlert(e.message, "danger"); }); });
  $("shift-deliver") && $("shift-deliver").addEventListener("click", function () { deliverPair().catch(function (e) { showAlert(e.message, "danger"); }); });
  $("shift-deliver-sample") && $("shift-deliver-sample").addEventListener("click", function () { deliverSample().catch(function (e) { showAlert(e.message, "danger"); }); });
  $("shift-ask-send") && $("shift-ask-send").addEventListener("click", function () { askShift(); });
  document.querySelectorAll("[data-ask]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if ($("shift-ask-input")) $("shift-ask-input").value = btn.getAttribute("data-ask");
      askShift(btn.getAttribute("data-ask"));
    });
  });
  $("shift-confirm-map") &&
    $("shift-confirm-map").addEventListener("click", function () {
      if (!state.workflowId) return;
      var maps = collectMappings();
      api("/api/shift/workflows/" + state.workflowId + "/confirm-mappings", {
        method: "POST",
        body: JSON.stringify({
          sales: maps.sales,
          inventory: maps.inventory,
          lookback_days: Number($("shift-lookback").value || 7),
          risk_days: Number($("shift-risk").value || 7),
          as_of_date: $("shift-asof").value || null,
        }),
      })
        .then(function () {
          return api("/api/shift/workflows/" + state.workflowId + "/quality", { method: "POST", body: "{}" });
        })
        .then(function (q) {
          var box = $("shift-quality-summary");
          clearChildren(box);
          box.appendChild(el("div", { text: (q.summary && q.summary.headline) || "Quality finished" }));
          showStep("shift-step-quality");
        })
        .catch(function (err) {
          showAlert(err.message, "danger");
        });
    });
  $("shift-run") &&
    $("shift-run").addEventListener("click", function () {
      if (!state.workflowId) return;
      api("/api/shift/workflows/" + state.workflowId + "/run", { method: "POST", body: JSON.stringify({ run_async: false }) })
        .then(function () {
          return openWorkflow(state.workflowId, { quiet: true });
        })
        .catch(function (err) {
          showAlert(err.message, "danger");
        });
    });

  document.querySelectorAll('input[name="shift-sched-mode"]').forEach(function (node) {
    node.addEventListener("change", function () {
      syncScheduleModeUi();
      updateSchedulePreview(state.interpretedSource);
    });
  });
  // A time the user typed is theirs: later instruction reviews must not overwrite it.
  ["shift-schedule-hour", "shift-schedule-minute"].forEach(function (id) {
    $(id) &&
      $(id).addEventListener("input", function () {
        state.scheduleManual = true;
        updateSchedulePreview(state.interpretedSource);
      });
  });
  ["shift-tz", "shift-interval"].forEach(function (id) {
    $(id) &&
      $(id).addEventListener("input", function () {
        updateSchedulePreview(state.interpretedSource);
      });
  });
  var reviewTimer = null;
  $("shift-goal") &&
    $("shift-goal").addEventListener("input", function () {
      clearTimeout(reviewTimer);
      reviewTimer = setTimeout(function () {
        reviewInstruction().catch(function () {});
      }, 500);
    });
  $("shift-schedule-reset") &&
    $("shift-schedule-reset").addEventListener("click", function () {
      state.scheduleManual = false;
      reviewInstruction().catch(function (e) {
        showAlert(e.message, "danger");
      });
    });
  ["shift-enable-hour", "shift-enable-minute", "shift-enable-tz"].forEach(function (id) {
    $(id) &&
      $(id).addEventListener("input", function () {
        state.enableManual = true;
        var hint = $("shift-enable-hint");
        if (hint) hint.textContent = "Using the time you entered.";
      });
  });
  $("shift-oneoff-activate") &&
    $("shift-oneoff-activate").addEventListener("click", function () {
      var drawer = $("shift-schedule-drawer");
      if (drawer) drawer.classList.remove("d-none");
      var hour = $("shift-enable-hour");
      if (hour) {
        hour.scrollIntoView({ block: "center" });
        hour.focus();
      }
    });
  $("shift-enable-schedule") &&
    $("shift-enable-schedule").addEventListener("click", function () {
      var hour = readInt("shift-enable-hour", 9);
      var minute = readInt("shift-enable-minute", 0);
      var tz = ($("shift-enable-tz") && $("shift-enable-tz").value.trim()) || "Asia/Kolkata";
      patchSchedule({ enabled: true, schedule_type: "cron_daily", hour: hour, minute: minute, timezone: tz })
        .then(function () {
          showAlert("Daily checks start at " + pad2(hour) + ":" + pad2(minute) + " " + tz + ".", "success");
        })
        .catch(function (e) {
          showAlert(e.message, "danger");
        });
    });
  syncScheduleModeUi();
  wireUpload("shift-upload-sales-btn", "shift-upload-sales", "sales");
  wireUpload("shift-upload-inventory-btn", "shift-upload-inventory", "inventory");

  refreshDatasets().catch(function () {});
  loadPicker().catch(function () {});
  reviewInstruction().catch(function () {});

  var params = new URLSearchParams(window.location.search);
  var wfId = params.get("workflow_id");
  if (wfId) {
    openWorkflow(wfId, { quiet: true, runId: params.get("run_id") || null }).catch(function (err) {
      showAlert(err.message, "danger");
    });
  }
})();
