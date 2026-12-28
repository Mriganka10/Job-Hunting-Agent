/*
 * Run & profile form:
 *  1. Target roles and Locations pickers: suggestions while typing, chips for
 *     the chosen values. Hidden textareas (#target_roles, #locations) keep the
 *     comma-separated values the server expects.
 *  2. "Fill from my resume": every field the resume shows is replaced with the
 *     resume's value. When the resume belongs to someone else (a different
 *     email or name), fields it does not show are cleared, so nothing from the
 *     previous person stays in the form.
 */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const escapeHtml = (value) => (window.UI && UI.escape ? UI.escape(value) : String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])));
  const form = $('agent-form');
  if (!form) return;

  const norm = (value) => String(value || '').replace(/\s+/g, ' ').trim();
  const same = (a, b) => norm(a).toLowerCase() === norm(b).toLowerCase();

  // Lower score = better match. -1 = no match.
  function score(text, query) {
    const t = text.toLowerCase();
    if (t === query) return 0;
    if (t.startsWith(query)) return 1;
    const words = t.split(/[\s/(),.-]+/).filter(Boolean);
    if (words.some((word) => word.startsWith(query))) return 2;
    if (t.includes(query)) return 3;
    const parts = query.split(/\s+/).filter(Boolean);
    if (parts.length > 1 && parts.every((part) => words.some((word) => word.startsWith(part)))) return 4;
    const initials = words.map((word) => word[0]).join('');
    if (query.length >= 2 && !query.includes(' ') && initials.startsWith(query)) return 5;
    return -1;
  }
  function highlight(text, query) {
    if (!query) return escapeHtml(text);
    const index = text.toLowerCase().indexOf(query);
    if (index < 0) return escapeHtml(text);
    return `${escapeHtml(text.slice(0, index))}<mark>${escapeHtml(text.slice(index, index + query.length))}</mark>${escapeHtml(text.slice(index + query.length))}`;
  }

  /*
   * A combobox with chips.
   *   items():            [{value, label, group, rank?}] for an empty query
   *   search(query):      [{value, label}] ranked
   *   labelOf(value):     chip text for a stored value
   *   canonical(text):    stored value for typed text
   */
  function chipPicker(opts) {
    const hidden = $(opts.hidden);
    const input = $(opts.input);
    const list = $(opts.list);
    const chips = $(opts.chips);
    const picker = $(opts.picker);
    const field = $(opts.field);
    let selected = [];
    let options = [];
    let activeIndex = -1;

    function split(value) {
      return String(value || '').split(opts.separator || /[,\n;]+/).map(norm).filter(Boolean);
    }
    function sync() {
      hidden.value = selected.join(', ');
      hidden.dispatchEvent(new Event('input', { bubbles: true }));
      if (selected.length) {
        hidden.removeAttribute('aria-invalid');
        const note = $(`err-${hidden.id}`);
        if (note) note.remove();
        picker.classList.remove('invalid');
      }
    }
    function render() {
      chips.innerHTML = selected.map((value, index) => {
        const label = opts.labelOf(value);
        return `<li class="chip-item"><span>${escapeHtml(label)}</span><button type="button" data-remove="${index}" aria-label="Remove ${escapeHtml(label)}">&times;</button></li>`;
      }).join('');
      const full = selected.length >= opts.max;
      input.placeholder = selected.length ? (full ? opts.fullText : opts.moreText) : opts.emptyText;
      input.disabled = full;
      picker.classList.toggle('has-items', selected.length > 0);
    }
    function add(value) {
      const stored = opts.canonical(norm(value).slice(0, 80));
      if (!stored || selected.length >= opts.max || selected.some((item) => same(item, stored))) return false;
      selected.push(stored);
      render();
      sync();
      return true;
    }
    function removeAt(index) {
      selected.splice(index, 1);
      render();
      sync();
      input.focus();
    }
    function setAll(values) {
      selected = [];
      values.forEach((value) => {
        const stored = opts.canonical(norm(value));
        if (stored && !selected.some((item) => same(item, stored)) && selected.length < opts.max) selected.push(stored);
      });
      render();
      sync();
    }
    function available(value) { return !selected.some((item) => same(item, value)); }
    function build(raw) {
      const query = norm(raw).toLowerCase();
      if (!query) {
        const list = opts.items().filter((item) => item.action || available(item.value));
        // Action rows ("Other: type a role…") always stay at the end.
        return [...list.filter((item) => !item.action).slice(0, 14), ...list.filter((item) => item.action)];
      }
      const ranked = opts.search(query).filter((item) => available(item.value)).slice(0, 10);
      const typed = norm(raw);
      if (typed.length >= 2 && opts.allowCustom !== false && !ranked.some((item) => same(item.label, typed) || same(item.value, typed)) && available(typed)) {
        ranked.push({ value: typed, label: typed, custom: true });
      }
      return ranked;
    }
    function open() {
      const query = norm(input.value).toLowerCase();
      options = build(input.value);
      if (!options.length || input.disabled) { close(); return; }
      let lastGroup = null;
      list.innerHTML = options.map((option, index) => {
        const header = option.group && option.group !== lastGroup ? `<li class="combo-group" role="presentation">${escapeHtml(option.group)}</li>` : '';
        lastGroup = option.group || lastGroup;
        const label = option.custom ? `Add “${escapeHtml(option.label)}” as your own` : (option.action ? escapeHtml(option.label) : highlight(option.label, query));
        const hint = option.hint ? `<span class="combo-hint">${escapeHtml(option.hint)}</span>` : '';
        return `${header}<li class="combo-option${option.custom || option.action ? ' custom' : ''}" role="option" id="${opts.input}-opt-${index}" data-index="${index}" aria-selected="${index === activeIndex}"><span>${label}</span>${hint}</li>`;
      }).join('');
      list.hidden = false;
      input.setAttribute('aria-expanded', 'true');
      markActive();
    }
    function close() {
      list.hidden = true;
      activeIndex = -1;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
    }
    function markActive() {
      list.querySelectorAll('.combo-option').forEach((node) => {
        const on = Number(node.dataset.index) === activeIndex;
        node.setAttribute('aria-selected', String(on));
        if (on) node.scrollIntoView({ block: 'nearest' });
      });
      if (activeIndex >= 0) input.setAttribute('aria-activedescendant', `${opts.input}-opt-${activeIndex}`);
      else input.removeAttribute('aria-activedescendant');
    }
    function choose(index) {
      const option = options[index];
      if (!option) return;
      if (option.action) { option.action(); return; }
      add(option.value);
      input.value = '';
      activeIndex = -1;
      open();
      input.focus();
    }
    // exactOnly: leaving the field keeps half-typed text in the box instead of
    // turning it into a chip; only an exact suggestion is added then.
    function commitPending(exactOnly = false) {
      const typed = norm(input.value);
      if (typed) {
        // Typed text that matches a suggestion becomes that suggestion.
        const best = opts.search(typed.toLowerCase())[0];
        const exact = best && (same(best.label, typed) || same(best.value, typed));
        if (exactOnly && !exact) { close(); return; }
        add(exact ? best.value : typed);
      }
      input.value = '';
      close();
    }

    input.addEventListener('focus', open);
    input.addEventListener('input', () => {
      if (opts.splitOnComma !== false && /[;\n]/.test(input.value)) {
        const parts = input.value.split(/[;\n]/);
        const rest = parts.pop();
        parts.forEach(add);
        input.value = rest.trimStart();
      }
      activeIndex = -1;
      open();
    });
    input.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        if (list.hidden) open();
        activeIndex = Math.min(options.length - 1, activeIndex + 1);
        markActive();
      } else if (event.key === 'ArrowUp') {
        event.preventDefault();
        activeIndex = Math.max(0, activeIndex - 1);
        markActive();
      } else if (event.key === 'Enter') {
        if (!input.value.trim() && activeIndex < 0) return;
        event.preventDefault(); // Enter adds a value; it never submits the form.
        if (activeIndex >= 0) choose(activeIndex);
        else { commitPending(); open(); }
      } else if (event.key === 'Escape') {
        close();
      } else if (event.key === 'Backspace' && !input.value && selected.length) {
        removeAt(selected.length - 1);
      } else if (event.key === 'Tab' && input.value.trim()) {
        commitPending(true);
      }
    });
    input.addEventListener('blur', () => setTimeout(() => {
      if (document.activeElement !== input) commitPending(true);
    }, 150));
    list.addEventListener('mousedown', (event) => {
      const node = event.target.closest('.combo-option');
      if (!node) return;
      event.preventDefault();
      choose(Number(node.dataset.index));
    });
    chips.addEventListener('click', (event) => {
      const button = event.target.closest('[data-remove]');
      if (button) removeAt(Number(button.dataset.remove));
    });
    picker.addEventListener('mousedown', (event) => {
      if (event.target === picker || event.target === chips) { event.preventDefault(); input.focus(); }
    });
    const toggle = picker.querySelector('.combo-toggle');
    if (toggle) {
      toggle.addEventListener('mousedown', (event) => {
        event.preventDefault();
        if (list.hidden) { input.focus(); open(); } else close();
      });
    }
    document.addEventListener('mousedown', (event) => {
      if (!field.contains(event.target)) close();
    });

    selected = [];
    split(hidden.value).forEach((value) => {
      if (!selected.some((item) => same(item, value)) && selected.length < opts.max) selected.push(value);
    });
    render();
    return {
      add, setAll, commitPending, render, sync, input, picker,
      values: () => selected.slice(),
      refresh() { selected = selected.map((value) => opts.canonical(value)); render(); sync(); if (document.activeElement === input) open(); },
    };
  }

  // ---------------------------------------------------------------- roles
  let roleCatalog = [];   // [{title, group}]
  let roleDefaults = [];
  let rolePrefixes = [];
  let fromResume = [];
  let areaRoles = {};     // job area -> its roles, shown first when that area is chosen
  const areaSelect = document.getElementById('job_area');
  const areaOtherField = document.getElementById('job-area-other-field');
  const roleInputEl = document.getElementById('role-input');
  if (areaSelect) {
    areaSelect.addEventListener('change', () => {
      const other = areaSelect.value === 'Other';
      if (areaOtherField) areaOtherField.hidden = !other;
      if (other) document.getElementById('job_area_other')?.focus();
    });
  }
  const roleIndex = new Map();
  function chosenArea() { return areaSelect ? areaSelect.value : ''; }
  function inArea(title) { return (areaRoles[chosenArea()] || []).some((role) => same(role, title)); }
  function canonicalRole(text) {
    const value = norm(text);
    const hit = roleIndex.get(value.toLowerCase());
    return hit || value;
  }
  function searchRoles(query) {
    const direct = roleCatalog
      .map((item) => ({ item, rank: score(item.title, query), boost: fromResume.some((r) => same(r, item.title)) ? -0.5 : 0, area: inArea(item.title) }))
      .filter((entry) => entry.rank >= 0)
      // Matching roles of the chosen job area come first, then the best text matches.
      .sort((a, b) => Number(b.area) - Number(a.area) || (a.rank + a.boost) - (b.rank + b.boost) || a.item.title.length - b.item.title.length || a.item.title.localeCompare(b.item.title))
      .slice(0, 10)
      .map((entry) => ({ value: entry.item.title, label: entry.item.title, hint: entry.area ? `In ${chosenArea()}` : entry.item.group }));
    // "senior data an" -> "Senior Data Analyst": level words in front of any title.
    const prefix = rolePrefixes.find((word) => query.startsWith(`${word.toLowerCase()} `));
    if (prefix) {
      const rest = query.slice(prefix.length + 1).trim();
      if (rest.length >= 2) {
        const startsWithLevel = (title) => rolePrefixes.some((word) => title.toLowerCase().startsWith(`${word.toLowerCase()} `));
        const variants = roleCatalog
          .filter((item) => !startsWithLevel(item.title))
          .map((item) => ({ item, rank: score(item.title, rest) }))
          .filter((entry) => entry.rank >= 0 && entry.rank <= 3)
          .sort((a, b) => a.rank - b.rank || a.item.title.length - b.item.title.length)
          .slice(0, 8)
          .map((entry) => {
            const title = prefix === 'Intern' ? `${entry.item.title} Intern` : `${prefix} ${entry.item.title}`;
            return { value: title, label: title, hint: entry.item.group };
          });
        const seen = new Set(direct.map((item) => item.value.toLowerCase()));
        variants.forEach((item) => { if (!seen.has(item.value.toLowerCase())) { direct.push(item); seen.add(item.value.toLowerCase()); } });
      }
    }
    return direct.slice(0, 10);
  }
  const roles = chipPicker({
    hidden: 'target_roles', input: 'role-input', list: 'role-list', chips: 'role-chips', picker: 'role-picker', field: 'role-field',
    max: 8, emptyText: 'Search roles, for example Data Analyst', moreText: 'Add another role', fullText: 'Role limit reached',
    labelOf: (value) => value,
    canonical: canonicalRole,
    items: () => {
      const area = chosenArea();
      const inThisArea = (areaRoles[area] || []).map((title) => ({ value: title, label: title, group: `Roles in ${area}` }));
      const resume = fromResume.filter((title) => !inArea(title)).map((title) => ({ value: title, label: title, group: 'From your resume' }));
      const popular = inThisArea.length ? [] : roleDefaults.filter((title) => !fromResume.some((r) => same(r, title))).map((title) => ({ value: title, label: title, group: 'Popular roles' }));
      const other = {
        value: '', label: 'Other: type a role that is not listed', group: 'Other', action: () => {
          roleInputEl.placeholder = 'Type the role, then press Enter';
          roleInputEl.focus();
        },
      };
      return [...inThisArea, ...resume, ...popular, other];
    },
    search: searchRoles,
  });
  fetch('/api/roles', { credentials: 'same-origin' })
    .then((response) => (response.ok ? response.json() : null))
    .then((payload) => {
      if (!payload) return;
      roleCatalog = payload.roles || [];
      roleDefaults = payload.defaults || [];
      rolePrefixes = payload.prefixes || [];
      areaRoles = payload.areas || {};
      roleCatalog.forEach((item) => roleIndex.set(item.title.toLowerCase(), item.title));
      roles.refresh();
    })
    .catch(() => { /* Typing a role still works without suggestions. */ });

  // ------------------------------------------------------------ locations
  let places = [];        // [{value, label, kind}]
  let popularPlaces = [];
  const placeByValue = new Map();
  const placeByLabel = new Map();
  const KIND_GROUP = { country: 'Country', remote: 'Remote', state: 'State', city: 'City' };
  function canonicalPlace(text) {
    const value = norm(text);
    const key = value.toLowerCase();
    if (placeByValue.has(key)) return placeByValue.get(key).value;
    if (placeByLabel.has(key)) return placeByLabel.get(key).value;
    const aliases = { bangalore: 'Bengaluru', gurgaon: 'Gurugram', bombay: 'Mumbai', calcutta: 'Kolkata', madras: 'Chennai', 'anywhere in india': 'India', 'pan india': 'India', wfh: 'Remote', 'work from home': 'Remote' };
    if (aliases[key]) return aliases[key];
    // "Kolkata, West Bengal" typed in full: the first part names the city.
    const first = key.split(',')[0].trim();
    if (placeByValue.has(first)) return placeByValue.get(first).value;
    return value.replace(/,/g, ' ').replace(/\s+/g, ' ').trim();
  }
  function placeLabel(value) {
    const hit = placeByValue.get(norm(value).toLowerCase());
    return hit ? hit.label : value;
  }
  function popularity(place) {
    const index = popularPlaces.findIndex((value) => same(value, place.value));
    return index < 0 ? popularPlaces.length : index;
  }
  function searchPlaces(query) {
    return places
      .map((place, order) => ({ place, order, rank: Math.min(...[score(place.label, query), score(place.value, query)].map((r) => (r < 0 ? 99 : r))) }))
      .filter((entry) => entry.rank < 99)
      // Ties keep the catalog order, which lists the larger cities of each state or country first.
      .sort((a, b) => a.rank - b.rank
        || (a.place.kind === 'country' && a.place.value === 'India' ? -1 : 0) - (b.place.kind === 'country' && b.place.value === 'India' ? -1 : 0)
        || popularity(a.place) - popularity(b.place)
        || a.order - b.order)
      .slice(0, 10)
      .map((entry) => ({ value: entry.place.value, label: entry.place.label, hint: KIND_GROUP[entry.place.kind] || '' }));
  }
  const locationsPicker = chipPicker({
    hidden: 'locations', input: 'location-input', list: 'location-list', chips: 'location-chips', picker: 'location-picker', field: 'location-field',
    max: 8, emptyText: 'Search a city, state or country', moreText: 'Add another location', fullText: 'Location limit reached',
    separator: /[,\n;]+/,
    labelOf: placeLabel,
    canonical: canonicalPlace,
    items: () => popularPlaces.map((value) => placeByValue.get(value.toLowerCase())).filter(Boolean)
      .map((place) => ({ value: place.value, label: place.label, group: 'Popular locations' })),
    search: searchPlaces,
  });
  fetch('/api/locations', { credentials: 'same-origin' })
    .then((response) => (response.ok ? response.json() : null))
    .then((payload) => {
      if (!payload) return;
      places = payload.places || [];
      popularPlaces = payload.popular || [];
      places.forEach((place) => {
        placeByValue.set(place.value.toLowerCase(), place);
        placeByLabel.set(place.label.toLowerCase(), place);
      });
      locationsPicker.refresh();
    })
    .catch(() => { /* Typing a location still works without suggestions. */ });

  // ------------------------------------------------- fill from resume / manual
  const resumeInput = $('resume');
  const choice = $('fill-choice');
  const status = $('fill-status');
  const autoButton = $('fill-auto');
  const manualButton = $('fill-manual');
  const TEXT_FIELDS = ['name', 'email', 'phone', 'skills', 'experience_years', 'linkedin_profile_url', 'naukri_profile_url'];

  function setStatus(html, kind) {
    status.innerHTML = html;
    status.className = `fill-status${kind ? ` ${kind}` : ''}`;
  }
  function press(button) {
    [autoButton, manualButton].forEach((node) => node.setAttribute('aria-pressed', String(node === button)));
  }
  function clearMark(el) { if (el) el.classList.remove('autofilled'); }
  function markFilled(el) {
    if (!el) return;
    el.classList.add('autofilled');
    el.removeAttribute('aria-invalid');
    const note = $(`err-${el.id}`);
    if (note) note.remove();
  }
  function setField(id, value) {
    const el = $(id);
    if (!el) return;
    el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    if (value !== '') markFilled(el); else clearMark(el);
  }
  TEXT_FIELDS.forEach((id) => {
    const el = $(id);
    if (el) el.addEventListener('input', (event) => { if (event.isTrusted) el.classList.remove('autofilled'); });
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
    TEXT_FIELDS.forEach((id) => clearMark($(id)));
    setStatus('Enter your details in the form below.', '');
    $('name').focus();
  });

  // Is this resume someone else's? Compare with what the form holds now.
  function isDifferentPerson(payload) {
    const email = norm($('email').value).toLowerCase();
    const name = norm($('name').value).toLowerCase();
    if (payload.email && email) return payload.email.toLowerCase() !== email;
    if (payload.name && name) return payload.name.toLowerCase() !== name;
    return Boolean(email || name);
  }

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
      const newPerson = isDifferentPerson(payload);
      const years = payload.experience_years;
      const values = {
        name: payload.name || '',
        email: payload.email || '',
        phone: payload.phone || '',
        skills: (payload.skills || []).join(', '),
        experience_years: years === null || years === undefined ? '' : String(years),
        linkedin_profile_url: payload.linkedin || '',
        naukri_profile_url: payload.naukri || '',
      };
      // A field the resume shows always takes the resume's value. A field it
      // does not show keeps the current value only for the same person.
      Object.entries(values).forEach(([id, value]) => {
        if (value !== '' || newPerson) setField(id, value);
      });
      fromResume = (payload.roles || []).map(canonicalRole);
      if (fromResume.length || newPerson) roles.setAll(fromResume);
      if (payload.location) locationsPicker.setAll([payload.location]);
      else if (newPerson) locationsPicker.setAll([]);
      if (newPerson) {
        const jd = $('job_description');
        if (jd) jd.value = '';
        // The job area belongs to the previous person too.
        if (areaSelect) { areaSelect.value = ''; areaSelect.dispatchEvent(new Event('change')); }
        const areaOther = $('job_area_other');
        if (areaOther) areaOther.value = '';
      }
      const missing = payload.missing || [];
      let message = missing.length
        ? `Filled from your resume. Your resume does not show: <strong>${escapeHtml(missing.join(', '))}</strong>. Please add ${missing.length === 1 ? 'it' : 'them'} below.`
        : 'Filled from your resume. Check the details before you run.';
      if (!payload.location) message += ' Choose your job locations.';
      setStatus(message, missing.length ? 'warn' : 'good');
      const order = { Name: 'name', Email: 'email', Phone: 'phone', Skills: 'skills', 'Target roles': 'role-input', Experience: 'experience_years' };
      const first = missing.map((label) => order[label]).find(Boolean);
      if (first && $(first)) $(first).focus();
    } catch (error) {
      setStatus(`${escapeHtml(error.message)} You can enter your details yourself.`, 'warn');
      press(manualButton);
    } finally {
      autoButton.disabled = false;
      manualButton.disabled = false;
    }
  });

  window.ProfileForm = {
    commitPendingRole: () => { roles.commitPending(); locationsPicker.commitPending(); },
    rolePicker: roles.picker,
    roleInput: roles.input,
    locationPicker: locationsPicker.picker,
    locationInput: locationsPicker.input,
  };
})();
