"""Admin pages for sign-in access (Access) and everyone's details (People)."""

from __future__ import annotations

from .pages import _ESCAPE_JS, app_shell

_STYLE = """<style>
  .ux .access-switch { display:flex; gap:16px; align-items:center; justify-content:space-between; flex-wrap:wrap; }
  .ux .access-state { display:flex; gap:12px; align-items:center; }
  .ux .access-state .badge { font-size:13px; }
  .ux .access-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:16px; margin-top:16px; }
  .ux .access-list { list-style:none; padding:0; margin:12px 0 0; }
  .ux .access-list li { display:flex; justify-content:space-between; gap:12px; align-items:center; padding:8px 0; border-top:1px solid var(--line); }
  .ux .access-list li:first-child { border-top:0; }
  .ux .access-form { display:flex; gap:10px; flex-wrap:wrap; align-items:end; margin-top:12px; }
  .ux .access-form .field { flex:1 1 180px; margin:0; }
  .ux .access-form input { width:100%; }
  .ux .request-tabs { display:flex; gap:0; border-bottom:1px solid var(--line); margin:4px 0 12px; flex-wrap:wrap; }
  .ux .request-tabs button { appearance:none; background:none; border:0; border-bottom:2px solid transparent; margin-bottom:-1px;
    padding:10px 16px; font:inherit; font-weight:600; color:var(--muted); cursor:pointer; display:flex; gap:8px; align-items:center; }
  .ux .request-tabs button[aria-selected="true"] { color:var(--text); border-bottom-color:var(--accent); }
  .ux .request-tabs button:focus-visible { outline:2px solid var(--accent); outline-offset:-2px; }
  .ux .request-tabs .count { min-width:22px; padding:1px 7px; border-radius:999px; background:var(--panel-2); font-size:12px; text-align:center; }
  .ux .request-tools { display:flex; gap:12px; align-items:end; flex-wrap:wrap; margin-bottom:8px; }
  .ux .request-tools .field { flex:1 1 260px; margin:0; }
  .ux .request-card { border-top:1px solid var(--line); padding:14px 0; display:flex; gap:16px; justify-content:space-between; flex-wrap:wrap; }
  .ux .request-card:first-child { border-top:0; }
  .ux .request-card p { margin:3px 0 0; }
  .ux .request-actions { display:flex; gap:8px; align-items:flex-start; flex-wrap:wrap; }
  .ux .reject-form { display:flex; gap:8px; align-items:end; flex-wrap:wrap; margin-top:8px; width:100%; }
  .ux .reject-form .field { flex:1 1 240px; margin:0; }
  .ux .request-history { list-style:none; margin:8px 0 0; padding:0 0 0 12px; border-left:2px solid var(--line); }
  .ux .request-history li { padding:3px 0; font-size:13px; }
  .ux .request-card [hidden] { display:none; }
  .ux .people-filters { display:flex; gap:12px; flex-wrap:wrap; align-items:end; margin-bottom:12px; }
  .ux .people-table td, .ux .people-table th { white-space:nowrap; }
</style>"""

