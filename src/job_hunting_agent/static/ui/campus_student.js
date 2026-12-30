/* The student's side of the institutional dashboard: sharing with the college (consent, academic details,
   offers and final outcome) and My readiness. */
(function () {
  'use strict';
  if (!window.UI) return;
  const { escape, api, toast } = window.UI;
  const locale = window.UI.locale;
  const day = (value) => {
    if (!value) return '';
    const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
    return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString(locale, { day: 'numeric', month: 'short', year: 'numeric' });
  };
  const money = (value) => (value === null || value === undefined ? '' : `₹${Number(value).toLocaleString(locale)}`);
  const PART = { resume: 'Resume', tests: 'Mock tests', interviews: 'Mock interviews', consistency: 'Practice consistency' };
  const LEVEL = { job_ready: 'Job Ready', improving: 'Improving', needs_attention: 'Needs Attention', not_assessed: 'Not Yet Assessed' };

  function parts(data, withWeights) {
    return `<div class="cx-parts">${Object.keys(PART).map((key) => {
      const value = data.parts[key];
      return `<div class="cx-part"><span>${PART[key]}${withWeights ? `<small>${escape(data.weights[key])}% of the score</small>` : ''}</span>
        <span class="cx-meter" role="img" aria-label="${value === null ? 'No score yet' : `${value} out of 100`}"><i style="width:${value || 0}%"></i></span>
        <b>${value === null ? '–' : Math.round(value)}</b></div>`;
    }).join('')}</div>`;
  }

  // ---------------------------------------------------------------- My readiness
  async function readiness() {
    const host = document.getElementById('ready');
    const data = await api('/api/student/readiness');
    document.getElementById('ready-sub').textContent = data.college ? `Worked out with ${data.college}'s settings.` : '';
    const step = data.next_step;
    host.innerHTML = `
      <div class="ready-score"><b>${data.total === null ? '–' : escape(data.total)}</b><span class="cx-level"><span class="cx-dot lv-${escape(data.level)}" aria-hidden="true"></span>${escape(LEVEL[data.level])}</span></div>
      ${parts(data, true)}
      ${data.level === 'not_assessed'
        ? `<p>To get your score: ${data.missing_text.map(escape).join(' ')}</p>`
        : `<p>Your weakest part is <strong>${escape(PART[data.weakest])}</strong>.</p>`}
      <p><a class="btn btn-primary" href="${escape(step.href)}">${escape(step.label)}</a></p>
      <p class="muted">Tests count when they have ${escape(data.rules.test_questions)} or more questions at mixed difficulty; interviews when they have ${escape(data.rules.interview_questions)} or more questions and are completed.
        Job Ready needs ${escape(data.cutoffs.ready)} or more, with resume, tests and interviews each at ${escape(data.cutoffs.part)} or more.</p>`;
  }

  // ---------------------------------------------------------------- sharing
  const PLAN = { job: 'Job', higher_studies: 'Higher studies', own_venture: 'Own venture' };
  let state = null;

  function consentCard(m, again) {
    return `<div class="share-card">
      <h2>${again ? `${escape(m.institution)} has updated what it asks to see` : 'Share your progress with your institute?'}</h2>
      <p>${escape(m.institution)} would like to support your placement. If you agree, these people can see your progress:</p>
      <p class="share-who">Placement cell, Dean and your programme director</p>
      <div class="share-box"><p><strong>They will see:</strong> resume, academic details, test and interview scores, readiness level and placement status.</p>
        <p><strong>They will not see:</strong> your interview answers or the jobs you apply to outside campus drives.</p></div>
      <label class="share-agree"><input type="checkbox" id="share-agree"> <span>I agree to share this with my institute. I can withdraw at any time.</span></label>
      <button class="btn btn-primary" type="button" id="share-yes" disabled>Agree and continue</button>
      ${again ? '' : '<button class="btn" type="button" id="share-no">Not now</button>'}
      <p class="share-foot">You can use Job Hunting Agent either way.</p></div>`;
  }

  function academicsForm(data) {
    const a = data.membership.academics;
    const opts = (items, chosen) => '<option value=""></option>' + items.map((item) => `<option value="${item.id}"${String(item.id) === String(chosen) ? ' selected' : ''}>${escape(item.label)}</option>`).join('');
    const field = (name, label, value, extra) => `<label class="field"><span class="field-label">${label}</span><input name="${name}" value="${escape(value === null || value === undefined ? '' : value)}" autocomplete="off" ${extra || ''}></label>`;
    return `<form class="share-card share-section" id="academics" novalidate>
      <h3>Academic details</h3>
      <p class="muted">${data.membership.verified ? 'Confirmed by your college. Changing anything sends it back for confirmation.' : 'Your college confirms these before they are used for shortlists.'}</p>
      <div class="share-grid">
        ${field('roll_no', 'Roll number or student ID *', a.roll_no, 'maxlength="30" required')}
        <label class="field"><span class="field-label">Programme and specialisation *</span><select name="programme_id" required>${opts(data.programmes, a.programme_id)}</select></label>
        <label class="field"><span class="field-label">Batch *</span><select name="batch_id" required>${opts(data.batches, a.batch_id)}</select></label>
        ${field('cgpa', 'Current CGPA or percentage *', a.cgpa, 'inputmode="decimal" required')}
        <label class="field"><span class="field-label">Scale</span><select name="cgpa_scale">${[10, 4, 5, 100].map((value) => `<option value="${value}"${Number(a.cgpa_scale || 10) === value ? ' selected' : ''}>${value === 100 ? 'Percentage' : `Out of ${value}`}</option>`).join('')}</select></label>
        ${field('backlogs', 'Active backlogs', a.backlogs, 'inputmode="numeric"')}
        ${field('marks_10', 'Class 10 marks (%)', a.marks_10, 'inputmode="decimal"')}
        ${field('marks_12', 'Class 12 marks (%)', a.marks_12, 'inputmode="decimal"')}
        ${field('marks_graduation', 'Graduation marks (%)', a.marks_graduation, 'inputmode="decimal"')}
        ${field('work_months', 'Work experience (months)', a.work_months, 'inputmode="numeric"')}
        <label class="field"><span class="field-label">Plan after graduation *</span><select name="career_plan" required><option value=""></option>${data.plans.map((item) => `<option value="${item.key}"${a.career_plan === item.key ? ' selected' : ''}>${escape(item.name)}</option>`).join('')}</select></label>
      </div>
      <button class="btn btn-primary" type="submit">Save details</button></form>`;
  }

  function placement(data) {
    const accepted = data.offers.filter((offer) => offer.accepted && offer.joining_on);
    const outcome = data.outcome;
    const confirmed = outcome && outcome.confirmed_at;
    return `<div class="share-card share-section" id="placement">
      <h3>Placement status</h3>
      ${data.offers.length ? `<ul class="cx-notes">${data.offers.map((offer) => `<li><strong>${escape(offer.company)}</strong> ${escape(offer.role)}
        <small>${[offer.offered_on && `Offered ${day(offer.offered_on)}`, offer.fixed_pay !== null && `${money(offer.fixed_pay)} fixed`, offer.variable_pay && `${money(offer.variable_pay)} variable`,
          offer.accepted ? 'Accepted' : '', offer.status === 'confirmed' ? 'Confirmed by your college' : 'Waiting for confirmation'].filter(Boolean).map(escape).join(' · ')}</small></li>`).join('')}</ul>`
        : '<p class="muted">No offers recorded yet.</p>'}
      <form id="offer" class="share-grid" novalidate>
        <label class="field"><span class="field-label">Company *</span><input name="company" maxlength="80" required autocomplete="off"></label>
        <label class="field"><span class="field-label">Role</span><input name="role" maxlength="80" autocomplete="off"></label>
        <label class="field"><span class="field-label">Offer date</span><input type="date" name="offered_on"></label>
        <label class="field"><span class="field-label">Fixed pay a year (₹)</span><input name="fixed_pay" inputmode="numeric" autocomplete="off"></label>
        <label class="field"><span class="field-label">Variable pay a year (₹)</span><input name="variable_pay" inputmode="numeric" autocomplete="off"></label>
        <label class="field"><span class="field-label">Joining date</span><input type="date" name="joining_on"></label>
        <label class="check"><input type="checkbox" name="accepted"> <span>I accepted this offer</span></label>
        <label class="field"><span class="field-label">Offer or admission letter</span><input type="file" name="proof" accept=".pdf,.png,.jpg,.jpeg"></label>
        <div><button class="btn" type="submit">Add offer</button></div>
      </form>
      <form id="outcome" class="share-grid share-section" novalidate>
        <label class="field"><span class="field-label">My outcome this season</span><select name="outcome" ${confirmed ? 'disabled' : ''}><option value=""></option>
          ${data.outcomes.map((item) => `<option value="${item.key}"${outcome && outcome.outcome === item.key ? ' selected' : ''}>${escape(item.name)}</option>`).join('')}</select></label>
        <label class="field"><span class="field-label">Accepted offer</span><select name="offer_id" ${confirmed ? 'disabled' : ''}><option value=""></option>
          ${accepted.map((offer) => `<option value="${offer.id}"${outcome && outcome.offer_id === offer.id ? ' selected' : ''}>${escape(offer.company)}</option>`).join('')}</select></label>
        <div>${confirmed ? '<p class="muted">Confirmed by your college.</p>' : '<button class="btn" type="submit">Save outcome</button>'}</div>
      </form></div>`;
  }

  async function sharing() {
    const host = document.getElementById('share');
    state = await api('/api/student/sharing');
    const m = state.membership;
    if (!m) {
      host.innerHTML = '<div class="share-card"><h2>No college has invited you</h2><p>When your college\'s placement cell invites you, you can choose here whether to share your progress with them.</p></div>';
      return;
    }
    if (m.status === 'invited' || m.status === 'declined' || m.status === 'left') {
      host.innerHTML = (m.status === 'declined' ? `<p class="notice">You chose not to share with ${escape(m.institution)}. You can change your mind.</p>` : '')
        + (m.status === 'left' ? `<p class="notice">You stopped sharing with ${escape(m.institution)}. You can share again.</p>` : '')
        + consentCard(m, false);
      return;
    }
    host.innerHTML = (m.needs_new_consent ? consentCard(m, true) : '')
      + `<div class="share-card"><h2>You share your progress with ${escape(m.institution)}</h2>
          <p>Their placement cell, Dean and your programme director can see your ${m.needs_new_consent ? 'scores, readiness level and placement status (not your resume)' : 'resume, academic details, test and interview scores, readiness level and placement status'}.
            They cannot see your interview answers or the jobs you apply to outside campus drives.</p>
          <button class="btn btn-danger" type="button" id="share-stop">Stop sharing</button></div>`
      + academicsForm(state)
      + placement(state);
  }

  function setup() {
    const host = document.getElementById('share');
    if (!host) return;
    host.addEventListener('change', (event) => {
      if (event.target.id === 'share-agree') document.getElementById('share-yes').disabled = !event.target.checked;
    });
    host.addEventListener('click', async (event) => {
      const button = event.target.closest('button');
      if (!button || button.type === 'submit') return;
      try {
        if (button.id === 'share-yes') {
          button.disabled = true;
          const result = await api('/api/student/sharing', { method: 'POST', body: { agree: true } });
          toast('Thank you. You now share your progress with your college.', 'good');
          await sharing();
          if (result.next === 'academics') document.getElementById('academics').scrollIntoView({ behavior: 'smooth', block: 'start' });
        } else if (button.id === 'share-no') {
          await api('/api/student/sharing/decline', { method: 'POST' });
          location.href = '/';
        } else if (button.id === 'share-stop') {
          if (button.dataset.armed !== 'yes') { button.dataset.armed = 'yes'; button.textContent = 'Select again to stop sharing'; return; }
          await api('/api/student/sharing', { method: 'DELETE' });
          toast('You stopped sharing. Your college can no longer see your record.', 'good');
          await sharing();
        }
      } catch (error) { toast(error.message, 'bad'); button.disabled = false; }
    });
    host.addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      const button = form.querySelector('button[type="submit"]');
      if (button) button.disabled = true;
      try {
        if (form.id === 'academics') {
          await api('/api/student/academics', { method: 'PUT', body: Object.fromEntries(new FormData(form).entries()) });
          toast('Saved. Your college will confirm the details.', 'good');
        } else if (form.id === 'offer') {
          const payload = new FormData(form);
          payload.set('accepted', form.accepted.checked ? 'true' : '');
          if (!form.proof.files.length) payload.delete('proof');
          const response = await fetch('/api/student/offers', { method: 'POST', body: payload });
          const data = await window.UI.payloadOf(response);
          if (!response.ok) throw new Error(data.detail || 'Could not save.');
          toast('Offer saved. Your college will confirm it.', 'good');
        } else if (form.id === 'outcome') {
          await api('/api/student/outcome', { method: 'PUT', body: { outcome: form.outcome.value, offer_id: Number(form.offer_id.value || 0) } });
          toast('Saved. Your college will confirm it.', 'good');
        }
        await sharing();
      } catch (error) { toast(error.message, 'bad'); if (button) button.disabled = false; }
    });
    sharing().catch((error) => toast(error.message, 'bad'));
  }

  document.addEventListener('DOMContentLoaded', () => {
    setup();
    if (document.getElementById('ready')) readiness().catch((error) => toast(error.message, 'bad'));
  });
})();
