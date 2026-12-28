/*
 * Job description view (#jd): one pasted or uploaded description gives the
 * matching and missing skills, likely interview questions, a mock test and a
 * mock interview for that role, and a resume tailored to it.
 */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const form = $('jd-form');
  if (!form) return;
  const esc = (value) => UI.escape(value);
  let items = [];
  let pollTimer = null;
  let loaded = false;

  function chips(list, kind) {
    if (!list || !list.length) return '<span class="faint">None found</span>';
    return list.map((skill) => `<span class="chip ${kind}">${esc(skill)}</span>`).join('');
  }

  function resumeActions(item) {
    const resume = item.resume || {};
    if (resume.status === 'ready') {
      return `<a class="btn btn-primary" href="/api/job-descriptions/${item.id}/resume.pdf">Download resume (PDF)</a>`
        + `<a class="btn btn-quiet" href="/api/job-descriptions/${item.id}/resume.docx">Word</a>`;
    }
    if (resume.status === 'preparing') return '<span class="badge">Preparing your tailored resume…</span>';
    const retry = resume.status === 'failed' ? `<span class="fill-status warn">${esc(resume.error || 'Could not build the resume.')}</span>` : '';
    return `<button class="btn btn-primary" type="button" data-jd-resume="${item.id}">Prepare tailored resume</button>${retry}`;
  }

  function card(item, open) {
    const analysis = item.analysis || {};
    const heading = [item.title || 'Role not named', item.company].filter(Boolean).join(' · ');
    const added = new Date(item.created_at).toLocaleDateString(UI.locale, { day: 'numeric', month: 'short', year: 'numeric' });
    const job = encodeURIComponent(item.job_id);
    const summary = analysis.required_count
      ? `${analysis.matched.length} of ${analysis.required_count} skills on your resume`
      : 'No specific skills named in this description';
    const questions = (item.questions || []).map((question) => `<li>${esc(question)}</li>`).join('');
    return `<details class="panel jd-card"${open ? ' open' : ''} data-jd="${item.id}">
      <summary><span class="jd-head"><b>${esc(heading)}${item.shared_by ? ` <span class="badge info">Shared by ${esc(item.shared_by)}</span>` : ''}</b><span class="faint">${esc(summary)} · Added ${esc(added)}${item.file_name ? ` · ${esc(item.file_name)}` : ''}</span></span></summary>
      <div class="jd-body">
        <section><h4>Skills you have</h4><div class="chips">${chips(analysis.matched, 'good')}</div></section>
        <section><h4>Skills to add or learn</h4><div class="chips">${chips(analysis.missing, 'gap')}</div>
          ${analysis.missing && analysis.missing.length ? '<p class="faint">Add a skill to your resume only if you have used it. The tailored resume never adds skills you have not shown.</p>' : ''}</section>
        <section><h4>Likely interview questions</h4><ol class="jd-questions">${questions}</ol></section>
        <section><h4>Practise and apply</h4><div class="btn-row">
          ${resumeActions(item)}
          <a class="btn btn-quiet" href="/mock-test?job=${job}">Mock test for this role</a>
          <a class="btn btn-quiet" href="/mock-interview?job=${job}">Mock interview for this role</a>
          <button class="btn btn-quiet" type="button" data-cover-letter="${esc(item.job_id)}" data-title="${esc(item.title || '')}" data-company="${esc(item.company || '')}">Cover letter</button>
          ${item.company ? `<button class="btn btn-quiet" type="button" data-company-research="${esc(item.job_id)}" data-company="${esc(item.company)}">Company research</button>` : ''}
          <button class="btn btn-quiet danger" type="button" data-jd-delete="${item.id}">Delete</button>
        </div></section>
      </div>
    </details>`;
  }

  function render(openId) {
    const host = $('jd-list');
    if (!items.length) { host.innerHTML = ''; return; }
    host.innerHTML = `<h3 class="jd-list-title">Your job descriptions</h3>${items.map((item, index) => card(item, openId ? item.id === openId : index === 0)).join('')}`;
    const waiting = items.some((item) => (item.resume || {}).status === 'preparing');
    clearTimeout(pollTimer);
    if (waiting) pollTimer = setTimeout(load, 4000);
  }

  async function load(openId) {
    try {
      const data = await UI.api('/api/job-descriptions');
      const opened = openId || Number((document.querySelector('.jd-card[open]') || {}).dataset?.jd || 0) || undefined;
      items = data.items || [];
      render(opened);
    } catch (error) {
      $('jd-error').textContent = error.message;
    }
  }

  $('jd-file').addEventListener('change', () => {
    const file = $('jd-file').files[0];
    $('jd-file-name').textContent = file ? file.name : '';
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    $('jd-error').textContent = '';
    const file = $('jd-file').files[0];
    const text = $('jd-text').value.trim();
    if (!file && text.length < 80) {
      $('jd-error').textContent = 'Paste the full job description, or upload it as a PDF or Word file.';
      return;
    }
    const body = new FormData();
    body.append('company', $('jd-company').value);
    body.append('title', $('jd-title').value);
    body.append('text', text);
    if (file) body.append('file', file);
    const button = $('jd-submit');
    button.disabled = true;
    button.textContent = 'Reading the description…';
    try {
      const item = await UI.api('/api/job-descriptions', { method: 'POST', body });
      form.reset();
      $('jd-file-name').textContent = '';
      await load(item.id);
      $('jd-list').scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (error) {
      $('jd-error').textContent = error.message;
    } finally {
      button.disabled = false;
      button.textContent = 'Prepare for this job';
    }
  });

  $('jd-list').addEventListener('click', async (event) => {
    const prepare = event.target.closest('[data-jd-resume]');
    const remove = event.target.closest('[data-jd-delete]');
    try {
      if (prepare) {
        prepare.disabled = true;
        await UI.api(`/api/job-descriptions/${prepare.dataset.jdResume}/resume`, { method: 'POST' });
        await load(Number(prepare.dataset.jdResume));
      } else if (remove) {
        await UI.api(`/api/job-descriptions/${remove.dataset.jdDelete}`, { method: 'DELETE' });
        await load();
      }
    } catch (error) {
      UI.toast(error.message, 'bad');
      if (prepare) prepare.disabled = false;
    }
  });

  function maybeLoad() {
    if (!loaded && (location.hash === '#jd')) { loaded = true; load(); }
  }
  window.addEventListener('hashchange', maybeLoad);
  maybeLoad();
}());