_ACCESS_BODY = """
<section class="panel" aria-labelledby="mode-title">
  <div class="access-switch">
    <div><h2 id="mode-title">Who can sign in</h2><p class="muted" id="mode-text">Loading…</p></div>
    <div class="access-state"><span class="badge" id="mode-badge"></span><button class="btn btn-primary" type="button" id="mode-button" disabled>…</button></div>
  </div>
  <p class="faint" id="mode-meta"></p>
</section>

<section class="panel" aria-labelledby="requests-title" style="margin-top:16px">
  <div class="panel-head"><div><h2 id="requests-title">Access requests</h2><p class="muted">People who asked to use the tool. Approving lets that email sign in and sends them an email.</p></div>
    <a class="btn" id="requests-download" href="/api/admin/access/requests.xlsx?status=pending">Download Excel</a></div>
  <div class="request-tabs" role="tablist" aria-label="Access requests">
    <button type="button" role="tab" id="tab-pending" data-status="pending" aria-selected="true" aria-controls="requests">Pending <span class="count" data-count="pending">0</span></button>
    <button type="button" role="tab" id="tab-approved" data-status="approved" aria-selected="false" aria-controls="requests" tabindex="-1">Approved <span class="count" data-count="approved">0</span></button>
    <button type="button" role="tab" id="tab-rejected" data-status="rejected" aria-selected="false" aria-controls="requests" tabindex="-1">Rejected <span class="count" data-count="rejected">0</span></button>
  </div>
  <div class="request-tools"><label class="field"><span class="field-label">Search requests</span><input id="request-search" type="search" maxlength="80" autocomplete="off"></label></div>
  <div id="requests" role="tabpanel" aria-labelledby="tab-pending" aria-live="polite"><p class="muted">Loading…</p></div>
</section>

<div class="access-grid">
  <section class="panel" aria-labelledby="emails-title"><h2 id="emails-title">Approved emails</h2>
    <p class="muted">These people can sign in while the tool is Kairoz only.</p>
    <form class="access-form" data-kind="email" novalidate><label class="field"><span class="field-label">Email</span><input type="email" name="value" maxlength="254" autocomplete="off" required></label><label class="field"><span class="field-label">Note (optional)</span><input name="note" maxlength="200" autocomplete="off"></label><button class="btn" type="submit">Add email</button></form>
    <ul class="access-list" id="list-email"></ul></section>
  <section class="panel" aria-labelledby="domains-title"><h2 id="domains-title">Approved college domains</h2>
    <p class="muted">Everyone whose email ends with this domain can sign in, for example a college's own email domain.</p>
    <form class="access-form" data-kind="domain" novalidate><label class="field"><span class="field-label">Domain</span><input name="value" maxlength="120" autocomplete="off" required></label><label class="field"><span class="field-label">Note (optional)</span><input name="note" maxlength="200" autocomplete="off"></label><button class="btn" type="submit">Add domain</button></form>
    <ul class="access-list" id="list-domain"></ul></section>
</div>

<section class="panel" aria-labelledby="removed-title" style="margin-top:16px"><h2 id="removed-title">Removed access</h2>
  <p class="muted">People an admin took access away from. They stay out, even with an account, until you allow them again.</p>
  <ul class="access-list" id="list-removed"></ul></section>

<section class="panel" aria-labelledby="always-title" style="margin-top:16px"><h2 id="always-title">Always allowed</h2>
  <ul id="always"></ul>
</section>
"""

