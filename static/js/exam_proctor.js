// Countdown timer, tab-switch beacon, and optional copy-paste lock for timed LabTests.
window.initExamProctor = function ({ beaconUrl, csrfToken, lockCopyPaste, isFinalized }) {
  const timerEl = document.getElementById("test-timer");
  if (timerEl) {
    let remaining = parseInt(timerEl.dataset.seconds || "0", 10);
    const renderTimer = () => {
      const mins = Math.floor(remaining / 60);
      const secs = remaining % 60;
      timerEl.textContent = String(mins).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
    };
    renderTimer();
    if (!isFinalized && remaining > 0) {
      const iv = setInterval(() => {
        remaining = Math.max(0, remaining - 1);
        renderTimer();
        if (remaining === 0) clearInterval(iv);
      }, 1000);
    }
  }

  if (!isFinalized) {
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        fetch(beaconUrl, {
          method: "POST",
          headers: { "X-CSRFToken": csrfToken },
          keepalive: true,
        })
          .then((r) => r.json())
          .then((data) => {
            const countEl = document.getElementById("tab-switch-count");
            if (countEl && data.tab_switch_count !== undefined) {
              countEl.textContent = data.tab_switch_count;
            }
          })
          .catch(() => {});
      }
    });

    if (lockCopyPaste) {
      ["copy", "paste", "cut"].forEach((evt) => {
        document.addEventListener(evt, (e) => e.preventDefault());
      });
    }
  }
};
