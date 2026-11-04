(function () {
    "use strict";

    const projectSelect = document.getElementById("models-project-select");
    const projectOutput = document.getElementById("models-project-output");
    const runOutput = document.getElementById("models-run-output");
    const sampleBtn = document.getElementById("models-sample-btn");
    const uploadBtn = document.getElementById("models-upload-btn");
    const refreshBtn = document.getElementById("models-refresh-btn");
    const runBtn = document.getElementById("models-run-btn");
    const zipInput = document.getElementById("models-zip");

    function setText(el, text) {
        if (el) el.textContent = text;
    }

    async function api(path, options) {
        const response = await fetch(path, {
            credentials: "same-origin",
            headers: options && options.body instanceof FormData
                ? undefined
                : { "Content-Type": "application/json", ...(options && options.headers) },
            ...options,
        });
        let payload = null;
        try {
            payload = await response.json();
        } catch (err) {
            payload = { detail: await response.text() };
        }
        if (!response.ok) {
            const detail = payload && payload.detail ? payload.detail : response.statusText;
            throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
        }
        return payload;
    }

    async function loadProjects(selectPath) {
        if (!projectSelect) return;
        const data = await api("/api/models/projects");
        const projects = (data && data.projects) || [];
        projectSelect.innerHTML = "";
        if (!projects.length) {
            const opt = document.createElement("option");
            opt.value = "";
            opt.textContent = "No projects yet — start sample or upload a zip";
            projectSelect.appendChild(opt);
            return;
        }
        projects.forEach(function (project) {
            const opt = document.createElement("option");
            opt.value = project.path;
            opt.textContent = project.slug + (project.has_dbt_project ? "" : " (missing dbt_project.yml)");
            projectSelect.appendChild(opt);
        });
        if (selectPath) {
            projectSelect.value = selectPath;
        }
    }

    async function createSample() {
        sampleBtn.disabled = true;
        setText(projectOutput, "Creating sample…");
        try {
            const data = await api("/api/models/sample", {
                method: "POST",
                body: JSON.stringify({}),
            });
            setText(projectOutput, "Sample ready: " + data.project.path);
            await loadProjects(data.project.path);
        } catch (error) {
            setText(projectOutput, "Error: " + error.message);
        } finally {
            sampleBtn.disabled = false;
        }
    }

    async function uploadZip() {
        if (!zipInput || !zipInput.files || !zipInput.files[0]) {
            setText(projectOutput, "Choose a .zip file first.");
            return;
        }
        uploadBtn.disabled = true;
        setText(projectOutput, "Uploading…");
        try {
            const form = new FormData();
            form.append("file", zipInput.files[0]);
            const response = await fetch("/api/models/upload", {
                method: "POST",
                credentials: "same-origin",
                body: form,
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.detail || response.statusText);
            }
            setText(projectOutput, "Uploaded: " + data.project.path);
            await loadProjects(data.project.path);
        } catch (error) {
            setText(projectOutput, "Error: " + error.message);
        } finally {
            uploadBtn.disabled = false;
        }
    }

    async function runProject() {
        const project_path = projectSelect && projectSelect.value;
        if (!project_path) {
            setText(runOutput, "Select a project first.");
            return;
        }
        runBtn.disabled = true;
        setText(runOutput, "Starting dbt job…");
        try {
            const selectEl = document.getElementById("models-select");
            const fullRefresh = document.getElementById("models-full-refresh");
            const runTests = document.getElementById("models-run-tests");
            const job = await api("/api/models/run", {
                method: "POST",
                body: JSON.stringify({
                    project_path: project_path,
                    select: (selectEl && selectEl.value.trim()) || null,
                    full_refresh: !!(fullRefresh && fullRefresh.checked),
                    run_tests: !(runTests && !runTests.checked),
                    run_async: true,
                }),
            });
            setText(
                runOutput,
                "Job started: " + job.job_id + "\nOpen Job runs to watch status and logs.\n/tools/jobs"
            );
            if (typeof showAlert === "function") {
                showAlert("dbt job started: " + job.job_id, "success");
            }
        } catch (error) {
            setText(runOutput, "Error: " + error.message);
        } finally {
            runBtn.disabled = false;
        }
    }

    if (sampleBtn) sampleBtn.addEventListener("click", createSample);
    if (uploadBtn) uploadBtn.addEventListener("click", uploadZip);
    if (refreshBtn) refreshBtn.addEventListener("click", function () { loadProjects(); });
    if (runBtn) runBtn.addEventListener("click", runProject);

    loadProjects().catch(function (error) {
        setText(projectOutput, "Could not list projects: " + error.message);
    });
})();