_ACCESS_SCRIPT = _ESCAPE_JS + r"""
    let mode = '';
    const when = (ts) => ts ? new Date(ts * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '';
    function renderMode(data) {
      mode = data.mode;
      const open = mode === 'open';
      document.getElementById('mode-text').textContent = open
        ? 'Open to everyone: any email can sign in.'
        : 'Kairoz only: Kairoz emails, people who already have an account and the people you approve below can sign in. New emails have to request access.';
      const badge = document.getElementById('mode-badge');
      badge.textContent = open ? 'Open to everyone' : 'Kairoz only';
      badge.className = `badge ${open ? 'good' : 'info'}`;
      const button = document.getElementById('mode-button');
      button.textContent = open ? 'Switch back to Kairoz only' : 'Open sign-in to everyone';
      button.className = open ? 'btn' : 'btn btn-primary';
      button.disabled = false;
      document.getElementById('mode-meta').textContent = data.updated_by ? `Last changed by ${data.updated_by}, ${when(data.updated_at)}.` : '';
    }
    function renderList(kind, items) {
      const host = document.getElementById(`list-${kind}`);
      host.innerHTML = items.length ? items.map((item) => `<li><span><strong>${escapeHtml(item.value)}</strong>${item.note ? ` <span class="faint">${escapeHtml(item.note)}</span>` : ''}<br><span class="faint">Added by ${escapeHtml(item.created_by || 'admin')}, ${escapeHtml(when(item.created_at))}</span></span>
        <button class="btn btn-sm btn-quiet" type="button" data-remove="${item.id}">Remove</button></li>`).join('')
        : '<li class="muted">None yet.</li>';
    }
    let requestStatus = 'pending';
    const ROLE_NAME = { teacher: 'Teacher', placement: 'Placement staff', student: 'Student' };
    const STEP = { requested: 'Requested', updated: 'Request updated', approved: 'Approved', rejected: 'Rejected', access_removed: 'Access removed' };
    const EMPTY = { pending: 'No requests waiting.', approved: 'No approved requests yet.', rejected: 'No rejected requests.' };
    function requestActions(item) {
      const approve = `<button class="btn btn-sm btn-primary" type="button" data-decide="approve" data-id="${item.id}">Approve</button>`;
      const reject = `<button class="btn btn-sm" type="button" data-reject-open="${item.id}">${item.status === 'approved' ? 'Move to rejected' : 'Reject'}</button>`;
      const buttons = item.status === 'pending' ? approve + reject : item.status === 'rejected' ? approve : reject;
      return `<div class="request-actions">${buttons}<button class="btn btn-sm btn-quiet" type="button" data-history="${item.id}" aria-expanded="false">History</button></div>`;
    }
    function renderRequests(items) {
      const host = document.getElementById('requests');
      host.innerHTML = items.length ? items.map((item) => {
        const decided = item.status !== 'pending' && item.decided_by
          ? `<p class="faint">${item.status === 'approved' ? 'Approved' : 'Rejected'} by ${escapeHtml(item.decided_by)}, ${escapeHtml(when(item.decided_at))}</p>` : '';
        return `<div class="request-card" data-card="${item.id}">
        <div><strong>${escapeHtml(item.name)}</strong> <span class="badge">${ROLE_NAME[item.role] || 'Student'}</span>
          <p>${[item.user_email, item.mobile, item.organisation].filter(Boolean).map(escapeHtml).join(' · ')}</p>
          ${item.message ? `<p class="muted">${escapeHtml(item.message)}</p>` : ''}
          <p class="faint">Requested ${escapeHtml(when(item.created_at))}</p>${decided}
          ${item.decision_note ? `<p class="muted">Reason: ${escapeHtml(item.decision_note)}</p>` : ''}
          <ol class="request-history" id="history-${item.id}" hidden></ol></div>
        ${requestActions(item)}
        <form class="reject-form" id="reject-${item.id}" data-reject="${item.id}" hidden novalidate>
          <label class="field"><span class="field-label">Reason (optional)</span><input name="note" maxlength="300" autocomplete="off"></label>
          <button class="btn btn-sm btn-danger" type="submit">${item.status === 'approved' ? 'Move to rejected' : 'Reject'}</button>
          <button class="btn btn-sm btn-quiet" type="button" data-reject-cancel="${item.id}">Cancel</button>
          ${item.status === 'approved' ? '<p class="faint" style="width:100%;margin:0">This removes their access; they are signed out on their next click.</p>' : ''}
        </form>
      </div>`; }).join('') : `<p class="muted">${EMPTY[requestStatus]}</p>`;
    }
    function renderCounts(counts) {
      Object.entries(counts || {}).forEach(([status, n]) => {
        const el = document.querySelector(`[data-count="${status}"]`);
        if (el) el.textContent = n;
      });
    }
    function selectTab(status) {
      requestStatus = status;
      document.querySelectorAll('.request-tabs [role=tab]').forEach((tab) => {
        const on = tab.dataset.status === status;
        tab.setAttribute('aria-selected', on ? 'true' : 'false');
        tab.tabIndex = on ? 0 : -1;
        if (on) document.getElementById('requests').setAttribute('aria-labelledby', tab.id);
      });
      load();
    }
    async function load() {
      try {
        const query = document.getElementById('request-search').value.trim();
        const data = await api(`/api/admin/access?requests=${requestStatus}&q=${encodeURIComponent(query)}`);
        renderMode(data.mode);
        renderCounts(data.counts);
        renderRequests(data.requests || []);
        document.getElementById('requests-download').href = `/api/admin/access/requests.xlsx?status=${requestStatus}&q=${encodeURIComponent(query)}`;
        renderList('email', (data.grants || []).filter((item) => item.kind === 'email'));
        renderList('domain', (data.grants || []).filter((item) => item.kind === 'domain'));
        const removed = data.removed || [];
        document.getElementById('list-removed').innerHTML = removed.length ? removed.map((item) => `<li><span><strong>${escapeHtml(item.value)}</strong>${item.note ? ` <span class="faint">${escapeHtml(item.note)}</span>` : ''}<br><span class="faint">Removed by ${escapeHtml(item.created_by || 'admin')}, ${escapeHtml(when(item.created_at))}</span></span>
          <button class="btn btn-sm btn-quiet" type="button" data-allow="${item.id}">Allow again</button></li>`).join('') : '<li class="muted">None yet.</li>';
        const always = [`Every email ending with ${data.admin_domains.map((d) => '@' + d).join(', ')} (admins)`,
                        ...data.admin_emails.map((e) => `${e} (admin)`), ...data.trusted_emails.map((e) => `${e} (allowed, not an admin)`),
                        ...(data.placement_emails || []).map((e) => `${e} (placement team)`), ...(data.direct_emails || []).map((e) => `${e} (student or teacher)`),
                        `Everyone who already has an account: ${data.existing_accounts} people`,
                        'Placement teams and students invited by an institution created on Institutions'];
        document.getElementById('always').innerHTML = always.map((line) => `<li>${escapeHtml(line)}</li>`).join('');
      } catch (error) { UI.toast(error.message, 'bad'); }
    }
    document.getElementById('mode-button').addEventListener('click', async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      const next = mode === 'open' ? 'kairoz_only' : 'open';
      try {
        renderMode(await api('/api/admin/access/mode', { method: 'POST', body: { mode: next } }));
        UI.toast(next === 'open' ? 'Sign-in is now open to everyone.' : 'Sign-in is now Kairoz only.', 'good');
      } catch (error) { UI.toast(error.message, 'bad'); button.disabled = false; }
    });
    document.querySelectorAll('.request-tabs [role=tab]').forEach((tab) => {
      tab.addEventListener('click', () => selectTab(tab.dataset.status));
      tab.addEventListener('keydown', (event) => {
        if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
        const tabs = [...document.querySelectorAll('.request-tabs [role=tab]')];
        const next = tabs[(tabs.indexOf(tab) + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
        next.focus(); selectTab(next.dataset.status);
      });
    });
    let searchTimer;
    document.getElementById('request-search').addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(load, 300); });
    async function decideRequest(id, decision, note, button) {
      if (button) button.disabled = true;
      try {
        const data = await api(`/api/admin/access/requests/${id}/${decision}`, { method: 'POST', body: { note: note || '' } });
        const moved = decision === 'approve' ? 'Approved' : 'Rejected';
        UI.toast(data.emailed ? `${moved}. They have been emailed.` : `${moved}.`, 'good');
        load();
      } catch (error) { UI.toast(error.message, 'bad'); if (button) button.disabled = false; load(); }
    }
    document.addEventListener('submit', async (event) => {
      const rejectForm = event.target.closest('[data-reject]');
      if (rejectForm) {
        event.preventDefault();
        decideRequest(rejectForm.dataset.reject, 'reject', rejectForm.note.value.trim(), rejectForm.querySelector('button[type=submit]'));
        return;
      }
      const form = event.target.closest('.access-form');
      if (!form) return;
      event.preventDefault();
      try {
        await api('/api/admin/access/grants', { method: 'POST', body: { kind: form.dataset.kind, value: form.value.value, note: form.note.value } });
        form.reset();
        UI.toast(form.dataset.kind === 'email' ? 'Email approved.' : 'Domain approved.', 'good');
        load();
      } catch (error) { UI.toast(error.message, 'bad'); }
    });
    document.addEventListener('click', async (event) => {
      const open = event.target.closest('[data-reject-open]');
      const cancel = event.target.closest('[data-reject-cancel]');
      const history = event.target.closest('[data-history]');
      const remove = event.target.closest('[data-remove]');
      const decide = event.target.closest('[data-decide]');
      const allow = event.target.closest('[data-allow]');
      if (allow) {
        allow.disabled = true;
        try { await api(`/api/admin/access/removed/${allow.dataset.allow}`, { method: 'DELETE' }); UI.toast('They can sign in again.', 'good'); load(); }
        catch (error) { UI.toast(error.message, 'bad'); allow.disabled = false; }
        return;
      }
      if (open || cancel) {
        const form = document.getElementById(`reject-${(open || cancel).dataset.rejectOpen || (open || cancel).dataset.rejectCancel}`);
        form.hidden = Boolean(cancel);
        if (open) form.note.focus();
        return;
      }
      if (history) {
        const list = document.getElementById(`history-${history.dataset.history}`);
        const show = list.hidden;
        history.setAttribute('aria-expanded', show ? 'true' : 'false');
        if (!show) { list.hidden = true; return; }
        try {
          const data = await api(`/api/admin/access/requests/${history.dataset.history}/history`);
          list.innerHTML = (data.history || []).map((step) => `<li><strong>${escapeHtml(STEP[step.action] || step.action)}</strong> · ${escapeHtml(step.actor || '')} · ${escapeHtml(when(step.created_at))}${step.note ? ` · ${escapeHtml(step.note)}` : ''}</li>`).join('');
          list.hidden = false;
        } catch (error) { UI.toast(error.message, 'bad'); }
        return;
      }
      if (decide) { decideRequest(decide.dataset.id, decide.dataset.decide, '', decide); return; }
      if (!remove) return;
      remove.disabled = true;
      try {
        await api(`/api/admin/access/grants/${remove.dataset.remove}`, { method: 'DELETE' });
        UI.toast('Removed.', 'good');
        load();
      } catch (error) { UI.toast(error.message, 'bad'); remove.disabled = false; }
    });
    load();
"""

