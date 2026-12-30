/* Institutional dashboard: one function per screen (body[data-screen]). Every call goes to /api/institution,
   which checks the role, programme and consent on the server. "Viewing as" is a preview for the placement
   cell head: it is kept for this browser tab and only ever narrows what the server returns. */
(function () {
  'use strict';
  if (!window.UI) return;
  const { escape, toast } = window.UI;
  const body = document.body;
  const screen = body.dataset.screen;
  const VIEW_KEY = 'jha-view-as';
  const ROLE_NOTE = {
    head: 'Can view and update all students, and change settings',
    staff: 'Can view and update all students',
    dean: 'Can view all students',
    director: 'Can view students of one programme',
    kairoz: 'Kairoz admin. Every record you open is logged.',
  };
  let me = null;

  // ---------------------------------------------------------------- helpers
  function viewAs() {
    try { return JSON.parse(sessionStorage.getItem(VIEW_KEY) || 'null') || {}; } catch (_) { return {}; }
  }
  function withView(url) {
    const view = viewAs();
    if (!view.as) return url;
    const target = new URL(url, location.origin);
    target.searchParams.set('as', view.as);
    if (view.programme) target.searchParams.set('as_programme', view.programme);
    return target.pathname + target.search;
  }
  const api = (url, options) => window.UI.api(withView(url), options);
  const $ = (id) => document.getElementById(id);
  const levelName = (key) => ((me && me.levels.find((item) => item.key === key)) || { name: key }).name;
  const level = (key, score) => `<span class="cx-level"><span class="cx-dot lv-${escape(key)}" aria-hidden="true"></span><span>${escape(levelName(key))}</span>${score === null || score === undefined ? '' : `<span>·</span><span>${escape(score)}</span>`}</span>`;
  // One element per reason, so each is translated on its own.
  const reasons = (row) => (row.reasons || []).map((item) => `<span>${escape(item.text)}</span>`).join('<span>. </span>');
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const locale = window.UI.locale;
  function day(value) {
    if (!value) return '';
    const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
    return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString(locale, { day: 'numeric', month: 'short', year: 'numeric' });
  }
  function stamp(value) {
    if (!value) return '';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '' : date.toLocaleString(locale, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  }
  function updatedText(value) {
    if (!value) return 'Scores have not been calculated yet';
    const when = new Date(value);
    const now = new Date();
    const time = when.toLocaleTimeString(locale, { hour: 'numeric', minute: '2-digit' });
    const sameDay = when.toDateString() === now.toDateString();
    if (sameDay && when.getHours() < 6) return `Updated last night at ${time}`;
    if (sameDay) return `Updated today at ${time}`;
    return `Updated ${day(value)} at ${time}`;
  }
  function inactiveText(days) {
    if (days === null || days === undefined) return 'No activity yet';
    if (days === 0) return 'Today';
    return days === 1 ? 'Yesterday' : `${days} days ago`;
  }
  function money(value) {
    if (value === null || value === undefined || value === '') return '';
    const amount = Number(value);
    return amount >= 100000 ? `₹${(amount / 100000).toFixed(2)} lakh` : `₹${amount.toLocaleString(locale)}`;
  }
  const pct = (value) => (value === null || value === undefined ? '' : `${value}%`);
  const programmeLabel = (id) => ((me.programmes.find((item) => item.id === Number(id)) || {}).label || '');
  const batchLabel = (id) => ((me.batches.find((item) => item.id === Number(id)) || {}).label || '');
  function options(items, chosen, blank) {
    return (blank === undefined ? '' : `<option value="">${escape(blank)}</option>`)
      + items.map((item) => `<option value="${escape(item.id)}"${String(item.id) === String(chosen) ? ' selected' : ''}>${escape(item.label)}</option>`).join('');
  }
  function query() { return new URLSearchParams(location.search); }
  function setQuery(params) {
    const next = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value) next.set(key, value); });
    history.replaceState(null, '', `${location.pathname}${next.toString() ? `?${next}` : ''}`);
  }
  function errorsBlock(error, data) {
    const list = (data && data.errors) || [];
    return `<div class="cx-errors" role="alert"><p>${escape(error)}</p>${list.length ? `<ul>${list.map((item) => `<li>${escape(item)}</li>`).join('')}</ul>` : ''}</div>`;
  }
  async function send(url, options) {
    const response = await fetch(withView(url), options);
    const data = await window.UI.payloadOf(response);
    if (!response.ok) {
      const error = new Error(data.detail || 'Request failed.');
      error.data = data;
      throw error;
    }
    return data;
  }
  function armed(button, label) {
    if (button.dataset.armed === 'yes') return true;
    button.dataset.armed = 'yes';
    button.dataset.label = button.textContent;
    button.textContent = label;
    setTimeout(() => { if (button.isConnected) { button.dataset.armed = ''; button.textContent = button.dataset.label; } }, 4000);
    return false;
  }

  // ---------------------------------------------------------------- sidebar
  function setupMenu() {
    const side = $('sidebar');
    const menu = $('menu-button');
    if (!side || !menu) return;
    menu.addEventListener('click', () => {
      const open = !side.classList.contains('open');
      side.classList.toggle('open', open);
      menu.setAttribute('aria-expanded', String(open));
      if (open) side.querySelector('a, button, select').focus();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && side.classList.contains('open')) { side.classList.remove('open'); menu.setAttribute('aria-expanded', 'false'); menu.focus(); }
    });
  }

  function renderSide() {
    document.querySelectorAll('[data-count]').forEach((node) => {
      const value = me.counts[node.dataset.count];
      node.textContent = value === undefined ? '' : value;
    });
    $('college-name').textContent = screen === 'overview' ? '' : me.college.name;   // the Overview names it in its own first line
    const box = $('viewing');
    const select = $('view-as');
    const programme = $('view-as-programme');
    const note = $('view-as-note');
    box.hidden = false;
    const own = me.actual_role;
    const ownName = own === 'kairoz' ? 'Kairoz admin' : { head: 'Placement cell head', staff: 'Placement staff', dean: 'Dean', director: 'Programme director' }[own];
    const view = viewAs();
    if (me.can.can_preview) {
      const roles = [['', ownName], ['staff', 'Placement staff'], ['dean', 'Dean'], ['director', 'Programme director']].filter(([key]) => key !== own);
      select.innerHTML = roles.map(([key, label]) => `<option value="${key}"${key === (view.as || '') ? ' selected' : ''}>${escape(label)}</option>`).join('');
      programme.innerHTML = options(me.programmes, view.programme, 'Choose a programme');
      programme.hidden = (view.as || '') !== 'director';
    } else {
      select.innerHTML = `<option>${escape(ownName)}</option>`;
      select.disabled = true;
    }
    note.textContent = me.role === 'director' ? `Can view students of ${programmeLabel(me.programme_id)} only` : (ROLE_NOTE[me.role] || '');
    if (me.previewing) note.textContent += '. Preview only.';
    select.addEventListener('change', () => {
      if (select.value === 'director') { programme.hidden = false; programme.focus(); return; }
      try { sessionStorage.setItem(VIEW_KEY, JSON.stringify(select.value ? { as: select.value } : {})); } catch (_) { /* private mode */ }
      location.reload();
    });
    programme.addEventListener('change', () => {
      if (!programme.value) return;
      try { sessionStorage.setItem(VIEW_KEY, JSON.stringify({ as: 'director', programme: programme.value })); } catch (_) { /* private mode */ }
      location.reload();
    });
    if (me.colleges.length > 1) {
      $('college-picker').hidden = false;
      const picker = $('college-select');
      picker.innerHTML = me.colleges.map((item) => `<option value="${item.id}"${item.id === me.college.id ? ' selected' : ''}>${escape(item.name)}</option>`).join('');
      picker.addEventListener('change', () => { location.href = `/institution/college/${picker.value}`; });
    }
    document.querySelectorAll('a[data-keep-view]').forEach((link) => { link.href = withView(link.getAttribute('href')); });
  }

  function fillFilters(scope) {
    const params = query();
    scope.querySelectorAll('select[data-filter="programme"]').forEach((select) => {
      select.innerHTML = options(me.programmes, params.get('programme'), 'All programmes');
      if (me.role === 'director') { select.value = String(me.programme_id); select.disabled = true; }
    });
    scope.querySelectorAll('select[data-filter="batch"]').forEach((select) => { select.innerHTML = options(me.batches, params.get('batch'), 'All batches'); });
    scope.querySelectorAll('select[data-filter="level"]').forEach((select) => {
      select.innerHTML = '<option value="">All levels</option>' + me.levels.map((item) => `<option value="${item.key}"${params.get('level') === item.key ? ' selected' : ''}>${escape(item.name)}</option>`).join('');
    });
    scope.querySelectorAll('[data-filter]').forEach((node) => {
      const key = node.dataset.filter;
      if (['programme', 'batch', 'level'].includes(key)) return;
      if (params.has(key)) node.value = params.get(key);
    });
  }
  const filterValues = (scope) => {
    const out = {};
    scope.querySelectorAll('[data-filter]').forEach((node) => { if (!node.disabled) out[node.dataset.filter] = node.value; });
    return out;
  };

  // ---------------------------------------------------------------- overview
  async function overview() {
    const filters = document.querySelector('.cx-filters');
    fillFilters(document);
    async function load() {
      const values = filterValues(document);
      setQuery(values);
      const params = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
      const data = await api(`/api/institution/overview?${params}`);
      const scoped = params.toString() ? `&${params}` : '';
      const batch = values.batch ? `, batch ${batchLabel(values.batch).replace('–', ' to ')}` : '';
      const programme = values.programme ? `, ${programmeLabel(values.programme)}` : '';
      $('ov-context').textContent = `${me.college.name}${programme}${batch}`;
      $('ov-updated').textContent = updatedText(data.updated_at);
      $('ov-headline').textContent = data.students ? `${data.ready} of ${data.students} students are ready for placement` : 'No students are sharing their progress yet';
      const levels = me.levels.filter((item) => data.levels[item.key] > 0);
      $('ov-bar').innerHTML = levels.length
        ? levels.map((item) => `<a role="listitem" class="lv-${item.key}" style="flex:${data.levels[item.key]} 1 0" href="/institution/students?level=${item.key}${scoped}"
            aria-label="${escape(item.name)}: ${data.levels[item.key]}">${data.levels[item.key]}</a>`).join('')
        : '<div class="cx-bar-empty">Scores appear here once students start practising</div>';
      $('ov-legend').innerHTML = me.levels.map((item) => `<li><span class="cx-dot lv-${item.key}" aria-hidden="true"></span>${escape(item.name)}</li>`).join('');
      const funnel = [
        [data.invited, 'invited', `/institution/students?tab=invites${scoped}`],
        [data.registered, 'registered', `/institution/students?tab=invites&show=registered${scoped}`],
        [data.agreed, 'agreed to share', `/institution/students?${params}`],
        [data.active_7, 'active in the last 7 days', `/institution/students?flag=active${scoped}`],
      ];
      $('ov-funnel').innerHTML = funnel.map(([count, label, href]) => `<a href="${href}"><b>${count}</b><span>${label}</span></a>`).join('');
      $('ov-not-agreed').textContent = data.not_agreed ? `${plural(data.not_agreed, 'invited student has', 'invited students have')} not agreed to share.` : '';
      $('ov-help-all').textContent = data.help_total ? `See all ${data.help_total}` : '';
      $('ov-help-all').href = `/institution/follow-up${params.toString() ? `?${params}` : ''}`;
      $('ov-help').innerHTML = data.help.length
        ? data.help.map((row) => `<div><a href="/institution/students/${row.member_id}">${escape(row.name || row.email)}</a><span>${reasons(row)}</span></div>`).join('')
        : '<div><span class="cx-empty">Nobody needs help right now.</span></div>';
      $('ov-jobs-all').textContent = data.jobs_total > data.jobs.length ? `See all ${data.jobs_total}` : '';
      $('ov-jobs').classList.add('cx-jobs');
      $('ov-jobs').innerHTML = data.jobs.length
        ? data.jobs.map((job) => `<div><span><a href="/institution/jobs/${job.id}">${escape(job.title)}</a><small>${escape(job.company)}</small></span><span>${job.eligible} eligible</span></div>`).join('')
        : `<div><span class="cx-empty">No open job descriptions.${me.can.can_edit ? ' <a href="/institution/jobs">Add one</a>' : ''}</span></div>`;
    }
    filters.addEventListener('change', () => load().catch((error) => toast(error.message, 'bad')));
    await load();
  }

  // ---------------------------------------------------------------- students
  async function students() {
    const params = query();
    const panel = $('students-panel');
    fillFilters(panel);
    const flagMap = { active: ['active', '7'], follow_up: ['follow_up', '1'], unverified: ['verified', 'no'], verified: ['verified', 'yes'] };
    let page = 1;
    const tabs = [$('tab-sharing'), $('tab-invites')];
    function selectTab(which) {
      tabs.forEach((tab) => {
        const on = tab.id === which;
        tab.setAttribute('aria-selected', String(on));
        tab.tabIndex = on ? 0 : -1;
      });
      $('students-panel').hidden = which !== 'tab-sharing';
      $('invites-panel').hidden = which !== 'tab-invites';
      if (which === 'tab-invites') loadInvites();
    }
    tabs.forEach((tab) => {
      tab.addEventListener('click', () => selectTab(tab.id));
      tab.addEventListener('keydown', (event) => {
        if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
        const next = tabs[(tabs.indexOf(tab) + 1) % 2];
        next.focus(); selectTab(next.id);
      });
    });

    function apiParams() {
      const values = filterValues(panel);
      const out = new URLSearchParams();
      ['q', 'level', 'programme', 'batch', 'sort'].forEach((key) => { if (values[key]) out.set(key, values[key]); });
      if (values.flag && flagMap[values.flag]) out.set(flagMap[values.flag][0], flagMap[values.flag][1]);
      return { values, out };
    }
    async function load() {
      const { values, out } = apiParams();
      setQuery(values);
      $('students-export').href = withView(`/api/institution/students/export.xlsx?${out}`);
      out.set('page', page);
      const data = await api(`/api/institution/students?${out}`);
      $('students-count').textContent = `${plural(data.total, 'student', 'students')}${data.not_agreed ? `. ${data.not_agreed} invited have not agreed to share.` : ''}`;
      $('students-rows').innerHTML = data.items.length ? data.items.map((row) => `<tr>
          <td><a href="/institution/students/${row.id}">${escape(row.name || row.email)}</a>${row.follow_up ? ' <span class="cx-tag warn">Follow-up</span>' : ''}</td>
          <td>${escape(row.roll_no)}</td><td>${escape(row.programme)}</td><td>${escape(row.batch)}</td><td>${level(row.level)}</td>
          <td class="num">${row.score === null ? '' : escape(row.score)}</td><td>${escape(inactiveText(row.days_inactive))}</td>
          <td>${row.verified ? '<span class="cx-tag good">Confirmed</span>' : '<span class="cx-tag">Not confirmed</span>'}</td></tr>`).join('')
        : '<tr><td colspan="8" class="cx-empty">No students match.</td></tr>';
      const pages = Math.ceil(data.total / data.page_size);
      $('students-pager').innerHTML = pages > 1
        ? `<button class="btn" type="button" data-page="${page - 1}"${page <= 1 ? ' disabled' : ''}>Previous</button><span class="cx-quiet">Page ${page} of ${pages}</span>
           <button class="btn" type="button" data-page="${page + 1}"${page >= pages ? ' disabled' : ''}>Next</button>` : '';
    }
    $('students-pager').addEventListener('click', (event) => {
      const button = event.target.closest('[data-page]');
      if (!button) return;
      page = Number(button.dataset.page);
      load().catch((error) => toast(error.message, 'bad'));
    });
    let timer;
    panel.querySelector('.cx-filters').addEventListener('input', (event) => {
      clearTimeout(timer);
      page = 1;
      timer = setTimeout(() => load().catch((error) => toast(error.message, 'bad')), event.target.type === 'search' ? 300 : 0);
    });

    const inviteFilter = $('invite-filter');
    if (params.get('show')) inviteFilter.value = params.get('show');
    async function loadInvites() {
      const choice = inviteFilter.value;
      const search = new URLSearchParams(choice === 'registered' ? { registered: 'yes' } : choice ? { status: choice } : {});
      const data = await api(`/api/institution/invitations?${search}`);
      const statusName = { invited: 'Waiting', declined: 'Declined', left: 'Stopped sharing', active: 'Sharing' };
      $('invites-count').textContent = plural(data.total, 'student', 'students');
      $('invites-rows').innerHTML = data.items.length ? data.items.map((row) => `<tr><td>${escape(row.email)}</td><td>${escape(row.roll_no)}</td>
        <td>${escape(row.programme)}</td><td>${escape(row.batch)}</td><td>${row.registered ? 'Yes' : 'No'}</td><td>${escape(statusName[row.status] || row.status)}</td></tr>`).join('')
        : '<tr><td colspan="6" class="cx-empty">Nobody invited yet.</td></tr>';
    }
    inviteFilter.addEventListener('change', () => loadInvites().catch((error) => toast(error.message, 'bad')));
    if (me.can.can_edit) {
      $('import-panel').hidden = false;
      $('import-form').addEventListener('submit', async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        if (!form.file.files.length) { toast('Choose the CSV file.', 'bad'); return; }
        const data = new FormData();
        data.append('file', form.file.files[0]);
        data.append('send_email', form.send_email.checked ? 'true' : 'false');
        const button = form.querySelector('button');
        button.disabled = true;
        try {
          const result = await send('/api/institution/students/import', { method: 'POST', body: data });
          $('import-result').innerHTML = `<p class="cx-ok">${result.invited.length} invited, ${result.updated.length} updated${result.emailed ? ', invitations emailed' : ''}.</p>`;
          form.reset();
          loadInvites();
        } catch (error) {
          $('import-result').innerHTML = errorsBlock(error.message, error.data);
        } finally { button.disabled = false; }
      });
    }
    if (params.get('tab') === 'invites') selectTab('tab-invites');
    await load();
  }

  // ---------------------------------------------------------------- one student
  const ACADEMIC_LABELS = [
    ['roll_no', 'Roll number'], ['programme_id', 'Programme'], ['batch_id', 'Batch'], ['cgpa', 'CGPA or percentage'],
    ['marks_10', 'Class 10 marks'], ['marks_12', 'Class 12 marks'], ['marks_graduation', 'Graduation marks'], ['backlogs', 'Active backlogs'],
    ['work_months', 'Work experience (months)'], ['career_plan', 'Plan after graduation'],
  ];
  const PLAN = { job: 'Job', higher_studies: 'Higher studies', own_venture: 'Own venture' };
  const OUTCOME = { placed: 'Placed', higher_studies: 'Higher studies', own_venture: 'Own venture', still_looking: 'Still looking', opted_out: 'Opted out' };

  function academicValue(key, data) {
    const value = data.academics[key];
    if (key === 'programme_id') return data.programme;
    if (key === 'batch_id') return data.batch;
    if (key === 'career_plan') return PLAN[value] || '';
    if (key === 'cgpa' && value !== null && value !== undefined) return `${value} of ${data.academics.cgpa_scale || 10}`;
    return value === null || value === undefined ? '' : String(value);
  }

  function partsBlock(ready) {
    return `<div class="cx-parts">${['resume', 'tests', 'interviews', 'consistency'].map((key) => {
      const value = ready.parts[key];
      return `<div class="cx-part"><span>${escape({ resume: 'Resume', tests: 'Mock tests', interviews: 'Mock interviews', consistency: 'Practice consistency' }[key])}
        </span><span class="cx-meter" role="img" aria-label="${value === null ? 'No score' : `${value} out of 100`}"><i style="width:${value || 0}%"></i></span><b>${value === null ? '–' : Math.round(value)}</b></div>`;
    }).join('')}</div>`;
  }

  async function student() {
    const id = body.dataset.memberId;
    const host = $('record');
    let data;
    async function load() {
      try { data = await api(`/api/institution/students/${id}`); } catch (error) {
        host.innerHTML = `<div class="cx-errors" role="alert"><p>${escape(error.message)}</p></div>`;
        return;
      }
      const ready = data.readiness;
      const can = me.can;
      const editing = host.dataset.editing === 'yes';
      const offers = data.offers.map((offer) => `<tr><td>${escape(offer.company)}<small class="cx-quiet">${escape(offer.role)}</small></td>
          <td>${escape(day(offer.offered_on))}</td><td class="num">${escape(money(offer.fixed_pay))}</td><td class="num">${escape(money(offer.variable_pay))}</td>
          <td>${offer.accepted ? `Accepted${offer.joining_on ? `, joins ${escape(day(offer.joining_on))}` : ''}` : 'Not accepted'}</td>
          <td>${offer.status === 'confirmed' ? '<span class="cx-tag good">Confirmed</span>' : `<span class="cx-tag">${offer.entered_by === 'student' ? 'From the student' : 'Not confirmed'}</span>`}</td>
          <td class="cx-actions">${offer.has_proof ? `<button class="btn btn-sm btn-quiet" type="button" data-proof="${offer.id}">Letter</button>` : ''}
            ${can.can_confirm ? `<button class="btn btn-sm btn-quiet" type="button" data-offer-status="${offer.id}" data-to="${offer.status === 'confirmed' ? 'unconfirmed' : 'confirmed'}">${offer.status === 'confirmed' ? 'Undo confirm' : 'Confirm'}</button>
            <button class="btn btn-sm btn-quiet" type="button" data-offer-delete="${offer.id}">Delete</button>` : ''}</td></tr>`).join('');
      const accepted = data.offers.filter((offer) => offer.accepted && offer.joining_on);
      host.innerHTML = `
        <div class="cx-record-head"><div><h2>${escape(data.name || data.email)}</h2>
          <p>${escape([data.email, data.mobile, data.roll_no && `Roll ${data.roll_no}`].filter(Boolean).join(' · '))}</p>
          <p>${escape([data.programme, data.batch].filter(Boolean).join(', ') || 'Programme and batch not set')}</p></div>
          <div class="cx-actions">${data.resume_available ? '<button class="btn" type="button" id="open-resume">Open resume</button>' : ''}
            ${can.can_note ? '<button class="btn" type="button" id="send-reminder">Send a reminder</button>' : ''}</div></div>
        ${data.resume_available ? '' : '<p class="cx-quiet">The resume is shown once the student agrees to the updated sharing wording.</p>'}
        <div class="cx-grid">
          <section class="cx-panel" aria-labelledby="r-ready"><h3 id="r-ready">Readiness</h3>
            <div class="cx-total"><b>${ready.total === null ? '–' : escape(ready.total)}</b>${level(ready.level)}</div>
            ${partsBlock(ready)}
            <p>${ready.level === 'not_assessed' ? escape(ready.missing_text.join(' ')) : `Weakest part: ${escape(ready.weakest_name)}.`}</p>
            <p class="cx-quiet">${escape(ready.qualifying.tests)} qualifying tests, ${escape(ready.qualifying.interviews)} qualifying interviews. Last activity: ${escape(stamp(ready.last_active) || 'none yet')}.</p>
          </section>
          <section class="cx-panel" aria-labelledby="r-acad"><h3 id="r-acad">Academic details</h3>
            ${editing ? academicForm(data) : `<dl class="cx-dl">${ACADEMIC_LABELS.map(([key, label]) => `<dt>${escape(label)}</dt><dd>${escape(academicValue(key, data)) || '<span class="cx-quiet">Not given</span>'}</dd>`).join('')}</dl>
            <p class="cx-quiet">${data.verified_at ? `Confirmed by ${escape(data.verified_by)} on ${escape(day(data.verified_at))}` : (data.academics_updated_at ? 'Not confirmed yet' : 'The student has not entered these yet')}</p>
            ${can.can_confirm ? `<div class="cx-actions">${data.academics_updated_at && !data.verified_at ? '<button class="btn btn-primary" type="button" id="verify">Confirm details</button>' : ''}
              <button class="btn" type="button" id="edit-academics">Correct details</button></div>` : ''}`}
          </section>
          <section class="cx-panel" aria-labelledby="r-follow"><h3 id="r-follow">Follow-up</h3>
            ${data.follow_up ? `<p><strong>${escape(data.follow_up.reason_text)}</strong></p>
              <p class="cx-quiet">${escape({ open: 'Open', in_progress: 'In progress', closed: 'Closed' }[data.follow_up.status])}${data.follow_up.assigned_to ? `, handled by ${escape(data.follow_up.assigned_to)}` : ', nobody assigned'}${data.follow_up.due_on ? `, due ${escape(day(data.follow_up.due_on))}` : ''}</p>
              <p><a href="/institution/follow-up">Open the follow-up list</a></p>`
              : `<p class="cx-quiet">Not on the follow-up list.</p>${can.can_note ? `<form id="fu-form" class="cx-form-row" novalidate><label class="cx-field cx-grow"><span>Reason</span><input name="reason" maxlength="200" required autocomplete="off"></label><button class="btn" type="submit">Add to follow-up</button></form>` : ''}`}
            <h3 class="cx-gap">Notes</h3>
            ${can.can_note ? '<form id="note-form" class="cx-form-row" novalidate><label class="cx-field cx-grow"><span>Note</span><input name="note" maxlength="1000" required autocomplete="off"></label><button class="btn" type="submit">Add note</button></form>' : ''}
            <ul class="cx-notes">${data.notes.length ? data.notes.map((note) => `<li>${escape(note.note)}<small>${escape(note.author)}, ${escape(stamp(note.at))}</small></li>`).join('') : '<li class="cx-quiet">No notes yet.</li>'}</ul>
          </section>
          <section class="cx-panel" aria-labelledby="r-out"><h3 id="r-out">Placement</h3>
            <p>${data.outcome ? `<strong>${escape(OUTCOME[data.outcome.outcome] || '')}</strong>${data.outcome.confirmed_at ? ` · confirmed ${escape(day(data.outcome.confirmed_at))}` : ' · from the student, not confirmed'}` : '<span class="cx-quiet">No final outcome yet.</span>'}</p>
            ${can.can_confirm ? `<form id="outcome-form" class="cx-form-row" novalidate>
              <label class="cx-field"><span>Final outcome</span><select name="outcome" required><option value=""></option>${Object.entries(OUTCOME).map(([key, name]) => `<option value="${key}"${data.outcome && data.outcome.outcome === key ? ' selected' : ''}>${escape(name)}</option>`).join('')}</select></label>
              <label class="cx-field"><span>Accepted offer</span><select name="offer_id"><option value=""></option>${accepted.map((offer) => `<option value="${offer.id}"${data.outcome && data.outcome.offer_id === offer.id ? ' selected' : ''}>${escape(offer.company)}</option>`).join('')}</select></label>
              <button class="btn" type="submit">Confirm outcome</button></form>` : ''}
          </section>
        </div>
        <section class="cx-panel" aria-labelledby="r-offers"><h3 id="r-offers">Offers</h3>
          <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Company</th><th>Offered</th><th class="num">Fixed pay a year</th><th class="num">Variable pay</th><th>Accepted</th><th>Status</th><th><span class="sr-only">Actions</span></th></tr></thead>
          <tbody>${offers || '<tr><td colspan="7" class="cx-empty">No offers yet.</td></tr>'}</tbody></table></div>
          ${can.can_confirm ? `<form id="offer-form" class="cx-form cx-gap" novalidate>
            <div class="cx-form-row"><label class="cx-field cx-grow"><span>Company</span><input name="company" maxlength="80" required autocomplete="off"></label>
              <label class="cx-field cx-grow"><span>Role</span><input name="role" maxlength="80" autocomplete="off"></label>
              <label class="cx-field"><span>Offer date</span><input type="date" name="offered_on"></label></div>
            <div class="cx-form-row"><label class="cx-field"><span>Fixed pay a year (₹)</span><input name="fixed_pay" inputmode="numeric" autocomplete="off"></label>
              <label class="cx-field"><span>Variable pay a year (₹)</span><input name="variable_pay" inputmode="numeric" autocomplete="off"></label>
              <label class="cx-check"><input type="checkbox" name="accepted"> Accepted</label>
              <label class="cx-field"><span>Joining date</span><input type="date" name="joining_on"></label></div>
            <div class="cx-form-row"><label class="cx-field cx-grow"><span>Offer letter (PDF or image)</span><input type="file" name="proof" accept=".pdf,.png,.jpg,.jpeg"></label>
              <button class="btn" type="submit">Add offer</button></div></form>` : ''}
        </section>
        <section class="cx-panel" aria-labelledby="r-consent"><h3 id="r-consent">Sharing</h3>
          <ul class="cx-notes">${data.consent.map((item) => `<li>${escape({ given: 'Agreed to share', declined: 'Declined', withdrawn: 'Stopped sharing' }[item.action] || item.action)}${item.action === 'given' ? ` (wording ${escape(item.wording_version)})` : ''}<small>${escape(stamp(item.at))}</small></li>`).join('') || '<li class="cx-quiet">No record.</li>'}</ul>
        </section>`;
    }

    function academicForm(data) {
      const a = data.academics;
      const field = (name, label, value, extra) => `<label class="cx-field"><span>${label}</span><input name="${name}" value="${escape(value === null || value === undefined ? '' : value)}" autocomplete="off" ${extra || ''}></label>`;
      return `<form id="academics-form" class="cx-form" novalidate>
        <div class="cx-form-row">${field('roll_no', 'Roll number', a.roll_no, 'maxlength="30"')}
          <label class="cx-field"><span>Programme</span><select name="programme_id">${options(me.programmes, a.programme_id, '')}</select></label>
          <label class="cx-field"><span>Batch</span><select name="batch_id">${options(me.batches, a.batch_id, '')}</select></label></div>
        <div class="cx-form-row">${field('cgpa', 'CGPA or percentage', a.cgpa, 'inputmode="decimal"')}
          <label class="cx-field"><span>Scale</span><select name="cgpa_scale">${[10, 4, 5, 100].map((value) => `<option value="${value}"${Number(a.cgpa_scale || 10) === value ? ' selected' : ''}>${value === 100 ? 'Percentage' : `Out of ${value}`}</option>`).join('')}</select></label>
          ${field('backlogs', 'Active backlogs', a.backlogs, 'inputmode="numeric"')}</div>
        <div class="cx-form-row">${field('marks_10', 'Class 10 %', a.marks_10, 'inputmode="decimal"')}${field('marks_12', 'Class 12 %', a.marks_12, 'inputmode="decimal"')}
          ${field('marks_graduation', 'Graduation %', a.marks_graduation, 'inputmode="decimal"')}${field('work_months', 'Work experience (months)', a.work_months, 'inputmode="numeric"')}</div>
        <label class="cx-field"><span>Plan after graduation</span><select name="career_plan"><option value=""></option>${Object.entries(PLAN).map(([key, name]) => `<option value="${key}"${a.career_plan === key ? ' selected' : ''}>${name}</option>`).join('')}</select></label>
        <div class="cx-actions"><button class="btn btn-primary" type="submit">Save and confirm</button><button class="btn btn-quiet" type="button" id="cancel-edit">Cancel</button></div></form>`;
    }

    host.addEventListener('click', async (event) => {
      const target = event.target.closest('button');
      if (!target) return;
      try {
        if (target.id === 'open-resume') {
          const link = await api(`/api/institution/students/${id}/resume`);
          window.open(link.url, '_blank', 'noopener');
        } else if (target.id === 'verify') {
          await api(`/api/institution/students/${id}/verify`, { method: 'PATCH' });
          toast('Details confirmed.', 'good'); load();
        } else if (target.id === 'edit-academics') {
          host.dataset.editing = 'yes'; load();
        } else if (target.id === 'cancel-edit') {
          host.dataset.editing = ''; load();
        } else if (target.id === 'send-reminder') {
          const result = await api(`/api/institution/students/${id}/remind`, { method: 'POST', body: {} });
          toast(result.emailed ? 'Reminder sent and emailed.' : 'Reminder sent. They see it when they sign in.', 'good');
        } else if (target.dataset.proof) {
          const link = await api(`/api/institution/offers/${target.dataset.proof}/proof`);
          window.open(link.url, '_blank', 'noopener');
        } else if (target.dataset.offerStatus) {
          await api(`/api/institution/offers/${target.dataset.offerStatus}`, { method: 'PATCH', body: { status: target.dataset.to } });
          load();
        } else if (target.dataset.offerDelete) {
          if (!armed(target, 'Select again to delete')) return;
          await api(`/api/institution/offers/${target.dataset.offerDelete}`, { method: 'DELETE' });
          toast('Offer deleted.', 'good'); load();
        }
      } catch (error) { toast(error.message, 'bad'); }
    });
    host.addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      const button = form.querySelector('button[type="submit"]');
      button.disabled = true;
      try {
        if (form.id === 'note-form') {
          await api(`/api/institution/students/${id}/notes`, { method: 'POST', body: { note: form.note.value } });
        } else if (form.id === 'fu-form') {
          await api('/api/institution/follow-ups', { method: 'POST', body: { member_id: Number(id), reason: form.reason.value } });
          toast('Added to the follow-up list.', 'good');
        } else if (form.id === 'academics-form') {
          await api(`/api/institution/students/${id}/academics`, { method: 'PATCH', body: Object.fromEntries(new FormData(form).entries()) });
          host.dataset.editing = '';
          toast('Details saved and confirmed.', 'good');
        } else if (form.id === 'outcome-form') {
          await api(`/api/institution/students/${id}/outcome`, { method: 'PUT', body: { outcome: form.outcome.value, offer_id: Number(form.offer_id.value || 0) } });
          toast('Outcome confirmed.', 'good');
        } else if (form.id === 'offer-form') {
          const payload = new FormData(form);
          payload.set('accepted', form.accepted.checked ? 'true' : '');
          if (!form.proof.files.length) payload.delete('proof');
          await send(`/api/institution/students/${id}/offers`, { method: 'POST', body: payload });
          toast('Offer added.', 'good');
        }
        await load();
      } catch (error) { toast(error.message, 'bad'); button.disabled = false; }
    });
    await load();
  }

  // ---------------------------------------------------------------- follow-up
  async function followUp() {
    fillFilters(document);
    $('fu-intro').textContent = 'Students are added each night with the reason: no activity for 21 days, a score below 50, a drop of 10 points in 30 days, or not assessed 14 days after registering.';
    const staff = me.staff;
    const staffOptions = (chosen) => `<option value="">Nobody</option>` + staff.map((person) => `<option value="${escape(person.email)}"${person.email === chosen ? ' selected' : ''}>${escape(person.name || person.email)}</option>`).join('');
    const statusOptions = (chosen) => [['open', 'Open'], ['in_progress', 'In progress'], ['closed', 'Closed']].map(([key, name]) => `<option value="${key}"${key === chosen ? ' selected' : ''}>${name}</option>`).join('');
    async function load() {
      const values = filterValues(document);
      setQuery(values);
      const params = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
      const data = await api(`/api/institution/follow-ups?${params}`);
      $('fu-count').textContent = plural(data.total, 'student', 'students');
      const edit = me.can.can_note;
      $('fu-rows').innerHTML = data.items.length ? data.items.map((row) => `<tr data-id="${row.id}">
          <td><a href="/institution/students/${row.member_id}">${escape(row.name || row.email)}</a><small class="cx-quiet">${escape([row.programme, row.batch].filter(Boolean).join(', '))}</small></td>
          <td>${reasons(row)}</td><td>${level(row.level, row.score)}</td>
          <td>${edit ? `<select data-field="assigned_to" aria-label="Handled by">${staffOptions(row.assigned_to)}</select>` : escape(row.assigned_to || 'Nobody')}</td>
          <td>${edit ? `<input type="date" data-field="due_on" value="${escape(row.due_on)}" aria-label="Due date">` : escape(day(row.due_on))}${row.overdue ? ' <span class="cx-tag warn">Overdue</span>' : ''}</td>
          <td>${edit ? `<select data-field="status" aria-label="Status">${statusOptions(row.status)}</select>` : escape({ open: 'Open', in_progress: 'In progress', closed: 'Closed' }[row.status])}</td>
          <td>${edit ? '<button class="btn btn-sm btn-quiet" type="button" data-note>Note</button>' : ''}</td></tr>`).join('')
        : '<tr><td colspan="7" class="cx-empty">Nobody on this list.</td></tr>';
    }
    document.querySelector('.cx-filters').addEventListener('change', () => load().catch((error) => toast(error.message, 'bad')));
    $('fu-rows').addEventListener('change', async (event) => {
      const field = event.target.dataset.field;
      if (!field) return;
      const row = event.target.closest('tr');
      try {
        await api(`/api/institution/follow-ups/${row.dataset.id}`, { method: 'PATCH', body: { [field]: event.target.value } });
        toast('Saved.', 'good');
        if (field === 'status') load();
      } catch (error) { toast(error.message, 'bad'); load(); }
    });
    $('fu-rows').addEventListener('click', (event) => {
      const button = event.target.closest('[data-note]');
      if (!button) return;
      const row = button.closest('tr');
      if (row.nextElementSibling && row.nextElementSibling.classList.contains('cx-note-row')) { row.nextElementSibling.remove(); return; }
      const extra = document.createElement('tr');
      extra.className = 'cx-note-row';
      extra.innerHTML = `<td colspan="7"><form class="cx-form-row" novalidate><label class="cx-field cx-grow"><span>Note</span><input name="note" maxlength="1000" required autocomplete="off"></label><button class="btn" type="submit">Save note</button></form></td>`;
      row.after(extra);
      extra.querySelector('input').focus();
      extra.querySelector('form').addEventListener('submit', async (submit) => {
        submit.preventDefault();
        try {
          await api(`/api/institution/follow-ups/${row.dataset.id}`, { method: 'PATCH', body: { note: submit.target.note.value } });
          toast('Note saved.', 'good');
          extra.remove();
        } catch (error) { toast(error.message, 'bad'); }
      });
    });
    if (me.can.can_note) {
      $('fu-add').hidden = false;
      const form = $('fu-add-form');
      form.assigned_to.innerHTML = staffOptions('');
      api('/api/institution/students?page_size=200&sort=name').then((data) => {
        form.member_id.innerHTML = '<option value=""></option>' + data.items.map((row) => `<option value="${row.id}">${escape(row.name || row.email)}</option>`).join('');
      }).catch(() => {});
      form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (!form.member_id.value || !form.reason.value.trim()) { toast('Choose the student and write the reason.', 'bad'); return; }
        try {
          await api('/api/institution/follow-ups', { method: 'POST', body: Object.fromEntries(new FormData(form).entries()) });
          toast('Added to the follow-up list.', 'good');
          form.reset();
          load();
        } catch (error) { toast(error.message, 'bad'); }
      });
    }
    await load();
  }

  // ---------------------------------------------------------------- job descriptions
  function rulesText(job) {
    const parts = [];
    if (job.programmes.length) parts.push(job.programmes.join(', '));
    if (job.batches.length) parts.push(`Batch ${job.batches.join(', ')}`);
    if (job.min_cgpa !== null && job.min_cgpa !== undefined) parts.push(`CGPA ${job.min_cgpa}+`);
    if (job.max_backlogs !== null && job.max_backlogs !== undefined) parts.push(job.max_backlogs === 0 ? 'No backlogs' : `Up to ${plural(job.max_backlogs, 'backlog', 'backlogs')}`);
    return parts.join(' · ') || 'Open to all';
  }
  const checks = (items, name, chosen) => items.map((item) => `<label class="cx-check"><input type="checkbox" name="${name}" value="${item.id}"${(chosen || []).includes(item.id) ? ' checked' : ''}> ${escape(item.label)}</label>`).join('') || '<span class="cx-quiet">Add them in Settings first.</span>';

  async function jobs() {
    async function load() {
      const data = await api('/api/institution/jobs');
      $('jobs-rows').innerHTML = data.items.length ? data.items.map((job) => `<tr>
          <td><a href="/institution/jobs/${job.id}">${escape(job.title)}</a><small class="cx-quiet">${escape(job.company)}</small></td>
          <td>${escape(rulesText(job))}</td><td>${escape(day(job.closes_on))}</td><td class="num">${job.eligible}</td><td class="num">${job.shortlisted}</td>
          <td>${job.open ? '<span class="cx-tag good">Open</span>' : '<span class="cx-tag">Closed</span>'}</td></tr>`).join('')
        : '<tr><td colspan="6" class="cx-empty">No job descriptions yet.</td></tr>';
    }
    if (me.can.can_edit) {
      $('job-add').hidden = false;
      const form = $('job-form');
      $('job-programmes').innerHTML = me.role === 'director' ? escape(programmeLabel(me.programme_id)) : checks(me.programmes, 'programme_ids');
      $('job-batches').innerHTML = checks(me.batches, 'batch_ids');
      form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (!form.text.value.trim() && !form.file.files.length) { toast('Paste the job description or upload the file.', 'bad'); return; }
        const payload = new FormData();
        ['title', 'company', 'closes_on', 'min_cgpa', 'max_backlogs', 'text'].forEach((key) => payload.append(key, form[key].value));
        if (form.file.files.length) payload.append('file', form.file.files[0]);
        payload.append('programme_ids', [...form.querySelectorAll('input[name="programme_ids"]:checked')].map((node) => node.value).join(','));
        payload.append('batch_ids', [...form.querySelectorAll('input[name="batch_ids"]:checked')].map((node) => node.value).join(','));
        payload.append('share', form.share.checked ? 'true' : 'false');
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        try {
          const result = await send('/api/institution/jobs', { method: 'POST', body: payload });
          location.href = `/institution/jobs/${result.id}`;
        } catch (error) { toast(error.message, 'bad'); button.disabled = false; }
      });
    }
    await load();
  }

  async function job() {
    const id = body.dataset.jdId;
    const host = $('job');
    async function load() {
      let info;
      let found;
      try {
        [info, found] = await Promise.all([api(`/api/institution/jobs/${id}`), api(`/api/institution/jobs/${id}/matches`)]);
      } catch (error) { host.innerHTML = `<div class="cx-errors" role="alert"><p>${escape(error.message)}</p></div>`; return; }
      const edit = me.can.can_edit;
      const editing = host.dataset.editing === 'yes';
      host.innerHTML = `
        <div class="cx-record-head"><div><h2>${escape(info.title)}</h2><p>${escape(info.company)}${info.closes_on ? ` · closes ${escape(day(info.closes_on))}` : ''}</p>
          <p>${escape(rulesText(info))}</p></div>
          <div class="cx-actions">${edit ? `<button class="btn" type="button" id="edit-rules">Change rules</button>
            <button class="btn" type="button" id="toggle-job">${info.status === 'open' ? 'Close job' : 'Reopen job'}</button>
            <button class="btn btn-quiet" type="button" id="delete-job">Delete</button>` : ''}
            <a class="btn" href="${withView(`/api/institution/jobs/${id}/shortlist.xlsx`)}">Download Excel</a></div></div>
        ${editing ? `<form id="rules-form" class="cx-panel cx-form" novalidate>
          <div class="cx-form-row"><label class="cx-field"><span>Minimum CGPA (out of 10)</span><input name="min_cgpa" value="${escape(info.min_cgpa === null ? '' : info.min_cgpa)}" inputmode="decimal" autocomplete="off"></label>
          <label class="cx-field"><span>Active backlogs allowed</span><input name="max_backlogs" value="${escape(info.max_backlogs === null ? '' : info.max_backlogs)}" inputmode="numeric" autocomplete="off"></label>
          <label class="cx-field"><span>Closes on</span><input type="date" name="closes_on" value="${escape(info.closes_on)}"></label></div>
          ${me.role === 'director' ? '' : `<fieldset class="cx-choices"><legend>Programmes (none ticked: all)</legend><div>${checks(me.programmes, 'programme_ids', info.programme_ids)}</div></fieldset>`}
          <fieldset class="cx-choices"><legend>Batches (none ticked: all)</legend><div>${checks(me.batches, 'batch_ids', info.batch_ids)}</div></fieldset>
          <div class="cx-actions"><button class="btn btn-primary" type="submit">Save rules</button><button class="btn btn-quiet" type="button" id="cancel-rules">Cancel</button></div></form>` : ''}
        <section class="cx-gap" aria-labelledby="eligible-title"><div class="cx-section-head"><h2 id="eligible-title">${plural(found.eligible.length, 'eligible student', 'eligible students')}</h2>
          <span class="cx-quiet">${found.eligible.filter((item) => item.shortlisted).length} shortlisted</span></div>
          <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Student</th><th>Programme</th><th>Batch</th><th class="num">Skill match</th><th>Readiness</th><th>Shortlist</th></tr></thead>
          <tbody>${found.eligible.length ? found.eligible.map((item) => `<tr><td><a href="/institution/students/${item.member_id}">${escape(item.name || item.email)}</a></td>
            <td>${escape(item.programme)}</td><td>${escape(item.batch)}</td><td class="num">${item.match_percent === null ? '<span class="cx-quiet" title="No resume yet">–</span>' : `${escape(item.match_percent)}%`}</td>
            <td>${level(item.level, item.score)}</td>
            <td>${edit ? `<label class="cx-check"><input type="checkbox" data-shortlist="${item.member_id}"${item.shortlisted ? ' checked' : ''}> <span class="sr-only">Shortlist ${escape(item.name || item.email)}</span>${item.shortlisted ? 'Yes' : ''}</label>` : (item.shortlisted ? 'Yes' : '')}</td></tr>`).join('')
            : '<tr><td colspan="6" class="cx-empty">Nobody meets the rules yet.</td></tr>'}</tbody></table></div></section>
        <section class="cx-gap" aria-labelledby="not-title"><h2 id="not-title">${plural(found.ineligible.length, 'student is', 'students are')} not eligible</h2>
          <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Student</th><th>Programme</th><th>Batch</th><th>Reason</th></tr></thead>
          <tbody>${found.ineligible.length ? found.ineligible.map((item) => `<tr><td><a href="/institution/students/${item.member_id}">${escape(item.name || item.email)}</a></td>
            <td>${escape(item.programme)}</td><td>${escape(item.batch)}</td><td>${escape(item.reason)}</td></tr>`).join('') : '<tr><td colspan="4" class="cx-empty">Everyone is eligible.</td></tr>'}</tbody></table></div></section>
        <details class="cx-panel"><summary>Job description</summary><p style="white-space:pre-wrap">${escape(info.description)}</p></details>`;
    }
    host.addEventListener('change', async (event) => {
      const box = event.target.closest('[data-shortlist]');
      if (!box) return;
      try {
        await api(`/api/institution/jobs/${id}/matches`, { method: 'PATCH', body: { member_id: Number(box.dataset.shortlist), shortlisted: box.checked } });
        load();
      } catch (error) { toast(error.message, 'bad'); box.checked = !box.checked; }
    });
    host.addEventListener('click', async (event) => {
      const target = event.target.closest('button');
      if (!target) return;
      try {
        if (target.id === 'edit-rules') { host.dataset.editing = 'yes'; load(); }
        if (target.id === 'cancel-rules') { host.dataset.editing = ''; load(); }
        if (target.id === 'toggle-job') {
          await api(`/api/institution/jobs/${id}`, { method: 'PATCH', body: { status: target.textContent.includes('Close') ? 'closed' : 'open' } });
          load();
        }
        if (target.id === 'delete-job') {
          if (!armed(target, 'Select again to delete')) return;
          await api(`/api/institution/jobs/${id}`, { method: 'DELETE' });
          location.href = '/institution/jobs';
        }
      } catch (error) { toast(error.message, 'bad'); }
    });
    host.addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      const payload = {
        min_cgpa: form.min_cgpa.value, max_backlogs: form.max_backlogs.value, closes_on: form.closes_on.value,
        batch_ids: [...form.querySelectorAll('input[name="batch_ids"]:checked')].map((node) => Number(node.value)),
      };
      if (me.role !== 'director') payload.programme_ids = [...form.querySelectorAll('input[name="programme_ids"]:checked')].map((node) => Number(node.value));
      try {
        await api(`/api/institution/jobs/${id}`, { method: 'PATCH', body: payload });
        host.dataset.editing = '';
        toast('Rules saved.', 'good');
        load();
      } catch (error) { toast(error.message, 'bad'); }
    });
    await load();
  }

  // ---------------------------------------------------------------- reports
  async function reports() {
    async function load() {
      const data = await api('/api/institution/reports/summary');
      $('rp-updated').textContent = updatedText(data.updated_at);
      const head = ['Programme', 'Batch', 'Students', ...me.levels.map((item) => item.name), 'Average score', 'Graduating', 'Placed', 'Placement %',
        'Higher studies %', 'Median fixed pay', 'Median fixed + variable', 'Offer conversion %'];
      const row = (line) => [line.programme, line.batch, line.students, ...me.levels.map((item) => line.levels[item.key]), line.average_score === null ? '' : line.average_score,
        line.graduating, line.placed, pct(line.placement_percent), pct(line.higher_studies_percent), money(line.median_fixed), money(line.median_total), pct(line.offer_conversion_percent)];
      const numeric = (index) => index >= 2;
      $('rp-table').innerHTML = `<thead><tr>${head.map((name, index) => `<th${numeric(index) ? ' class="num"' : ''}>${escape(name)}</th>`).join('')}</tr></thead>
        <tbody>${[...data.lines, data.total].map((line) => `<tr>${row(line).map((value, index) => `<td${numeric(index) ? ' class="num"' : ''}>${escape(value)}</td>`).join('')}</tr>`).join('')}</tbody>`;
      const basis = data.salary_basis === 'fixed' ? 'fixed' : 'total';
      $('rp-years').innerHTML = `<thead><tr><th>Year</th><th>Programme</th><th class="num">Graduating</th><th class="num">Placed</th><th class="num">Placement %</th>
        <th class="num">Higher studies %</th><th class="num">Median salary (${basis === 'fixed' ? 'fixed' : 'fixed + variable'})</th><th class="num">NIRF placement and higher studies (of 40)</th></tr></thead>
        <tbody>${data.years.length ? data.years.map((item) => `<tr><td>${escape(item.year)}</td><td>${escape(item.programme)}</td><td class="num">${item.graduating}</td><td class="num">${item.placed}</td>
          <td class="num">${pct(item.placement_percent)}</td><td class="num">${pct(item.higher_studies_percent)}</td>
          <td class="num">${escape(money(basis === 'fixed' ? item.median_fixed : item.median_total))}</td><td class="num">${item.nirf_marks === null ? '' : item.nirf_marks}</td></tr>`).join('')
          : '<tr><td colspan="8" class="cx-empty">No seasons closed yet.</td></tr>'}</tbody>`;
    }
    if (me.can.can_settings) {
      $('rp-admin').hidden = false;
      const years = [...new Set(me.batches.map((item) => item.end_year))].sort((a, b) => b - a);
      $('rp-close').year.innerHTML = years.map((year) => `<option value="${year}">${year}</option>`).join('');
      $('rp-close').addEventListener('submit', async (event) => {
        event.preventDefault();
        const button = event.target.querySelector('button');
        if (!armed(button, `Select again to save ${event.target.year.value}`)) return;
        try {
          await api('/api/institution/reports/close-season', { method: 'POST', body: { year: Number(event.target.year.value) } });
          toast('Season saved.', 'good'); load();
        } catch (error) { toast(error.message, 'bad'); }
      });
      $('rp-upload').addEventListener('submit', async (event) => {
        event.preventDefault();
        const form = event.target;
        if (!form.file.files.length) { toast('Choose the CSV file.', 'bad'); return; }
        const payload = new FormData();
        payload.append('file', form.file.files[0]);
        try {
          const result = await send('/api/institution/reports/years', { method: 'POST', body: payload });
          $('rp-upload-result').innerHTML = `<p class="cx-ok">${result.saved} rows saved.</p>`;
          form.reset(); load();
        } catch (error) { $('rp-upload-result').innerHTML = errorsBlock(error.message, error.data); }
      });
    }
    await load();
  }

  // ---------------------------------------------------------------- settings
  async function settings() {
    const host = $('settings');
    async function load() {
      const data = await api('/api/institution/settings');
      const edit = data.can_edit;
      const s = data.score;
      const progOptions = (chosen) => options(data.programmes.filter((item) => item.active).map((item) => ({ id: item.id, label: [item.name, item.specialisation].filter(Boolean).join(' ') })), chosen, '');
      host.innerHTML = `
        ${edit ? '' : '<p class="cx-quiet">Only the placement cell head can change settings.</p>'}
        <section class="cx-panel" aria-labelledby="st-prog"><h2 id="st-prog">Programmes and specialisations</h2>
          <p>Students pick from this list, so every report counts each course once.</p>
          <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Programme</th><th>Specialisation</th><th class="num">Students</th><th>Status</th><th><span class="sr-only">Action</span></th></tr></thead>
          <tbody>${data.programmes.map((item) => `<tr><td>${escape(item.name)}</td><td>${escape(item.specialisation)}</td><td class="num">${item.students}</td>
            <td>${item.active ? 'In use' : 'Hidden'}</td><td>${edit ? `<button class="btn btn-sm btn-quiet" type="button" data-programme="${item.id}" data-active="${item.active ? '' : '1'}">${item.active ? 'Hide' : 'Use again'}</button>` : ''}</td></tr>`).join('') || '<tr><td colspan="5" class="cx-empty">None yet.</td></tr>'}</tbody></table></div>
          ${edit ? `<form id="programme-form" class="cx-form-row" novalidate><label class="cx-field cx-grow"><span>Programme</span><input name="name" maxlength="60" required autocomplete="off"></label>
            <label class="cx-field cx-grow"><span>Specialisation</span><input name="specialisation" maxlength="60" autocomplete="off"></label><button class="btn" type="submit">Add programme</button></form>` : ''}
        </section>
        <section class="cx-panel" aria-labelledby="st-batch"><h2 id="st-batch">Batches</h2>
          <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Batch</th><th>Programme</th><th>Status</th><th><span class="sr-only">Action</span></th></tr></thead>
          <tbody>${data.batches.map((item) => `<tr><td>${item.start_year}–${item.end_year}</td><td>${escape(item.programme_id ? programmeLabel(item.programme_id) || 'Hidden programme' : 'All programmes')}</td>
            <td>${item.active ? 'In use' : 'Hidden'}</td><td>${edit ? `<button class="btn btn-sm btn-quiet" type="button" data-batch="${item.id}" data-active="${item.active ? '' : '1'}">${item.active ? 'Hide' : 'Use again'}</button>` : ''}</td></tr>`).join('') || '<tr><td colspan="4" class="cx-empty">None yet.</td></tr>'}</tbody></table></div>
          ${edit ? `<form id="batch-form" class="cx-form-row" novalidate><label class="cx-field"><span>Start year</span><input name="start_year" inputmode="numeric" maxlength="4" required autocomplete="off"></label>
            <label class="cx-field"><span>End year</span><input name="end_year" inputmode="numeric" maxlength="4" required autocomplete="off"></label>
            <label class="cx-field"><span>Programme</span><select name="programme_id">${progOptions('').replace('<option value=""></option>', '<option value="">All programmes</option>')}</select></label>
            <button class="btn" type="submit">Add batch</button></form>` : ''}
        </section>
        ${edit ? `<section class="cx-panel" aria-labelledby="st-staff"><h2 id="st-staff">Staff access</h2>
          <p>Staff sign in with their official college email. Switch someone off when they leave the role.</p>
          <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Email</th><th>Role</th><th>Programme</th><th>Access</th><th><span class="sr-only">Action</span></th></tr></thead>
          <tbody>${data.staff.map((item) => `<tr><td>${escape(item.email)}<small class="cx-quiet">${escape(item.name)}</small></td><td>${escape(item.role_name)}</td>
            <td>${escape(item.role === 'director' ? programmeLabel(item.programme_id) : '')}</td><td>${item.active ? 'On' : 'Switched off'}</td>
            <td>${item.active && item.email !== me.email ? `<button class="btn btn-sm btn-quiet" type="button" data-staff-off="${item.id}">Switch off</button>` : ''}</td></tr>`).join('')}</tbody></table></div>
          <form id="staff-form" class="cx-form-row" novalidate><label class="cx-field cx-grow"><span>Official email</span><input type="email" name="email" maxlength="254" required autocomplete="off"></label>
            <label class="cx-field"><span>Role</span><select name="role" required>${data.roles.map((item) => `<option value="${item.key}">${escape(item.name)}</option>`).join('')}</select></label>
            <label class="cx-field" id="staff-programme" hidden><span>Programme</span><select name="programme_id">${progOptions('')}</select></label>
            <button class="btn" type="submit">Save access</button></form>
        </section>` : ''}
        <section class="cx-panel" aria-labelledby="st-score"><h2 id="st-score">Readiness score</h2>
          <p>Weights of the four parts (they add up to 100) and the cut-offs for each level. Changing them recalculates every student now; old scores keep the version they were made with. Version ${escape(s.version || 0)}${s.version ? `, changed by ${escape(s.created_by)}` : ' (Kairoz starting point)'}.</p>
          <form id="score-form" class="cx-form" novalidate><div class="cx-form-row">
            ${[['resume', 'Resume'], ['tests', 'Mock tests'], ['interviews', 'Mock interviews'], ['consistency', 'Practice consistency']].map(([key, label]) => `<label class="cx-field"><span>${label} %</span><input name="w_${key}" value="${escape(s.weights[key])}" inputmode="numeric" ${edit ? '' : 'disabled'} required></label>`).join('')}</div>
            <div class="cx-form-row"><label class="cx-field"><span>Job Ready at</span><input name="c_ready" value="${escape(s.cutoffs.ready)}" inputmode="numeric" ${edit ? '' : 'disabled'}></label>
            <label class="cx-field"><span>Each of resume, tests and interviews at least</span><input name="c_part" value="${escape(s.cutoffs.part)}" inputmode="numeric" ${edit ? '' : 'disabled'}></label>
            <label class="cx-field"><span>Improving from</span><input name="c_improving" value="${escape(s.cutoffs.improving)}" inputmode="numeric" ${edit ? '' : 'disabled'}></label></div>
            ${edit ? '<div class="cx-actions"><button class="btn btn-primary" type="submit">Save and recalculate</button><button class="btn btn-quiet" type="button" id="score-defaults">Use Kairoz starting point</button></div>' : ''}</form>
        </section>
        <section class="cx-panel" aria-labelledby="st-nirf"><h2 id="st-nirf">Salary in reports</h2>
          <p>Both amounts are kept for every offer. Choose which median counts as the college's salary figure for NIRF.</p>
          <form id="salary-form" class="cx-form-row" novalidate><label class="cx-check"><input type="radio" name="salary_basis" value="total"${data.college.salary_basis === 'total' ? ' checked' : ''} ${edit ? '' : 'disabled'}> Fixed plus variable</label>
            <label class="cx-check"><input type="radio" name="salary_basis" value="fixed"${data.college.salary_basis === 'fixed' ? ' checked' : ''} ${edit ? '' : 'disabled'}> Fixed pay only</label></form>
        </section>
        ${edit ? '<section class="cx-panel" aria-labelledby="st-log"><h2 id="st-log">Who opened what</h2><p>Every opened record and every download, newest first.</p><div class="cx-table-wrap"><table class="cx-table" id="access-log"></table></div></section>' : ''}`;
      if (edit) {
        const log = await api('/api/institution/access-log');
        const names = { record_opened: 'Opened record', resume_opened: 'Opened resume', offer_letter_opened: 'Opened offer letter', report_downloaded: 'Downloaded report',
          students_exported: 'Downloaded student list', shortlist_exported: 'Downloaded shortlist', students_imported: 'Uploaded student list',
          academics_confirmed: 'Confirmed details', academics_edited: 'Corrected details', shortlisted: 'Shortlisted', shortlist_removed: 'Removed from shortlist',
          offer_added: 'Added offer', offer_confirmed: 'Confirmed offer', offer_unconfirmed: 'Undid offer confirmation', offer_deleted: 'Deleted offer',
          outcome_confirmed: 'Confirmed outcome', staff_set: 'Changed staff access', staff_switched_off: 'Switched off staff', score_settings_changed: 'Changed score settings',
          season_closed: 'Closed season', earlier_years_uploaded: 'Uploaded earlier years', job_added: 'Added job description' };
        $('access-log').innerHTML = `<thead><tr><th>When</th><th>Who</th><th>What</th><th>Student</th></tr></thead><tbody>${log.items.map((item) => `<tr><td>${escape(stamp(item.at))}</td>
          <td>${escape(item.staff_email)}</td><td>${escape(names[item.action] || item.action)}${item.detail ? ` <small class="cx-quiet">${escape(item.detail)}</small>` : ''}</td><td>${escape(item.user_email)}</td></tr>`).join('') || '<tr><td colspan="4" class="cx-empty">Nothing yet.</td></tr>'}</tbody>`;
        const staffForm = $('staff-form');
        staffForm.role.addEventListener('change', () => { $('staff-programme').hidden = staffForm.role.value !== 'director'; });
        $('score-defaults').addEventListener('click', () => {
          const form = $('score-form');
          Object.entries(data.defaults.weights).forEach(([key, value]) => { form[`w_${key}`].value = value; });
          Object.entries(data.defaults.cutoffs).forEach(([key, value]) => { form[`c_${key}`].value = value; });
        });
      }
    }
    host.addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      try {
        if (form.id === 'programme-form') await api('/api/institution/settings/programmes', { method: 'POST', body: { name: form.name.value, specialisation: form.specialisation.value } });
        if (form.id === 'batch-form') await api('/api/institution/settings/batches', { method: 'POST', body: { start_year: Number(form.start_year.value), end_year: Number(form.end_year.value), programme_id: Number(form.programme_id.value || 0) } });
        if (form.id === 'staff-form') await api('/api/institution/settings/staff', { method: 'POST', body: { email: form.email.value, role: form.role.value, programme_id: Number(form.programme_id.value || 0) } });
        if (form.id === 'score-form') {
          const weights = {}; const cutoffs = {};
          ['resume', 'tests', 'interviews', 'consistency'].forEach((key) => { weights[key] = Number(form[`w_${key}`].value); });
          ['ready', 'part', 'improving'].forEach((key) => { cutoffs[key] = Number(form[`c_${key}`].value); });
          await api('/api/institution/settings', { method: 'PUT', body: { weights, cutoffs } });
        }
        toast('Saved.', 'good');
        me = await api('/api/institution/me');
        load();
      } catch (error) { toast(error.message, 'bad'); }
    });
    host.addEventListener('change', async (event) => {
      if (event.target.name !== 'salary_basis') return;
      try { await api('/api/institution/settings', { method: 'PUT', body: { salary_basis: event.target.value } }); toast('Saved.', 'good'); } catch (error) { toast(error.message, 'bad'); }
    });
    host.addEventListener('click', async (event) => {
      const target = event.target.closest('button');
      if (!target) return;
      try {
        if (target.dataset.programme) await api(`/api/institution/settings/programmes/${target.dataset.programme}`, { method: 'PATCH', body: { active: Boolean(target.dataset.active) } });
        else if (target.dataset.batch) await api(`/api/institution/settings/batches/${target.dataset.batch}`, { method: 'PATCH', body: { active: Boolean(target.dataset.active) } });
        else if (target.dataset.staffOff) {
          if (!armed(target, 'Select again to switch off')) return;
          await api(`/api/institution/settings/staff/${target.dataset.staffOff}`, { method: 'DELETE' });
        } else return;
        me = await api('/api/institution/me');
        load();
      } catch (error) { toast(error.message, 'bad'); }
    });
    await load();
  }

  const SCREENS = { overview, students, student, follow_up: followUp, jobs, job, reports, settings };

  async function boot() {
    setupMenu();
    try {
      me = await api('/api/institution/me');
    } catch (error) {
      if (viewAs().as) { try { sessionStorage.removeItem(VIEW_KEY); } catch (_) { /* private mode */ } location.reload(); return; }
      toast(error.message, 'bad');
      return;
    }
    renderSide();
    try { await SCREENS[screen](); } catch (error) { toast(error.message, 'bad'); }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
