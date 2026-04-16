(function () {
    const voiceServiceBaseUrl = window.VOICE_SERVICE_BASE_URL || "/voice-api";

    function $(id) {
        return document.getElementById(id);
    }

    const stateEl = $("voice-status-text");
    const transcriptEl = $("voice-transcript");
    const responseEl = $("voice-response");
    const sendBtn = $("voice-send-btn");
    const startBtn = $("voice-start-btn");
    const stopBtn = $("voice-stop-btn");
    const confirmBtn = $("voice-confirm-btn");
    const languageEl = $("voice-language");

    if (!stateEl || !transcriptEl || !responseEl || !sendBtn) {
        return;
    }

    let recorder = null;
    let chunks = [];
    let pendingTranscript = "";

    function setState(message, variant) {
        stateEl.textContent = message;
        stateEl.className = "small mb-0 " + (variant || "text-muted");
    }

    function renderResult(result) {
        pendingTranscript = result.transcript || transcriptEl.value.trim();
        const lines = [];
        lines.push(`<strong>${result.intent}</strong>: ${result.message}`);
        if (result.requires_confirmation) {
            confirmBtn.classList.remove("d-none");
        } else {
            confirmBtn.classList.add("d-none");
        }

        if (result.data) {
            if (result.data.results_file) {
                lines.push(`Results file: <code>${result.data.results_file}</code>`);
            }
            if (result.data.output_file) {
                lines.push(`Output file: <code>${result.data.output_file}</code>`);
            }
            if (result.data.download_path) {
                lines.push(`Download path: <code>${result.data.download_path}</code>`);
            }
            if (result.data.embed_url) {
                lines.push(`<a href="${result.data.embed_url}" target="_blank" rel="noopener">Open dashboard</a>`);
            }
            if (result.data.examples) {
                lines.push(`Examples: ${result.data.examples.join(" | ")}`);
            }
        }

        responseEl.innerHTML = lines.map((line) => `<div class="mb-1">${line}</div>`).join("");
        responseEl.classList.remove("d-none");
    }

    async function sendTranscript(confirm) {
        const text = (confirm ? pendingTranscript : transcriptEl.value).trim();
        if (!text) {
            setState("Enter or record a command first.", "text-danger");
            return;
        }

        setState("Sending command...", "text-primary");
        sendBtn.disabled = true;
        confirmBtn.disabled = true;

        try {
            const response = await fetch(`${voiceServiceBaseUrl}/transcript`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    text,
                    confirm: !!confirm,
                    language_hint: languageEl.value || null
                })
            });
            const payload = await response.json();
            if (!response.ok) {
                throw new Error(payload.detail || payload.message || "Voice request failed");
            }
            setState("Command processed.", payload.ok ? "text-success" : "text-warning");
            renderResult(payload);
        } catch (error) {
            setState(error.message, "text-danger");
        } finally {
            sendBtn.disabled = false;
            confirmBtn.disabled = false;
        }
    }

    async function sendAudio(blob) {
        setState("Uploading audio...", "text-primary");
        const formData = new FormData();
        formData.append("file", blob, "voice-input.webm");
        if (languageEl.value) {
            formData.append("language_hint", languageEl.value);
        }

        try {
            const response = await fetch(`${voiceServiceBaseUrl}/audio`, {
                method: "POST",
                body: formData
            });
            const payload = await response.json();
            if (!response.ok) {
                throw new Error(payload.detail || payload.message || "Audio request failed");
            }
            transcriptEl.value = payload.transcript || transcriptEl.value;
            setState("Audio transcribed and processed.", payload.ok ? "text-success" : "text-warning");
            renderResult(payload);
        } catch (error) {
            setState(error.message, "text-danger");
        }
    }

    async function startRecording() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            setState("Browser recording is not supported here. Use the text command box instead.", "text-danger");
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            recorder = new MediaRecorder(stream);
            chunks = [];
            recorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    chunks.push(event.data);
                }
            };
            recorder.onstop = async () => {
                const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
                stream.getTracks().forEach((track) => track.stop());
                await sendAudio(blob);
            };
            recorder.start();
            startBtn.disabled = true;
            stopBtn.disabled = false;
            setState("Listening...", "text-primary");
        } catch (error) {
            setState(`Microphone access failed: ${error.message}`, "text-danger");
        }
    }

    function stopRecording() {
        if (recorder && recorder.state !== "inactive") {
            recorder.stop();
            startBtn.disabled = false;
            stopBtn.disabled = true;
            setState("Transcribing audio...", "text-primary");
        }
    }

    sendBtn.addEventListener("click", function () {
        sendTranscript(false);
    });
    confirmBtn.addEventListener("click", function () {
        sendTranscript(true);
    });
    startBtn.addEventListener("click", startRecording);
    stopBtn.addEventListener("click", stopRecording);
})();