_PEOPLE_BODY = """
<section class="panel" aria-labelledby="people-title">
  <div class="panel-head"><div><h2 id="people-title">Everyone who signed in</h2><p class="muted">The details each person filled in. Only Kairoz admins see this page.</p></div>
    <a class="btn" id="people-download" href="/api/admin/people.xlsx">Download Excel</a></div>
  <div class="people-filters">
    <label><span class="control-label">Role</span><select id="people-role"><option value="">Everyone</option><option value="student">Students</option><option value="teacher">Teachers</option><option value="placement">Placement staff</option><option value="staff">Kairoz staff</option><option value="missing">Details not filled</option></select></label>
    <label style="flex:1 1 240px"><span class="control-label">Search</span><input id="people-search" type="search" maxlength="80" aria-label="Search people"></label>
  </div>
  <p class="faint" id="people-count"></p>
  <div class="table-wrap"><table class="people-table"><thead><tr>
    <th>Name</th><th>Email</th><th>Role</th><th>Mobile</th><th>Course / subject</th><th>Batch / department</th><th>Specialisation / experience</th><th>CGPA</th><th>Institution</th><th>Access</th><th>Joined</th><th><span class="sr-only">Actions</span></th>
  </tr></thead><tbody id="people-rows"><tr><td colspan="12" class="muted">Loading…</td></tr></tbody></table></div>
</section>
"""

