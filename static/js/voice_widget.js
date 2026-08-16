(function () {
    const voiceServiceBaseUrl = window.VOICE_SERVICE_BASE_URL || "/voice-api";
    const userDisplayName = window.DISHA_USER_NAME || "there";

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
    let ttsEnabled = false;
    let asrEnabled = false;
    let currentAudio = null;

    function setState(message, variant) {
        stateEl.textContent = message;
        stateEl.className = "small mb-0 " + (variant || "text-muted");
    }

    function stopAudio() {
        if (currentAudio) {
            try {
                currentAudio.pause();
            } catch (e) {}
            currentAudio = null;
        }
    }

    function playBase64Audio(b64, contentType) {
        if (!b64) return;
        stopAudio();
        try {
            const mime = contentType || "audio/wav";
            currentAudio = new Audio("data:" + mime + ";base64," + b64);
            currentAudio.play().catch(function () {
                /* autoplay blocked — text still shown */
            });
        } catch (e) {}
    }

    async function speakText(text) {
        if (!ttsEnabled || !text) return;
        try {
            const response = await fetch(voiceServiceBaseUrl + "/tts", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    text: text,
                    language_hint: languageEl.value || null
                })
            });
            if (!response.ok) return;
            const blob = await response.blob();
            stopAudio();
            currentAudio = new Audio(URL.createObjectURL(blob));
            currentAudio.play().catch(function () {});
        } catch (e) {
            /* fail soft — text UI remains */
        }
    }

    function renderResult(result) {
        pendingTranscript = result.transcript || transcriptEl.value.trim();
        const lines = [];
        lines.push("<strong>" + (result.intent || "disha") + "</strong>: " + result.message);
        if (result.requires_confirmation) {
            confirmBtn.classList.remove("d-none");
        } else {
            confirmBtn.classList.add("d-none");
        }

        if (result.data) {
            if (result.data.results_file) {
                lines.push("Results file: <code>" + result.data.results_file + "</code>");
            }
            if (result.data.output_file) {
                lines.push("Output file: <code>" + result.data.output_file + "</code>");
            }
            if (result.data.download_path) {
                lines.push("Download path: <code>" + result.data.download_path + "</code>");
            }
            if (result.data.embed_url) {
                lines.push('<a href="' + result.data.embed_url + '" target="_blank" rel="noopener">Open dashboard</a>');
            }
            if (result.data.examples) {
                lines.push("Examples: " + result.data.examples.join(" | "));
            }
        }

        responseEl.innerHTML = lines.map(function (line) {
            return '<div class="mb-1">' + line + "</div>";
        }).join("");
        responseEl.classList.remove("d-none");

        if (result.message) {
            speakText(result.message);
        }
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
            const response = await fetch(voiceServiceBaseUrl + "/transcript", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    text: text,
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
            const response = await fetch(voiceServiceBaseUrl + "/audio", {
                method: "POST",
                credentials: "include",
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
            setState(error.message + " You can still type a command.", "text-danger");
        }
    }

    async function startRecording() {
        if (!asrEnabled) {
            setState("Microphone transcription is off right now. Type a command for Disha instead.", "text-warning");
            return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            setState("Browser recording is not supported here. Use the text command box instead.", "text-danger");
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            recorder = new MediaRecorder(stream);
            chunks = [];
            recorder.ondataavailable = function (event) {
                if (event.data.size > 0) {
                    chunks.push(event.data);
                }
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
            setState("Listening...", "text-primary");
        } catch (error) {
            setState("Microphone access failed: " + error.message, "text-danger");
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

    async function greetOnLoad() {
        try {
            const statusRes = await fetch(voiceServiceBaseUrl + "/status", { credentials: "include" });
            if (statusRes.ok) {
                const status = await statusRes.json();
                ttsEnabled = !!(status.tts_detail && status.tts_detail.enabled) || status.tts === "sarvam";
                asrEnabled = !!(status.asr && status.asr.enabled);
                if (startBtn && !asrEnabled) {
                    startBtn.title = "Speech-to-text is not enabled. Type a command instead.";
                }
            }
        } catch (e) {
            /* status optional */
        }

        try {
            const response = await fetch(voiceServiceBaseUrl + "/greeting", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    name: userDisplayName,
                    language_hint: languageEl.value || "en",
                    speak: true
                })
            });
            if (!response.ok) return;
            const data = await response.json();
            if (data.message) {
                responseEl.innerHTML = '<div class="mb-1"><strong>Disha</strong>: ' + data.message + "</div>";
                responseEl.classList.remove("d-none");
                setState(ttsEnabled && data.tts ? "Disha is ready (voice on)." : "Disha is ready (text).", "text-muted");
            }
            if (data.tts && data.audio_base64) {
                playBase64Audio(data.audio_base64, data.audio_content_type);
            }
        } catch (e) {
            setState("Idle. Type a command for Disha anytime.", "text-muted");
        }
    }

    sendBtn.addEventListener("click", function () {
        sendTranscript(false);
    });
    confirmBtn.addEventListener("click", function () {
        sendTranscript(true);
    });
    if (startBtn) startBtn.addEventListener("click", startRecording);
    if (stopBtn) stopBtn.addEventListener("click", stopRecording);

    greetOnLoad();
})();
