"""Pages for placement teams (/institution) and for Kairoz admins (/admin/institutions)."""

from __future__ import annotations

import json
from html import escape

from .pages import _ESCAPE_JS, _PAGE_STYLE, app_shell

_INSTITUTION_STYLE = r"""<style>
  .ux .inst-filters { margin-bottom: 16px; }
  .ux .inst-downloads { margin-inline-start: auto; }
  .ux .inst-form { display: grid; gap: 14px; }
  .ux .inst-form .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; }
  .ux .inst-form .check { display: flex; align-items: center; gap: 8px; }
  .ux .inst-batches { display: flex; flex-wrap: wrap; gap: 8px 16px; margin-top: 6px; }
  .ux .inst-batches label { display: inline-flex; gap: 6px; align-items: center; font-size: 14px; }
  .ux .inst-search input { min-width: 240px; }
  .ux .inst-pair { white-space: nowrap; }
  .ux .inst-pair em { font-style: normal; font-size: 12px; margin-inline-start: 4px; }
  .ux .inst-pair .up { color: var(--good); }
  .ux .inst-pair .down { color: var(--bad); }
  .ux .inst-gaps { display: flex; flex-wrap: wrap; gap: 4px; }
  .ux .inst-gaps .chip { font-size: 12px; padding: 1px 7px; }
  .ux .inst-edit input { width: 100%; min-width: 90px; }
  .ux .inst-score-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .ux .inst-score-grid div { border: 1px solid var(--line); border-radius: var(--r-md); padding: 10px 12px; }
  .ux .inst-score-grid span { display: block; color: var(--muted); font-size: 13px; }
  .ux .inst-score-grid strong { display: block; font-size: 20px; }
  .ux .inst-score-grid small { display: block; margin-top: 2px; line-height: 1.4; }
  .ux .inst-outcome-form { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .ux .inst-outcome-form .btn-row { grid-column: 1 / -1; }
  .ux .req-card { border: 1px solid var(--line); border-radius: var(--r-md); padding: 14px 16px; display: grid; gap: 12px; }
  .ux .req-card + .req-card { margin-top: 12px; }
  .ux .req-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
  .ux .req-facts { display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; margin: 0; font-size: 14px; }
  .ux .req-facts dt { color: var(--muted); }
  .ux .req-facts dd { margin: 0; }
  .ux .req-decide { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; align-items: end; }
  .ux .req-decide .btn-row { grid-column: 1 / -1; }
  .ux .visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  @media (max-width: 720px) { .ux .inst-downloads { margin-inline-start: 0; } .ux .inst-search input { min-width: 0; width: 100%; } }
</style>"""


_ADMIN_BODY = r"""
  <section>
    <p class="muted" style="max-width:72ch">Create an account for a college's placement team. Its admins sign in with these emails, invite their students and see the progress of students who accept.</p>
  </section>
  <section class="panel"><div class="panel-head"><div><h2>Account requests</h2>
    <p class="muted">Colleges that asked for a placement team account. Check the email domain and the contact before approving: approval gives them access to the progress of students who later accept their invitation.</p></div>
    <label><span class="control-label">Show</span><select id="req-status"><option value="pending">Waiting for review</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="">All</option></select></label></div>
    <div id="req-list"></div></section>
  <section class="panel"><h2>New institution</h2>
    <form id="new-inst" class="inst-form" novalidate autocomplete="off" style="margin-top:12px">
      <label class="field"><span class="field-label">Institution name</span><input id="new-name" maxlength="120" required></label>
      <label class="field"><span class="field-label">Placement team emails</span> <span class="field-hint">Separate with commas or new lines</span><textarea id="new-admins" rows="3"></textarea></label>
      <div class="btn-row"><button class="btn btn-primary" type="submit">Create</button></div>
      <p class="fill-status warn" id="new-error" role="alert"></p>
    </form></section>
  <section class="panel"><h2>Institutions</h2><div id="inst-list" style="margin-top:12px"></div></section>
"""

