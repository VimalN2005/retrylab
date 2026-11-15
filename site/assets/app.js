function initTabs() {
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const container = btn.closest('.tabs');
      container.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      container.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
      btn.classList.add('active');
      const target = container.querySelector('#' + btn.dataset.tab);
      if (target) target.classList.add('active');
    });
  });
}

function runChaosSimulation() {
  const fault = document.getElementById('sim-fault').value;
  const attempts = parseInt(document.getElementById('sim-retries').value) || 3;
  const timeline = document.getElementById('sim-timeline');
  timeline.innerHTML = '';

  let curr = 1;
  const timer = setInterval(() => {
    if (curr >= attempts) {
      clearInterval(timer);
      appendTimelineItem(curr, 200, "OK - Recovered successfully with Idempotency Key", "success");
      return;
    }

    if (fault === "429") {
      appendTimelineItem(curr, 429, "Too Many Requests - Rate Limit Exceeded (Retry-After: 0.4s)", "warning");
    } else if (fault === "503") {
      appendTimelineItem(curr, 503, "Service Unavailable - Gateway Overload", "danger");
    } else if (fault === "timeout") {
      appendTimelineItem(curr, "TIMEOUT", "Simulated Read Timeout (2000ms deadline exceeded)", "danger");
    }
    curr++;
  }, 450);
}

function appendTimelineItem(attempt, status, msg, badge) {
  const timeline = document.getElementById('sim-timeline');
  const div = document.createElement('div');
  div.className = 'timeline-item';
  const colorMap = { success: '#10b981', warning: '#f59e0b', danger: '#ef4444' };
  div.innerHTML = `
    <span><strong>Attempt #${attempt}:</strong> ${msg}</span>
    <span style="background: ${colorMap[badge] || '#38bdf8'}; color: #fff; padding: 2px 8px; border-radius: 4px; font-weight: 700;">${status}</span>
  `;
  timeline.appendChild(div);
}

document.addEventListener('DOMContentLoaded', () => {
  initTabs();
  const btn = document.getElementById('run-sim-btn');
  if (btn) btn.addEventListener('click', runChaosSimulation);
});