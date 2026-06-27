(function () {
    const statusEl = document.getElementById("ml-status-line");
    const lastModelEl = document.getElementById("ml-last-model-line");
    const outputEl = document.getElementById("ml-predict-output");
    const predictBtn = document.getElementById("ml-predict-btn");
    const useLastBtn = document.getElementById("ml-use-last-model-btn");
    const uriInput = document.getElementById("ml-model-uri");
    const instancesEl = document.getElementById("ml-instances");
    const recipesListEl = document.getElementById("ml-recipes-list");
    const mlflowBanner = document.getElementById("mlflow-ui-banner");

    const trainBtn = document.getElementById("ml-train-btn");
    const trainFileSelect = document.getElementById("ml-train-file-select");
    const trainFile = document.getElementById("ml-train-file");
    const trainTarget = document.getElementById("ml-train-target");
    const trainMode = document.getElementById("ml-train-mode");
    const trainRecipe = document.getElementById("ml-train-recipe");
    const trainRecipeRow = document.getElementById("ml-train-recipe-row");
    const trainOutput = document.getElementById("ml-train-output");
    const trainTargetList = document.getElementById("ml-train-target-columns");
    const trainColumnsHint = document.getElementById("ml-train-columns-hint");
    const trainExperiment = document.getElementById("ml-train-experiment");
    const trainExperimentList = document.getElementById("ml-train-experiment-list");
    const trainExperimentHint = document.getElementById("ml-train-experiment-hint");
    const quickTestBtn = document.getElementById("ml-quick-test-btn");
    const fillPredictJsonBtn = document.getElementById("ml-fill-predict-json-btn");

    const TARGET_SUGGESTIONS = [
        "USER_SEGMENT",
        "PREFERENCE_BUCKET",
        "MCP_LEVEL",
        "label",
        "isenabled",
        "emailconfirmed",
    ];

    let defaultExperimentName = "datakru_tabular";

    const SAMPLE_TRAIN = {
        file_path: "tests/fixtures/ml_classify.csv",
        target_column: "label",
        recipe: "logistic_regression",
    };

    function escapeHtml(s) {
        return String(s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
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

    async function loadRecentFiles() {
        if (!trainFileSelect) return;
        try {
            const data = await api("/api/ingestion/recent-files");
            const files = data.files || data.recent_files || [];
            trainFileSelect.innerHTML = '<option value="">Choose a file…</option>';
            files.forEach(function (file) {
                const path = file.path || file.file_path || file;
                const name = file.name || file.filename || path;
                const option = document.createElement("option");
                option.value = typeof path === "string" ? path : String(path);
                option.textContent = name;
                trainFileSelect.appendChild(option);
            });
            if (files.length === 0) {
                trainFileSelect.innerHTML = '<option value="">No uploads yet — use Ingestion</option>';
            }
        } catch (error) {
            trainFileSelect.innerHTML = '<option value="">Could not load files</option>';
        }
    }

    function applyExperimentsLinks(url) {
        if (!url) return;
        ["mlflow-experiments-link", "mlflow-experiments-link-train"].forEach(function (id) {
            const el = document.getElementById(id);
            if (el) el.href = url;
        });
    }

    function renderMlflowUiBanner(data) {
        if (!mlflowBanner) return;
        const expUrl = data.mlflow_experiments_url || "http://127.0.0.1:5000/#/experiments";
        applyExperimentsLinks(expUrl);
        document.querySelectorAll('a[href="/tools/mlflow"]').forEach(function (a) {
            a.href = expUrl;
        });

        const expLink =
            '<a href="' +
            escapeHtml(expUrl) +
            '" target="_blank" rel="noopener"><strong>MLflow experiments</strong></a>';

        if (data.tracking_mode === "file" && data.mlflow_ui_start_command) {
            mlflowBanner.className = "alert alert-info border small mb-4";
            mlflowBanner.innerHTML =
                "<strong>How training works:</strong> Start job → DataKru runs sklearn in the background → " +
                "metrics go to <code>./mlruns</code> and status to <a href=\"/tools/jobs\">Job runs</a>. " +
                "Browse runs in " +
                expLink +
                " (run <code>bash scripts/run_mlflow_ui.sh</code> in a second terminal first). " +
                'Tracking: <code>' +
                escapeHtml(data.mlflow_tracking_uri || "file:./mlruns") +
                "</code>";
            return;
        }
        if (data.mlflow_tracking_ok === false) {
            mlflowBanner.className = "alert alert-warning border small mb-4";
            mlflowBanner.innerHTML =
                "<strong>MLflow not reachable.</strong> Start <code>bash scripts/run_mlflow_ui.sh</code> " +
                "then restart DataKru. " +
                escapeHtml(data.mlflow_tracking_error || "") +
                " · Tracking: <code>" +
                escapeHtml(data.mlflow_tracking_uri || "") +
                "</code>";
            return;
        }
        if (data.mlflow_ui_url) {
            mlflowBanner.className = "alert alert-success border small mb-4";
            mlflowBanner.innerHTML =
                "<strong>How training works:</strong> Job → MLflow tracking server → " +
                expLink +
                " · <code>" +
                escapeHtml(data.mlflow_tracking_uri || "") +
                "</code>";
            return;
        }
        mlflowBanner.className = "alert alert-secondary border small mb-4";
        mlflowBanner.innerHTML = "MLflow experiments: " + expLink;
    }

    async function loadStatus() {
        if (!statusEl) return;
        try {
            const data = await api("/api/ml/status");
            if (data.mlflow_experiment_name) {
                defaultExperimentName = data.mlflow_experiment_name;
                if (trainExperiment && !trainExperiment.value.trim()) {
                    trainExperiment.value = defaultExperimentName;
                }
            }
            renderMlflowUiBanner(data);
            if (data.predict_configured) {
                statusEl.innerHTML =
                    "Server default model: <code>" +
                    escapeHtml(data.default_model_uri || "") +
                    "</code>" +
                    (data.mlflow_tracking_uri
                        ? ' · tracking <code>' + escapeHtml(data.mlflow_tracking_uri) + "</code>"
                        : "");
                if (data.default_model_uri && uriInput && !uriInput.value.trim()) {
                    uriInput.value = data.default_model_uri;
                }
            } else {
                statusEl.textContent =
                    "No server default model — train below, then Use last trained model or paste model_uri.";
            }
        } catch (e) {
            if (e.message && e.message.indexOf("401") !== -1) {
                statusEl.textContent = "Sign in to use ML Studio.";
            } else {
                statusEl.textContent = "Could not load MLflow status.";
            }
        }
    }

    function extractModelUri(job) {
        const summary = job.result_summary || {};
        if (summary.model_uri) return summary.model_uri;
        if (summary.best_model_uri) return summary.best_model_uri;
        const artifacts = job.artifacts || [];
        for (let i = 0; i < artifacts.length; i++) {
            if (artifacts[i].kind === "mlflow_model_uri" || artifacts[i].name === "mlflow_model") {
                return artifacts[i].uri;
            }
            if (artifacts[i].name === "best_model") return artifacts[i].uri;
        }
        return null;
    }

    async function loadLastTrainedModel() {
        if (!lastModelEl) return null;
        try {
            const types = ["ml_train", "ml_experiment"];
            let best = null;
            for (let i = 0; i < types.length; i++) {
                const data = await api("/api/jobs?job_type=" + encodeURIComponent(types[i]) + "&limit=10");
                const jobs = data.jobs || [];
                for (let j = 0; j < jobs.length; j++) {
                    if (jobs[j].status === "succeeded") {
                        best = jobs[j];
                        break;
                    }
                }
                if (best) break;
            }
            if (!best) {
                lastModelEl.textContent = "No succeeded train/experiment jobs yet.";
                return null;
            }
            const uri = extractModelUri(best);
            if (!uri) {
                lastModelEl.textContent = "Last job succeeded but no model_uri found.";
                return null;
            }
            lastModelEl.innerHTML =
                'Last model: <code class="small">' +
                escapeHtml(uri) +
                "</code> · job " +
                escapeHtml(best.job_id.slice(0, 8)) +
                "…";
            return uri;
        } catch (e) {
            lastModelEl.textContent = "";
            return null;
        }
    }

    async function useLastModel() {
        const uri = await loadLastTrainedModel();
        if (uri && uriInput) {
            uriInput.value = uri;
            if (typeof showAlert === "function") showAlert("Model URI filled from last successful job.", "success");
        } else if (typeof showAlert === "function") {
            showAlert("No trained model found yet. Run a train job first.", "warning");
        }
    }

    async function loadMlflowExperiments() {
        if (!trainExperimentList) return;
        try {
            const data = await api("/api/ml/experiments");
            defaultExperimentName = data.default_experiment_name || defaultExperimentName;
            const experiments = data.experiments || [];
            trainExperimentList.innerHTML = "";
            experiments.forEach(function (exp) {
                const opt = document.createElement("option");
                opt.value = exp.name;
                trainExperimentList.appendChild(opt);
            });
            if (trainExperiment && !trainExperiment.value.trim()) {
                trainExperiment.value = defaultExperimentName;
            }
            if (trainExperimentHint) {
                trainExperimentHint.textContent =
                    "Pick existing or type a new name — MLflow creates it on train. Server default: " +
                    defaultExperimentName;
            }
        } catch (e) {
            if (trainExperimentHint) {
                trainExperimentHint.textContent = "Could not list MLflow experiments: " + e.message;
            }
        }
    }

    function resolveExperimentName() {
        const typed = trainExperiment && trainExperiment.value.trim();
        return typed || defaultExperimentName;
    }

    async function loadTrainRecipes() {
        if (!trainRecipe) return [];
        try {
            const data = await api("/api/ml/recipes");
            const recipes = data.recipes || [];
            trainRecipe.innerHTML = "";
            recipes.forEach(function (name) {
                const opt = document.createElement("option");
                opt.value = name;
                opt.textContent = name;
                trainRecipe.appendChild(opt);
            });
            if (recipesListEl) {
                recipesListEl.textContent = recipes.length
                    ? recipes.length + " small models (sklearn): " + recipes.join(" · ")
                    : "No recipes in config.";
            }
            return recipes;
        } catch (e) {
            if (trainRecipe) trainRecipe.innerHTML = '<option value="">Error loading recipes</option>';
            if (recipesListEl) recipesListEl.textContent = "Could not load recipes.";
            return [];
        }
    }

    function updateTrainModeUi() {
        if (!trainMode || !trainRecipeRow) return;
        trainRecipeRow.style.display = trainMode.value === "ml_train" ? "block" : "none";
    }

    function resolveTrainFilePath() {
        const manual = (trainFile && trainFile.value || "").trim();
        if (manual) return manual;
        return (trainFileSelect && trainFileSelect.value) || "";
    }

    async function loadDatasetColumns(filePath) {
        if (!filePath || !trainTargetList) return;
        if (trainColumnsHint) {
            trainColumnsHint.textContent = "Loading columns…";
        }
        try {
            const data = await api(
                "/api/ml/dataset-columns?file_path=" + encodeURIComponent(filePath)
            );
            const cols = data.columns || [];
            trainTargetList.innerHTML = "";
            cols.forEach(function (col) {
                const opt = document.createElement("option");
                opt.value = col;
                trainTargetList.appendChild(opt);
            });
            if (trainColumnsHint) {
                trainColumnsHint.textContent = cols.length
                    ? "Columns: " + cols.join(", ")
                    : "No columns found.";
            }
            if (trainTarget && !trainTarget.value.trim()) {
                if (cols.length === 1) {
                    trainTarget.value = cols[0];
                } else {
                    for (let i = 0; i < TARGET_SUGGESTIONS.length; i++) {
                        if (cols.indexOf(TARGET_SUGGESTIONS[i]) !== -1) {
                            trainTarget.value = TARGET_SUGGESTIONS[i];
                            break;
                        }
                    }
                }
            }
            if (trainColumnsHint && trainTarget && trainTarget.value.trim()) {
                const feats = cols.filter(function (c) {
                    return c !== trainTarget.value.trim() && c !== "USER_ID" && c !== "id";
                });
                trainColumnsHint.textContent =
                    "Target: " +
                    trainTarget.value.trim() +
                    " · Features for predict: " +
                    (feats.length ? feats.join(", ") : "(pick target)");
            }
        } catch (e) {
            if (trainColumnsHint) {
                trainColumnsHint.textContent = "Could not read columns: " + e.message;
            }
        }
    }

    function buildSampleInstances(featureColumns) {
        if (!featureColumns || !featureColumns.length) {
            return [{ feature_a: 1.0, feature_b: 2.0 }];
        }
        const row = {};
        featureColumns.forEach(function (col, idx) {
            row[col] = idx % 2 === 0 ? 1.0 : 0.5;
        });
        return [row, row];
    }

    function formatTrainSuccess(finished, uri) {
        const summary = finished.result_summary || {};
        const lines = ["✓ Training finished", "────────────────────────────"];
        if (summary.mlflow_experiment_name) {
            lines.push("MLflow experiment: " + summary.mlflow_experiment_name);
        }
        if (summary.recipe) lines.push("Recipe: " + summary.recipe);
        if (summary.best_recipe) {
            lines.push("Best recipe: " + summary.best_recipe + " (of " + (summary.recipe_count || "?") + " models)");
        }
        if (summary.target_column) lines.push("Target: " + summary.target_column);
        if (summary.feature_columns && summary.feature_columns.length) {
            lines.push("Features: " + summary.feature_columns.join(", "));
        }
        if (uri) lines.push("model_uri: " + uri);
        const metrics = summary.metrics || summary.best_metrics;
        if (metrics) {
            lines.push("", "Metrics:");
            Object.keys(metrics).forEach(function (k) {
                if (k === "primary_metric" || k === "primary_metric_name") return;
                lines.push("  · " + k + ": " + metrics[k]);
            });
        }
        if (summary.leaderboard_preview && summary.leaderboard_preview.length) {
            lines.push("", "Leaderboard (each row is a separate MLflow run):");
            summary.leaderboard_preview.forEach(function (row) {
                const m = row.metrics || {};
                const score =
                    m.primary_metric !== undefined
                        ? m.primary_metric
                        : m.accuracy !== undefined
                          ? m.accuracy
                          : m.r2;
                lines.push(
                    "  · " +
                        row.recipe +
                        " → " +
                        (score !== undefined ? score : JSON.stringify(m)) +
                        (row.mlflow_ui_run_url ? "\n      " + row.mlflow_ui_run_url : "")
                );
            });
        }
        if (summary.mlflow_ui_run_url) {
            lines.push("", "MLflow run: " + summary.mlflow_ui_run_url);
        } else if (summary.mlflow_ui_experiments_url) {
            lines.push("", "MLflow experiments: " + summary.mlflow_ui_experiments_url);
        }
        lines.push("", "Next: Run predict below (URI filled automatically).");
        return lines.join("\n");
    }

    function formatPredictSuccess(data) {
        const lines = ["✓ Predict finished", "────────────────────────────", "model_uri: " + data.model_uri];
        lines.push("rows scored: " + data.row_count);
        lines.push("", "predictions:");
        (data.predictions || []).forEach(function (p, i) {
            lines.push("  [" + i + "] " + JSON.stringify(p));
        });
        return lines.join("\n");
    }

    function applyQuickTestPreset() {
        if (trainFile) trainFile.value = SAMPLE_TRAIN.file_path;
        if (trainTarget) trainTarget.value = SAMPLE_TRAIN.target_column;
        if (trainMode) trainMode.value = "ml_train";
        updateTrainModeUi();
        loadDatasetColumns(SAMPLE_TRAIN.file_path).then(function () {
            if (trainRecipe) {
                for (let i = 0; i < trainRecipe.options.length; i++) {
                    if (trainRecipe.options[i].value === SAMPLE_TRAIN.recipe) {
                        trainRecipe.selectedIndex = i;
                        break;
                    }
                }
            }
            if (trainOutput) {
                trainOutput.textContent =
                    "Quick test preset loaded.\nfile: " +
                    SAMPLE_TRAIN.file_path +
                    "\ntarget: " +
                    SAMPLE_TRAIN.target_column +
                    "\nrecipe: " +
                    SAMPLE_TRAIN.recipe +
                    "\n\nClick Start training job (MLflow server must be running).";
            }
            if (typeof showAlert === "function") {
                showAlert("Sample CSV loaded — click Start training job.", "info");
            }
        });
    }

    async function fillPredictJsonFromTrainFile() {
        const file_path = resolveTrainFilePath();
        const target_column = trainTarget && trainTarget.value.trim();
        if (!file_path) {
            if (typeof showAlert === "function") showAlert("Select a data file on the Train side first.", "warning");
            return;
        }
        if (!target_column) {
            if (typeof showAlert === "function") showAlert("Enter a target column on the Train side first.", "warning");
            return;
        }
        if (!instancesEl) return;
        try {
            const q =
                "/api/ml/dataset-columns?file_path=" +
                encodeURIComponent(file_path) +
                "&target_column=" +
                encodeURIComponent(target_column) +
                "&include_samples=true";
            const data = await api(q);
            const rows = data.sample_instances || [];
            if (!rows.length) {
                throw new Error("No sample rows found in file");
            }
            instancesEl.value = JSON.stringify(rows, null, 2);
            if (typeof showAlert === "function") {
                showAlert(
                    "Predict JSON filled (" +
                        (data.feature_columns || []).join(", ") +
                        "). Train with the same target, then Run predict.",
                    "success"
                );
            }
        } catch (e) {
            if (typeof showAlert === "function") showAlert(e.message, "danger");
        }
    }

    async function pollJobUntilDone(jobId) {
        const maxAttempts = 120;
        for (let i = 0; i < maxAttempts; i++) {
            await new Promise(function (r) {
                setTimeout(r, 2000);
            });
            const job = await api("/api/jobs/" + encodeURIComponent(jobId));
            if (job.status === "succeeded" || job.status === "failed") {
                return job;
            }
            if (trainOutput) {
                trainOutput.textContent = "Job " + jobId + " — " + (job.status || "running") + "…";
            }
        }
        return null;
    }

    async function startTrainJob() {
        if (!trainBtn || !trainOutput) return;
        const file_path = resolveTrainFilePath();
        const target_column = (trainTarget && trainTarget.value || "").trim();
        const job_type = trainMode ? trainMode.value : "ml_train";
        if (!file_path || !target_column) {
            if (typeof showAlert === "function") showAlert("Select a file and enter target column.", "warning");
            return;
        }
        const parameters = {
            file_path: file_path,
            target_column: target_column,
            experiment_name: resolveExperimentName(),
        };
        if (job_type === "ml_train") {
            parameters.recipe = trainRecipe && trainRecipe.value;
            if (!parameters.recipe) {
                if (typeof showAlert === "function") showAlert("Select a recipe.", "warning");
                return;
            }
        }
        if (job_type === "ml_experiment") {
            const recipes = await loadTrainRecipes();
            parameters.recipes = recipes;
        }
        trainBtn.disabled = true;
        trainOutput.textContent = "Starting job…";
        try {
            const data = await api("/api/jobs", {
                method: "POST",
                body: JSON.stringify({
                    job_type: job_type,
                    parameters: parameters,
                    run_async: true,
                    triggered_by: "ml_ui",
                }),
            });
            const jobId = data.job_id;
            trainOutput.textContent = "Job " + jobId + " started — waiting for completion…";
            const finished = await pollJobUntilDone(jobId);
            if (!finished) {
                trainOutput.textContent =
                    "Job " + jobId + " still running. See Job runs for details.";
                return;
            }
            if (finished.status === "failed") {
                trainOutput.textContent =
                    "Job failed: " + (finished.error_message || "unknown error");
                return;
            }
            const uri = extractModelUri(finished);
            const summary = finished.result_summary || {};
            trainOutput.textContent = formatTrainSuccess(finished, uri);
            if (uri && uriInput) {
                uriInput.value = uri;
            }
            if (instancesEl && summary.feature_columns) {
                instancesEl.value = JSON.stringify(buildSampleInstances(summary.feature_columns), null, 2);
            } else if (instancesEl && SAMPLE_TRAIN.target_column === summary.target_column) {
                instancesEl.value = JSON.stringify(
                    [
                        { feature_a: 0.1, feature_b: 0.2 },
                        { feature_a: 0.9, feature_b: 0.8 },
                    ],
                    null,
                    2
                );
            }
            await loadLastTrainedModel();
            if (typeof showAlert === "function") showAlert("Training job completed.", "success");
        } catch (e) {
            trainOutput.textContent = e.message;
        } finally {
            trainBtn.disabled = false;
        }
    }

    async function runPredict() {
        if (!instancesEl || !outputEl) return;
        let instances;
        try {
            instances = JSON.parse(instancesEl.value);
            if (!Array.isArray(instances) || instances.length === 0) {
                throw new Error("instances must be a non-empty JSON array");
            }
        } catch (e) {
            if (typeof showAlert === "function") showAlert("Invalid JSON: " + e.message, "danger");
            outputEl.textContent = "Invalid JSON: " + e.message;
            return;
        }
        const body = { instances: instances };
        const uri = uriInput && uriInput.value.trim();
        if (!uri) {
            if (typeof showAlert === "function") showAlert("Enter a model URI or use last trained model.", "warning");
            return;
        }
        body.model_uri = uri;

        predictBtn.disabled = true;
        outputEl.textContent = "Running…";
        try {
            const data = await api("/api/ml/predict", {
                method: "POST",
                body: JSON.stringify(body),
            });
            outputEl.textContent = formatPredictSuccess(data);
            if (typeof showAlert === "function") showAlert("Predict completed.", "success");
        } catch (e) {
            outputEl.textContent = e.message;
        } finally {
            predictBtn.disabled = false;
        }
    }

    if (trainFileSelect) {
        trainFileSelect.addEventListener("change", function () {
            if (trainFile && trainFileSelect.value) trainFile.value = trainFileSelect.value;
            loadDatasetColumns(trainFileSelect.value);
        });
    }
    if (trainFile) {
        trainFile.addEventListener("change", function () {
            loadDatasetColumns(trainFile.value.trim());
        });
        trainFile.addEventListener("blur", function () {
            loadDatasetColumns(trainFile.value.trim());
        });
    }
    if (trainMode) trainMode.addEventListener("change", updateTrainModeUi);
    if (quickTestBtn) quickTestBtn.addEventListener("click", applyQuickTestPreset);
    if (fillPredictJsonBtn) fillPredictJsonBtn.addEventListener("click", fillPredictJsonFromTrainFile);
    if (trainTarget) {
        trainTarget.addEventListener("change", function () {
            loadDatasetColumns(resolveTrainFilePath());
        });
    }
    if (trainBtn) trainBtn.addEventListener("click", startTrainJob);
    if (predictBtn) predictBtn.addEventListener("click", runPredict);
    if (useLastBtn) useLastBtn.addEventListener("click", useLastModel);

    async function syncMlflowLinksFromApi() {
        try {
            const data = await api("/api/ml/status");
            applyExperimentsLinks(data.mlflow_experiments_url);
        } catch (e) {
            applyExperimentsLinks("http://127.0.0.1:5000/#/experiments");
        }
        const jobsLink = document.getElementById("jobs-mlflow-link");
        if (jobsLink) {
            jobsLink.href = document.getElementById("mlflow-experiments-link")
                ? document.getElementById("mlflow-experiments-link").href
                : "/tools/mlflow";
        }
    }

    loadRecentFiles();
    loadMlflowExperiments();
    loadTrainRecipes();
    updateTrainModeUi();
    loadStatus();
    loadLastTrainedModel();
    syncMlflowLinksFromApi();
})();