_ADMIN_SCRIPT = _ESCAPE_JS + r"""
    function render(items) {
      document.getElementById('inst-list').innerHTML = items.length ? `<div class="table-wrap"><table><thead><tr><th>Institution</th><th>Placement team</th><th>Students sharing</th><th>Invited</th><th>Add admin</th></tr></thead><tbody>${items.map((item) => `<tr data-id="${escapeHtml(item.id)}">
        <td><b>${escapeHtml(item.name)}</b></td>
        <td>${item.admins.map((email) => `<div>${escapeHtml(email)} <button class="btn btn-sm btn-quiet" type="button" data-remove="${escapeHtml(email)}">Remove</button></div>`).join('') || '<span class="faint">None</span>'}</td>
        <td>${escapeHtml(item.students.active)}</td><td>${escapeHtml(item.students.invited)}</td>
        <td><form class="btn-row" data-add><input type="email" placeholder="name@college.edu" aria-label="Admin email" required><button class="btn btn-sm" type="submit">Add</button></form></td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">No institutions yet.</p>';
    }
    async function load() { try { render((await api('/api/admin/institutions')).items); } catch (error) { UI.toast(error.message, 'bad'); } }
    document.getElementById('new-inst').addEventListener('submit', async (event) => {
      event.preventDefault();
      const error = document.getElementById('new-error');
      error.textContent = '';
      try {
        const data = await api('/api/admin/institutions', { method: 'POST', body: { name: document.getElementById('new-name').value, admins: document.getElementById('new-admins').value } });
        event.target.reset(); render(data.items); UI.toast('Institution created.', 'good');
      } catch (failure) { error.textContent = failure.message; }
    });
    const list = document.getElementById('inst-list');
    list.addEventListener('submit', async (event) => {
      const form = event.target.closest('[data-add]');
      if (!form) return;
      event.preventDefault();
      const id = form.closest('tr').dataset.id;
      try { render((await api(`/api/admin/institutions/${id}/admins`, { method: 'POST', body: { emails: form.querySelector('input').value } })).items); }
      catch (failure) { UI.toast(failure.message, 'bad'); }
    });
    list.addEventListener('click', async (event) => {
      const button = event.target.closest('[data-remove]');
      if (!button) return;
      if (button.dataset.armed !== 'yes') { button.dataset.armed = 'yes'; button.textContent = 'Select again to remove'; return; }
      const id = button.closest('tr').dataset.id;
      try { render((await api(`/api/admin/institutions/${id}/admins/remove`, { method: 'POST', body: { email: button.dataset.remove } })).items); }
      catch (failure) { UI.toast(failure.message, 'bad'); }
    });
    load();

    const REQ_STATUS = { pending: ['Waiting for review', 'warn'], approved: ['Approved', 'good'], rejected: ['Rejected', 'bad'] };
    function renderRequests(items) {
      const list = document.getElementById('req-list');
      list.innerHTML = items.length ? items.map((item) => `<div class="req-card" data-id="${escapeHtml(item.id)}">
        <div class="req-head"><div><b>${escapeHtml(item.institution_name)}</b>${item.city ? ` · ${escapeHtml(item.city)}` : ''}
          <div class="faint">Requested ${escapeHtml(String(item.created_at).slice(0, 10))}${item.students ? ` · ${escapeHtml(item.students)} students` : ''}</div></div>
          <span class="badge ${REQ_STATUS[item.status][1]}">${escapeHtml(REQ_STATUS[item.status][0])}</span></div>
        <dl class="req-facts">
          <dt>Contact</dt><dd>${escapeHtml(item.contact_name)}${item.role ? `, ${escapeHtml(item.role)}` : ''}</dd>
          <dt>Email</dt><dd>${escapeHtml(item.email)} ${item.personal_email ? '<span class="badge warn">Personal email, not the college domain</span>' : '<span class="badge good">Signed in with this email</span>'}</dd>
          ${item.phone ? `<dt>Phone</dt><dd>${escapeHtml(item.phone)}</dd>` : ''}
          ${item.website ? `<dt>Website</dt><dd>${escapeHtml(item.website)}</dd>` : ''}
          ${item.extra_admins.length ? `<dt>Other team emails</dt><dd>${escapeHtml(item.extra_admins.join(', '))}</dd>` : ''}
          ${item.message ? `<dt>Message</dt><dd>${escapeHtml(item.message)}</dd>` : ''}
          ${item.status !== 'pending' ? `<dt>Decision</dt><dd>${escapeHtml(item.decided_by)} on ${escapeHtml(String(item.decided_at).slice(0, 10))}${item.decision_note ? `: ${escapeHtml(item.decision_note)}` : ''}</dd>` : ''}
        </dl>
        ${item.status === 'pending' ? `<form class="req-decide" novalidate>
          <label class="field"><span class="field-label">Institution name</span><input name="name" value="${escapeHtml(item.institution_name)}" maxlength="120"></label>
          <label class="field"><span class="field-label">Note to the college</span> <span class="field-hint">Optional; included in the email</span><input name="note" maxlength="300"></label>
          <div class="btn-row"><button class="btn btn-primary" type="button" data-decide="approve">Approve and create account</button><button class="btn btn-danger" type="button" data-decide="reject">Reject</button></div>
        </form>` : ''}
      </div>`).join('') : '<p class="muted">No requests here.</p>';
    }
    async function loadRequests() {
      try { renderRequests((await api('/api/admin/institution-requests?status=' + document.getElementById('req-status').value)).items); }
      catch (error) { UI.toast(error.message, 'bad'); }
    }
    document.getElementById('req-status').addEventListener('change', loadRequests);
    document.getElementById('req-list').addEventListener('click', async (event) => {
      const button = event.target.closest('[data-decide]');
      if (!button) return;
      const card = button.closest('.req-card');
      const form = card.querySelector('form');
      if (button.dataset.decide === 'reject' && button.dataset.armed !== 'yes') { button.dataset.armed = 'yes'; button.textContent = 'Select again to reject'; return; }
      button.disabled = true;
      try {
        await api(`/api/admin/institution-requests/${card.dataset.id}/${button.dataset.decide}`, { method: 'POST', body: { name: form.name.value, note: form.note.value } });
        UI.toast(button.dataset.decide === 'approve' ? 'Approved. The placement team can sign in now.' : 'Request rejected.', 'good');
        loadRequests(); load();
      } catch (error) { UI.toast(error.message, 'bad'); button.disabled = false; }
    });
    loadRequests();
"""


