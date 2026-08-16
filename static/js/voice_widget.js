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

    function setState(message, variant) {
        stateEl.textContent = message;
        stateEl.className = "dk-disha-hint" + (variant ? " " + variant : "");
    }

    function setPill(label, live) {
        if (!statusPill) return;
        statusPill.textContent = label;
        statusPill.className = "dk-disha-status-pill" + (live ? " is-live" : "");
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
        return currentAudio
            .play()
            .then(function () {
                currentAudio.onended = function () {
                    setPill("Voice", true);
                };
                return true;
            })
            .catch(function () {
                setState("Audio blocked — tap Play greeting again, or stay in Text mode.", "text-warning");
                setPill("Voice", true);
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
        const language = lang.indexOf("hi") === 0 ? "hi" : "en";
        const speaker = speakerEl ? speakerEl.value || "ritu" : "ritu";
        return staticVoiceBase + "/hello_" + language + "_" + speaker + ".wav";
    }

    async function speakText(text) {
        if (mode !== "voice" || !text) return;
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
            if (!response.ok) return;
            const blob = await response.blob();
            const url = URL.createObjectURL(blob);
            await playUrl(url);
        } catch (e) {
            /* fail soft */
        }
    }

    function renderResult(result, userText) {
        if (userText) {
            appendMessage("user", escapeHtml(userText));
        }
        pendingTranscript = result.transcript || transcriptEl.value.trim();
        let body = "<strong>" + escapeHtml(result.intent || "disha") + "</strong>: " + escapeHtml(result.message || "");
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
        }
        appendMessage("agent", body);

        if (result.requires_confirmation) {
            confirmBtn.classList.remove("d-none");
        } else {
            confirmBtn.classList.add("d-none");
        }

        if (mode === "voice" && result.message) {
            speakText(result.message);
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

    async function sendTranscript(confirm) {
        const text = (confirm ? pendingTranscript : transcriptEl.value).trim();
        if (!text) {
            setState("Enter or record a command first.", "text-danger");
            return;
        }

        setState("Sending…", "text-primary");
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
            setState(payload.ok ? "Done." : "Needs attention.", payload.ok ? "text-success" : "text-warning");
            renderResult(payload, confirm ? null : text);
            if (!confirm) transcriptEl.value = "";
        } catch (error) {
            setState(error.message, "text-danger");
        } finally {
            sendBtn.disabled = false;
            confirmBtn.disabled = false;
        }
    }

    async function sendAudio(blob) {
        setState("Uploading audio…", "text-primary");
        setPill("Listening", true);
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
            setState("Heard you.", payload.ok ? "text-success" : "text-warning");
            renderResult(payload, payload.transcript || "");
            transcriptEl.value = "";
        } catch (error) {
            setState(error.message + " You can still type.", "text-danger");
        } finally {
            setPill("Voice", true);
        }
    }

    async function startRecording() {
        if (mode !== "voice") {
            setMode("voice");
        }
        if (!asrEnabled) {
            setState("Mic transcription is off. Type a command, or use Play greeting for voice.", "text-warning");
            return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            setState("Recording not supported here. Use text.", "text-danger");
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            recorder = new MediaRecorder(stream);
            chunks = [];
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
        } catch (error) {
            setState("Microphone access failed: " + error.message, "text-danger");
        }
    }

    function stopRecording() {
        if (recorder && recorder.state !== "inactive") {
            recorder.stop();
            startBtn.disabled = false;
            stopBtn.disabled = true;
            setState("Transcribing…", "text-primary");
        }
    }

    async function playGreeting() {
        if (mode !== "voice") setMode("voice");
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
            setPill("Text", false);
            setState("Text mode — type anytime. Switch to Voice to hear Disha.");
            return;
        }

        setPill("Voice", true);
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

    async function loadGreeting() {
        try {
            const statusRes = await fetch(voiceServiceBaseUrl + "/status", { credentials: "include" });
            if (statusRes.ok) {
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
            }
        } catch (e) {
            /* optional */
        }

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
        modeVoiceBtn.addEventListener("click", function () {
            modeChosenByUser = true;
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
