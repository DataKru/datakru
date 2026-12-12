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
  };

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
    if (brief.diff) {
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

  function renderSchedule(schedule) {
    var box = $("shift-schedule-panel");
    if (!box) return;
    clearChildren(box);
    state.schedule = schedule || null;
    if (!schedule) {
      box.appendChild(el("div", { text: "No schedule yet." }));
      return;
    }
    var mode = schedule.schedule_type === "cron_daily" ? "Daily" : "Demo interval";
    var local =
      schedule.local_time ||
      (schedule.hour != null
        ? String(schedule.hour).padStart(2, "0") + ":" + String(schedule.minute || 0).padStart(2, "0")
        : null);
    box.appendChild(
      el("div", {
        text:
          (schedule.enabled && !schedule.paused ? "Active" : "Paused") +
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
    if (schedule.next_run_at) {
      box.appendChild(el("div", { text: "Next check: " + formatNextRun(schedule.next_run_at, schedule.timezone) }));
    }
  }

  function renderDelivery(delivery) {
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
          (delivery.message ? " — " + delivery.message : ""),
      })
    );
  }

  function renderBlocker(blocked, brief) {
    var box = $("shift-blocker");
    if (!box) return;
    if (!blocked || !blocked.reason) {
      box.classList.add("d-none");
      clearChildren(box);
      return;
    }
    box.classList.remove("d-none");
    clearChildren(box);
    box.appendChild(el("strong", { text: "Delivery blocked" }));
    box.appendChild(el("div", { className: "mt-1", text: blocked.reason }));
    if (brief && brief.as_of_date) {
      box.appendChild(
        el("div", {
          className: "shift-meta mt-1",
          text: "Last verified brief from " + brief.as_of_date + " stays visible below.",
        })
      );
    }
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
    var links = el("div", { className: "mt-2 d-flex flex-wrap gap-2" });
    links.appendChild(el("a", { className: "btn btn-sm btn-outline-secondary", href: safeHref(ev.jobs_url || (brief.job_id ? "/tools/jobs?job_id=" + brief.job_id : "/tools/jobs")), text: "Job" }));
    links.appendChild(el("a", { className: "btn btn-sm btn-outline-secondary", href: safeHref(ev.lineage_url || "/tools/lineage"), text: "Lineage" }));
    links.appendChild(el("a", { className: "btn btn-sm btn-outline-secondary", href: safeHref(ev.explore_url || "/tools/eda"), text: "Explore" }));
    box.appendChild(links);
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

  function renderWorkspace(brief, extras) {
    extras = extras || {};
    state.brief = brief;
    showView("workspace");
    var summary = summarizeBrief(brief);
    text($("shift-headline"), summary.headline);
    text($("shift-lede"), summary.lede);
    text($("shift-change"), summary.change);
    var meta = $("shift-meta-row");
    clearChildren(meta);
    meta.appendChild(el("span", { html: "Data date <strong>" + (brief.as_of_date || "—") + "</strong>" }));
    var schedule = extras.schedule || state.schedule;
    if (schedule) {
      meta.appendChild(
        el("span", {
          html:
            "Schedule <strong>" +
            (schedule.enabled && !schedule.paused ? "active" : "paused") +
            "</strong>",
        })
      );
      if (schedule.next_run_at) {
        meta.appendChild(
          el("span", {
            html: "Next check <strong>" + formatNextRun(schedule.next_run_at, schedule.timezone) + "</strong>",
          })
        );
      }
    }
    if (brief.job_id) meta.appendChild(el("span", { html: "Job <strong>" + brief.job_id.slice(0, 8) + "</strong>" }));
    renderHorizontalChart(brief);
    renderBriefTable(brief);
    renderEvidence(brief);
    renderTimeline(brief.timeline || extras.timeline || [], !!extras.forceTimeline);
    renderToolCalls(brief.tool_calls || extras.tool_calls || []);
    renderSchedule(schedule);
    renderDelivery(extras.delivery);
    renderBlocker(extras.blocked_attempt, brief);
    renderNotifications(extras.notifications || state.notifications);
    renderWatches(extras.watches || state.watches);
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
        text: (wf.goal || "Stockout").slice(0, 48) + " · " + (wf.as_of_date || wf.status),
      });
      if (selectedId && wf.workflow_id === selectedId) opt.selected = true;
      select.appendChild(opt);
    });
    return rows;
  }

  async function openWorkflow(workflowId, opts) {
    opts = opts || {};
    state.quietOpen = !!opts.quiet;
    if (!opts.quiet || state.workflowId !== workflowId) clearAskPanel();
    setBusy(true, "Opening brief…", workflowId);
    try {
      var resume = await api("/api/shift/workflows/" + workflowId + "/resume");
      var wf = resume.workflow;
      state.workflowId = wf.workflow_id;
      history.replaceState({}, "", "/tools/shift?workflow_id=" + encodeURIComponent(wf.workflow_id));
      await loadPicker(wf.workflow_id);
      $("shift-goal").value = wf.goal || $("shift-goal").value;
      await refreshDatasets(wf.sales_path, wf.inventory_path);
      state.schedule = resume.schedule || (wf.rules && wf.rules.schedule);
      state.watches = resume.watches || [];
      state.notifications = resume.notifications || [];

      if (resume.brief && !opts.forceMap) {
        var brief = resume.brief;
        brief.evidence = resume.evidence || brief.evidence || {};
        if ((!brief.timeline || !brief.timeline.length) && resume.timeline) brief.timeline = resume.timeline;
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
      if (!opts.quiet) showAlert("Opened latest verified brief.", "success");
    } finally {
      state.quietOpen = false;
      setBusy(false);
    }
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

  async function reviewInstruction() {
    var result = await api("/api/shift/agent/interpret", {
      method: "POST",
      body: JSON.stringify({
        instruction: $("shift-goal").value.trim(),
        sales_path: ($("shift-sales") && $("shift-sales").value) || "uploads/preview.csv",
        inventory_path: ($("shift-inventory") && $("shift-inventory").value) || "uploads/preview.csv",
      }),
    });
    var box = $("shift-interpret-preview");
    var s = result.schedule || {};
    if ($("shift-schedule-hour") && s.hour != null) $("shift-schedule-hour").value = s.hour;
    if ($("shift-schedule-minute") && s.minute != null) $("shift-schedule-minute").value = s.minute;
    if (box) {
      box.textContent =
        "Understood: " +
        String(s.hour != null ? s.hour : 9).padStart(2, "0") +
        ":" +
        String(s.minute || 0).padStart(2, "0") +
        " " +
        (s.timezone || "Asia/Kolkata") +
        " · interpreter " +
        (result.interpreter || "rules");
    }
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
      var result = await api("/api/shift/agent/activate", {
        method: "POST",
        body: JSON.stringify({
          instruction: $("shift-goal").value.trim(),
          sales_path: sales,
          inventory_path: inv,
          timezone: ($("shift-tz") && $("shift-tz").value) || "Asia/Kolkata",
          schedule_type: scheduleMode(),
          interval_seconds: Number(($("shift-interval") && $("shift-interval").value) || 20),
          hour: Number(($("shift-schedule-hour") && $("shift-schedule-hour").value) || 9),
          minute: Number(($("shift-schedule-minute") && $("shift-schedule-minute").value) || 0),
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
          ans.appendChild(
            document.createTextNode(
              result.interpreter === "rules"
                ? "\n\n(Interpreter: rules" +
                    (result.interpreter_meta && result.interpreter_meta.fallback_reason
                      ? ", " + result.interpreter_meta.fallback_reason
                      : "") +
                    ")"
                : "\n\n(Interpreter: model)"
            )
          );
        } else {
          ans.textContent =
            body +
            (result.interpreter === "rules"
              ? "\n\n(Interpreter: rules" +
                (result.interpreter_meta && result.interpreter_meta.fallback_reason
                  ? ", " + result.interpreter_meta.fallback_reason
                  : "") +
                ")"
              : "\n\n(Interpreter: model)");
        }
      }
      var tools = $("shift-ask-tools");
      if (tools) {
        clearChildren(tools);
        (result.tool_calls || []).forEach(function (c) {
          tools.appendChild(el("div", { text: c.tool + " · " + c.status }));
        });
      }
      var prop = $("shift-ask-proposal");
      if (result.proposal && prop) {
        prop.classList.remove("d-none");
        clearChildren(prop);
        prop.appendChild(el("div", { text: result.proposal.summary || "Approve watch?" }));
        var approve = el("button", { type: "button", className: "btn btn-sm btn-primary mt-2", text: "Approve watch" });
        approve.addEventListener("click", function () {
          api("/api/shift/workflows/" + state.workflowId + "/ask", {
            method: "POST",
            body: JSON.stringify({
              question: q,
              run_id: runId,
              approve_watch: true,
              watch_product_id: result.proposal.product_id,
              watch_threshold_days: result.proposal.threshold_days,
            }),
          })
            .then(function (r) {
              showAlert(r.answer || "Watch saved.", "success");
              return openWorkflow(state.workflowId, { quiet: true });
            })
            .catch(function (err) {
              showAlert(err.message, "danger");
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
      if (token === state.askToken) setBusy(false);
    }
  }

  async function patchSchedule(payload) {
    if (!state.workflowId) return;
    var result = await api("/api/shift/workflows/" + state.workflowId + "/schedule", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderSchedule(result.schedule);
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

  async function deliverSample(fixture) {
    if (!state.workflowId) return;
    var delivery = await api(
      "/api/shift/workflows/" + state.workflowId + "/deliver-sample?fixture=" + encodeURIComponent(fixture || "D"),
      { method: "POST", body: "{}" }
    );
    renderDelivery(delivery);
    showAlert("Sample batch " + (delivery.batch_id || "") + " queued.", "success");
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
      state.workflowId = null;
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
      clearAskPanel();
      api("/api/shift/workflows/" + state.workflowId + "/brief?run_id=" + encodeURIComponent(e.target.value))
        .then(function (brief) {
          return api("/api/shift/workflows/" + state.workflowId + "/evidence?run_id=" + encodeURIComponent(e.target.value)).then(function (ev) {
            brief.evidence = ev;
            renderWorkspace(brief, { schedule: state.schedule, watches: state.watches, notifications: state.notifications });
          });
        })
        .catch(function (err) {
          showAlert(err.message, "danger");
        });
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
  $("shift-deliver-sample") && $("shift-deliver-sample").addEventListener("click", function () { deliverSample("D").catch(function (e) { showAlert(e.message, "danger"); }); });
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
    node.addEventListener("change", syncScheduleModeUi);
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
    openWorkflow(wfId, { quiet: true }).catch(function (err) {
      showAlert(err.message, "danger");
    });
  }
})();
