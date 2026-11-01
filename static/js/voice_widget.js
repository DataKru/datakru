(function () {
    const voiceServiceBaseUrl = window.VOICE_SERVICE_BASE_URL || "/voice-api";
    const userDisplayName = window.DISHA_USER_NAME || "there";

    function $(id) {
        return document.getElementById(id);
    }

    const shell = $("dk-disha");
    const stateEl = $("voice-status-text");
    const transcriptEl = $("voice-transcript");
    const responseEl = $("voice-response");
    const sendBtn = $("voice-send-btn");
    const startBtn = $("voice-start-btn");
    const stopBtn = $("voice-stop-btn");
    const confirmBtn = $("voice-confirm-btn");
    const playGreetingBtn = $("voice-play-greeting-btn");
    const languageEl = $("voice-language");
    const speakerEl = $("voice-speaker");
    const modeTextBtn = $("disha-mode-text");
    const modeVoiceBtn = $("disha-mode-voice");
    const statusPill = $("disha-status-pill");
    const orbStage = $("disha-orb-stage");
    const orbStateEl = $("disha-orb-state");
    const orbDetailEl = $("disha-orb-detail");
    const runStateEl = $("disha-run-state");
    const runIntentEl = $("disha-run-intent");
    const runLatencyEl = $("disha-run-latency");
    const runConfidenceEl = $("disha-run-confidence");
    const runProviderEl = $("disha-run-provider");
    const runModeEl = $("disha-run-mode");
    const runRequestEl = $("disha-run-request");
    const runResultEl = $("disha-run-result");

    if (!stateEl || !transcriptEl || !responseEl || !sendBtn || !shell) {
        return;
    }

    let recorder = null;
    let chunks = [];
    let pendingTranscript = "";
    let ttsEnabled = false;
    let asrEnabled = false;
    let currentAudio = null;
    let mode = "text";
    let modeChosenByUser = false;
    let greetingPayload = null;
    let staticVoiceBase = "/static/voice/disha";
    let micAudioContext = null;
    let micAnimationFrame = null;
    let requestStartedAt = null;
    let restingOrbState = {
        state: "ready",
        label: "Ready",
        detail: "Voice channel standing by"
    };

    const INTENT_LABELS = {
        help: "Help",
        run_quality: "Data quality",
        run_pipeline: "Pipeline",
        lineage_lookup: "Lineage",
        eda_summary: "EDA / analytics",
        dashboard_open: "Dashboards",
        run_plan: "Plan",
        list_files: "Files",
        list_jobs: "Jobs",
        get_job_status: "Job status",
        unknown: "Disha",
        request_failed: "Request failed"
    };

    function intentLabel(intent) {
        return INTENT_LABELS[intent] || "Disha";
    }

    function engineLabel(result) {
        const data = result && result.data ? result.data : {};
        const parts = [];
        if (data.asr) parts.push("Sarvam STT");
        if (data.engine === "sarvam") parts.push("Sarvam brain");
        else if (data.engine === "rules") parts.push("Rules fallback");
        return parts.length ? parts.join(" + ") : "—";
    }

    function userStatusMessage(result) {
        if (!result) return { text: "Something went wrong.", variant: "text-danger" };
        if (result.ok) return { text: "Done.", variant: "text-success" };
        if (result.error === "missing_entities") {
            return { text: result.message || "Add the missing details and try again.", variant: "text-warning" };
        }
        if (result.error === "auth_required") {
            return { text: "Please log in again, then retry.", variant: "text-warning" };
        }
        return { text: result.message || "Needs attention.", variant: "text-warning" };
    }

    function needsConfirm(result) {
        return (
            result &&
            result.ok &&
            result.requires_confirmation &&
            (!result.missing_entities || !result.missing_entities.length)
        );
    }

    function isSoftFailure(result) {
        return (
            result &&
            !result.ok &&
            (result.error === "missing_entities" || result.error === "auth_required")
        );
    }

    async function readJsonResponse(response) {
        const text = await response.text();
        if (!text) return {};
        try {
            return JSON.parse(text);
        } catch (e) {
            throw new Error(
                response.status >= 500
                    ? "Voice service unavailable. Try again in a moment."
                    : "Unexpected response from voice service."
            );
        }
    }

    function setState(message, variant) {
        stateEl.textContent = message;
        stateEl.className = "dk-disha-hint" + (variant ? " " + variant : "");
    }

    function setPill(label, live) {
        if (!statusPill) return;
        statusPill.textContent = label;
        statusPill.className = "dk-disha-status-pill" + (live ? " is-live" : "");
    }

    function setOrbState(state, label, detail) {
        if (orbStage) {
            orbStage.setAttribute("data-state", state || "ready");
            if (state !== "listening") {
                orbStage.style.setProperty("--voice-level", "0");
            }
        }
        if (orbStateEl) orbStateEl.textContent = label || "Ready";
        if (orbDetailEl) orbDetailEl.textContent = detail || "Voice channel standing by";
    }

    function setRestingOrbState(state, label, detail, render) {
        restingOrbState = { state: state, label: label, detail: detail };
        if (render !== false) setOrbState(state, label, detail);
    }

    function restoreRestingOrbState() {
        setOrbState(
            restingOrbState.state,
            restingOrbState.label,
            restingOrbState.detail
        );
    }

    function beginRun(label) {
        setRestingOrbState("ready", "Ready", "Voice channel standing by", false);
        requestStartedAt = window.performance ? performance.now() : Date.now();
        if (runStateEl) {
            runStateEl.textContent = label || "Running";
            runStateEl.className = "dk-disha-run-state is-live";
        }
        if (runLatencyEl) runLatencyEl.textContent = "Running…";
        if (runModeEl) runModeEl.textContent = mode === "voice" ? "Voice" : "Text";
    }

    function renderRunData(data, error) {
        if (!runResultEl) return;
        runResultEl.innerHTML = "";
        const payload = data && typeof data === "object" ? { ...data } : {};
        if (payload.asr && typeof payload.asr === "object") {
            payload.voice_input = {
                transcript: payload.asr.text || "",
                language: payload.asr.language || "auto",
                language_confidence: payload.asr.language_probability
            };
            delete payload.asr;
        }
        const entries = Object.entries(payload);
        if (error) entries.unshift(["error", error]);
        if (!entries.length) {
            const empty = document.createElement("p");
            empty.className = "dk-disha-result-empty";
            empty.textContent = "No structured data returned. The conversation contains the full response.";
            runResultEl.appendChild(empty);
            return;
        }
        entries.forEach(function (entry) {
            const key = entry[0];
            const value = entry[1];
            const card = document.createElement("div");
            card.className = "dk-disha-result-card";
            const label = document.createElement("span");
            label.className = "dk-disha-result-key";
            label.textContent = key.replace(/_/g, " ");
            card.appendChild(label);

            if (typeof value === "string" && /^https?:\/\//i.test(value)) {
                const link = document.createElement("a");
                link.className = "dk-disha-result-link";
                link.href = value;
                link.target = "_blank";
                link.rel = "noopener";
                link.textContent = "Open result ↗";
                card.appendChild(link);
            } else {
                const content = document.createElement("pre");
                content.className = "dk-disha-result-value";
                if (value && typeof value === "object") {
                    const limited = Array.isArray(value) ? value.slice(0, 8) : value;
                    content.textContent = JSON.stringify(limited, null, 2);
                } else {
                    content.textContent = String(value == null ? "—" : value);
                }
                card.appendChild(content);
            }
            runResultEl.appendChild(card);
        });
    }

    function completeRun(result) {
        const now = window.performance ? performance.now() : Date.now();
        const elapsed = requestStartedAt == null ? null : Math.max(0, now - requestStartedAt);
        requestStartedAt = null;
        if (runStateEl) {
            if (result.ok) {
                runStateEl.textContent = "Complete";
                runStateEl.className = "dk-disha-run-state";
            } else if (isSoftFailure(result)) {
                runStateEl.textContent = "Needs info";
                runStateEl.className = "dk-disha-run-state";
            } else {
                runStateEl.textContent = "Needs attention";
                runStateEl.className = "dk-disha-run-state is-live";
            }
        }
        if (runIntentEl) {
            runIntentEl.textContent = intentLabel(result.intent || "unknown");
        }
        if (runLatencyEl) runLatencyEl.textContent = elapsed == null ? "—" : Math.round(elapsed) + " ms";
        if (runConfidenceEl) {
            runConfidenceEl.textContent =
                typeof result.confidence === "number"
                    ? Math.round(result.confidence * 100) + "%"
                    : "—";
        }
        if (runProviderEl) {
            runProviderEl.textContent = engineLabel(result);
        }
        if (runModeEl) runModeEl.textContent = mode === "voice" ? "Voice" : "Text";
        if (runRequestEl) runRequestEl.textContent = result.request_id || "—";
        renderRunData(result.data, result.error);
        if (result.ok) {
            setRestingOrbState("success", "Completed", "Disha understood and completed the response");
        } else if (isSoftFailure(result)) {
            setRestingOrbState("ready", "More info needed", result.message || "Add missing details and try again");
        } else {
            setRestingOrbState("error", "Needs attention", "Disha could not complete this request");
        }
    }

    function failRun(error) {
        completeRun({
            ok: false,
            intent: "request_failed",
            confidence: null,
            request_id: null,
            data: {},
            error: error && error.message ? error.message : String(error || "Request failed")
        });
    }

    function startMicVisualizer(stream) {
        if (!orbStage || !window.AudioContext) return;
        stopMicVisualizer();
        try {
            micAudioContext = new AudioContext();
            const analyser = micAudioContext.createAnalyser();
            const source = micAudioContext.createMediaStreamSource(stream);
            const samples = new Uint8Array(analyser.fftSize);
            analyser.smoothingTimeConstant = 0.72;
            source.connect(analyser);

            function drawVoiceLevel() {
                analyser.getByteTimeDomainData(samples);
                let sum = 0;
                for (let i = 0; i < samples.length; i += 1) {
                    const value = (samples[i] - 128) / 128;
                    sum += value * value;
                }
                const level = Math.min(1, Math.sqrt(sum / samples.length) * 5.5);
                orbStage.style.setProperty("--voice-level", level.toFixed(3));
                micAnimationFrame = requestAnimationFrame(drawVoiceLevel);
            }
            drawVoiceLevel();
        } catch (e) {
            /* The listening animation still works without amplitude data. */
        }
    }

    function stopMicVisualizer() {
        if (micAnimationFrame) {
            cancelAnimationFrame(micAnimationFrame);
            micAnimationFrame = null;
        }
        if (micAudioContext) {
            micAudioContext.close().catch(function () {});
            micAudioContext = null;
        }
        if (orbStage) orbStage.style.setProperty("--voice-level", "0");
    }

    function stopAudio() {
        if (currentAudio) {
            try {
                currentAudio.pause();
                if (currentAudio.src && currentAudio.src.indexOf("blob:") === 0) {
                    URL.revokeObjectURL(currentAudio.src);
                }
            } catch (e) {}
            currentAudio = null;
        }
    }

    function playUrl(url) {
        if (!url || mode !== "voice") return Promise.resolve(false);
        stopAudio();
        currentAudio = new Audio(url);
        setPill("Speaking", true);
        setOrbState("speaking", "Disha speaking", "Response propagating outward");
        return currentAudio
            .play()
            .then(function () {
                currentAudio.onended = function () {
                    setPill("Voice", true);
                    restoreRestingOrbState();
                };
                return true;
            })
            .catch(function () {
                setState("Audio blocked — tap Play greeting again, or stay in Text mode.", "text-warning");
                setPill("Voice", true);
                setRestingOrbState("error", "Audio blocked", "Tap Play greeting to try again");
                return false;
            });
    }

    function playBase64Audio(b64, contentType) {
        if (!b64 || mode !== "voice") return Promise.resolve(false);
        const mime = contentType || "audio/wav";
        return playUrl("data:" + mime + ";base64," + b64);
    }

    function appendMessage(role, html) {
        const div = document.createElement("div");
        div.className = "dk-disha-msg " + (role === "user" ? "is-user" : "is-agent");
        div.innerHTML = html;
        responseEl.appendChild(div);
        responseEl.scrollTop = responseEl.scrollHeight;
    }

    function clearChat() {
        responseEl.innerHTML = "";
    }

    function helloUrlForLang() {
        const lang = (languageEl.value || "en").toLowerCase();
        const language =
            lang.indexOf("hi") === 0 || lang === "hinglish" ? "hi" : "en";
        const speaker = speakerEl ? speakerEl.value || "ritu" : "ritu";
        return staticVoiceBase + "/hello_" + language + "_" + speaker + ".wav";
    }

    async function speakText(text) {
        if (mode !== "voice" || !text) return;
        setOrbState("processing", "Preparing voice", "Selecting and caching the response");
        try {
            const response = await fetch(voiceServiceBaseUrl + "/tts", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    text: text,
                    language_hint: languageEl.value || null,
                    speaker: speakerEl ? speakerEl.value || "ritu" : "ritu"
                })
            });
            if (!response.ok) {
                restoreRestingOrbState();
                return;
            }
            const blob = await response.blob();
            const url = URL.createObjectURL(blob);
            await playUrl(url);
        } catch (e) {
            /* fail soft */
            restoreRestingOrbState();
        }
    }

    function renderResult(result, userText) {
        completeRun(result);
        if (userText) {
            appendMessage("user", escapeHtml(userText));
        }
        pendingTranscript = result.transcript || transcriptEl.value.trim();
        const displayMessage = result.message || "";
        let body =
            "<strong>" +
            escapeHtml(intentLabel(result.intent)) +
            "</strong>: " +
            escapeHtml(displayMessage);
        if (result.data) {
            if (result.data.results_file) {
                body += "<br>Results: <code>" + escapeHtml(result.data.results_file) + "</code>";
            }
            if (result.data.output_file) {
                body += "<br>Output: <code>" + escapeHtml(result.data.output_file) + "</code>";
            }
            if (result.data.download_path) {
                body += "<br>Download: <code>" + escapeHtml(result.data.download_path) + "</code>";
            }
            if (result.data.embed_url) {
                body +=
                    '<br><a href="' +
                    escapeAttr(result.data.embed_url) +
                    '" target="_blank" rel="noopener">Open dashboard</a>';
            }
            if (result.data.examples) {
                body += "<br>Examples: " + escapeHtml(result.data.examples.join(" | "));
            }
            if (result.data.plan && result.data.plan.length) {
                body += "<br>Plan: " + escapeHtml(
                    result.data.plan.map(function (step, index) {
                        const target = (step.entities && (step.entities.file_path || step.entities.file_name)) || "";
                        return (index + 1) + ". " + (step.action_name || step.intent) + (target ? " (" + target + ")" : "");
                    }).join(" → ")
                );
            }
            if (result.data.job_url) {
                body += '<br><a href="' + escapeAttr(result.data.job_url) + '">Open jobs</a>';
            }
        }
        appendMessage("agent", body);

        if (needsConfirm(result)) {
            confirmBtn.classList.remove("d-none");
            transcriptEl.value = pendingTranscript;
        } else {
            confirmBtn.classList.add("d-none");
            if (result.ok && !result.requires_confirmation) {
                pendingTranscript = "";
            }
            if (isSoftFailure(result) && pendingTranscript) {
                transcriptEl.value = pendingTranscript;
            }
        }

        const status = userStatusMessage(result);
        setState(status.text, status.variant);

        if (mode === "voice" && result.message) {
            speakText(result.message);
        } else {
            restoreRestingOrbState();
        }
    }

    function escapeHtml(s) {
        return String(s || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function escapeAttr(s) {
        return escapeHtml(s).replace(/'/g, "&#39;");
    }

    async function sendTranscript(confirm, resume) {
        const text = (confirm ? pendingTranscript : transcriptEl.value).trim();
        if (!text) {
            setState("Enter or record a command first.", "text-danger");
            return;
        }

        setState("Sending…", "text-primary");
        beginRun(confirm ? "Confirming" : "Running");
        setOrbState("processing", "Processing", "Running the request");
        sendBtn.disabled = true;
        confirmBtn.disabled = true;

        try {
            const response = await fetch(voiceServiceBaseUrl + "/transcript", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    text: text,
                    confirm: !!confirm,
                    resume: !!resume,
                    language_hint: languageEl.value || null
                })
            });
            const payload = await readJsonResponse(response);
            if (!response.ok) {
                throw new Error(payload.detail || payload.message || "Voice request failed");
            }
            renderResult(payload, confirm ? null : text);
            if (!confirm) transcriptEl.value = "";
            await watchJobs(payload, text);
        } catch (error) {
            setState(error.message, "text-danger");
            failRun(error);
            restoreRestingOrbState();
        } finally {
            sendBtn.disabled = false;
            confirmBtn.disabled = false;
        }
    }

    function sleep(ms) {
        return new Promise(function (resolve) {
            setTimeout(resolve, ms);
        });
    }

    function jobSummary(job) {
        if (!job) return "Job update.";
        const summary = job.result_summary || {};
        if (job.status === "failed") {
            return "Job failed: " + (job.error_message || "unknown error");
        }
        if (summary.original_rows != null && summary.cleaned_rows != null) {
            const removed = Number(summary.original_rows) - Number(summary.cleaned_rows);
            return (
                "Quality finished. Started with " +
                summary.original_rows +
                " rows, kept " +
                summary.cleaned_rows +
                ", removed " +
                Math.max(removed, 0) +
                "."
            );
        }
        if (job.status === "succeeded") {
            return "The " + (job.job_type || "job") + " finished.";
        }
        return "The " + (job.job_type || "job") + " is " + (job.status || "running") + ".";
    }

    async function pollJob(jobId) {
        for (let i = 0; i < 45; i += 1) {
            const response = await fetch("/api/jobs/" + encodeURIComponent(jobId), {
                credentials: "include"
            });
            if (!response.ok) return null;
            const job = await response.json();
            if (job.status === "succeeded" || job.status === "failed" || job.status === "cancelled") {
                return job;
            }
            setState(jobSummary(job), "text-primary");
            await sleep(2000);
        }
        return null;
    }

    async function watchJobs(result, originalText) {
        const data = result && result.data ? result.data : {};
        const jobs = data.jobs || [];
        if (!jobs.length || !data.poll) return;
        for (let i = 0; i < jobs.length; i += 1) {
            const current = jobs[i];
            if (!current || !current.job_id) continue;
            if (current.status === "succeeded" || current.status === "failed") continue;
            const finished = await pollJob(current.job_id);
            if (finished) {
                appendMessage("agent", escapeHtml(jobSummary(finished)));
                if (finished.status === "failed") return;
            }
        }
        if (data.continue_plan && originalText) {
            pendingTranscript = originalText;
            await sendTranscript(true, true);
        }
    }

    async function sendAudio(blob) {
        setState("Uploading audio…", "text-primary");
        setPill("Listening", true);
        beginRun("Transcribing");
        setOrbState("processing", "Transcribing", "Turning your voice into a command");
        const formData = new FormData();
        formData.append("file", blob, "voice-input.webm");
        if (languageEl.value) {
            formData.append("language_hint", languageEl.value);
        }

        try {
            const response = await fetch(voiceServiceBaseUrl + "/audio", {
                method: "POST",
                credentials: "include",
                body: formData
            });
            const payload = await readJsonResponse(response);
            if (!response.ok) {
                throw new Error(payload.detail || payload.message || "Audio request failed");
            }
            transcriptEl.value = payload.transcript || transcriptEl.value;
            renderResult(payload, payload.transcript || "");
            if (!needsConfirm(payload)) {
                transcriptEl.value = payload.transcript || "";
            }
            await watchJobs(payload, payload.transcript || "");
        } catch (error) {
            setState(error.message + " You can still type.", "text-danger");
            failRun(error);
            restoreRestingOrbState();
        } finally {
            setPill("Voice", true);
        }
    }

    async function startRecording() {
        if (mode !== "voice") {
            setMode("voice");
        }
        await refreshVoiceStatus();
        if (!asrEnabled) {
            setState("Mic transcription is off. Type a command, or use Play greeting for voice.", "text-warning");
            return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            setState("Recording not supported here. Use text.", "text-danger");
            return;
        }

        try {
            setRestingOrbState("ready", "Ready", "Voice channel standing by", false);
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            recorder = new MediaRecorder(stream);
            chunks = [];
            startMicVisualizer(stream);
            recorder.ondataavailable = function (event) {
                if (event.data.size > 0) chunks.push(event.data);
            };
            recorder.onstop = async function () {
                const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
                stream.getTracks().forEach(function (track) {
                    track.stop();
                });
                await sendAudio(blob);
            };
            recorder.start();
            startBtn.disabled = true;
            stopBtn.disabled = false;
            setState("Listening…", "text-primary");
            setPill("Listening", true);
            setOrbState("listening", "Listening", "Your voice is flowing into Disha");
        } catch (error) {
            setState("Microphone access failed: " + error.message, "text-danger");
            stopMicVisualizer();
            setRestingOrbState("error", "Microphone unavailable", "Check browser microphone permission");
        }
    }

    function stopRecording() {
        if (recorder && recorder.state !== "inactive") {
            recorder.stop();
            stopMicVisualizer();
            startBtn.disabled = false;
            stopBtn.disabled = true;
            setState("Transcribing…", "text-primary");
            setOrbState("processing", "Processing", "Globe paused while the backend works");
        }
    }

    async function playGreeting() {
        if (mode !== "voice") setMode("voice");
        setRestingOrbState("ready", "Voice ready", "Playing Disha's greeting", false);
        const url =
            (greetingPayload && greetingPayload.audio_url) ||
            helloUrlForLang();
        if (greetingPayload && greetingPayload.audio_base64) {
            await playBase64Audio(greetingPayload.audio_base64, greetingPayload.audio_content_type);
            return;
        }
        const ok = await playUrl(url);
        if (ok) setState("Playing greeting (static pack — free).", "text-muted");
    }

    function setMode(next, options) {
        const autoplay = !options || options.autoplay !== false;
        mode = next === "voice" ? "voice" : "text";
        shell.setAttribute("data-mode", mode);
        if (modeTextBtn) {
            modeTextBtn.classList.toggle("is-active", mode === "text");
            modeTextBtn.setAttribute("aria-pressed", mode === "text" ? "true" : "false");
        }
        if (modeVoiceBtn) {
            modeVoiceBtn.classList.toggle("is-active", mode === "voice");
            modeVoiceBtn.setAttribute("aria-pressed", mode === "voice" ? "true" : "false");
        }
        try {
            sessionStorage.setItem("dk-disha-mode", mode);
        } catch (e) {}

        if (mode === "text") {
            stopAudio();
            stopMicVisualizer();
            setPill("Text", false);
            setState("Text mode — type anytime. Switch to Voice to hear Disha.");
            setRestingOrbState("ready", "Text mode", "Switch to Voice for live activity");
            return;
        }

        setPill("Voice", true);
        setRestingOrbState("ready", "Voice ready", "Speak, type, or play a greeting");
        setState(
            asrEnabled
                ? "Voice on — Play greeting or use the mic. Side effects still need Confirm."
                : "Voice on — Play greeting to hear Disha. Mic STT may be off; typing still works."
        );
        if (autoplay) {
            // Gesture chain: switching to Voice can unlock playback
            playGreeting();
        }
    }

    async function refreshVoiceStatus() {
        try {
            const statusRes = await fetch(voiceServiceBaseUrl + "/status", { credentials: "include" });
            if (!statusRes.ok) return;
            const status = await statusRes.json();
            ttsEnabled =
                !!(status.tts_detail && status.tts_detail.enabled) ||
                status.tts === "sarvam" ||
                status.tts === "static";
            asrEnabled = !!(status.asr && status.asr.enabled);
            if (status.static_pack && status.static_pack.base_url) {
                staticVoiceBase = status.static_pack.base_url;
            }
            if (speakerEl && status.voice_options && status.voice_options.length) {
                const current = speakerEl.value;
                speakerEl.innerHTML = "";
                status.voice_options.forEach(function (voice) {
                    const option = document.createElement("option");
                    option.value = voice.id;
                    option.textContent =
                        voice.label + (voice.description ? " · " + voice.description : "");
                    speakerEl.appendChild(option);
                });
                speakerEl.value = current || status.default_voice || "ritu";
            }
        } catch (e) {
            /* optional */
        }
    }

    async function loadGreeting() {
        await refreshVoiceStatus();

        try {
            const response = await fetch(voiceServiceBaseUrl + "/greeting", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    name: userDisplayName,
                    language_hint: languageEl.value || "en",
                    speaker: speakerEl ? speakerEl.value || "ritu" : "ritu",
                    speak: false
                })
            });
            if (!response.ok) throw new Error("greeting failed");
            greetingPayload = await response.json();
            clearChat();
            if (greetingPayload.message) {
                appendMessage("agent", "<strong>Disha</strong>: " + escapeHtml(greetingPayload.message));
            }
        } catch (e) {
            clearChat();
            appendMessage(
                "agent",
                "<strong>Disha</strong>: Hello. I'm Disha — DataKru's data agent. Tell me what you need."
            );
            setState("Idle. Type a command anytime.", "text-muted");
        }
    }

    sendBtn.addEventListener("click", function () {
        sendTranscript(false);
    });
    document.querySelectorAll("[data-disha-prompt]").forEach(function (btn) {
        btn.addEventListener("click", function () {
            const text = (btn.getAttribute("data-disha-prompt") || "").trim();
            if (!text) return;
            transcriptEl.value = text;
            sendTranscript(false);
        });
    });
    confirmBtn.addEventListener("click", function () {
        sendTranscript(true);
    });
    if (startBtn) startBtn.addEventListener("click", startRecording);
    if (stopBtn) stopBtn.addEventListener("click", stopRecording);
    if (playGreetingBtn) playGreetingBtn.addEventListener("click", playGreeting);
    if (speakerEl) {
        speakerEl.addEventListener("change", function () {
            greetingPayload = null;
            if (mode === "voice") {
                setState("Voice changed to " + speakerEl.options[speakerEl.selectedIndex].text + ".");
                playGreeting();
            }
        });
    }
    if (languageEl) {
        languageEl.addEventListener("change", function () {
            greetingPayload = null;
            loadGreeting().then(function () {
                if (mode === "voice") playGreeting();
            });
        });
    }
    if (modeTextBtn) {
        modeTextBtn.addEventListener("click", function () {
            modeChosenByUser = true;
            setMode("text");
        });
    }
    if (modeVoiceBtn) {
        modeVoiceBtn.addEventListener("click", async function () {
            modeChosenByUser = true;
            await refreshVoiceStatus();
            setMode("voice");
        });
    }

    transcriptEl.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendTranscript(false);
        }
    });

    // Paint the toggle immediately so clicks never wait on the network.
    setMode("text", { autoplay: false });

    loadGreeting().then(function () {
        // A click during the greeting fetch must win over the restored default.
        if (modeChosenByUser) return;
        let saved = null;
        try {
            saved = sessionStorage.getItem("dk-disha-mode");
        } catch (e) {}
        setMode(saved === "voice" ? "voice" : "text", { autoplay: false });
    });
})();
