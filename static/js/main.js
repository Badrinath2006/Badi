/* BioRx — Main JavaScript */

// ── Auto-dismiss alerts ───────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  const alerts = document.querySelectorAll(".alert");
  alerts.forEach((alert) => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 5000);
  });
});

// ── Verification method toggler ───────────────────────────
function selectMethod(method) {
  document.querySelectorAll(".method-card").forEach((c) => c.classList.remove("active"));
  document.querySelectorAll(".verify-section").forEach((s) => (s.style.display = "none"));

  const card = document.getElementById("card-" + method);
  const section = document.getElementById("section-" + method);
  if (card) card.classList.add("active");
  if (section) section.style.display = "block";

  const input = document.getElementById("method-input");
  if (input) input.value = method;
}

// ── Fingerprint scan feedback ─────────────────────────────
function simulateScan() {
  const btn = document.getElementById("scan-btn");
  const ring = document.getElementById("fp-ring");
  if (!btn) return;

  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Scanning…';
  if (ring) ring.style.borderColor = "#f59e0b";

  setTimeout(() => {
    btn.disabled = false;
    btn.innerHTML = '<i class="bi bi-fingerprint me-1"></i> Place Finger Again';
    if (ring) ring.style.borderColor = "";
  }, 2000);
}

// ── Copy to clipboard ─────────────────────────────────────
function copyToClipboard(text, btnEl) {
  navigator.clipboard.writeText(text).then(() => {
    const orig = btnEl.innerHTML;
    btnEl.innerHTML = '<i class="bi bi-check-lg"></i> Copied!';
    btnEl.disabled = true;
    setTimeout(() => {
      btnEl.innerHTML = orig;
      btnEl.disabled = false;
    }, 2000);
  });
}

// ── OTP lookup (dev helper) ───────────────────────────────
async function fetchOTP(prescId) {
  const resp = await fetch(`/otp/${prescId}`);
  const data = await resp.json();
  const el = document.getElementById("otp-hint");
  if (el && data.otp) {
    el.textContent = `Demo OTP: ${data.otp}`;
    el.style.display = "inline-block";
  }
}
