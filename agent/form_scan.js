// Analyse la page (ou une iframe) : repère le formulaire de participation et décrit ses champs.
// Retourne {captcha, password, formFound, fields:[...], submit:idx|null}
() => {
  const html = document.documentElement.outerHTML.toLowerCase();
  const captcha = /recaptcha|hcaptcha|h-captcha|cf-turnstile|challenges\.cloudflare|friendlycaptcha|frc-captcha|geetest|arkoselabs|funcaptcha|mtcaptcha|captcha/.test(html);
  const visible = el => {
    const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const labelOf = el => {
    let t = [];
    if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) t.push(l.innerText); }
    const pl = el.closest('label'); if (pl) t.push(pl.innerText);
    for (const a of ['name','id','placeholder','aria-label','autocomplete','title','data-name']) {
      const v = el.getAttribute(a); if (v) t.push(v);
    }
    const lb = el.getAttribute('aria-labelledby');
    if (lb) lb.split(/\s+/).forEach(i => { const e = document.getElementById(i); if (e) t.push(e.innerText); });
    if (t.join('').trim().length < 3) {               // texte juste avant le champ
      let p = el.previousElementSibling; if (p) t.push(p.innerText || '');
      const par = el.parentElement; if (par) t.push((par.innerText || '').slice(0, 200));
    }
    return t.join(' | ').replace(/\s+/g, ' ').trim();
  };
  const emails = [...document.querySelectorAll('input')].filter(i =>
    visible(i) && (i.type === 'email' || /mail/i.test(i.name + i.id + i.placeholder + (i.getAttribute('autocomplete')||''))));
  if (!emails.length) return {captcha, password: false, formFound: false, fields: [], submit: null};
  // conteneur de chaque champ email : son <form>, sinon l'ancêtre le plus proche qui contient un bouton
  const containerOf = em => {
    let r = em.closest('form');
    if (!r) { r = em.parentElement;
      while (r && r !== document.body && !r.querySelector('button, input[type=submit], [role=button]')) r = r.parentElement; }
    return r || document.body;
  };
  // on choisit le formulaire du concours, pas celui de la newsletter du site
  const scoreOf = c => {
    const txt = (c.innerText || '').toLowerCase();
    const n = c.querySelectorAll('input:not([type=hidden]), select, textarea').length;
    let sc = Math.min(n, 8);
    if (/r[eè]glement|particip|tirage|concours|jeu|gagn|tente/.test(txt)) sc += 5;
    if (/newsletter|ne ratez|inscrivez-vous à notre|abonnez/.test(txt) && n <= 2) sc -= 8;
    if (/(pr[ée]nom|first.?name)/i.test(c.innerHTML)) sc += 3;
    return sc;
  };
  let root = null, best = -99;
  for (const em of emails) { const c = containerOf(em); const sc = scoreOf(c); if (sc > best) { best = sc; root = c; } }
  if (best < 0) return {captcha, password: false, formFound: false, fields: [], submit: null};
  root = root || document.body;
  const els = [...root.querySelectorAll('input, select, textarea')].filter(e =>
    !['hidden','submit','button','image','reset','file'].includes(e.type) && (visible(e) || e.type === 'checkbox' || e.type === 'radio'));
  const password = els.some(e => e.type === 'password');
  const fields = els.map((e, i) => {
    e.setAttribute('data-agent-idx', String(i));
    const req = e.required || e.getAttribute('aria-required') === 'true' || /\*/.test(labelOf(e));
    return {idx: i, tag: e.tagName.toLowerCase(), type: (e.type || '').toLowerCase(), name: e.name || '',
            label: labelOf(e).slice(0, 300), required: !!req, checked: !!e.checked, value: e.value || '',
            options: e.tagName === 'SELECT' ? [...e.options].map(o => [o.value, o.text.trim()]) : []};
  });
  let btns = [...root.querySelectorAll('button, input[type=submit], input[type=image], a[role=button], [role=button], a.btn, a.button')]
    .filter(b => visible(b));
  let submit = btns.find(b => b.type === 'submit') ||
               btns.find(b => /particip|valid|jouer|joue|envoy|tente|inscri|confirm|go\b|ok\b|submit|gagn|termin|suivant/i.test(b.innerText || b.value || ''));
  if (submit) submit.setAttribute('data-agent-submit', '1');
  return {captcha, password, formFound: true, fields, submit: submit ? 1 : null};
}