_PEOPLE_SCRIPT = _ESCAPE_JS + r"""
    const ACCESS = { admin: 'Kairoz admin', trusted: 'Always allowed', open: 'Open sign-in', email: 'Approved email', domain: 'Approved domain',
                     placement_team: 'Placement team', placement_listed: 'Placement email list', listed: 'Direct access list', invitation: 'Invited by college', existing: 'Has an account', blocked: 'Removed' };
    const ROLE = { student: 'Student', teacher: 'Teacher', placement: 'Placement staff', staff: 'Kairoz staff', '': 'Not filled' };
    let timer = null;
    function day(value) { const d = new Date(value); return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString([], { dateStyle: 'medium' }); }
    async function load() {
      const role = document.getElementById('people-role').value;
      const query = document.getElementById('people-search').value.trim();
      const params = new URLSearchParams({ role, q: query });
      document.getElementById('people-download').href = `/api/admin/people.xlsx?${params}`;
      try {
        const data = await api(`/api/admin/people?${params}`);
        const rows = data.people || [];
        document.getElementById('people-count').textContent = `${rows.length} ${rows.length === 1 ? 'person' : 'people'}`;
        document.getElementById('people-rows').innerHTML = rows.length ? rows.map((p) => {
          const teacher = p.role === 'teacher';
          return `<tr><td>${escapeHtml(p.name)}</td><td>${escapeHtml(p.email)}</td><td>${escapeHtml(ROLE[p.role] || p.role)}</td><td>${escapeHtml(p.mobile)}</td>
            <td>${escapeHtml(teacher ? p.subject : p.course)}</td><td>${escapeHtml(teacher ? p.department : p.batch)}</td>
            <td>${escapeHtml(teacher ? (p.experience_years ? `${p.experience_years} yrs` : '') : p.specialisation)}</td><td>${escapeHtml(p.cgpa)}</td>
            <td>${escapeHtml(p.institution)}</td><td>${escapeHtml(ACCESS[p.access] || p.access)}</td><td>${escapeHtml(day(p.created_at))}</td>
            <td>${['admin', 'trusted'].includes(p.access) ? '' : p.access === 'blocked'
              ? `<button class="btn btn-sm btn-quiet" type="button" data-allow-email="${escapeHtml(p.email)}">Allow again</button>`
              : `<button class="btn btn-sm btn-quiet" type="button" data-remove-email="${escapeHtml(p.email)}">Remove access</button>`}</td></tr>`;
        }).join('') : '<tr><td colspan="12" class="muted">Nobody matches.</td></tr>';
      } catch (error) { UI.toast(error.message, 'bad'); }
    }
    document.getElementById('people-rows').addEventListener('click', async (event) => {
      const remove = event.target.closest('[data-remove-email]');
      const allow = event.target.closest('[data-allow-email]');
      if (!remove && !allow) return;
      const button = remove || allow;
      button.disabled = true;
      try {
        if (remove) {
          await api('/api/admin/access/remove', { method: 'POST', body: { email: remove.dataset.removeEmail } });
          UI.toast('Access removed. They are signed out on their next click.', 'good');
        } else {
          await api('/api/admin/access/allow', { method: 'POST', body: { email: allow.dataset.allowEmail } });
          UI.toast('They can sign in again.', 'good');
        }
        load();
      } catch (error) { UI.toast(error.message, 'bad'); button.disabled = false; }
    });
    document.getElementById('people-role').addEventListener('change', load);
    document.getElementById('people-search').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(load, 300); });
    load();
"""


def access_page(user_email: str) -> str:
    return app_shell("Access", user_email, _ACCESS_BODY, active="access", script=_ACCESS_SCRIPT, is_admin=True, extra_head=_STYLE)


def people_page(user_email: str) -> str:
    return app_shell("People", user_email, _PEOPLE_BODY, active="people", script=_PEOPLE_SCRIPT, is_admin=True, extra_head=_STYLE)