def admin_institutions_page(user_email: str) -> str:
    return app_shell("Institutions", user_email, _ADMIN_BODY, active="institutions", script=_ADMIN_SCRIPT,
                     is_admin=True, extra_head=_PAGE_STYLE + _INSTITUTION_STYLE)


_REQUEST_BODY = r"""
  <section class="panel req-intro">
    <h2>Request a placement team account</h2>
    <p class="muted" style="max-width:70ch">For a college's training and placement team. Once Kairoz approves, you can invite your students, share job descriptions with batches and see the progress of students who choose to share it with you.</p>
    <ul class="membership-list" style="max-width:70ch">
      <li>__WHO__</li>
      <li>Kairoz checks every request before creating the account. You get an email when it is decided.</li>
      <li>Students decide for themselves whether to share their progress with you, and they can stop at any time.</li>
    </ul>
  </section>
  <div id="req-state"></div>
  <section class="panel" id="req-form-panel">
    <form id="req-form" class="inst-form" novalidate autocomplete="off">
      __EMAIL_FIELD__
      <div class="grid-2">
        <label class="field"><span class="field-label">Institution name <span class="req" aria-hidden="true">*</span></span><input id="r-name" maxlength="120" required></label>
        <label class="field"><span class="field-label">City</span> <span class="field-hint">Optional</span><input id="r-city" maxlength="60"></label>
        <label class="field"><span class="field-label">Your name <span class="req" aria-hidden="true">*</span></span><input id="r-contact" maxlength="80" required></label>
        <label class="field"><span class="field-label">Your role</span> <span class="field-hint">Optional</span><input id="r-role" maxlength="80"></label>
        <label class="field"><span class="field-label">Phone</span> <span class="field-hint">Optional</span><input id="r-phone" type="tel" maxlength="20"></label>
        <label class="field"><span class="field-label">Website</span> <span class="field-hint">Optional</span><input id="r-website" maxlength="200"></label>
        <label class="field"><span class="field-label">Students</span> <span class="field-hint">Optional</span><select id="r-students"><option value=""></option>__RANGES__</select></label>
      </div>
      <label class="field"><span class="field-label">Other placement team emails</span> <span class="field-hint">Optional, up to 4, separated by commas</span><input id="r-extra" maxlength="400"></label>
      <label class="field"><span class="field-label">Anything else</span> <span class="field-hint">Optional</span><textarea id="r-message" rows="3" maxlength="500"></textarea></label>
      <div class="btn-row"><button class="btn btn-primary" type="submit">Send request</button></div>
      <p class="fill-status warn" id="r-error" role="alert"></p>
    </form>
  </section>
"""

