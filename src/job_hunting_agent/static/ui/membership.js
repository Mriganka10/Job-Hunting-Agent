/* The student's side of college sharing on the dashboard and on Privacy & my data: invitations, updated
   wording, reminders and the current choice. Choosing (and withdrawing) happens on /sharing.
   data-membership="notice" shows only what needs the student's attention; "full" (Privacy page) also
   shows the college the student shares with. */
(function () {
  'use strict';
  const slot = document.getElementById('membership-slot');
  if (!slot || !window.UI) return;
  const { escape, api } = window.UI;
  const full = slot.dataset.membership === 'full';
  const emptyFull = slot.innerHTML;

  async function load() {
    let sharing;
    let notices;
    try {
      [sharing, notices] = await Promise.all([api('/api/student/sharing'), api('/api/institution/membership')]);
    } catch (error) { return; }
    const m = sharing.membership;
    const parts = [];
    if (notices.reminder && !full) {
      parts.push(`<div class="notice warn membership-reminder"><span><strong>Reminder from ${escape(notices.reminder.from)}:</strong> ${escape(notices.reminder.message)}</span></div>`);
    }
    if (m && m.status === 'invited') {
      parts.push(`<div class="membership-card"><p><strong>${escape(m.institution)}</strong> would like to support your placement and asks you to share your progress.</p>
        <div class="btn-row"><a class="btn btn-primary" href="/sharing">Review and choose</a></div></div>`);
    } else if (m && m.needs_new_consent) {
      parts.push(`<div class="membership-card"><p><strong>${escape(m.institution)}</strong> has updated what it asks to see.</p>
        <div class="btn-row"><a class="btn btn-primary" href="/sharing">Review</a></div></div>`);
    } else if (m && m.status === 'active' && !m.academics_filled && !full) {
      parts.push(`<div class="membership-card"><p>Add your academic details for <strong>${escape(m.institution)}</strong>.</p>
        <div class="btn-row"><a class="btn btn-primary" href="/sharing#academics">Add details</a></div></div>`);
    }
    if (full && m && m.status === 'active') {
      parts.push(`<div class="membership-card"><p>You share your progress with <strong>${escape(m.institution)}</strong>.</p>
        <div class="btn-row"><a class="btn" href="/sharing">Manage sharing</a></div></div>`);
    }
    slot.innerHTML = parts.length ? parts.join('') : (full ? emptyFull : '');
    slot.classList.toggle('membership-slot', parts.length > 0 && !full);
  }

  load();
})();
