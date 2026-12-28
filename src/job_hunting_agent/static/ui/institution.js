/* Placement team workspace: report, students, shared job descriptions and follow-up. */
(function () {
  'use strict';
  const { escape, api, toast } = window.UI;
  const $ = (id) => document.getElementById(id);
  const institutions = window.JHA_INSTITUTIONS || [];
  const state = { id: institutions[0] && institutions[0].id, report: null, students: [], options: { batch: [], course: [], specialisation: [] } };
  const STATUS = { invited: ['Invited', ''], active: ['Sharing', 'good'], declined: ['Declined', 'warn'], left: ['Stopped sharing', 'warn'] };
  const LEVEL = { Ready: 'good', 'Almost ready': 'info', 'Needs support': 'warn', 'Not started': '' };
  const KIND = { application: 'Applied', interview: 'Interview call', offer: 'Offer', placed: 'Placed' };
  const base = () => `/api/institutions/${state.id}`;
  const date = (iso) => (iso ? String(iso).slice(0, 10) : '');
  const num = (value) => (value === null || value === undefined ? '-' : escape(value));

  function pair(item, unit) {
    if (!item || item.latest === null || item.latest === undefined) return '<span class="faint">-</span>';
    const change = item.change;
    const mark = change === null || change === undefined ? '' : `<em class="${change > 0 ? 'up' : change < 0 ? 'down' : ''}">${change > 0 ? '+' : ''}${escape(change)}</em>`;
    const start = item.first !== null && item.first !== undefined && change !== null && change !== undefined ? `${escape(item.first)} → ` : '';
    return `<span class="inst-pair">${start}${escape(item.latest)}${unit || ''}${mark}</span>`;
  }
  const gaps = (items) => (items && items.length ? `<div class="inst-gaps">${items.map((gap) => `<span class="chip">${escape(gap.skill)}${gap.students ? ` (${escape(gap.students)})` : ''}</span>`).join('')}</div>` : '<span class="faint">-</span>');
  const confirmed = (item) => `${escape(item.total)}${item.total ? ` <small class="faint">${escape(item.confirmed)} confirmed</small>` : ''}`;

  // ---------------------------------------------------------------- tabs
  function showTab(name) {
    document.querySelectorAll('#inst-tabs [data-tab]').forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.tab === name)));
    document.querySelectorAll('[data-tab-panel]').forEach((panel) => { panel.hidden = panel.dataset.tabPanel !== name; });
    if (name === 'students') loadStudents();
    if (name === 'jds') loadJds();
    if (name === 'report' || name === 'followup') loadReport();
  }
  $('inst-tabs').addEventListener('click', (event) => { const button = event.target.closest('[data-tab]'); if (button) showTab(button.dataset.tab); });

  // ---------------------------------------------------------------- report
  function query(extra) {
    const params = new URLSearchParams({ batch: $('f-batch').value, course: $('f-course').value, specialisation: $('f-specialisation').value,
      group_by: $('f-group').value, inactive_days: $('f-inactive').value });
    Object.entries(extra || {}).forEach(([key, value]) => params.set(key, value));
    return params.toString();
  }
  function fillSelect(select, values, allLabel) {
    const current = select.value;
    select.innerHTML = `<option value="">${escape(allLabel)}</option>` + values.map((value) => `<option>${escape(value)}</option>`).join('');
    if (values.includes(current)) select.value = current;
  }
  function renderKpis(report) {
    const totals = report.totals;
    const levels = totals.readiness_levels;
    $('inst-kpis').innerHTML = [
      ['Sharing progress', totals.students, report.invitations.pending === 1 ? '1 invitation not accepted yet' : `${report.invitations.pending} invitations not accepted yet`],
      ['Active in 7 days', totals.active_7, `${totals.active_30} in the last 30 days`],
      ['Average readiness', totals.readiness === null ? '-' : totals.readiness, `${levels.Ready} ready, ${levels['Almost ready']} almost, ${levels['Needs support']} need support`],
      ['Practice', totals.mock_tests + totals.mock_interviews, `${totals.mock_tests} mock tests, ${totals.mock_interviews} interviews`],
      ['Offers', totals.outcomes.offer.total, `${totals.outcomes.offer.confirmed} confirmed; ${totals.outcomes.placed.total} placed (${totals.outcomes.placed.confirmed} confirmed)`],
    ].map(([label, value, note]) => `<div class="kpi"><span>${escape(label)}</span><strong>${escape(value)}</strong><small class="faint">${escape(note)}</small></div>`).join('');
  }
  function renderCompare(report) {
    $('compare-title').textContent = `Compare by ${report.group_label.toLowerCase()}`;
    $('compare').innerHTML = report.groups.length ? `<div class="table-wrap"><table><thead><tr><th>${escape(report.group_label)}</th><th>Students</th><th>Active (7 days)</th><th>Readiness</th>
      <th>Resume score</th><th>Mock test %</th><th>Interview</th><th>Applied</th><th>Interview calls</th><th>Offers</th><th>Placed</th><th>Top skill gaps</th></tr></thead><tbody>${report.groups.map((group) => `<tr>
      <td><b>${escape(group.name)}</b></td><td>${escape(group.students)}</td><td>${escape(group.active_7)}</td><td>${num(group.readiness)}</td>
      <td>${pair(group.resume_score)}</td><td>${pair(group.mock_test)}</td><td>${pair(group.mock_interview)}</td>
      <td>${escape(group.outcomes.application.total)}</td><td>${escape(group.outcomes.interview.total)}</td><td>${confirmed(group.outcomes.offer)}</td><td>${confirmed(group.outcomes.placed)}</td>
      <td>${gaps(group.skill_gaps.slice(0, 5))}</td></tr>`).join('')}</tbody></table></div>`
      : '<p class="muted">No student shares progress yet. Invite students on the Students section; their numbers appear here once they accept.</p>';
  }
  function renderCompanies(report) {
    $('companies').innerHTML = report.companies.length ? `<div class="table-wrap"><table><thead><tr><th>Role</th><th>Shared with</th><th>Match 60%+ of skills</th><th>Average match</th>
      <th>Took its mock test</th><th>Average mock test</th><th>Most missing skills</th></tr></thead><tbody>${report.companies.map((item) => `<tr>
      <td><b>${escape(item.title || 'Role')}</b>${item.company ? ` · ${escape(item.company)}` : ''}<br><small class="faint">${escape(item.batches.length ? item.batches.join(', ') : 'All batches')}</small></td>
      <td>${escape(item.shared_with)}</td><td>${escape(item.matching)}</td><td>${item.average_match === null ? '-' : `${escape(item.average_match)}%`}</td>
      <td>${escape(item.practised)}</td><td>${item.average_test === null ? '-' : `${escape(item.average_test)}%`}</td><td>${gaps(item.top_missing)}</td></tr>`).join('')}</tbody></table></div>`
      : '<p class="muted">Share a job description on the Job descriptions section to see which students are ready for that company.</p>';
  }
  function studentRow(row) {
    return `<tr>
      <td><b>${escape(row.name || row.email)}</b>${row.name ? `<br><small class="faint">${escape(row.email)}</small>` : ''}</td>
      <td>${escape(row.batch || '-')}</td><td>${row.last_active ? escape(date(row.last_active)) : '<span class="faint">Never</span>'}</td>
      <td>${escape(row.completion)}%</td><td>${pair(row.resume_score)}</td><td>${pair(row.mock_test, '%')}</td><td>${pair(row.mock_interview)}</td>
      <td><span class="badge ${LEVEL[row.readiness.label] || ''}">${escape(row.readiness.label)}${row.readiness.score === null ? '' : ` ${escape(row.readiness.score)}`}</span></td>
      <td>${escape(row.outcomes.application.total)} / ${escape(row.outcomes.interview.total)} / ${escape(row.outcomes.offer.total)} / ${escape(row.outcomes.placed.total)}</td>
      <td><button class="btn btn-sm" type="button" data-open="${escape(row.email)}">Open</button></td></tr>`;
  }
  function renderStudentTable() {
    const report = state.report;
    if (!report) return;
    const term = $('student-search').value.trim().toLowerCase();
    const rows = report.students.filter((row) => !term || `${row.name} ${row.email}`.toLowerCase().includes(term));
    $('student-table').innerHTML = rows.length ? `<div class="table-wrap"><table><thead><tr><th>Student</th><th>Batch</th><th>Last active</th><th>Profile</th><th>Resume score</th>
      <th>Mock test</th><th>Interview</th><th>Readiness</th><th>Applied / calls / offers / placed</th><th></th></tr></thead><tbody>${rows.map(studentRow).join('')}</tbody></table></div>`
      : `<p class="muted">${term ? 'No student matches this search.' : 'No student shares progress yet.'}</p>`;
  }
  function renderInactive(report) {
    const rows = report.students.filter((row) => report.inactive.includes(row.email));
    $('inactive').innerHTML = rows.length ? `<div class="table-wrap"><table><thead><tr><th><input type="checkbox" id="inactive-all" aria-label="Select all" checked></th><th>Student</th><th>Batch</th><th>Last active</th><th>Last reminder</th></tr></thead><tbody>${rows.map((row) => `<tr>
      <td><input type="checkbox" data-remind="${escape(row.email)}" aria-label="Remind ${escape(row.name || row.email)}" checked></td>
      <td><b>${escape(row.name || row.email)}</b>${row.name ? `<br><small class="faint">${escape(row.email)}</small>` : ''}</td><td>${escape(row.batch || '-')}</td>
      <td>${row.last_active ? `${escape(date(row.last_active))} <small class="faint">(${escape(row.days_inactive)} days)</small>` : '<span class="faint">Never</span>'}</td>
      <td>${row.reminded_at ? escape(date(row.reminded_at)) : '<span class="faint">None</span>'}</td></tr>`).join('')}</tbody></table></div>`
      : '<p class="muted">Every student was active in this period.</p>';
    $('remind-send').disabled = !rows.length;
  }
  function setDownloads() {
    $('dl-pdf').href = `${base()}/report.pdf?${query()}`;
    $('dl-xlsx').href = `${base()}/report.xlsx?${query()}`;
  }
  async function loadReport() {
    const status = $('report-status');
    status.textContent = 'Loading…';
    setDownloads();
    try {
      const report = await api(`${base()}/report?${query()}`);
      state.report = report;
      state.options = report.options;
      fillSelect($('f-batch'), report.options.batch, 'All batches');
      fillSelect($('f-course'), report.options.course, 'All courses');
      fillSelect($('f-specialisation'), report.options.specialisation, 'All specialisations');
      renderKpis(report); renderCompare(report); renderCompanies(report); renderStudentTable(); renderInactive(report);
      status.textContent = '';
    } catch (error) { status.textContent = error.message; }
  }
  ['f-batch', 'f-course', 'f-specialisation', 'f-group', 'f-inactive'].forEach((id) => $(id).addEventListener('change', loadReport));
  $('student-search').addEventListener('input', renderStudentTable);

  // ---------------------------------------------------------------- student drawer
  const drawer = $('student-drawer');
  $('student-drawer-close').addEventListener('click', () => drawer.close());
  async function openStudent(email) {
    $('student-drawer-body').innerHTML = '<div class="skeleton" style="height:160px"></div>';
    if (!drawer.open) drawer.showModal();
    try {
      const row = await api(`${base()}/student?email=${encodeURIComponent(email)}`);
      $('student-drawer-title').textContent = row.name || row.email;
      $('student-drawer-body').innerHTML = `
        <p class="muted">${escape(row.email)}${row.batch ? ` · ${escape(row.batch)}` : ''}${row.course ? ` · ${escape(row.course)}` : ''}${row.specialisation ? ` · ${escape(row.specialisation)}` : ''}</p>
        <div class="inst-score-grid">
          <div><span>Profile and resume</span><strong>${escape(row.completion)}%</strong>${row.missing.length ? `<small class="faint">Missing: ${escape(row.missing.join(', '))}</small>` : ''}</div>
          <div><span>Readiness</span><strong>${row.readiness.score === null ? '-' : escape(row.readiness.score)}</strong><small class="faint">${escape(row.readiness.label)}</small></div>
          <div><span>Resume score</span><strong>${pair(row.resume_score)}</strong></div>
          <div><span>Mock test (${escape(row.mock_test.count)})</span><strong>${pair(row.mock_test, '%')}</strong></div>
          <div><span>Mock interview (${escape(row.mock_interview.count)})</span><strong>${pair(row.mock_interview)}</strong></div>
          <div><span>Last active</span><strong>${row.last_active ? escape(date(row.last_active)) : 'Never'}</strong></div>
        </div>
        <div><h3 style="font-size:15px;margin-bottom:6px">Skills to improve</h3>${row.skills_to_improve.length ? `<div class="inst-gaps">${row.skills_to_improve.map((skill) => `<span class="chip">${escape(skill)}</span>`).join('')}</div>` : '<p class="faint">Nothing flagged yet.</p>'}</div>
        <div><h3 style="font-size:15px;margin-bottom:6px">Applications and offers</h3>
          ${row.outcome_items.length ? `<div class="table-wrap"><table><tbody>${row.outcome_items.map((item) => `<tr>
            <td>${escape(KIND[item.kind] || item.kind)}<br><small class="faint">${escape(item.entered_by === 'placement' ? 'Added by placement team' : 'Added by student')}</small></td>
            <td>${escape(item.company)}${item.role ? `<br><small class="faint">${escape(item.role)}</small>` : ''}</td><td class="faint">${escape(item.happened_on || date(item.ts))}</td>
            <td><span class="badge ${item.status === 'confirmed' ? 'good' : ''}">${item.status === 'confirmed' ? 'Confirmed' : 'Unconfirmed'}</span></td>
            <td><button class="btn btn-sm" type="button" data-status="${item.status === 'confirmed' ? 'unconfirmed' : 'confirmed'}" data-outcome="${escape(item.id)}">${item.status === 'confirmed' ? 'Mark unconfirmed' : 'Confirm'}</button></td></tr>`).join('')}</tbody></table></div>` : '<p class="faint">Nothing recorded yet.</p>'}
        </div>
        <form class="inst-outcome-form" id="drawer-outcome" novalidate autocomplete="off">
          <label class="field"><span class="field-label">Record</span><select id="d-kind"><option value="offer">Offer</option><option value="placed">Placed (joined)</option><option value="interview">Interview call</option><option value="application">Applied</option></select></label>
          <label class="field"><span class="field-label">Company</span><input id="d-company" maxlength="80"></label>
          <label class="field"><span class="field-label">Role</span> <span class="field-hint">Optional</span><input id="d-role" maxlength="80"></label>
          <label class="field"><span class="field-label">Date</span> <span class="field-hint">Optional</span><input id="d-date" type="date"></label>
          <div class="btn-row"><button class="btn btn-primary" type="submit">Add as confirmed</button><span class="fill-status warn" id="d-error" role="alert"></span></div>
        </form>`;
      $('drawer-outcome').addEventListener('submit', async (event) => {
        event.preventDefault();
        try {
          await api(`${base()}/outcomes`, { method: 'POST', body: { email: row.email, kind: $('d-kind').value, company: $('d-company').value, role: $('d-role').value, happened_on: $('d-date').value } });
          toast('Saved as confirmed.', 'good'); openStudent(row.email); loadReport();
        } catch (failure) { $('d-error').textContent = failure.message; }
      });
      $('student-drawer-body').querySelectorAll('[data-outcome]').forEach((button) => button.addEventListener('click', async () => {
        try {
          await api(`${base()}/outcomes/${button.dataset.outcome}/status`, { method: 'POST', body: { email: row.email, status: button.dataset.status } });
          openStudent(row.email); loadReport();
        } catch (failure) { toast(failure.message, 'bad'); }
      }));
    } catch (error) { $('student-drawer-body').innerHTML = `<p class="muted">${escape(error.message)}</p>`; }
  }
  $('student-table').addEventListener('click', (event) => { const button = event.target.closest('[data-open]'); if (button) openStudent(button.dataset.open); });

  // ---------------------------------------------------------------- students
  function renderMembers() {
    $('members').innerHTML = state.students.length ? `<div class="table-wrap"><table><thead><tr><th>Student</th><th>Batch</th><th>Course</th><th>Specialisation</th><th>Status</th><th></th></tr></thead><tbody>${state.students.map((row) => `<tr data-email="${escape(row.email)}">
      <td><b>${escape(row.name || row.email)}</b>${row.name ? `<br><small class="faint">${escape(row.email)}</small>` : ''}</td>
      <td class="inst-edit"><input value="${escape(row.batch)}" data-field="batch" aria-label="Batch" maxlength="40"></td>
      <td class="inst-edit"><input value="${escape(row.course)}" data-field="course" aria-label="Course" maxlength="60"></td>
      <td class="inst-edit"><input value="${escape(row.specialisation)}" data-field="specialisation" aria-label="Specialisation" maxlength="60"></td>
      <td><span class="badge ${STATUS[row.status][1]}">${escape(STATUS[row.status][0])}</span></td>
      <td><div class="btn-row"><button class="btn btn-sm" type="button" data-save>Save</button><button class="btn btn-sm btn-quiet" type="button" data-remove>Remove</button></div></td></tr>`).join('')}</tbody></table></div>`
      : '<p class="muted">No students invited yet.</p>';
  }
  async function loadStudents() {
    try {
      const data = await api(`${base()}/students`);
      state.students = data.items;
      $('invite-email').disabled = !data.email_configured;
      $('invite-email').checked = data.email_configured;
      $('invite-email-note').textContent = data.email_configured
        ? 'Invited students get an email. Everyone also sees the invitation when they sign in with that email.'
        : 'Email is not set up, so no invitation email is sent. Ask students to sign in with the email you add; they see the invitation there.';
      renderMembers();
    } catch (error) { $('members').innerHTML = `<p class="muted">${escape(error.message)}</p>`; }
  }
  $('invite-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const result = $('invite-result');
    const form = new FormData();
    form.append('text', $('invite-text').value);
    if ($('invite-file').files[0]) form.append('file', $('invite-file').files[0]);
    form.append('send_email', String($('invite-email').checked));
    result.textContent = 'Inviting…';
    try {
      const data = await api(`${base()}/students`, { method: 'POST', body: form });
      const parts = [`${data.invited.length} invited`, `${data.updated.length} updated`];
      if (data.skipped.length) parts.push(`${data.skipped.length} skipped`);
      if (data.errors.length) parts.push(`check line ${data.errors.map((item) => item.line).join(', ')}`);
      result.textContent = parts.join(', ') + '.';
      event.target.reset();
      loadStudents();
    } catch (error) { result.textContent = error.message; }
  });
  $('members').addEventListener('click', async (event) => {
    const row = event.target.closest('tr[data-email]');
    if (!row) return;
    const email = row.dataset.email;
    try {
      if (event.target.closest('[data-save]')) {
        const value = (field) => row.querySelector(`[data-field="${field}"]`).value;
        await api(`${base()}/students/update`, { method: 'POST', body: { email, batch: value('batch'), course: value('course'), specialisation: value('specialisation') } });
        toast('Saved.', 'good');
      } else if (event.target.closest('[data-remove]')) {
        const button = event.target.closest('[data-remove]');
        if (button.dataset.armed !== 'yes') { button.dataset.armed = 'yes'; button.textContent = 'Select again to remove'; return; }
        await api(`${base()}/students/remove`, { method: 'POST', body: { email } });
        loadStudents();
      }
    } catch (error) { toast(error.message, 'bad'); }
  });

  // ---------------------------------------------------------------- job descriptions
  function renderBatchChoices() {
    const batches = state.options.batch || [];
    $('share-batches').innerHTML = `<label><input type="checkbox" value="" data-all checked> All students</label>`
      + batches.map((batch) => `<label><input type="checkbox" value="${escape(batch)}" data-batch> ${escape(batch)}</label>`).join('');
  }
  $('share-batches').addEventListener('change', (event) => {
    const all = $('share-batches').querySelector('[data-all]');
    const picked = [...$('share-batches').querySelectorAll('[data-batch]')];
    if (event.target === all && all.checked) picked.forEach((box) => { box.checked = false; });
    else if (event.target.dataset.batch !== undefined) all.checked = !picked.some((box) => box.checked);
  });
  async function loadJds() {
    try {
      const data = await api(`${base()}/jds`);
      state.options = data.options;
      renderBatchChoices();
      $('jd-shared').innerHTML = data.items.length ? `<div class="table-wrap"><table><thead><tr><th>Role</th><th>Shared with</th><th>Students</th><th>Added</th><th></th></tr></thead><tbody>${data.items.map((item) => `<tr data-id="${escape(item.id)}">
        <td><b>${escape(item.title || 'Role')}</b>${item.company ? ` · ${escape(item.company)}` : ''}${item.file_name ? `<br><small class="faint">${escape(item.file_name)}</small>` : ''}</td>
        <td>${escape(item.batches.length ? item.batches.join(', ') : 'All students')}</td><td>${escape(item.shared_with)}</td><td class="faint">${escape(date(item.created_at))}</td>
        <td><button class="btn btn-sm btn-quiet" type="button" data-delete>Stop sharing</button></td></tr>`).join('')}</tbody></table></div>`
        : '<p class="muted">Nothing shared yet.</p>';
    } catch (error) { $('jd-shared').innerHTML = `<p class="muted">${escape(error.message)}</p>`; }
  }
  $('share-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const result = $('share-result');
    const form = new FormData();
    form.append('company', $('share-company').value);
    form.append('title', $('share-title').value);
    form.append('text', $('share-text').value);
    if ($('share-file').files[0]) form.append('file', $('share-file').files[0]);
    form.append('batches', JSON.stringify([...$('share-batches').querySelectorAll('[data-batch]:checked')].map((box) => box.value)));
    result.textContent = 'Sharing…';
    try {
      const data = await api(`${base()}/jds`, { method: 'POST', body: form });
      result.textContent = data.students
        ? `Shared with ${data.students} students. Each one gets it on their Job description page within a minute.`
        : 'Saved. No student in these batches shares progress yet; students get it when they accept your invitation.';
      event.target.reset();
      setTimeout(loadJds, 1500);
    } catch (error) { result.textContent = error.message; }
  });
  $('jd-shared').addEventListener('click', async (event) => {
    const button = event.target.closest('[data-delete]');
    if (!button) return;
    if (button.dataset.armed !== 'yes') { button.dataset.armed = 'yes'; button.textContent = 'Select again to stop'; return; }
    try { await api(`${base()}/jds/${button.closest('tr').dataset.id}`, { method: 'DELETE' }); loadJds(); }
    catch (error) { toast(error.message, 'bad'); }
  });

  // ---------------------------------------------------------------- follow-up
  $('remind-text').value = 'Your placement team asks you to continue your preparation: update your resume, take a mock test or practise a mock interview.';
  $('inactive').addEventListener('change', (event) => {
    if (event.target.id === 'inactive-all') $('inactive').querySelectorAll('[data-remind]').forEach((box) => { box.checked = event.target.checked; });
  });
  $('remind-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const emails = [...$('inactive').querySelectorAll('[data-remind]:checked')].map((box) => box.dataset.remind);
    const result = $('remind-result');
    if (!emails.length) { result.textContent = 'Select at least one student.'; return; }
    try {
      const data = await api(`${base()}/reminders`, { method: 'POST', body: { emails, message: $('remind-text').value } });
      result.textContent = `${data.sent} reminded${data.emailed ? ' (also by email)' : ' on their dashboard'}.`
        + (data.skipped_recent.length ? ` ${data.skipped_recent.length} skipped: reminded in the last 3 days.` : '');
      loadReport();
    } catch (error) { result.textContent = error.message; }
  });

  // ---------------------------------------------------------------- start
  const picker = $('inst-picker');
  if (picker) picker.addEventListener('change', () => { state.id = Number(picker.value); showTab('report'); });
  if (state.id) loadReport();
})();
