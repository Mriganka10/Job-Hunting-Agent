/* The student's side of placement-team sharing: invitations, what is shared, stop sharing, reminders.
   Renders into #membership-slot. data-membership="notice" shows only invitations and reminders;
   "full" (Privacy page) also shows the institution the student shares with. */
(function () {
  'use strict';
  const slot = document.getElementById('membership-slot');
  if (!slot || !window.UI) return;
  const { escape, api, toast } = window.UI;
  const full = slot.dataset.membership === 'full';
  const emptyFull = slot.innerHTML;

  const list = (items) => `<ul class="membership-list">${items.map((item) => `<li>${escape(item)}</li>`).join('')}</ul>`;
  const details = (data) => `
    <div class="membership-cols">
      <div><h3>They can see</h3>${list(data.shared)}</div>
      <div><h3>They cannot see</h3>${list(data.not_shared)}</div>
    </div>`;
  const placement = (item) => [item.batch, item.course, item.specialisation].filter(Boolean).join(', ');

  function invitation(item, data) {
    const where = placement(item);
    return `<div class="membership-card" data-id="${escape(item.id)}">
      <p><strong>${escape(item.name)}</strong>'s placement team invited you to share your progress with them${where ? ` (${escape(where)})` : ''}.</p>
      ${full ? details(data) : `<details><summary>What they can and cannot see</summary>${details(data)}</details>`}
      <p class="muted">You can stop sharing at any time on Privacy &amp; my data.</p>
      <div class="btn-row"><button class="btn btn-primary" type="button" data-respond="accept">Share my progress</button>
        <button class="btn btn-quiet" type="button" data-respond="decline">Decline</button></div>
    </div>`;
  }

  function active(item, data) {
    return `<div class="membership-card" data-id="${escape(item.id)}">
      <p>You share your progress with <strong>${escape(item.name)}</strong>'s placement team${placement(item) ? ` (${escape(placement(item))})` : ''}.</p>
      ${details(data)}
      <div class="btn-row"><button class="btn btn-danger" type="button" data-leave>Stop sharing</button></div>
    </div>`;
  }

  async function load() {
    let data;
    try { data = await api('/api/institution/membership'); } catch (error) { return; }
    const invites = data.items.filter((item) => item.status === 'invited');
    const current = data.items.find((item) => item.status === 'active');
    const parts = [];
    if (data.reminder && !full) {
      parts.push(`<div class="notice warn membership-reminder"><span><strong>Reminder from ${escape(data.reminder.from)}:</strong> ${escape(data.reminder.message)}</span></div>`);
    }
    invites.forEach((item) => parts.push(invitation(item, data)));
    if (full && current) parts.push(active(current, data));
    slot.innerHTML = parts.length ? parts.join('') : (full ? emptyFull : '');
    slot.classList.toggle('membership-slot', parts.length > 0 && !full);
  }

  slot.addEventListener('click', async (event) => {
    const card = event.target.closest('[data-id]');
    if (!card) return;
    const respond = event.target.closest('[data-respond]');
    const leave = event.target.closest('[data-leave]');
    try {
      if (respond) {
        const accept = respond.dataset.respond === 'accept';
        respond.disabled = true;
        await api(`/api/institution/membership/${card.dataset.id}/respond`, { method: 'POST', body: { accept } });
        toast(accept ? 'You now share your progress with your placement team.' : 'Invitation declined.', 'good');
        load();
      } else if (leave) {
        if (leave.dataset.armed !== 'yes') {
          leave.dataset.armed = 'yes';
          leave.textContent = 'Select again to stop sharing';
          return;
        }
        await api(`/api/institution/membership/${card.dataset.id}/leave`, { method: 'POST' });
        toast('You stopped sharing your progress.', 'good');
        load();
      }
    } catch (error) {
      toast(error.message, 'bad');
      if (respond) respond.disabled = false;
    }
  });

  load();
})();
