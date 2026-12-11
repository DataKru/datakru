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
  };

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
    [
      "shift-start",
      "shift-use-samples",
      "shift-confirm-map",
      "shift-run",
      "shift-rerun",
      "shift-upload-sales-btn",
      "shift-upload-inventory-btn",
      "shift-upload-rerun-inv-btn",
      "shift-upload-rerun-sales-btn",
    ].forEach(function (id) {
      var btn = $(id);
      if (btn) btn.disabled = !!busy;
    });
  }

  function showStep(id) {
    showSteps([id]);
  }

  function showSteps(ids) {
    var set = {};
    (ids || []).forEach(function (id) {
      set[id] = true;
    });
    document.querySelectorAll(".shift-step").forEach(function (node) {
      node.classList.toggle("is-active", !!set[node.id]);
    });
  }

  function showBriefWithAgent() {
    showSteps(["shift-step-agent", "shift-step-brief"]);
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
      return (
        new Date(iso).toLocaleString("en-IN", {
          timeZone: tz || "Asia/Kolkata",
          weekday: "short",
          year: "numeric",
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        }) +
        " (" +
        (tz || "Asia/Kolkata") +
        ")"
      );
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
    fillSelect($("shift-rerun-inventory"), data.datasets, preferInv);
    fillSelect($("shift-rerun-sales"), data.datasets, preferSales || "", "Keep current");
    return data.datasets;
  }

  async function uploadFile(fileInput, role) {
    var file = fileInput.files && fileInput.files[0];
    if (!file) return;
    if (state.busy) return;
    setBusy(true, "Uploading " + role + "…", file.name);
    try {
      var form = new FormData();
      form.append("file", file);
      var result = await api("/api/ingestion/upload-file", { method: "POST", body: form, headers: {} });
      var path = result.file_path || result.path;
      if (!path) throw new Error("Upload succeeded but no file path was returned");
      await refreshDatasets(
        role === "sales" || role === "rerun-sales" ? path : $("shift-sales").value,
        role === "inventory" || role === "rerun-inv" ? path : $("shift-inventory").value
      );
      if (role === "sales") $("shift-sales").value = path;
      if (role === "inventory") $("shift-inventory").value = path;
      if (role === "rerun-inv") $("shift-rerun-inventory").value = path;
      if (role === "rerun-sales") $("shift-rerun-sales").value = path;
      showAlert("Uploaded " + file.name + " and selected it for " + role + ".", "success");
    } finally {
      setBusy(false);
      fileInput.value = "";
    }
  }

  function renderPlan(plan) {
    var box = $("shift-plan");
    clearChildren(box);
    if (!plan) {
      box.appendChild(el("p", { className: "mb-0 text-muted", text: "No plan yet." }));
      return;
    }
    box.appendChild(el("p", { className: "mb-2", text: plan.summary || "" }));
    var ol = el("ol");
    (plan.steps || []).forEach(function (s) {
      var li = el("li");
      li.appendChild(el("strong", { text: s.step || "" }));
      li.appendChild(document.createTextNode(" — " + (s.description || "")));
      ol.appendChild(li);
    });
    box.appendChild(ol);
    if ((plan.questions || []).length) {
      box.appendChild(el("p", { className: "mt-2 mb-1", text: "Needs confirmation" }));
      var ul = el("ul");
      plan.questions.forEach(function (q) {
        ul.appendChild(el("li", { text: q }));
      });
      box.appendChild(ul);
    }
  }

  function renderAsOfBanner(asOf, coverage) {
    var banner = $("shift-asof-banner");
    clearChildren(banner);
    var lines = [];
    if (asOf) {
      lines.push(asOf.reason || ("As-of: " + (asOf.as_of_date || "unknown")));
      if (asOf.as_of_date) $("shift-asof").value = asOf.as_of_date;
      if (asOf.needs_confirmation) banner.className = "alert alert-warning border small";
      else banner.className = "alert alert-light border small";
    }
    if (coverage && coverage.message) lines.push(coverage.message);
    lines.forEach(function (line, idx) {
      if (idx) banner.appendChild(el("br"));
      banner.appendChild(document.createTextNode(line));
    });
  }

  function renderMappingEditors(proposals) {
    function build(containerId, list, columns) {
      var root = $(containerId);
      clearChildren(root);
      (list || []).forEach(function (p) {
        var row = el("div", { className: "shift-map-row" });
        var labelWrap = el("div");
        labelWrap.appendChild(
          el("label", { className: "shift-map-label", text: p.label || p.canonical })
        );
        labelWrap.appendChild(
          el("div", { className: "shift-map-hint", text: p.plain_language || "" })
        );
        var select = el("select", {
          className: "form-select form-select-sm",
          dataset: { canonical: p.canonical },
        });
        select.appendChild(el("option", { value: "", text: "—" }));
        columns.forEach(function (col) {
          var opt = el("option", { value: col, text: col });
          if (p.source_column === col) opt.selected = true;
          select.appendChild(opt);
        });
        var conf = el("span", {
          className: "shift-confidence",
          text:
            Math.round((p.confidence || 0) * 100) +
            "%" +
            (p.needs_confirmation ? " ?" : ""),
        });
        row.appendChild(labelWrap);
        row.appendChild(select);
        row.appendChild(conf);
        root.appendChild(row);
      });
    }
    build("shift-map-sales", proposals.sales, state.salesColumns);
    build("shift-map-inventory", proposals.inventory, state.inventoryColumns);
  }

  function readMappings(containerId) {
    var out = {};
    $(containerId)
      .querySelectorAll("select")
      .forEach(function (sel) {
        if (sel.value) out[sel.dataset.canonical] = sel.value;
      });
    return out;
  }

  function renderQuality(quality) {
    var box = $("shift-quality-summary");
    clearChildren(box);
    var summary = (quality && quality.summary) || {};
    box.appendChild(
      el("p", {
        className: "mb-2 fw-semibold",
        text: summary.headline || "Quality review",
      })
    );
    if ((summary.passed || []).length) {
      box.appendChild(el("div", { className: "shift-meta mb-1", text: "Passed" }));
      var passed = el("ul");
      summary.passed.forEach(function (item) {
        passed.appendChild(el("li", { text: item }));
      });
      box.appendChild(passed);
    }
    if ((summary.attention || []).length) {
      box.appendChild(el("div", { className: "shift-meta mb-1", text: "Needs attention" }));
      var attn = el("ul");
      summary.attention.forEach(function (item) {
        attn.appendChild(el("li", { text: item.issue || JSON.stringify(item) }));
      });
      box.appendChild(attn);
    }
    if ((summary.fixes || []).length) {
      box.appendChild(el("div", { className: "shift-meta mb-1", text: "What to fix" }));
      var fixes = el("ul");
      summary.fixes.forEach(function (item) {
        fixes.appendChild(el("li", { text: item }));
      });
      box.appendChild(fixes);
    }
    if (quality.coverage && quality.coverage.message) {
      box.appendChild(el("p", { className: "mb-1", text: "Sales window: " + quality.coverage.message }));
    }
    if (quality.snapshot && quality.snapshot.message) {
      box.appendChild(el("p", { className: "mb-0", text: "Inventory snapshot: " + quality.snapshot.message }));
    }
    text($("shift-quality-raw"), JSON.stringify(quality, null, 2));
  }

  function renderBrief(brief) {
    var tbody = $("shift-brief-body");
    clearChildren(tbody);
    (brief.rows || []).forEach(function (row) {
      var tr = el("tr");
      if (row.at_risk) tr.classList.add("table-danger");
      if (row.incomplete) tr.classList.add("table-secondary");
      var product = el("td");
      product.appendChild(document.createTextNode(row.product_id || ""));
      if (row.at_risk) {
        product.appendChild(document.createTextNode(" "));
        product.appendChild(el("span", { className: "shift-risk", text: "at risk" }));
      }
      if (row.incomplete) {
        product.appendChild(document.createTextNode(" "));
        product.appendChild(el("span", { className: "shift-incomplete", text: "incomplete" }));
      }
      tr.appendChild(product);
      tr.appendChild(el("td", { text: row.stock_on_hand == null ? "—" : String(row.stock_on_hand) }));
      tr.appendChild(el("td", { text: row.sales_rate == null ? "—" : String(row.sales_rate) }));
      tr.appendChild(el("td", { text: row.days_remaining == null ? "—" : String(row.days_remaining) }));
      tr.appendChild(el("td", { text: row.explanation || "" }));
      tbody.appendChild(tr);
    });

    var stale = $("shift-stale");
    if (brief.stale) {
      stale.classList.remove("d-none");
      var parts = [];
      parts.push(
        "Showing last verified brief" +
          (brief.verified_as_of_date || brief.as_of_date
            ? " (as-of " + (brief.verified_as_of_date || brief.as_of_date) + ")"
            : "") +
          "."
      );
      if (brief.attempted_as_of_date) {
        parts.push("Failed attempt as-of " + brief.attempted_as_of_date + " was not published.");
      }
      parts.push(
        brief.recovery_action ||
          brief.error_message ||
          "Fix inputs, then use Refresh with new data."
      );
      text(stale, parts.join(" "));
    } else {
      stale.classList.add("d-none");
      text(stale, "");
    }

    var diffBox = $("shift-diff");
    clearChildren(diffBox);
    if (brief.diff) {
      (brief.diff.newly_at_risk || []).forEach(function (p) {
        diffBox.appendChild(el("span", { className: "shift-diff-chip", text: "new risk: " + p }));
      });
      (brief.diff.cleared_risk || []).forEach(function (p) {
        diffBox.appendChild(el("span", { className: "shift-diff-chip", text: "cleared: " + p }));
      });
      if (!diffBox.childNodes.length) {
        diffBox.appendChild(el("span", { className: "text-muted small", text: "No risk changes vs last verified brief." }));
      }
    }

    var meta = [];
    if (brief.as_of_date) meta.push("As-of " + brief.as_of_date);
    if (brief.lookback_start && brief.lookback_end) {
      meta.push("Sales window " + brief.lookback_start + " → " + brief.lookback_end);
    }
    text($("shift-job-status"), meta.join(" · ") + (brief.job_id ? " · job " + brief.job_id : ""));

    renderTimeline(brief.timeline || []);
    renderChart(brief);
    renderEvidence(brief);
  }

  function renderTimeline(timeline) {
    var box = $("shift-timeline");
    if (!box) return;
    clearChildren(box);
    box.appendChild(el("strong", { text: "Run timeline" }));
    if (!timeline || !timeline.length) {
      box.appendChild(el("div", { className: "shift-meta mt-1", text: "No timeline events for this run yet." }));
      return;
    }
    timeline.forEach(function (step) {
      var row = el("div", { className: "shift-timeline-step" });
      row.appendChild(el("div", { className: "shift-dot " + (step.status || "waiting") }));
      var body = el("div");
      body.appendChild(el("div", { text: (step.label || step.id || "step") + " · " + (step.status || "waiting") }));
      if (step.detail) body.appendChild(el("div", { className: "shift-meta", text: step.detail }));
      row.appendChild(body);
      box.appendChild(row);
    });
  }

  function renderChart(brief) {
    var box = $("shift-chart");
    if (!box) return;
    clearChildren(box);
    var rows = (brief.rows || []).filter(function (r) {
      return r.days_remaining != null;
    });
    if (!rows.length) {
      box.appendChild(el("div", { className: "shift-meta", text: "No days-of-cover values to chart." }));
      return;
    }
    var threshold = brief.risk_days || 7;
    var maxDays = Math.max(threshold, ...rows.map(function (r) { return Number(r.days_remaining) || 0; }));
    box.appendChild(el("div", { className: "fw-semibold mb-1", text: "Days of stock remaining" }));
    box.appendChild(
      el("div", {
        className: "shift-chart-threshold",
        text: "Seven-day threshold at " + threshold + " days",
      })
    );
    var newly = {};
    var cleared = {};
    ((brief.diff && brief.diff.newly_at_risk) || []).forEach(function (p) { newly[p] = true; });
    ((brief.diff && brief.diff.cleared_risk) || []).forEach(function (p) { cleared[p] = true; });
    var bars = el("div", { className: "shift-chart-bars" });
    rows.slice(0, 8).forEach(function (r) {
      var col = el("div", { className: "shift-chart-col" });
      var h = Math.max(4, Math.round((Number(r.days_remaining) / maxDays) * 120));
      var barClass = "shift-chart-bar";
      if (r.at_risk || newly[r.product_id]) barClass += " at-risk";
      if (cleared[r.product_id]) barClass += " cleared";
      var bar = el("div", { className: barClass });
      bar.style.height = h + "px";
      col.appendChild(bar);
      col.appendChild(el("div", { className: "shift-meta", text: r.product_id }));
      col.appendChild(el("div", { className: "shift-meta", text: String(r.days_remaining) }));
      bars.appendChild(col);
    });
    box.appendChild(bars);
  }

  function renderToolCalls(toolCalls) {
    var box = $("shift-tool-calls");
    if (!box) return;
    clearChildren(box);
    box.appendChild(el("strong", { text: "Tool calls" }));
    if (!toolCalls || !toolCalls.length) {
      box.appendChild(el("div", { className: "shift-meta mt-1", text: "No tool calls recorded yet." }));
      return;
    }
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

  function renderSchedule(schedule, inbox) {
    var box = $("shift-schedule-panel");
    if (!box) return;
    clearChildren(box);
    if (!schedule) {
      box.appendChild(el("div", { text: "No continuous schedule on this workflow yet." }));
      return;
    }
    var modeLabel = schedule.schedule_type === "cron_daily" ? "Daily" : "Demo interval";
    var localTime =
      schedule.local_time ||
      (schedule.hour != null
        ? String(schedule.hour).padStart(2, "0") + ":" + String(schedule.minute || 0).padStart(2, "0")
        : null);
    box.appendChild(
      el("div", {
        text:
          (schedule.enabled && !schedule.paused ? "Schedule active" : "Schedule paused") +
          " · " +
          modeLabel +
          (localTime && schedule.schedule_type === "cron_daily" ? " at " + localTime : "") +
          " · tz " +
          (schedule.timezone || "—"),
      })
    );
    if (schedule.schedule_type === "interval" && schedule.interval_seconds) {
      box.appendChild(el("div", { text: "Interval: " + schedule.interval_seconds + "s (demo)" }));
    }
    if (schedule.next_run_at) {
      box.appendChild(el("div", { text: "Next run: " + formatNextRun(schedule.next_run_at, schedule.timezone) }));
    }
    if (schedule.last_error) box.appendChild(el("div", { text: "Last block: " + schedule.last_error }));
    if (inbox && inbox.inbox_rel) {
      box.appendChild(el("div", { text: "Inbox: " + inbox.inbox_rel }));
    } else if (schedule.inbox_rel) {
      box.appendChild(el("div", { text: "Inbox: " + schedule.inbox_rel }));
    }
  }

  function renderDelivery(delivery) {
    var box = $("shift-delivery-panel");
    if (!box) return;
    clearChildren(box);
    box.appendChild(el("strong", { text: "Delivery status" }));
    if (!delivery || delivery.status === "idle") {
      box.appendChild(el("div", { className: "shift-meta mt-1", text: "No fresh pair queued. Waiting for delivery." }));
      return;
    }
    box.appendChild(
      el("div", {
        className: "shift-meta mt-1",
        text:
          "Status: " +
          (delivery.status || "—") +
          (delivery.sales_file && delivery.inventory_file
            ? " · " + delivery.sales_file + " + " + delivery.inventory_file
            : ""),
      })
    );
    if (delivery.source) box.appendChild(el("div", { className: "shift-meta", text: "Source: " + delivery.source }));
    if (delivery.delivered_at) {
      box.appendChild(el("div", { className: "shift-meta", text: "Delivered: " + delivery.delivered_at }));
    }
    if (delivery.message) box.appendChild(el("div", { className: "shift-meta", text: delivery.message }));
  }

  function renderBlockedAttempt(blocked) {
    var box = $("shift-blocked-panel");
    if (!box) return;
    if (!blocked || !blocked.reason) {
      box.classList.add("d-none");
      clearChildren(box);
      return;
    }
    box.classList.remove("d-none");
    clearChildren(box);
    box.appendChild(el("strong", { text: "Latest blocked attempt" }));
    box.appendChild(el("div", { className: "mt-1", text: blocked.reason }));
    if (blocked.at) box.appendChild(el("div", { className: "shift-meta", text: "At " + blocked.at }));
    box.appendChild(
      el("div", {
        className: "shift-meta",
        text: "Last verified brief is still available below. Shift will retry when valid data arrives.",
      })
    );
  }

  function renderInterpreterMeta(meta, interpreted) {
    var box = $("shift-interpreter-meta");
    if (!box) return;
    clearChildren(box);
    var mode = (meta && meta.used_model) || (interpreted && interpreted.interpreter === "model") ? "model" : "rules";
    var line = "Instruction interpreter: " + mode;
    if (meta && meta.provider) line += " · provider " + meta.provider;
    if (meta && meta.model) line += " · model " + meta.model;
    if (meta && meta.fallback_reason && mode === "rules") line += " · fallback (" + meta.fallback_reason + ")";
    box.appendChild(el("div", { text: line }));
    if (interpreted && interpreted.schedule) {
      var s = interpreted.schedule;
      box.appendChild(
        el("div", {
          className: "shift-meta",
          text:
            "Understood schedule: " +
            String(s.hour != null ? s.hour : 9).padStart(2, "0") +
            ":" +
            String(s.minute || 0).padStart(2, "0") +
            " " +
            (s.timezone || "Asia/Kolkata") +
            " · risk " +
            (s.risk_days || 7) +
            " days",
        })
      );
    }
  }

  function renderEvidence(brief) {
    var box = $("shift-evidence");
    clearChildren(box);
    var ev = brief.evidence || {};
    box.appendChild(el("strong", { text: "Evidence" }));
    box.appendChild(el("div", { className: "shift-meta mt-1", text: "Sales input: " + (ev.sales_path || "—") }));
    box.appendChild(el("div", { className: "shift-meta", text: "Inventory input: " + (ev.inventory_path || "—") }));
    if (brief.lookback_start || (ev.sales_window && ev.sales_window.start)) {
      box.appendChild(
        el("div", {
          className: "shift-meta",
          text:
            "Calculation window: " +
            (brief.lookback_start || ev.sales_window.start || "?") +
            " → " +
            (brief.lookback_end || ev.sales_window.end || brief.as_of_date || "?"),
        })
      );
    }
    if (brief.job_id || ev.jobs_url) {
      box.appendChild(el("div", { className: "shift-meta", text: "Producing job: " + (brief.job_id || "see link") }));
    }
    if (ev.mapping) {
      box.appendChild(el("div", { className: "shift-meta", text: "Approved mapping saved with this workflow." }));
    }
    var qs = brief.quality_summary && brief.quality_summary.summary ? brief.quality_summary.summary : null;
    if (!qs && brief.quality_summary && brief.quality_summary.headline) qs = brief.quality_summary;
    if (qs) {
      box.appendChild(el("div", { className: "fw-semibold mt-2", text: "Quality" }));
      if (qs.headline) box.appendChild(el("div", { className: "shift-meta", text: qs.headline }));
      (qs.passed || []).slice(0, 6).forEach(function (line) {
        box.appendChild(el("div", { className: "shift-meta", text: "Passed: " + line }));
      });
      (qs.attention || []).slice(0, 6).forEach(function (item) {
        var msg = typeof item === "string" ? item : item.issue || JSON.stringify(item);
        box.appendChild(el("div", { className: "shift-meta", text: "Attention: " + msg }));
      });
    } else if (ev.quality_artifact) {
      box.appendChild(el("div", { className: "shift-meta mt-2", text: "Quality artifact: " + ev.quality_artifact }));
    }
    var links = el("div", { className: "mt-2 d-flex flex-wrap gap-2" });
    function addLink(label, href) {
      links.appendChild(
        el("a", { className: "btn btn-sm btn-outline-secondary", href: safeHref(href, "#"), text: label })
      );
    }
    addLink("Producing job", ev.jobs_url || (brief.job_id ? "/tools/jobs?job_id=" + brief.job_id : "/tools/jobs"));
    addLink("Lineage (both inputs)", ev.lineage_url || "/tools/lineage");
    if (ev.lineage_sales_url) addLink("Lineage: sales", ev.lineage_sales_url);
    if (ev.lineage_inventory_url) addLink("Lineage: inventory", ev.lineage_inventory_url);
    addLink("Explore output", ev.explore_url || "/tools/eda");
    box.appendChild(links);
  }

  async function loadRunHistory(selectRunId) {
    if (!state.workflowId) return;
    var select = $("shift-run-select");
    if (!select) return;
    var runs = await api("/api/shift/workflows/" + state.workflowId + "/runs");
    clearChildren(select);
    (runs || []).forEach(function (run, idx) {
      var asOf =
        (run.brief_json && run.brief_json.as_of_date) ||
        (run.evidence && run.evidence.attempted_as_of_date) ||
        "";
      var label =
        (idx === 0 ? "Latest · " : "") +
        (run.status || "run") +
        (asOf ? " · as-of " + asOf : "") +
        " · " +
        String(run.run_id || "").slice(0, 8);
      var opt = el("option", { value: run.run_id, text: label });
      select.appendChild(opt);
    });
    if (selectRunId) select.value = selectRunId;
    select.onchange = function () {
      openRun(select.value).catch(function (err) {
        showAlert(err.message, "danger");
      });
    };
  }

  async function openRun(runId) {
    if (!state.workflowId || !runId) return;
    setBusy(true, "Loading run…", runId);
    try {
      var brief = await api(
        "/api/shift/workflows/" + state.workflowId + "/brief?run_id=" + encodeURIComponent(runId)
      );
      var evidence = await api(
        "/api/shift/workflows/" +
          state.workflowId +
          "/evidence?run_id=" +
          encodeURIComponent(brief.run_id || runId)
      );
      brief.evidence = evidence;
      showStep("shift-step-brief");
      renderBrief(brief);
      await loadRunHistory(brief.run_id || runId);
    } finally {
      setBusy(false);
    }
  }

  async function pollUntilDone() {
    if (!state.workflowId) return;
    setBusy(true, "Running stockout job…", "Waiting for DataKru Jobs to finish");
    var runList = await api("/api/shift/workflows/" + state.workflowId + "/runs");
    var latest = (runList || [])[0];
    if (!latest) {
      setBusy(false);
      return;
    }
    text(
      $("shift-job-status"),
      "Run " + latest.run_id + " · job " + (latest.job_id || "—") + " · " + latest.status
    );
    if (latest.status === "pending" || latest.status === "running") {
      state.pollTimer = setTimeout(function () {
        pollUntilDone().catch(function (err) {
          setBusy(false);
          showAlert(err.message, "danger");
        });
      }, 800);
      return;
    }
    var brief = await api(
      "/api/shift/workflows/" + state.workflowId + "/brief?run_id=" + encodeURIComponent(latest.run_id)
    );
    var evidence = await api(
      "/api/shift/workflows/" + state.workflowId + "/evidence?run_id=" + encodeURIComponent(brief.run_id || latest.run_id)
    );
    brief.evidence = evidence;
    renderBrief(brief);
    await loadRunHistory(brief.run_id || latest.run_id);
    setBusy(false);
    if (latest.status === "failed") {
      showAlert(latest.error_message || brief.error_message || "Run failed", "danger");
    } else {
      showAlert("Stockout brief ready.", "success");
    }
    loadRecent();
  }

  async function startWorkflow(useSamples) {
    if (state.busy) return;
    var goal = $("shift-goal").value.trim();
    var payload = {
      goal: goal,
      use_samples: !!useSamples,
      sales_path: useSamples ? null : $("shift-sales").value || null,
      inventory_path: useSamples ? null : $("shift-inventory").value || null,
      lookback_days: 7,
      risk_days: 7,
      as_of_date: useSamples ? null : null,
    };
    if (!useSamples && (!payload.sales_path || !payload.inventory_path)) {
      showAlert("Select or upload sales and inventory files, or use sample CSVs.", "warning");
      return;
    }
    setBusy(true, "Starting Shift…", useSamples ? "Loading sample CSVs" : "Inspecting your files");
    try {
      state.useSamples = !!useSamples;
      var wf = await api("/api/shift/workflows", { method: "POST", body: JSON.stringify(payload) });
      state.workflowId = wf.workflow_id;
      history.replaceState({}, "", "/tools/shift?workflow_id=" + encodeURIComponent(wf.workflow_id));
      await openWorkflow(wf.workflow_id, { forceMap: true });
    } finally {
      setBusy(false);
    }
  }

  async function openWorkflow(workflowId, opts) {
    opts = opts || {};
    setBusy(true, "Opening workflow…", workflowId);
    try {
      var resume = await api("/api/shift/workflows/" + workflowId + "/resume");
      var wf = resume.workflow;
      state.workflowId = wf.workflow_id;
      state.useSamples = !!(wf.rules && wf.rules.use_samples);
      $("shift-goal").value = wf.goal || $("shift-goal").value;
      await refreshDatasets(wf.sales_path, wf.inventory_path);
      $("shift-lookback").value = wf.lookback_days || 7;
      $("shift-risk").value = wf.risk_days || 7;
      $("shift-asof").value = wf.as_of_date || "";
      $("shift-rerun-asof").value = "";

      var step = opts.forceMap ? "map" : wf.ui_step || "goal";
      renderToolCalls(resume.tool_calls || (wf.rules && wf.rules.agent && wf.rules.agent.tool_calls) || []);
      renderInterpreterMeta(
        resume.interpreter,
        wf.rules && wf.rules.agent ? wf.rules.agent.interpreted : null
      );
      if (resume.schedule || (wf.rules && wf.rules.schedule)) {
        renderSchedule(resume.schedule || wf.rules.schedule);
      }
      renderDelivery(resume.delivery);
      renderBlockedAttempt(resume.blocked_attempt);
      if (resume.timeline && resume.timeline.length) {
        renderTimeline(resume.timeline);
      }
      if (resume.brief && !opts.forceMap) {
        var brief = resume.brief;
        brief.evidence = resume.evidence || brief.evidence || {};
        if ((!brief.timeline || !brief.timeline.length) && resume.timeline) brief.timeline = resume.timeline;
        renderBrief(brief);
        await loadRunHistory(brief.run_id);
        showBriefWithAgent();
      } else if (wf.sales_path && wf.inventory_path) {
        var salesSchema = await api("/api/shift/inspect?file_path=" + encodeURIComponent(wf.sales_path));
        var invSchema = await api("/api/shift/inspect?file_path=" + encodeURIComponent(wf.inventory_path));
        state.salesColumns = salesSchema.columns;
        state.inventoryColumns = invSchema.columns;
        var proposals =
          resume.proposals ||
          (await api("/api/shift/workflows/" + workflowId + "/propose-mappings", {
            method: "POST",
            body: "{}",
          }));
        state.proposals = proposals;
        renderPlan(proposals.plan);
        renderMappingEditors(proposals);
        renderAsOfBanner(proposals.as_of, proposals.coverage);
        if (proposals.as_of && proposals.as_of.as_of_date && !$("shift-asof").value) {
          $("shift-asof").value = proposals.as_of.as_of_date;
        }
        if (resume.quality && step === "quality") {
          renderQuality(resume.quality);
          showStep("shift-step-quality");
        } else {
          showStep("shift-step-map");
        }
      } else {
        showStep("shift-step-goal");
      }

      if (resume.latest_run && (resume.latest_run.status === "pending" || resume.latest_run.status === "running")) {
        showStep("shift-step-brief");
        await pollUntilDone();
      }
      showAlert("Workflow restored.", "info");
      loadRecent();
    } finally {
      setBusy(false);
    }
  }

  async function loadRecent() {
    var list = $("shift-recent-list");
    clearChildren(list);
    try {
      var rows = await api("/api/shift/workflows");
      if (!rows.length) {
        list.appendChild(el("div", { text: "No saved workflows yet." }));
        return;
      }
      rows.slice(0, 8).forEach(function (wf) {
        var item = el("div", { className: "shift-recent-item" });
        var left = el("div");
        left.appendChild(el("div", { text: (wf.goal || "Stockout workflow").slice(0, 80) }));
        left.appendChild(
          el("div", {
            className: "shift-meta",
            text:
              (wf.status || "") +
              (wf.as_of_date ? " · as-of " + wf.as_of_date : "") +
              (wf.last_run_status ? " · last run " + wf.last_run_status : ""),
          })
        );
        var openBtn = el("button", {
          type: "button",
          className: "btn btn-sm btn-outline-primary",
          text: "Open",
          onClick: function () {
            history.replaceState({}, "", "/tools/shift?workflow_id=" + encodeURIComponent(wf.workflow_id));
            openWorkflow(wf.workflow_id).catch(function (err) {
              showAlert(err.message, "danger");
            });
          },
        });
        item.appendChild(left);
        item.appendChild(openBtn);
        list.appendChild(item);
      });
    } catch (err) {
      list.appendChild(el("div", { text: err.message || "Could not load recent workflows." }));
    }
  }

  function wireUpload(btnId, inputId, role) {
    var btn = $(btnId);
    var input = $(inputId);
    if (!btn || !input) return;
    btn.addEventListener("click", function () {
      if (!state.busy) input.click();
    });
    input.addEventListener("change", function () {
      uploadFile(input, role).catch(function (err) {
        setBusy(false);
        showAlert(err.message, "danger");
      });
    });
  }

  $("shift-use-samples").addEventListener("click", function () {
    startWorkflow(true).catch(function (err) {
      setBusy(false);
      showAlert(err.message, "danger");
    });
  });

  $("shift-start").addEventListener("click", function () {
    startWorkflow(false).catch(function (err) {
      setBusy(false);
      showAlert(err.message, "danger");
    });
  });

  $("shift-new").addEventListener("click", function () {
    state.workflowId = null;
    history.replaceState({}, "", "/tools/shift");
    showStep("shift-step-goal");
    showAlert("Start a new stockout workflow.", "info");
  });

  $("shift-confirm-map").addEventListener("click", function () {
    if (state.busy || !state.workflowId) return;
    var body = {
      sales: readMappings("shift-map-sales"),
      inventory: readMappings("shift-map-inventory"),
      lookback_days: parseInt($("shift-lookback").value, 10) || 7,
      risk_days: parseInt($("shift-risk").value, 10) || 7,
      as_of_date: $("shift-asof").value || null,
    };
    if (!body.as_of_date && !state.useSamples) {
      showAlert("Enter or confirm the as-of date before continuing.", "warning");
      return;
    }
    setBusy(true, "Saving mappings…", "Running quality checks");
    api("/api/shift/workflows/" + state.workflowId + "/confirm-mappings", {
      method: "POST",
      body: JSON.stringify(body),
    })
      .then(function () {
        return api("/api/shift/workflows/" + state.workflowId + "/quality", {
          method: "POST",
          body: "{}",
        });
      })
      .then(function (quality) {
        renderQuality(quality);
        showStep("shift-step-quality");
        showAlert("Mappings saved. Review quality, then run the pipeline.", "success");
      })
      .catch(function (err) {
        showAlert(err.message, "danger");
      })
      .finally(function () {
        setBusy(false);
      });
  });

  $("shift-run").addEventListener("click", function () {
    if (state.busy || !state.workflowId) return;
    setBusy(true, "Starting job…", "Creating shift_stockout job");
    api("/api/shift/workflows/" + state.workflowId + "/run", {
      method: "POST",
      body: JSON.stringify({ run_async: true }),
    })
      .then(function () {
        showStep("shift-step-brief");
        return pollUntilDone();
      })
      .catch(function (err) {
        setBusy(false);
        showAlert(err.message, "danger");
      });
  });

  $("shift-rerun").addEventListener("click", function () {
    if (state.busy || !state.workflowId) return;
    var inv = $("shift-rerun-inventory").value;
    if (!inv) {
      showAlert("Select or upload a newer inventory file to refresh.", "warning");
      return;
    }
    var payload = {
      inventory_path: inv,
      sales_path: $("shift-rerun-sales").value || null,
      as_of_date: $("shift-rerun-asof").value || null,
      run_async: true,
    };
    setBusy(true, "Refreshing with new data…", "Queuing stockout job");
    api("/api/shift/workflows/" + state.workflowId + "/rerun", {
      method: "POST",
      body: JSON.stringify(payload),
    })
      .then(function () {
        showStep("shift-step-brief");
        return pollUntilDone();
      })
      .catch(function (err) {
        setBusy(false);
        showAlert(err.message, "danger");
      });
  });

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
    if (!box) return result;
    var s = result.schedule || {};
    var hour = s.hour != null ? s.hour : 9;
    var minute = s.minute != null ? s.minute : 0;
    if ($("shift-schedule-hour")) $("shift-schedule-hour").value = hour;
    if ($("shift-schedule-minute")) $("shift-schedule-minute").value = minute;
    if ($("shift-tz") && s.timezone) $("shift-tz").value = s.timezone;
    var mode = (result.interpreter_meta && result.interpreter_meta.used_model) || result.interpreter === "model" ? "model" : "rules";
    box.textContent =
      "Understood: daily " +
      String(hour).padStart(2, "0") +
      ":" +
      String(minute).padStart(2, "0") +
      " " +
      (s.timezone || "Asia/Kolkata") +
      " · risk " +
      (s.risk_days || 7) +
      " days · interpreter " +
      mode +
      (result.summary ? " — " + result.summary : "");
    renderInterpreterMeta(result.interpreter_meta, result);
    return result;
  }

  async function pollActivation(workflowId) {
    var tries = 0;
    while (tries < 90) {
      tries += 1;
      var resume = await api("/api/shift/workflows/" + workflowId + "/resume");
      var agent = (resume.workflow && resume.workflow.rules && resume.workflow.rules.agent) || {};
      renderToolCalls(resume.tool_calls || agent.tool_calls || []);
      renderTimeline(resume.timeline || agent.timeline || []);
      renderSchedule(resume.schedule || (resume.workflow.rules && resume.workflow.rules.schedule));
      renderDelivery(resume.delivery);
      renderBlockedAttempt(resume.blocked_attempt);
      renderInterpreterMeta(resume.interpreter, agent.interpreted);
      showBriefWithAgent();
      var note = agent.status_note || "";
      if (resume.brief && (note === "active" || resume.brief.status === "succeeded")) {
        var brief = resume.brief;
        brief.evidence = resume.evidence || brief.evidence || {};
        if ((!brief.timeline || !brief.timeline.length) && resume.timeline) brief.timeline = resume.timeline;
        renderBrief(brief);
        await loadRunHistory(brief.run_id);
        return resume;
      }
      if (note === "needs_decisions" || note === "blocked_quality" || note === "failed") {
        return resume;
      }
      await new Promise(function (resolve) {
        setTimeout(resolve, 700);
      });
    }
    throw new Error("Activation is taking longer than expected. Reopen the workflow to check progress.");
  }

  async function activateContinuous() {
    if (state.busy) return;
    var sales = $("shift-sales").value;
    var inv = $("shift-inventory").value;
    if (!sales || !inv) {
      showAlert("Select or upload sales and inventory files first (or use sample CSVs).", "warning");
      return;
    }
    setBusy(true, "Activating continuous workflow…", "Recording Inspect → Map → Quality → Calculate → Verify → Publish");
    try {
      await reviewInstruction();
      var mode = scheduleMode();
      var result = await api("/api/shift/agent/activate", {
        method: "POST",
        body: JSON.stringify({
          instruction: $("shift-goal").value.trim(),
          sales_path: sales,
          inventory_path: inv,
          timezone: ($("shift-tz") && $("shift-tz").value) || "Asia/Kolkata",
          schedule_type: mode,
          interval_seconds: Number(($("shift-interval") && $("shift-interval").value) || 20),
          hour: Number(($("shift-schedule-hour") && $("shift-schedule-hour").value) || 9),
          minute: Number(($("shift-schedule-minute") && $("shift-schedule-minute").value) || 0),
          run_now: true,
          run_async: true,
        }),
      });
      state.workflowId = result.workflow_id;
      history.replaceState({}, "", "/tools/shift?workflow_id=" + encodeURIComponent(result.workflow_id));
      renderToolCalls(result.tool_calls || []);
      renderTimeline(result.timeline || []);
      renderSchedule(result.activation, result.inbox);
      renderInterpreterMeta(result.interpreter, result.interpreted);
      showBriefWithAgent();
      var finished = result;
      if (result.status === "activating") {
        finished = await pollActivation(result.workflow_id);
        result = {
          status: (finished.workflow && finished.workflow.rules && finished.workflow.rules.agent && finished.workflow.rules.agent.status_note) || "active",
          brief: finished.brief,
          workflow_id: result.workflow_id,
        };
      }
      if (result.brief || (finished && finished.brief)) {
        var brief = result.brief || finished.brief;
        brief.evidence = (finished && finished.evidence) || brief.evidence || {};
        renderBrief(brief);
        showBriefWithAgent();
        await loadRunHistory(brief.run_id);
        showAlert("Continuous workflow activated.", "success");
      } else if (result.status === "needs_decisions") {
        showAlert("Shift needs a few decisions before activation can finish.", "warning");
        await openWorkflow(result.workflow_id, { forceMap: true });
      } else if (result.status === "blocked_quality") {
        showAlert("Inputs blocked quality/coverage checks. Last setup saved; fix files then Run now.", "warning");
        showBriefWithAgent();
      } else {
        showAlert("Continuous workflow activated.", "success");
      }
      loadRecent();
    } catch (err) {
      showAlert(err.message, "danger");
    } finally {
      setBusy(false);
    }
  }

  $("shift-activate") &&
    $("shift-activate").addEventListener("click", function () {
      activateContinuous();
    });
  $("shift-review") &&
    $("shift-review").addEventListener("click", function () {
      reviewInstruction().catch(function (err) {
        showAlert(err.message, "danger");
      });
    });

  async function patchSchedule(payload) {
    if (!state.workflowId) return;
    var result = await api("/api/shift/workflows/" + state.workflowId + "/schedule", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderSchedule(result.schedule || (result.workflow && result.workflow.rules && result.workflow.rules.schedule));
    showBriefWithAgent();
    if (payload.run_now) {
      await pollUntilDone();
    }
    return result;
  }

  $("shift-pause") &&
    $("shift-pause").addEventListener("click", function () {
      patchSchedule({ paused: true }).catch(function (err) {
        showAlert(err.message, "danger");
      });
    });
  $("shift-resume-sched") &&
    $("shift-resume-sched").addEventListener("click", function () {
      patchSchedule({ paused: false }).catch(function (err) {
        showAlert(err.message, "danger");
      });
    });
  $("shift-run-now") &&
    $("shift-run-now").addEventListener("click", function () {
      patchSchedule({ run_now: true, run_async: true }).catch(function (err) {
        showAlert(err.message, "danger");
      });
    });

  async function deliverPair() {
    if (!state.workflowId) {
      showAlert("Activate or open a workflow first.", "warning");
      return;
    }
    var salesInput = $("shift-deliver-sales");
    var invInput = $("shift-deliver-inventory");
    if (!salesInput || !invInput || !salesInput.files[0] || !invInput.files[0]) {
      showAlert("Choose both sales and inventory files to deliver together.", "warning");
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
    showBriefWithAgent();
    showAlert("Queued sales + inventory for the next scheduled run (not run now).", "success");
  }

  async function deliverSample() {
    if (!state.workflowId) {
      showAlert("Activate or open a workflow first.", "warning");
      return;
    }
    var delivery = await api("/api/shift/workflows/" + state.workflowId + "/deliver-sample?fixture=D", {
      method: "POST",
      body: "{}",
    });
    renderDelivery(delivery);
    showBriefWithAgent();
    showAlert("Next-day sample queued for the next scheduled run (not run now).", "success");
  }

  $("shift-deliver") &&
    $("shift-deliver").addEventListener("click", function () {
      deliverPair().catch(function (err) {
        showAlert(err.message, "danger");
      });
    });
  $("shift-deliver-sample") &&
    $("shift-deliver-sample").addEventListener("click", function () {
      deliverSample().catch(function (err) {
        showAlert(err.message, "danger");
      });
    });

  document.querySelectorAll('input[name="shift-sched-mode"]').forEach(function (node) {
    node.addEventListener("change", syncScheduleModeUi);
  });
  syncScheduleModeUi();

  wireUpload("shift-upload-sales-btn", "shift-upload-sales", "sales");
  wireUpload("shift-upload-inventory-btn", "shift-upload-inventory", "inventory");
  wireUpload("shift-upload-rerun-inv-btn", "shift-upload-rerun-inv", "rerun-inv");
  wireUpload("shift-upload-rerun-sales-btn", "shift-upload-rerun-sales", "rerun-sales");

  refreshDatasets().catch(function (err) {
    showAlert(err.message, "danger");
  });
  loadRecent();
  reviewInstruction().catch(function () {});

  var params = new URLSearchParams(window.location.search);
  var wfId = params.get("workflow_id");
  if (wfId) {
    openWorkflow(wfId).catch(function (err) {
      showAlert(err.message, "danger");
    });
  }
})();
