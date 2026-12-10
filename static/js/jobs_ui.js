(function () {
    const fileSelect = document.getElementById("jobs-file-select");
    const filePathInput = document.getElementById("jobs-file-path");
    const typeSelect = document.getElementById("jobs-type-select");
    const startBtn = document.getElementById("jobs-start-btn");
    const refreshBtn = document.getElementById("jobs-refresh-btn");
    const tableBody = document.getElementById("jobs-table-body");
    const detailCard = document.getElementById("jobs-detail-card");
    const mlFields = document.getElementById("jobs-ml-fields");
    const dbtFields = document.getElementById("jobs-dbt-fields");
    const projectPathInput = document.getElementById("jobs-project-path");
    const targetColumnInput = document.getElementById("jobs-target-column");
    const recipeSelect = document.getElementById("jobs-recipe-select");
    const recipeRow = document.getElementById("jobs-recipe-row");
    const pollTimers = new Map();

    if (!tableBody || !startBtn) {
        return;
    }

    function resolveFilePath() {
        const manual = (filePathInput && filePathInput.value || "").trim();
        if (manual) {
            return manual;
        }
        return (fileSelect && fileSelect.value) || "";
    }

    function statusBadgeClass(status) {
        switch (status) {
            case "succeeded":
                return "bg-success";
            case "failed":
                return "bg-danger";
            case "running":
                return "bg-primary";
            case "pending":
                return "bg-secondary";
            default:
                return "bg-secondary";
        }
    }

    function formatTime(iso) {
        if (!iso) {
            return "—";
        }
        try {
            return new Date(iso).toLocaleString();
        } catch (e) {
            return iso;
        }
    }

    async function api(path, options) {
        const response = await fetch(path, {
            credentials: "same-origin",
            headers: { "Content-Type": "application/json", ...(options && options.headers) },
            ...options,
        });
        const payload = await response.json().catch(function () {
            return {};
        });
        if (!response.ok) {
            const detail = payload.detail || payload.message || response.statusText;
            throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
        }
        return payload;
    }

    function isMlJobType(type) {
        return type === "ml_split" || type === "ml_train" || type === "ml_experiment";
    }

    function isDbtJobType(type) {
        return type === "dbt_run";
    }

    function updateMlFieldsVisibility() {
        if (!typeSelect) {
            return;
        }
        const t = typeSelect.value;
        if (mlFields) {
            mlFields.style.display = isMlJobType(t) ? "block" : "none";
        }
        if (dbtFields) {
            dbtFields.style.display = isDbtJobType(t) ? "block" : "none";
        }
        if (recipeRow) {
            recipeRow.style.display = t === "ml_split" ? "none" : "block";
        }
    }

    async function loadRecipes() {
        if (!recipeSelect) {
            return;
        }
        try {
            const data = await api("/api/ml/recipes");
            const recipes = data.recipes || [];
            recipeSelect.innerHTML = "";
            recipes.forEach(function (name) {
                const option = document.createElement("option");
                option.value = name;
                option.textContent = name;
                recipeSelect.appendChild(option);
            });
            if (recipes.length === 0) {
                recipeSelect.innerHTML = '<option value="">No recipes configured</option>';
            }
        } catch (error) {
            recipeSelect.innerHTML = '<option value="">Could not load recipes</option>';
        }
    }

    function buildJobParameters(file_path) {
        const jobType = typeSelect.value;
        if (isDbtJobType(jobType)) {
            const project_path = (projectPathInput && projectPathInput.value || "").trim() || file_path;
            if (!project_path) {
                throw new Error("Enter a dbt project path (or use Models).");
            }
            return { project_path: project_path, run_tests: true };
        }
        if (!isMlJobType(jobType)) {
            return { file_path: file_path };
        }
        const target = (targetColumnInput && targetColumnInput.value || "").trim();
        if (!target) {
            throw new Error("Target column is required for ML jobs.");
        }
        const params = { file_path: file_path, target_column: target };
        if (jobType === "ml_train") {
            const recipe = (recipeSelect && recipeSelect.value) || "";
            if (!recipe) {
                throw new Error("Select a recipe.");
            }
            params.recipe = recipe;
        }
        if (jobType === "ml_experiment") {
            params.recipes = recipeSelect
                ? Array.from(recipeSelect.options)
                      .map(function (o) {
                          return o.value;
                      })
                      .filter(Boolean)
                : [];
        }
        return params;
    }

    async function loadRecentFiles() {
        if (!fileSelect) {
            return;
        }
        try {
            const data = await api("/api/ingestion/recent-files");
            const files = data.files || data.recent_files || [];
            fileSelect.innerHTML = '<option value="">Choose a file…</option>';
            files.forEach(function (file) {
                const path = file.path || file.file_path || file;
                const name = file.name || file.filename || path;
                const option = document.createElement("option");
                option.value = typeof path === "string" ? path : String(path);
                option.textContent = name;
                fileSelect.appendChild(option);
            });
            if (files.length === 0) {
                fileSelect.innerHTML = '<option value="">No uploaded files yet</option>';
            }
        } catch (error) {
            fileSelect.innerHTML = '<option value="">Could not load files</option>';
            if (typeof showAlert === "function") {
                showAlert(error.message, "warning");
            }
        }
    }

    function renderJobsTable(jobs) {
        if (!jobs || jobs.length === 0) {
            tableBody.innerHTML =
                '<tr><td colspan="4" class="text-muted text-center py-4">No runs yet. Start a job above.</td></tr>';
            return;
        }
        tableBody.innerHTML = jobs
            .map(function (job) {
                const badge = statusBadgeClass(job.status);
                return (
                    "<tr>" +
                    '<td><span class="text-capitalize">' +
                    escapeHtml(job.job_type) +
                    "</span></td>" +
                    '<td><span class="badge ' +
                    badge +
                    '">' +
                    escapeHtml(job.status) +
                    "</span></td>" +
                    "<td>" +
                    escapeHtml(formatTime(job.started_at || job.created_at)) +
                    "</td>" +
                    '<td class="text-end"><button type="button" class="btn btn-link btn-sm p-0" data-job-id="' +
                    escapeHtml(job.job_id) +
                    '">View</button></td>' +
                    "</tr>"
                );
            })
            .join("");

        tableBody.querySelectorAll("[data-job-id]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                showJobDetail(btn.getAttribute("data-job-id"));
            });
        });
    }

    function escapeHtml(text) {
        const div = document.createElement("div");
        div.textContent = text == null ? "" : String(text);
        return div.innerHTML;
    }

    async function loadJobsList() {
        try {
            const data = await api("/api/jobs?limit=30");
            renderJobsTable(data.jobs || []);
        } catch (error) {
            tableBody.innerHTML =
                '<tr><td colspan="4" class="text-danger text-center py-4">' +
                escapeHtml(error.message) +
                "</td></tr>";
        }
    }

    async function showJobDetail(jobId) {
        if (!jobId || !detailCard) {
            return;
        }
        detailCard.style.display = "block";
        document.getElementById("jobs-detail-id").textContent = jobId;
        try {
            const job = await api("/api/jobs/" + encodeURIComponent(jobId));
            const badge = document.getElementById("jobs-detail-status-badge");
            badge.textContent = job.status;
            badge.className = "badge " + statusBadgeClass(job.status);
            document.getElementById("jobs-detail-progress").textContent =
                job.progress_message || (job.duration_seconds != null ? "Duration: " + job.duration_seconds.toFixed(1) + "s" : "");

            const mlflowLinks = document.getElementById("jobs-detail-mlflow");
            if (mlflowLinks) {
                const summary = job.result_summary || {};
                const runUrl = summary.mlflow_ui_run_url;
                const expUrl = summary.mlflow_ui_experiments_url || "/tools/mlflow";
                const lineageCta =
                    job.status === "succeeded"
                        ? '<a href="/tools/lineage?guide=1&step=lineage" class="btn btn-sm btn-outline-success me-2">View lineage</a>'
                        : "";
                if (
                    lineageCta ||
                    runUrl ||
                    (job.job_type && job.job_type.indexOf("ml_") === 0 && job.status === "succeeded")
                ) {
                    mlflowLinks.style.display = "block";
                    mlflowLinks.innerHTML =
                        lineageCta +
                        (runUrl
                            ? '<a href="' +
                              escapeHtml(runUrl) +
                              '" target="_blank" rel="noopener" class="btn btn-sm btn-outline-primary me-2">Open run in MLflow</a>'
                            : "") +
                        (job.job_type && job.job_type.indexOf("ml_") === 0
                            ? '<a href="' +
                              escapeHtml(expUrl) +
                              '" target="_blank" rel="noopener" class="btn btn-sm btn-outline-secondary">All experiments</a>'
                            : "");
                } else {
                    mlflowLinks.style.display = "none";
                    mlflowLinks.innerHTML = "";
                }
            }
            const errEl = document.getElementById("jobs-detail-error");
            if (job.error_message) {
                errEl.style.display = "block";
                errEl.textContent = job.error_message;
            } else {
                errEl.style.display = "none";
            }

            const logs = await api("/api/jobs/" + encodeURIComponent(jobId) + "/logs");
            const logText =
                logs.length === 0
                    ? "No log lines yet."
                    : logs.map(function (l) {
                          return "[" + l.level + "] " + l.message;
                      }).join("\n");
            document.getElementById("jobs-detail-logs").textContent = logText;

            const artifacts = await api("/api/jobs/" + encodeURIComponent(jobId) + "/artifacts");
            const list = document.getElementById("jobs-detail-artifacts");
            if (!artifacts.length) {
                list.innerHTML = '<li class="text-muted">No artifacts yet.</li>';
            } else {
                list.innerHTML = artifacts
                    .map(function (a) {
                        return (
                            "<li class=\"mb-1\"><strong>" +
                            escapeHtml(a.name) +
                            '</strong> <code class="small">' +
                            escapeHtml(a.uri) +
                            "</code></li>"
                        );
                    })
                    .join("");
            }

            if (job.status === "pending" || job.status === "running") {
                schedulePoll(jobId);
            } else {
                clearPoll(jobId);
            }
        } catch (error) {
            if (typeof showAlert === "function") {
                showAlert(error.message, "danger");
            }
        }
    }

    function schedulePoll(jobId) {
        clearPoll(jobId);
        const timer = setInterval(function () {
            showJobDetail(jobId);
            loadJobsList();
        }, 2500);
        pollTimers.set(jobId, timer);
    }

    function clearPoll(jobId) {
        const timer = pollTimers.get(jobId);
        if (timer) {
            clearInterval(timer);
            pollTimers.delete(jobId);
        }
    }

    async function startJob() {
        const jobType = typeSelect.value;
        const file_path = resolveFilePath();
        if (!isDbtJobType(jobType) && !file_path) {
            if (typeof showAlert === "function") {
                showAlert("Select a file or enter a path.", "warning");
            }
            return;
        }
        startBtn.disabled = true;
        try {
            const parameters = buildJobParameters(file_path);
            const job = await api("/api/jobs", {
                method: "POST",
                body: JSON.stringify({
                    job_type: typeSelect.value,
                    parameters: parameters,
                    run_async: true,
                    triggered_by: "ui",
                }),
            });
            if (typeof showAlert === "function") {
                showAlert("Job started: " + job.job_id, "success");
            }
            await loadJobsList();
            showJobDetail(job.job_id);
        } catch (error) {
            if (typeof showAlert === "function") {
                showAlert(error.message, "danger");
            }
        } finally {
            startBtn.disabled = false;
        }
    }

    if (fileSelect) {
        fileSelect.addEventListener("change", function () {
            if (filePathInput && fileSelect.value) {
                filePathInput.value = fileSelect.value;
            }
        });
    }

    if (typeSelect) {
        typeSelect.addEventListener("change", updateMlFieldsVisibility);
    }

    startBtn.addEventListener("click", startJob);
    if (refreshBtn) {
        refreshBtn.addEventListener("click", loadJobsList);
    }

    async function syncJobsMlflowLink() {
        const link = document.getElementById("jobs-mlflow-link");
        if (!link) return;
        try {
            const data = await api("/api/ml/status");
            if (data.mlflow_experiments_url) {
                link.href = data.mlflow_experiments_url;
            }
        } catch (e) {
            link.href = "/tools/mlflow";
        }
    }

    loadRecentFiles();
    loadRecipes();
    updateMlFieldsVisibility();
    loadJobsList().then(function () {
        var params = new URLSearchParams(window.location.search);
        var deepJobId = params.get("job_id");
        if (deepJobId) {
            showJobDetail(deepJobId);
        }
    });
    syncJobsMlflowLink();
})();
