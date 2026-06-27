(function () {
    const statusEl = document.getElementById("ml-status-line");
    const outputEl = document.getElementById("ml-predict-output");
    const btn = document.getElementById("ml-predict-btn");
    const uriInput = document.getElementById("ml-model-uri");
    const instancesEl = document.getElementById("ml-instances");

    async function loadStatus() {
        if (!statusEl) return;
        try {
            const res = await fetch("/api/ml/status", { credentials: "include" });
            if (res.status === 401) {
                statusEl.textContent = "Sign in to use Predict.";
                return;
            }
            const data = await res.json();
            if (data.predict_configured) {
                statusEl.innerHTML =
                    "Default model: <code>" +
                    escapeHtml(data.default_model_uri || "") +
                    "</code>" +
                    (data.mlflow_tracking_uri
                        ? " · tracking: <code>" + escapeHtml(data.mlflow_tracking_uri) + "</code>"
                        : "");
            } else {
                statusEl.textContent =
                    "No default model on server — set MLFLOW_PREDICT_MODEL_URI or enter model_uri below.";
            }
            if (data.default_model_uri && uriInput && !uriInput.value.trim()) {
                uriInput.placeholder = data.default_model_uri;
            }
        } catch (e) {
            statusEl.textContent = "Could not load MLflow status.";
        }
    }

    function escapeHtml(s) {
        return String(s)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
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
            if (typeof showAlert === "function") {
                showAlert("Invalid JSON: " + e.message, "danger");
            }
            outputEl.textContent = "Invalid JSON: " + e.message;
            return;
        }

        const body = { instances: instances };
        const uri = uriInput && uriInput.value.trim();
        if (uri) body.model_uri = uri;

        btn.disabled = true;
        outputEl.textContent = "Running…";
        try {
            const res = await fetch("/api/ml/predict", {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            });
            const data = await res.json();
            if (!res.ok) {
                const detail = data.detail || JSON.stringify(data);
                outputEl.textContent = "Error " + res.status + ": " + detail;
                if (typeof showAlert === "function") showAlert(String(detail), "danger");
                return;
            }
            outputEl.textContent = JSON.stringify(data, null, 2);
            if (typeof showAlert === "function") showAlert("Predict completed.", "success");
        } catch (e) {
            outputEl.textContent = "Request failed: " + e.message;
        } finally {
            btn.disabled = false;
        }
    }

    if (btn) btn.addEventListener("click", runPredict);
    loadStatus();

    const trainBtn = document.getElementById("ml-train-btn");
    const trainFile = document.getElementById("ml-train-file");
    const trainTarget = document.getElementById("ml-train-target");
    const trainMode = document.getElementById("ml-train-mode");
    const trainRecipe = document.getElementById("ml-train-recipe");
    const trainRecipeRow = document.getElementById("ml-train-recipe-row");
    const trainOutput = document.getElementById("ml-train-output");

    async function loadTrainRecipes() {
        if (!trainRecipe) return;
        try {
            const res = await fetch("/api/ml/recipes", { credentials: "include" });
            const data = await res.json();
            trainRecipe.innerHTML = "";
            (data.recipes || []).forEach(function (name) {
                const opt = document.createElement("option");
                opt.value = name;
                opt.textContent = name;
                trainRecipe.appendChild(opt);
            });
        } catch (e) {
            trainRecipe.innerHTML = '<option value="">Error loading recipes</option>';
        }
    }

    function updateTrainModeUi() {
        if (!trainMode || !trainRecipeRow) return;
        trainRecipeRow.style.display = trainMode.value === "ml_train" ? "block" : "none";
    }

    async function startTrainJob() {
        if (!trainBtn || !trainOutput) return;
        const file_path = (trainFile && trainFile.value || "").trim();
        const target_column = (trainTarget && trainTarget.value || "").trim();
        const job_type = trainMode ? trainMode.value : "ml_train";
        if (!file_path || !target_column) {
            if (typeof showAlert === "function") showAlert("File path and target column required.", "warning");
            return;
        }
        const parameters = { file_path: file_path, target_column: target_column };
        if (job_type === "ml_train") {
            parameters.recipe = trainRecipe && trainRecipe.value;
            if (!parameters.recipe) {
                if (typeof showAlert === "function") showAlert("Select a recipe.", "warning");
                return;
            }
        }
        if (job_type === "ml_experiment") {
            parameters.recipes = trainRecipe
                ? Array.from(trainRecipe.options)
                      .map(function (o) {
                          return o.value;
                      })
                      .filter(Boolean)
                : [];
        }
        trainBtn.disabled = true;
        trainOutput.textContent = "Starting job…";
        try {
            const res = await fetch("/api/jobs", {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    job_type: job_type,
                    parameters: parameters,
                    run_async: true,
                    triggered_by: "ml_ui",
                }),
            });
            const data = await res.json();
            if (!res.ok) {
                trainOutput.textContent = JSON.stringify(data.detail || data, null, 2);
                return;
            }
            trainOutput.textContent =
                "Job " + data.job_id + " started.\nOpen Job runs for status and model_uri.";
            if (typeof showAlert === "function") showAlert("Training job started.", "success");
        } catch (e) {
            trainOutput.textContent = e.message;
        } finally {
            trainBtn.disabled = false;
        }
    }

    if (trainMode) trainMode.addEventListener("change", updateTrainModeUi);
    if (trainBtn) trainBtn.addEventListener("click", startTrainJob);
    loadTrainRecipes();
    updateTrainModeUi();
})();