_REQUEST_SCRIPT = _ESCAPE_JS + r"""
    const value = (id) => (document.getElementById(id) || { value: '' }).value;
    const signedIn = document.body.hasAttribute('data-jha-account');
    function sent(name) {
      document.getElementById('req-state').innerHTML = `<div class="notice warn"><span>Your request for <b>${escapeHtml(name)}</b> was sent and is waiting for review. You get an email when it is decided; then sign in on Placement team with the same email.</span></div>`;
      document.getElementById('req-form-panel').hidden = true;
    }
    function show(data) {
      const state = document.getElementById('req-state');
      const panel = document.getElementById('req-form-panel');
      const latest = data.items[0];
      if (data.manages.length) {
        state.innerHTML = `<div class="notice good"><span>You manage the placement team account for <b>${escapeHtml(data.manages.map((item) => item.name).join(', '))}</b>. <a href="/institution">Open Placement team</a></span></div>`;
        panel.hidden = true;
      } else if (latest && latest.status === 'pending') {
        state.innerHTML = `<div class="notice warn"><span>Your request for <b>${escapeHtml(latest.institution_name)}</b> was sent on ${escapeHtml(String(latest.created_at).slice(0, 10))} and is waiting for review. You get an email when it is decided.</span></div>`;
        panel.hidden = true;
      } else if (latest && latest.status === 'rejected') {
        state.innerHTML = `<div class="notice bad"><span>Your request for <b>${escapeHtml(latest.institution_name)}</b> was not approved${latest.decision_note ? `: ${escapeHtml(latest.decision_note)}` : '.'} You can send a new request below.</span></div>`;
        panel.hidden = false;
      } else {
        state.innerHTML = '';
        panel.hidden = false;
      }
    }
    async function load() {
      if (!signedIn) return;   // someone who cannot sign in yet just fills in the form
      try { show(await api('/api/institution-requests/mine')); } catch (error) { UI.toast(error.message, 'bad'); }
    }
    document.getElementById('req-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const error = document.getElementById('r-error');
      error.textContent = '';
      try {
        await api('/api/institution-requests', { method: 'POST', body: {
          email: value('r-email'), institution_name: value('r-name'), city: value('r-city'), contact_name: value('r-contact'), role: value('r-role'),
          phone: value('r-phone'), website: value('r-website'), students: value('r-students'), extra_admins: value('r-extra'), message: value('r-message') } });
        UI.toast('Request sent.', 'good');
        if (signedIn) load(); else sent(value('r-name'));
      } catch (failure) { error.textContent = failure.message; }
    });
    load();
"""


def request_page(user_email: str, ranges: tuple[str, ...], is_admin: bool = False) -> str:
    """Open without signing in: a new placement team cannot sign in until Kairoz approves the request."""
    options = "".join(f"<option>{escape(item)}</option>" for item in ranges)
    if user_email:
        who = f"You are signed in as <b>{escape(user_email)}</b>. This email becomes the placement team's sign-in."
        email_field = ""
    else:
        who = "The email you give becomes the placement team's sign-in, so use your official college email."
        email_field = ('<label class="field"><span class="field-label">Official email <span class="req" aria-hidden="true">*</span></span>'
                       '<input id="r-email" type="email" maxlength="254" autocomplete="email" required></label>')
    body = _REQUEST_BODY.replace("__WHO__", who).replace("__EMAIL_FIELD__", email_field).replace("__RANGES__", options)
    return app_shell("Placement team account", user_email, body, active="", script=_REQUEST_SCRIPT,
                     is_admin=is_admin, extra_head=_PAGE_STYLE + _INSTITUTION_STYLE)
