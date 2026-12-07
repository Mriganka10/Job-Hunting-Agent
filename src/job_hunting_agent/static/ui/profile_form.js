/*
 * Run & profile form helpers:
 *  1. After a resume is chosen, the user picks "Fill from my resume" (Name,
 *     Phone, Email and Skills are read from the file) or "Enter details myself".
 *  2. Target roles picker: default suggestions on focus, live suggestions while
 *     typing, chips for chosen roles. The hidden #target_roles textarea keeps
 *     the comma-separated value the server already expects.
 */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const escapeHtml = (value) => (window.UI && UI.escape ? UI.escape(value) : String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])));
  const form = $('agent-form');
  if (!form) return;

  // ------------------------------------------------------------ roles picker
  const hidden = $('target_roles');
  const input = $('role-input');
  const list = $('role-list');
  const chips = $('role-chips');
  const picker = $('role-picker');
  const MAX_ROLES = 8;
  let catalog = [];          // [{title, group}]
  let defaults = [];         // titles shown on an empty search
  let fromResume = [];       // titles inferred from the uploaded resume
  let selected = [];
  let options = [];          // currently rendered options
  let activeIndex = -1;

  function splitRoles(value) {
    return String(value || '').split(/[,\n;]+/).map((item) => item.replace(/\s+/g, ' ').trim()).filter(Boolean);
  }
  function sameRole(a, b) { return a.toLowerCase() === b.toLowerCase(); }
  function canonical(title) {
    const hit = catalog.find((item) => sameRole(item.title, title));
    return hit ? hit.title : title;
  }
  function syncHidden() {
    hidden.value = selected.join(', ');
    hidden.dispatchEvent(new Event('input', { bubbles: true }));
    if (selected.length) {
      hidden.removeAttribute('aria-invalid');
      const note = $('err-target_roles');
      if (note) note.remove();
      picker.classList.remove('invalid');
    }
  }
  function renderChips() {
    chips.innerHTML = selected.map((role, index) => `<li class="role-chip"><span>${escapeHtml(role)}</span><button type="button" data-remove="${index}" aria-label="Remove ${escapeHtml(role)}">&times;</button></li>`).join('');
    input.placeholder = selected.length ? (selected.length >= MAX_ROLES ? 'Role limit reached' : 'Add another role') : 'Search roles, for example Data Analyst';
    input.disabled = selected.length >= MAX_ROLES;
  }
  function addRole(value) {
    const role = canonical(String(value || '').replace(/\s+/g, ' ').trim().slice(0, 80));
    if (!role || selected.length >= MAX_ROLES || selected.some((item) => sameRole(item, role))) return false;
    selected.push(role);
    renderChips();
    syncHidden();
    return true;
  }
  function removeRole(index) {
    selected.splice(index, 1);
    renderChips();
    syncHidden();
    input.focus();
  }

  // Lower score = better match.
  function score(title, query) {
    const t = title.toLowerCase();
    if (t === query) return 0;
    if (t.startsWith(query)) return 1;
    const words = t.split(/[\s/().-]+/).filter(Boolean);
    if (words.some((word) => word.startsWith(query))) return 2;
    if (t.includes(query)) return 3;
    const parts = query.split(/\s+/).filter(Boolean);
    if (parts.length > 1 && parts.every((part) => words.some((word) => word.startsWith(part)))) return 4;
    const initials = words.map((word) => word[0]).join('');
    if (query.length >= 2 && !query.includes(' ') && initials.startsWith(query)) return 5;
    return -1;
  }
  function highlight(title, query) {
    if (!query) return escapeHtml(title);
    const index = title.toLowerCase().indexOf(query);
    if (index < 0) return escapeHtml(title);
    return `${escapeHtml(title.slice(0, index))}<mark>${escapeHtml(title.slice(index, index + query.length))}</mark>${escapeHtml(title.slice(index + query.length))}`;
  }
  function available(title) { return !selected.some((item) => sameRole(item, title)); }
  function buildOptions(rawQuery) {
    const query = rawQuery.trim().toLowerCase();
    if (!query) {
      const resume = fromResume.filter(available).map((title) => ({ title, group: 'From your resume' }));
      const popular = defaults.filter((title) => available(title) && !fromResume.some((r) => sameRole(r, title))).map((title) => ({ title, group: 'Popular roles' }));
      return [...resume, ...popular].slice(0, 14);
    }
    const ranked = catalog
      .filter((item) => available(item.title))
      .map((item) => ({ ...item, rank: score(item.title, query), boost: fromResume.some((r) => sameRole(r, item.title)) ? -0.5 : 0 }))
      .filter((item) => item.rank >= 0)
      .sort((a, b) => (a.rank + a.boost) - (b.rank + b.boost) || a.title.length - b.title.length || a.title.localeCompare(b.title))
      .slice(0, 8)
      .map((item) => ({ title: item.title, group: '' }));
    const typed = rawQuery.trim().replace(/\s+/g, ' ');
    if (typed.length >= 2 && !ranked.some((item) => sameRole(item.title, typed)) && available(typed)) {
      ranked.push({ title: typed, group: '', custom: true });
    }
    return ranked;
  }
  function renderList() {
    const query = input.value.trim().toLowerCase();
    options = buildOptions(input.value);
    if (!options.length || input.disabled) { closeList(); return; }
    let lastGroup = null;
    list.innerHTML = options.map((option, index) => {
      const header = option.group && option.group !== lastGroup ? `<li class="role-group" role="presentation">${escapeHtml(option.group)}</li>` : '';
      lastGroup = option.group;
      const label = option.custom ? `Add “${escapeHtml(option.title)}”` : highlight(option.title, query);
      return `${header}<li class="role-option${option.custom ? ' custom' : ''}" role="option" id="role-opt-${index}" data-index="${index}" aria-selected="${index === activeIndex}">${label}</li>`;
    }).join('');
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    updateActive();
  }
  function closeList() {
    list.hidden = true;
    activeIndex = -1;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  }
  function updateActive() {
    list.querySelectorAll('.role-option').forEach((node) => {
      const on = Number(node.dataset.index) === activeIndex;
      node.setAttribute('aria-selected', String(on));
      if (on) node.scrollIntoView({ block: 'nearest' });
    });
    if (activeIndex >= 0) input.setAttribute('aria-activedescendant', `role-opt-${activeIndex}`);
    else input.removeAttribute('aria-activedescendant');
  }
  function choose(index) {
    const option = options[index];
    if (!option) return;
    addRole(option.title);
    input.value = '';
    activeIndex = -1;
    renderList();
    input.focus();
  }
  // Text typed but not yet added (for example the user clicks Run straight away).
  function commitPending() {
    splitRoles(input.value).forEach(addRole);
    input.value = '';
    closeList();
  }

  input.addEventListener('focus', renderList);
  input.addEventListener('input', () => {
    if (/[,;\n]/.test(input.value)) {
      const parts = input.value.split(/[,;\n]/);
      const rest = parts.pop();
      parts.forEach(addRole);
      input.value = rest.trimStart();
    }
    activeIndex = -1;
    renderList();
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (list.hidden) renderList();
      activeIndex = Math.min(options.length - 1, activeIndex + 1);
      updateActive();
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      activeIndex = Math.max(0, activeIndex - 1);
      updateActive();
    } else if (event.key === 'Enter') {
      if (!input.value.trim() && activeIndex < 0) return;
      event.preventDefault();  // Enter adds a role; it never submits the form.
      if (activeIndex >= 0) choose(activeIndex);
      else { commitPending(); renderList(); }
    } else if (event.key === 'Escape') {
      closeList();
    } else if (event.key === 'Backspace' && !input.value && selected.length) {
      removeRole(selected.length - 1);
    } else if (event.key === 'Tab' && input.value.trim()) {
      commitPending();
    }
  });
  input.addEventListener('blur', () => setTimeout(() => {
    if (document.activeElement !== input) { commitPending(); }
  }, 120));
  // mousedown (not click) so the input does not lose focus before the choice.
  list.addEventListener('mousedown', (event) => {
    const node = event.target.closest('.role-option');
    if (!node) return;
    event.preventDefault();
    choose(Number(node.dataset.index));
  });
  chips.addEventListener('click', (event) => {
    const button = event.target.closest('[data-remove]');
    if (button) removeRole(Number(button.dataset.remove));
  });
  picker.addEventListener('mousedown', (event) => {
    if (event.target === picker || event.target === chips) { event.preventDefault(); input.focus(); }
  });
  $('role-toggle').addEventListener('mousedown', (event) => {
    event.preventDefault();
    if (list.hidden) { input.focus(); renderList(); } else closeList();
  });
  document.addEventListener('mousedown', (event) => {
    if (!$('role-field').contains(event.target)) closeList();
  });

  selected = [];
  splitRoles(hidden.value).forEach((role) => {
    if (!selected.some((item) => sameRole(item, role)) && selected.length < MAX_ROLES) selected.push(role);
  });
  renderChips();
  fetch('/api/roles', { credentials: 'same-origin' })
    .then((response) => (response.ok ? response.json() : null))
    .then((payload) => {
      if (!payload) return;
      catalog = payload.roles || [];
      defaults = payload.defaults || [];
      selected = selected.map(canonical);
      renderChips();
      syncHidden();
      if (document.activeElement === input) renderList();
    })
    .catch(() => { /* Typing a role still works without suggestions. */ });

  // ------------------------------------------------- fill from resume / manual
  const resumeInput = $('resume');
  const choice = $('fill-choice');
  const status = $('fill-status');
  const autoButton = $('fill-auto');
  const manualButton = $('fill-manual');
  const FIELDS = { name: 'name', email: 'email', phone: 'phone', skills: 'skills' };

  function setStatus(html, kind) {
    status.innerHTML = html;
    status.className = `fill-status${kind ? ` ${kind}` : ''}`;
  }
  function press(button) {
    [autoButton, manualButton].forEach((node) => node.setAttribute('aria-pressed', String(node === button)));
  }
  function markFilled(el) {
    el.classList.add('autofilled');
    el.removeAttribute('aria-invalid');
    const note = $(`err-${el.id}`);
    if (note) note.remove();
  }
  ['name', 'email', 'phone', 'skills'].forEach((id) => {
    const el = $(id);
    if (el) el.addEventListener('input', () => el.classList.remove('autofilled'));
  });

  resumeInput.addEventListener('change', () => {
    const file = resumeInput.files && resumeInput.files[0];
    choice.hidden = !file;
    press(null);
    setStatus('', '');
    if (file) choice.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  });

  manualButton.addEventListener('click', () => {
    press(manualButton);
    ['name', 'email', 'phone', 'skills'].forEach((id) => $(id).classList.remove('autofilled'));
    setStatus('Enter your name, phone, email and skills below.', '');
    $('name').focus();
  });

  autoButton.addEventListener('click', async () => {
    const file = resumeInput.files && resumeInput.files[0];
    if (!file) return;
    press(autoButton);
    autoButton.disabled = true;
    manualButton.disabled = true;
    setStatus('Reading your resume…', '');
    try {
      const data = new FormData();
      data.append('resume', file);
      const response = await fetch('/api/resume/extract', { method: 'POST', body: data, credentials: 'same-origin' });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || 'We couldn\'t read this resume.');
      const filled = [];
      if (payload.name) { $(FIELDS.name).value = payload.name; markFilled($(FIELDS.name)); filled.push('name'); }
      if (payload.email) { $(FIELDS.email).value = payload.email; markFilled($(FIELDS.email)); filled.push('email'); }
      if (payload.phone) { $(FIELDS.phone).value = payload.phone; markFilled($(FIELDS.phone)); filled.push('phone'); }
      if ((payload.skills || []).length) {
        $(FIELDS.skills).value = payload.skills.join(', ');
        markFilled($(FIELDS.skills));
        filled.push(`${payload.skills.length} skill${payload.skills.length === 1 ? '' : 's'}`);
      }
      fromResume = (payload.roles || []).map(canonical);
      const missing = (payload.missing || []).map((item) => item.toLowerCase());
      let message = filled.length
        ? `Filled from your resume: ${escapeHtml(filled.join(', '))}. Please check them before you run.`
        : 'We couldn\'t find these details in your resume.';
      if (missing.length) message += ` <strong>Please type your ${escapeHtml(missing.join(', '))}.</strong>`;
      if (fromResume.length) message += ` Suggested roles from your resume are at the top of the Target roles list.`;
      setStatus(message, missing.length ? 'warn' : 'good');
      const firstMissing = (payload.missing || [])[0];
      if (firstMissing) $(firstMissing.toLowerCase()).focus();
    } catch (error) {
      setStatus(`${escapeHtml(error.message)} You can enter your details yourself.`, 'warn');
      press(manualButton);
    } finally {
      autoButton.disabled = false;
      manualButton.disabled = false;
    }
  });

  window.ProfileForm = { commitPendingRole: commitPending, rolePicker: picker, roleInput: input };
})();
