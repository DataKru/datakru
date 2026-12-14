/* Shift sample run: local-only walkthrough (no network, no job).
   Shared by the homepage and /shift. Dates and the check time come from the markup (data-label-*). */
(function () {
  var card = document.querySelector("[data-sample-run]");
  if (!card) return;
  var play = card.querySelector("[data-sample-play]");
  var replay = card.querySelector("[data-sample-replay]");
  var live = card.querySelector("[data-sample-live]");
  var chart = card.querySelector("[data-chart]");
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var LABEL_INITIAL = card.getAttribute("data-label-initial") || "";
  var LABEL_DONE = card.getAttribute("data-label-done") || "";
  var timer = null;

  function say(text) {
    if (!live) return;
    live.textContent = "";
    window.clearTimeout(timer);
    timer = window.setTimeout(function () { live.textContent = text; }, 60);
  }
  function set(state, announce, focusEl) {
    card.setAttribute("data-state", state);
    if (chart) chart.setAttribute("aria-label", state === "done" ? LABEL_DONE : LABEL_INITIAL);
    if (announce) say(state === "done"
      ? "Next delivery received. P2 recovered to 8.75 days of stock, above the 7 day threshold. Shift alerted you when P2 recovered."
      : "Sample reset. P2 fell from 20 days to 5 days, at risk, below 7 days. A recovery watch is waiting.");
    if (focusEl) focusEl.focus({ preventScroll: true });
  }
  set("initial", false);
  if (play) play.addEventListener("click", function () { set("done", true, replay); });
  if (replay) replay.addEventListener("click", function () { set("initial", true, play); });

  function spotlight() {
    if (card.getAttribute("data-state") === "done") set("initial", false);
    var r = card.getBoundingClientRect();
    var vh = window.innerHeight || document.documentElement.clientHeight;
    if (r.top < 0 || r.bottom > vh) {
      card.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: r.height > vh ? "start" : "center" });
    }
    if (play) {
      play.focus({ preventScroll: true });
      play.classList.add("is-spotlight");
      window.setTimeout(function () { play.classList.remove("is-spotlight"); }, 1600);
    }
    say("Sample ready. P2 is at risk at 5 days. Activate Show the next delivery to continue.");
  }
  Array.prototype.forEach.call(document.querySelectorAll('a[href="#sample-run"]'), function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      if (window.history && history.replaceState) history.replaceState(null, "", "#sample-run");
      spotlight();
    });
  });
  if (location.hash === "#sample-run") window.setTimeout(spotlight, 0);
})();
