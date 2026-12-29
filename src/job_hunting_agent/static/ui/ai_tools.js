/* Shared by several pages: permission for AI features, cover letters and company research.
   Buttons opt in with data attributes:
     data-cover-letter="<job id>"  data-company-research="<job id>"  (optional data-run-id, data-title, data-company)
   Pages with #ai-consent-slot show the consent notice (data-ai-consent="notice") or the full setting ("full"). */
(function () {
  'use strict';
  if (!window.UI) return;
  const { escape, api, toast } = window.UI;
  let consent = null;

  async function consentState(force) {
    if (!consent || force) {
      try { consent = await api('/api/ai-consent'); } catch (error) { consent = { given: false, available: false }; }
    }
    return consent;
  }
  async function setConsent(given) {
    consent = { ...(consent || {}), ...(await api('/api/ai-consent', { method: 'POST', body: { given } })) };
    renderConsentSlot();
    return consent;
  }
  const PRIVACY_LINK = '<a class="faint" href="/privacy">How we use your data</a>';

  async function renderConsentSlot() {
    const slot = document.getElementById('ai-consent-slot');
    if (!slot) return;
    const state = await consentState();
    if (!state.available) { slot.innerHTML = slot.dataset.aiConsent === 'full' ? '<p class="muted">Not available on this site yet.</p>' : ''; return; }
    if (slot.dataset.aiConsent === 'full') {
      slot.innerHTML = `<label class="check"><input type="checkbox" id="ai-consent-toggle" ${state.given ? 'checked' : ''}> <span>Write cover letters and review my practice for me</span></label>`;
      slot.querySelector('#ai-consent-toggle').addEventListener('change', async (event) => {
        try { await setConsent(event.target.checked); toast(event.target.checked ? 'Turned on.' : 'Turned off.', 'good'); }
        catch (error) { toast(error.message, 'bad'); }
      });
      return;
    }
    // Other pages ask at the moment the student uses a feature, not with a banner.
    slot.innerHTML = '';
  }

  // The student's click on the feature's own button is the permission.
  function consentBlock(host, onAllowed, label) {
    host.innerHTML = `<div class="btn-row"><button class="btn btn-primary btn-sm" type="button" data-ai-allow-here>${escape(label || 'Continue')}</button>${PRIVACY_LINK}</div>`;
    host.querySelector('[data-ai-allow-here]').addEventListener('click', async () => {
      try { await setConsent(true); host.innerHTML = ''; onAllowed(); } catch (error) { toast(error.message, 'bad'); }
    });
  }
  window.JHA_AI = { consentState, setConsent, consentBlock };

  // ------------------------------------------------------------------ dialog shell
  function dialog(title) {
    let node = document.getElementById('ai-dialog');
    if (!node) {
      node = document.createElement('dialog');
      node.id = 'ai-dialog';
      node.className = 'drawer ai-dialog';
      node.setAttribute('aria-labelledby', 'ai-dialog-title');
      node.innerHTML = '<div class="drawer-head"><h2 id="ai-dialog-title" style="font-size:19px"></h2><button class="btn btn-icon btn-quiet" type="button" data-ai-close aria-label="Close">×</button></div><div class="drawer-body" id="ai-dialog-body"></div>';
      document.body.appendChild(node);
      node.querySelector('[data-ai-close]').addEventListener('click', () => node.close());
    }
    node.querySelector('#ai-dialog-title').textContent = title;
    if (!node.open) node.showModal();
    return node.querySelector('#ai-dialog-body');
  }
  const list = (items) => (items && items.length ? `<ul class="ai-list">${items.map((item) => `<li>${escape(item)}</li>`).join('')}</ul>` : '<p class="faint">Not found.</p>');

  // ------------------------------------------------------------------ company research
  async function openResearch(button, refresh) {
    const body = dialog(`Company research: ${button.dataset.company || 'company'}`);
    body.innerHTML = '<div class="skeleton" style="height:180px"></div><p class="muted">Searching the web. This can take up to a minute the first time.</p>';
    const params = new URLSearchParams({ job_id: button.dataset.companyResearch });
    if (button.dataset.runId) params.set('run_id', button.dataset.runId);
    if (refresh) params.set('refresh', 'true');
    try {
      const data = await api(`/api/company-research?${params}`);
      const r = data.research;
      const when = data.fetched_at ? new Date(data.fetched_at * 1000).toLocaleDateString(window.UI.locale || undefined) : '';
      body.innerHTML = `
        <p>${escape(r.summary)}</p>
        <h3>Recent news</h3>${list(r.recent_news)}
        <h3>Funding</h3><p>${escape(r.funding || 'Not found')}</p>
        <h3>Products and services</h3>${list(r.products)}
        <h3>Leadership</h3>${list(r.leadership)}
        <h3>Hiring trends</h3>${list(r.hiring_trends)}
        <h3>Talking points for your letter or interview</h3>${list(r.talking_points)}
        ${data.sources && data.sources.length ? `<h3>Sources</h3><ul class="ai-list">${data.sources.map((url) => `<li><a href="${escape(url)}" target="_blank" rel="noreferrer">${escape(url.replace(/^https?:\/\//, '').slice(0, 70))}</a></li>`).join('')}</ul>` : ''}
        <p class="faint">${when ? `${escape(when)}. ` : ''}Check key facts on the company's website.</p>
        <div class="btn-row"><button class="btn btn-sm" type="button" data-research-refresh>Search again</button></div>`;
      body.querySelector('[data-research-refresh]').addEventListener('click', () => openResearch(button, true));
    } catch (error) { body.innerHTML = `<p class="muted">${escape(error.message)}</p>`; }
  }

  // ------------------------------------------------------------------ cover letters
  const MATCH = { strong: ['Strong', 'good'], partial: ['Partial', 'warn'], none: ['Not shown', 'bad'] };
  function letterForm(saved, state) {
    const notes = saved?.candidate_notes || '';
    return `
      <form class="ai-form" id="cl-form" novalidate autocomplete="off">
        <div class="btn-row"><button class="btn btn-primary" type="submit" id="cl-submit">${saved ? 'Write again' : 'Write my cover letter'}</button>${state.given ? '' : PRIVACY_LINK}<span class="fill-status warn" id="cl-error" role="alert"></span></div>
        <details class="ai-options"><summary>Options</summary>
          <div class="ai-grid">
            <label class="field"><span class="field-label">Tone</span><select id="cl-tone"><option value="formal">Formal</option><option value="friendly">Friendly</option></select></label>
            <label class="field"><span class="field-label">Language</span><input id="cl-language" value="${escape(saved?.language || 'English')}" maxlength="30"></label>
            <label class="field"><span class="field-label">Hiring manager</span><input id="cl-manager" value="${escape(saved?.hiring_manager || '')}" maxlength="80" placeholder="Name, if you know it"></label>
          </div>
          <label class="field"><span class="field-label">Your notes</span><textarea id="cl-notes" rows="3" maxlength="3000" placeholder="Anything the letter should mention that is not in your CV">${escape(notes)}</textarea></label>
          <label class="field"><span class="field-label">About the company</span><textarea id="cl-company" rows="2" maxlength="3000">${escape(saved?.company_notes || '')}</textarea></label>
          ${state.company_research ? '<label class="check"><input type="checkbox" id="cl-research" checked> <span>Add facts about the company</span></label>' : ''}
        </details>
      </form>
      <div id="cl-result"></div>`;
  }
  function letterResult(data) {
    return `
      <label class="field"><span class="field-label">Subject line</span><input id="cl-subject" value="${escape(data.subject_line)}"></label>
      <label class="field"><span class="field-label">Your letter</span> <span class="field-hint">${escape(data.word_count)} words</span><textarea id="cl-letter" rows="16">${escape(data.cover_letter)}</textarea></label>
      <div class="btn-row"><button class="btn btn-sm" type="button" data-cl-copy>Copy</button><button class="btn btn-sm btn-primary" type="button" data-cl-download="pdf">Download PDF</button><button class="btn btn-sm" type="button" data-cl-download="docx">Download Word</button></div>
      ${data.checks.length ? `<div class="notice warn"><span><strong>Check before sending</strong>${list(data.checks)}</span></div>` : ''}
      <details class="ai-options"><summary>How your CV matches this job</summary>
      <div class="table-wrap"><table><thead><tr><th>Requirement</th><th>Your evidence</th><th>Match</th></tr></thead><tbody>${data.requirements.map((item) => `<tr><td>${escape(item.requirement)}</td><td class="faint">${escape(item.evidence || '-')}</td><td><span class="badge ${MATCH[item.match][1]}">${MATCH[item.match][0]}</span></td></tr>`).join('')}</tbody></table></div>
      ${data.gaps.length ? `<h3>Gaps</h3>${list(data.gaps)}` : ''}
      ${data.questions.length ? `<h3>Answer these to make the letter stronger</h3>
        <div id="cl-questions">${data.questions.map((question, index) => `<label class="field"><span class="field-label">${escape(question)}</span><input data-cl-answer="${index}" data-question="${escape(question)}"></label>`).join('')}</div>
        <div class="btn-row"><button class="btn btn-sm btn-primary" type="button" data-cl-answers>Add my answers and rewrite</button></div>` : ''}
      </details>`;
  }
  async function openCoverLetter(button) {
    const title = [button.dataset.title, button.dataset.company].filter(Boolean).join(' at ');
    const body = dialog(`Cover letter${title ? `: ${title}` : ''}`);
    body.innerHTML = '<div class="skeleton" style="height:160px"></div>';
    const jobId = button.dataset.coverLetter;
    let saved = null;
    let state = await consentState(true);
    try { saved = (await api(`/api/cover-letters?job_id=${encodeURIComponent(jobId)}`)).letter; } catch (error) { /* first letter */ }
    if (!state.available) { body.innerHTML = '<p class="muted">Cover letters are not available yet.</p>'; return; }
    body.innerHTML = letterForm(saved, state);
    if (saved) { body.querySelector('#cl-tone').value = saved.tone || 'formal'; body.querySelector('#cl-result').innerHTML = letterResult(saved); }
    const write = async () => {
      const error = body.querySelector('#cl-error');
      const submit = body.querySelector('#cl-submit');
      error.textContent = '';
      submit.disabled = true;
      submit.textContent = 'Writing…';
      try {
        // Pressing "Write my cover letter" is the student's permission for this feature.
        if (!consent?.given) await setConsent(true);
        body.querySelector('#cl-form .btn-row a.faint')?.remove();
        const data = await api('/api/cover-letters', { method: 'POST', body: {
          job_id: jobId, run_id: button.dataset.runId ? Number(button.dataset.runId) : null,
          tone: body.querySelector('#cl-tone').value, language: body.querySelector('#cl-language').value,
          hiring_manager: body.querySelector('#cl-manager').value, candidate_notes: body.querySelector('#cl-notes').value,
          company_notes: body.querySelector('#cl-company').value, use_company_research: !!body.querySelector('#cl-research')?.checked } });
        body.querySelector('#cl-result').innerHTML = letterResult(data);
        saved = data;
      } catch (failure) {
        error.textContent = failure.message;
      } finally { submit.disabled = false; submit.textContent = 'Write again'; }
    };
    body.querySelector('#cl-form').addEventListener('submit', (event) => { event.preventDefault(); write(); });
    body.querySelector('#cl-result').addEventListener('click', async (event) => {
      const letter = body.querySelector('#cl-letter');
      if (event.target.closest('[data-cl-copy]')) {
        try { await navigator.clipboard.writeText(`${body.querySelector('#cl-subject').value}\n\n${letter.value}`); toast('Copied.', 'good'); }
        catch (error) { letter.select(); toast('Press Ctrl+C to copy.', 'warn'); }
      } else if (event.target.closest('[data-cl-download]')) {
        const format = event.target.closest('[data-cl-download]').dataset.clDownload || 'docx';
        try {
          const response = await fetch('/api/cover-letters/download', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: letter.value, company: saved?.company || button.dataset.company || '', job_id: jobId, format }) });
          if (!response.ok) throw new Error('Could not create the file.');
          const url = URL.createObjectURL(await response.blob());
          const link = Object.assign(document.createElement('a'), { href: url, download: `cover-letter.${format}` });
          document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
        } catch (error) { toast(error.message, 'bad'); }
      } else if (event.target.closest('[data-cl-answers]')) {
        const answers = [...body.querySelectorAll('[data-cl-answer]')].filter((input) => input.value.trim())
          .map((input) => `${input.dataset.question} ${input.value.trim()}`);
        if (!answers.length) { toast('Answer at least one question.', 'warn'); return; }
        const notes = body.querySelector('#cl-notes');
        notes.value = [notes.value.trim(), ...answers].filter(Boolean).join('\n');
        write();
      }
    });
    if (!saved && state.given) write();
  }

  // ------------------------------------------------------------------ cover letter files on a job card
  async function downloadLetterFile(button) {
    const label = button.textContent;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = 'Preparing…';
    try {
      const state = await consentState();
      if (!state.available) throw new Error('Cover letters are not available yet.');
      // Asking for the file is the student's permission for this feature.
      if (!state.given) await setConsent(true);
      const params = new URLSearchParams({ job_id: button.dataset.job, format: button.dataset.clFile });
      if (button.dataset.runId) params.set('run_id', button.dataset.runId);
      const response = await fetch(`/api/cover-letters/file?${params}`, { credentials: 'same-origin' });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'Could not create the cover letter.');
      }
      const disposition = response.headers.get('Content-Disposition') || '';
      const name = (disposition.match(/filename="([^"]+)"/) || [])[1] || `cover-letter.${button.dataset.clFile}`;
      const url = URL.createObjectURL(await response.blob());
      const link = Object.assign(document.createElement('a'), { href: url, download: name });
      document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
    } catch (error) { toast(error.message, 'bad'); }
    finally { button.disabled = false; button.removeAttribute('aria-busy'); button.textContent = label; }
  }

  document.addEventListener('click', (event) => {
    const file = event.target.closest('[data-cl-file]');
    if (file) { event.preventDefault(); downloadLetterFile(file); return; }
    const letter = event.target.closest('[data-cover-letter]');
    if (letter) { event.preventDefault(); openCoverLetter(letter); return; }
    const research = event.target.closest('[data-company-research]');
    if (research) { event.preventDefault(); openResearch(research, false); }
  });

  renderConsentSlot();
})();
