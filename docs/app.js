'use strict';

const $ = selector => document.querySelector(selector);
const format = n => n.toLocaleString('en-US');
const price = n => '$' + (n / 1e6).toFixed(6);
const escapeHtml = str => String(str).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const paths = {
  help: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 2.8Q12 12.5 12 14m0 3v.1"/>',
  git: '<path fill="currentColor" stroke="none" d="M12 .9A11.25 11.25 0 0 0 8.46 22.83c.55.1.76-.24.76-.54l-.02-2.1c-3.13.68-3.8-1.32-3.8-1.32-.51-1.3-1.25-1.64-1.25-1.64-1.02-.7.08-.69.08-.69 1.13.08 1.72 1.16 1.72 1.16 1.01 1.72 2.65 1.22 3.29.93.1-.73.39-1.22.72-1.5-2.51-.29-5.14-1.26-5.14-5.57 0-1.23.44-2.24 1.16-3.03-.12-.29-.5-1.43.11-2.99 0 0 .95-.3 3.1 1.16a10.74 10.74 0 0 1 5.64 0c2.15-1.46 3.1-1.16 3.1-1.16.61 1.56.23 2.7.11 2.99.72.79 1.16 1.8 1.16 3.03 0 4.33-2.64 5.28-5.15 5.56.4.35.76 1.04.76 2.1l-.02 3.07c0 .3.21.65.78.54A11.25 11.25 0 0 0 12 .9Z"/>',
  out: '<path d="M5 19 19 5M6 5h13v13"/>',
  play: '<path fill="currentColor" d="M6 4a1 1 0 0 1 1.6-.85L20 11a1 1 0 0 1 0 2L7.6 20.85A1 1 0 0 1 6 20Z"/>',
  repeat: '<path d="M3 9a9 9 0 1 1 .4 7M3 3v6h6"/>',
  reset: '<path d="M3 9a9 9 0 1 1 .4 7M3 3v6h6M12 7v5l3 2"/>',
  down: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
  filter: '<path d="M3 7h3m4 0h11M3 17h11m4 0h3"/><circle cx="8" cy="7" r="2.3"/><circle cx="16" cy="17" r="2.3"/>',
  menu: '<path d="m6 9 6 6 6-6"/>', right: '<path d="m9 6 6 6-6 6"/>', left: '<path d="m15 6-6 6 6 6"/>',
  check: '<path d="m4 12 5 5L20 6"/>', x: '<path d="m6 6 12 12M6 18 18 6"/>',
  review: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  delivered: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  rejected: '<circle cx="12" cy="12" r="9"/><path d="M8.5 12h7"/>',
  quarantined: '<path d="M12 2 3.5 6v5q0 7 8.5 11 8.5-4 8.5-11V6Z M12 7v5m0 3v.1"/>',
  budget_exhausted: '<circle cx="12" cy="12" r="9"/><path d="M10 9v6m4-6v6"/>',
  json: '<path d="M8 3Q5 3 5 6v3q0 3-3 3 3 0 3 3v3q0 3 3 3M16 3q3 0 3 3v3q0 3 3 3-3 0-3 3v3q0 3-3 3"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>', search: '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
  doc: '<path d="M5 3h9l5 5v13H5ZM14 3v5h5M9 12h6m-6 4h4"/>',
  inbox: '<path d="m3 13 3-9h12l3 9v7H3Zm0 0h5l1 3h6l1-3h5"/>',
  bolt: '<path d="M14 2 4 14h7l-1 8 10-12h-7z"/>',
};
function icon(id) {
  return `<svg aria-hidden="true" class="ico i-${id}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${paths[id]}</svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon));

// Distinct marks make it easier to follow the same fictional entity across views.
const symbols = {
  latticekite: ['#192951', '#82acff', '<path d="M3 12 13 3h13L16 12zm6 8 9-9h12l-10 9zM3 14l6 7v8L3 22z"/>'],
  copperthistle: ['#39251f', '#ff9b56', Array.from({length: 12}, (_,i) => `<path transform="rotate(${30*i} 16 16)" d="M16 2q4 3 0 12-4-9 0-12"/>`).join('')],
  velvetspindle: ['#2c2248', '#b696ff', '<path d="M2 7q7-7 14 3t14-3q-7 20-14 10T2 7m0 10q7-7 14 3t14-3q-7 20-14 10T2 17"/>'],
  mallowfinch: ['#103430', '#4cd8be', '<path d="M3 7q13 0 14 11Q21 4 30 4q0 18-15 20Q5 23 3 7M7 29l8-4 2 4z"/>'],
  ochretern: ['#352c1d', '#ffd169', '<path d="M2 26 14 3h6L8 26zm9 0 10-19 3 6-7 13zm9 0 6-11 5 11z"/>'],
  silverbobbin: ['#162e42', '#66cfff', '<path d="m16 2 14 7-14 7L2 9zM2 13l14 7 14-7v5l-14 7-14-7zm0 8 14 7 14-7v3l-14 7-14-7z"/>'],
  marblegull: ['#252b3a', '#b1bfd7', '<path d="M2 26V6l14 11L30 6v20h-7v-7l-7 6-7-6v7z"/>']
};
function symbol(job) {
  const [bg, color, shape] = symbols[job.domain.split('.')[0]];
  return `<span class="mark" style="background:${bg}"><svg aria-hidden="true" viewBox="0 0 32 32" fill="${color}">${shape}</svg></span>`;
}

const statusNames = { review: 'Needs review', delivered: 'Delivered', rejected: 'Rejected',
  quarantined: 'Quarantined', budget_exhausted: 'Over budget' };
const statusTag = job => `<span class="tag ${job.status}">${icon(job.status)}${statusNames[job.status]}</span>`;
const identity = job => `<span class="identity">${symbol(job)}<span><b>${job.name}</b><small>${job.domain}</small></span></span>`;
const mobile = matchMedia('(max-width: 840px)');
const key = 'roxy.lead-demo.1';
const dialog = $('#dialog');
let run, active, page = 'queue', filter = '', detail = false, message = '';

function start(options) {
  run = new LeadRun(options);
  active = null;
  filter = '';
  page = 'queue';
  detail = false;
  message = '';
  active = firstPending()?.domain;
}
const all = () => Array.from(run.jobs.values());
const pending = () => all().filter(job => job.status === 'review');
const firstPending = () => pending()[0];
const visible = () => all().filter(job => !filter || job.status === filter);
function save() {
  try {
    const decided = all().filter(j => j.decision === 'rejected');
    for (const { job, source } of run.ledger.values()) if (source === 'human') decided.push(job);
    const decisions = decided.map(j => [j.domain, j.decision]);
    sessionStorage.setItem(key, JSON.stringify({ options: run.config, decisions, replays: run.attempts.length - 1 }));
  } catch { /* Private browsing can disable tab storage. In-memory decisions still work. */ }
}
function restore() {
  try {
    const state = JSON.parse(sessionStorage.getItem(key));
    if (!state) return start();
    start(state.options);
    for (const [domain, value] of state.decisions) {
      if (['approved', 'rejected'].includes(value)) run.decide(domain, value === 'approved');
    }
    for (let i=0; i < Math.min(100, state.replays); i++) run.run();
    active = firstPending()?.domain;
  } catch { start(); }
}

function selectFilter() {
  return `<label class="selector">${icon('filter')}<span>${statusNames[filter] || 'All statuses'}</span>${icon('menu')}
    <select id="filter" aria-label="Filter by status">
      ${Object.entries({ '': 'All statuses', ...statusNames }).map(([k, v]) =>
        `<option value="${k}" ${k===filter?'selected':''}>${v}</option>`).join('')}
    </select></label>`;
}

function queue() {
  const jobs = visible();
  if (!jobs.some(j => j.domain === active)) active = jobs[0]?.domain;
  if (!active) detail = false;
  const selected = run.jobs.get(active);
  return `<div class="panes ${detail ? 'expanded' : ''}">
    <section class="list panel" aria-labelledby="queue-title">
      <div class="panel-head"><h2 id="queue-title">Companies <span class="count">${jobs.length}</span></h2>${selectFilter()}</div>
      ${jobs.length ? `<div class="row cols"><span>Company</span><span>Score</span><span>Status</span></div>
      ${jobs.map(j => `<button class="row company ${j.domain===active?'selected':''}" data-act="select" data-id="${j.domain}"
        aria-pressed="${j.domain===active}">${identity(j)}
        <span class="score">${j.verdict ? j.verdict.score+'<small> / 6</small>' : '—'}</span>
        ${statusTag(j)}${icon('right')}</button>`).join('')}` :
      empty(filter?'No companies with this status':'No matches', filter?'Show the rest of the queue to continue.':'Try “office” or leave the keyword blank.', filter?'clear':'configure',filter?'Show all':'Change keyword')}
      <div class="list-foot"><span>${run.inputs.length} records · ${run.discovery.filter(r=>r.matched).length} matches · ${run.discovery.filter(r=>r.duplicate).length} duplicate${run.discovery.filter(r=>r.duplicate).length===1?'':'s'}</span><button class="link" data-act="trace">View trace ${icon('arrow')}</button></div>
    </section>
    ${selected?inspector(selected,jobs):''}
  </div>`;
}

function empty(title, copy, action, button) {
  return `<div class="empty">${icon('inbox')}<h2>${title}</h2><p>${copy}</p><button class="btn" data-act="${action}">${button}</button></div>`;
}

function explanation(job) {
  if (job.decision) return job.decision==='approved'
    ? 'You approved this lead. Its evidence and original score are saved in the sales inbox.'
    : 'You rejected this lead. It stays out of the sales inbox, including on replay.';
  if (job.status==='budget_exhausted') return `The run could not reserve enough budget for ${job.finding?'scoring':'extraction'}. No lead was sent. Start a new run with a higher limit.`;
  if (job.status==='quarantined') return 'Copper Thistle opened the office. Mallow Finch only reported it. The agent quarantined the claim before scoring.';
  if (job.status==='delivered') return 'The company confirmed an overseas opening. It met both requirements for automatic delivery.';
  if (job.status==='review') return job.verdict.score===5
    ? 'The score reaches 5, but the office is still a plan. Automatic delivery requires full commitment. Would sales want an early signal?'
    : 'The company named a location but hasn’t confirmed an opening. Approve if sales wants an early signal.';
  return job.evidence.includes('didn’t') ? 'The company explicitly denied opening the office. The judge found no expansion signal.'
    : 'This update has no evidence of sales expansion. It stays out of the sales inbox.';
}

function quote(job) {
  const phrases = ['Copper Thistle','plan to open','didn’t open','opened a sales office','office stationery','label printer'];
  const found = phrases.find(p => job.evidence.includes(p));
  const plain = escapeHtml(job.evidence);
  return !found || job.status==='budget_exhausted' ? plain : plain.replace(found, `<mark>${found}</mark>`);
}

function rubric(job) {
  const v = job.verdict;
  if (!v) return `<div class="blocked">${icon(job.status)}<div><b>${job.reason==='subject_unverified'?'Company mismatch':'Budget limit reached'}</b><code>${job.reason}</code></div></div>`;
  return `<div class="line"><h3>Judge score</h3><strong>${v.score}<span> / 6</span></strong></div>
    <div class="rubric">${['Relevance','Specificity','Commitment'].map(label=>{
      const value = v[label.toLowerCase()];
      return `<div><div class="line">${label} <b>${value}/2</b></div>
        <div class="meter"><i class="${value>=1?'on':''}"></i><i class="${value===2?'on':''}"></i></div></div>`;
    }).join('')}</div>`;
}

function inspector(job, jobs) {
  const index=jobs.indexOf(job);
  const next = firstPending();
  let buttons = '';
  if (job.status === 'review') buttons = `<button class="btn" data-act="reject">${icon('x')}Reject</button>
    <button class="btn primary" data-act="approve">${icon('check')}Approve &amp; deliver</button>`;
  else if(job.status === 'budget_exhausted') buttons = '<button class="btn" data-act="configure">Adjust budget</button>';
  else {
    if(job.status==='delivered') buttons+='<button class="btn" data-act="inbox">View inbox</button>';
    if(next) buttons+=`<button class="btn primary" data-act="next">Next review ${icon('arrow')}</button>`;
    else buttons+=`<button class="btn" data-act="trace">Run trace ${icon('arrow')}</button>`;
  }
  return `<section class="inspector panel ${job.status}" aria-label="Lead details">
    <button data-act="back" class="back link">${icon('left')} All companies</button>
    <div class="line profile">${identity(job)}<div class="arrows">
      <button class="square" data-act="prev" aria-label="Previous company" ${index===0?'disabled':''}>${icon('left')}</button>
      <button class="square" data-act="forward" aria-label="Next company" ${index===jobs.length-1?'disabled':''}>${icon('right')}</button></div></div>
    <div class="line evidence"><h3>Source evidence</h3><button class="link" data-act="json">${icon('json')} View JSON</button></div>
    <blockquote>“${quote(job)}”</blockquote>
    ${rubric(job)}
    <div class="outcome">${statusTag(job)}<p>${explanation(job)}</p></div>
    <div class="decisions">${buttons}</div>
  </section>`;
}

function inbox() {
  const items = Array.from(run.ledger.values());
  return `<section class="panel log">
    <div class="panel-head"><h2>Delivered leads <span class="count">${items.length}</span></h2>
    <button class="link" data-act="queue">Review queue ${icon('arrow')}</button></div>
    ${items.length ? items.map(({job,source})=>`
      <button class="inbox-row" data-act="select" data-id="${job.domain}">
        ${identity(job)}<span class="quote">“${escapeHtml(job.evidence)}”</span>
        <span class="source">${icon(source==='human'?'check':'bolt')}${source==='human'?'Approved by you':'Automatic'}</span>${icon('right')}
      </button>`).join('') : empty('Inbox empty','Only qualified or approved companies appear here.','queue','Review companies')}
    <p class="note">Each domain appears once. Replaying this run keeps your decisions and skips completed jobs.</p></section>`;
}

function trace() {
  const u=run.usage, c=run.config, last=run.attempts.at(-1);
  const progress=(title,used,limit,value)=>`<div class="progress"><div class="line"><strong>${title}</strong><span>${value(used)} / ${value(limit)}</span></div>
    <progress value="${used}" max="${limit||1}" aria-label="${title}"></progress></div>`;
  return `<div class="trace">
    <section class="panel">
      <div class="panel-head"><h2>Source records <span class="count">${run.inputs.length}</span></h2><span class="term">Keyword <b>${escapeHtml(c.query)||'All'}</b></span></div>
      ${run.discovery.map(row=>`<details class="record"><summary>${icon('right')}<b>${row.name}</b>
        <span>${!row.matched?'No match':row.duplicate?'Duplicate skipped':'Matched'}</span></summary>
        <div><code>${row.domain}</code><p>“${escapeHtml(row.evidence)}”</p>
        ${row.duplicate?'<p>Removing the www prefix, trailing period and capitalization maps this record to latticekite.example.</p>':''}</div></details>`).join('')}
    </section>
    <div class="panel spend"><h2>Budget &amp; retries</h2>
      <p>${u.calls} mock calls. Each reservation includes the prompt, framing and maximum response size.</p>
      ${progress('Token units',u.tokens,c.tokens,format)}
      ${progress('Estimated cost',u.cost,c.cost,price)}
      <h3>Run history</h3>
      <div class="history">${run.attempts.map((a,i)=>`<p><b>${i?'Replay '+i:'Initial run'}</b><span>${a.calls} calls · ${a.delivered} auto-delivered${i?' · '+a.reused+' reused':''}</span></p>`).reverse().join('')}</div>
      <p>${run.attempts.length>1 ? `The last retry reused ${last.reused} results and kept the same delivery log.` : 'Replay this batch to check that completed jobs consume no extra budget.'}</p>
      <button class="link" data-act="inbox">View sales inbox ${icon('arrow')}</button>
    </div>
  </div>`;
}

function render() {
  const home = page==='queue', log=page==='inbox';
  const waiting = pending().length;
  $('#title').textContent = home?'Sales expansion leads':log?'Sales inbox':'Run trace';
  $('#subtitle').textContent = home?'Check who’s opening a sales office and decide which leads to deliver.'
    :log?'Inspect approved leads, then export their evidence as a CSV file.'
    :'See what matched, what the agent skipped and how much budget it reserved.';
  $('#pending').textContent = waiting;
  $('#sent').textContent = run.ledger.size;
  $('header nav').querySelectorAll('button').forEach(b=>{
    if (b.dataset.act===page) b.setAttribute('aria-current','page');
    else b.removeAttribute('aria-current');
  });
  $('#export').classList.toggle('hidden',!log);
  $('#export').disabled = !run.ledger.size;
  $('[data-act="configure"]').classList.toggle('hidden',log);
  $('#view').innerHTML = home?queue():log?inbox():trace();
  document.body.classList.toggle('show-detail',home&&detail);
  $('#notice').innerHTML = message ?
    `${icon('delivered')}<span>${message}</span><button data-act="dismiss" class="square" aria-label="Dismiss">${icon('x')}</button>` : '';
}

function modal(title, html) {
  dialog.innerHTML = `<div class="line dialog-top"><h2 id="dialog-title">${title}</h2><button data-act="close" class="square" aria-label="Close">${icon('x')}</button></div>${html}`;
  if(!dialog.open) dialog.showModal();
}

function settings() {
  const c=run.config;
  modal('New run', `<form id="settings">
    <p>Choose a fictional directory and a keyword. Each new run starts with an empty sales inbox.</p>
    <label>Sample data<select name="batch">
    ${[['full','All examples · 8 records'],['sample','Original batch · 5 records'],['checks','Evidence checks · 3 records']]
      .map(([id,label])=>`<option value="${id}" ${id===c.batch?'selected':''}>${label}</option>`).join('')}</select></label>
    <label>Keyword<input type="search" name="query" value="${escapeHtml(c.query)}" maxlength="120" placeholder="Leave blank for all companies" autocomplete="off"></label>
    <div class="pair"><label>Token cap<input type="number" name="tokens" min="0" max="1000000" required value="${c.tokens}"></label>
    <label>Cost cap (µUSD)<input type="number" name="cost" min="0" max="1000000" required value="${c.cost}"></label></div>
    <p>Each token unit reserves 2 microdollars of simulated cost.</p>
    <button class="link" type="button" data-act="limit">${icon('bolt')}Try the 3,000-token limit</button>
    <div class="decisions"><button type="button" data-act="close" class="btn">Cancel</button>
      <button type="submit" class="btn primary">${icon('play')} Run agent</button></div>
  </form>`);
}

function how() {
  modal('How it works',`<div class="help">
    <p>Find companies opening sales offices. The first run is ready for you to inspect.</p>
    <h3>1. Read the source</h3><p>Select a company. The agent checks the company name, domain, full sentence and who took the action. A mismatch goes into quarantine.</p>
    <h3>2. Make a decision</h3><p>The judge scores relevance, specificity and commitment. Automatic delivery requires at least 5/6 and commitment of 2/2. Plans go to review. Approve or reject a pending lead.</p>
    <h3>3. Test a retry</h3><p>Open the sales inbox and replay the run. Completed jobs use no additional budget, and each domain gets one delivery.</p>
    <h3>What runs here</h3><p>This browser demo uses fictional records and outputs from the Python mock provider. Filtering, budgets, decisions and deduplication run in this tab. The repository contains the FastAPI service, worker recovery and SQLite ledger.</p>
    <a class="link" target="_blank" rel="noopener" href="https://github.com/roxy3221/lead-intelligence-agent">Read the source on GitHub ${icon('out')}</a></div>`);
}

function showJSON(job) {
  const {name, domain, evidence, status, decision, finding, verdict, reason, units} = job;
  const data = {name, domain, evidence, status, reason, finding, verdict,
    human_decision: decision, delivery: run.ledger.get(domain)?.source ?? null,
    token_units: {extract: units[0] || 0, judge: units[1] || 0}};
  modal('Record JSON',`<pre>${escapeHtml(JSON.stringify(data,null,2))}</pre>`);
}

function download() {
  if (!run.ledger.size) return;
  const url=URL.createObjectURL(new Blob(['\uFEFF'+run.csv()],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');
  link.href=url;
  link.download='sales-inbox.csv';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),10000);
}

function act(action, target) {
  const job=run.jobs.get(active);
  const jobs=visible();
  switch(action) {
    case 'help': return how();
    case 'json': return showJSON(job);
    case 'configure': return settings();
    case 'export': return download();
    case 'close': return dialog.close();
    case 'limit': {
      const form=$('#settings').elements;
      form.batch.value='full';
      form.query.value='office';
      form.tokens.value=3000;
      form.cost.value=90000;
      form.tokens.focus();
      return;
    }
    case 'reset':
      return modal('Reset demo?',`<p>Clear this tab’s decisions and restore all eight fictional records with the original budget.</p>
        <div class="decisions"><button class="btn" data-act="close">Cancel</button>
        <button class="btn primary" data-act="restore">Reset demo</button></div>`);
    case 'restore': dialog.close(); start(); break;
    case 'queue': case 'inbox': case 'trace':
      page=action; filter=''; detail=false; message=''; break;
    case 'replay': {
      const result = run.run();
      message = `<b>Replay ${run.attempts.length-1} complete.</b> ${result.reused} results reused · ${result.calls} new calls · ${result.delivered} new deliveries.`;
      break;
    }
    case 'dismiss': message='';break;
    case 'clear': filter=''; break;
    case 'back': detail=false; message=''; break;
    case 'select': case 'next': {
      if(page==='inbox'||action==='next') filter='';
      page='queue';
      active = action==='next'?firstPending()?.domain:target.dataset.id;
      detail=true;
      message='';
      break;
    }
    case 'prev': case 'forward':
      active = jobs[jobs.indexOf(job)+(action==='prev'?-1:1)]?.domain || active;
      message=''; break;
    case 'approve': case 'reject': {
      const approved=action==='approve';
      if (!run.decide(active,approved)) return;
      message=approved?`<b>${job.name} delivered.</b> <button class="link" data-act="inbox">View sales inbox ${icon('arrow')}</button>`
        :`<b>${job.name} rejected.</b> This lead stays out of the inbox.`;
      filter='';
      break;
    }
    default: return;
  }
  save();
  render();
  if (mobile.matches || ['queue','inbox','trace','restore','replay','approve','reject'].includes(action))
    window.scrollTo(0,0);
  if (action==='select' || action==='next' || action==='back') {
    const focus = mobile.matches && detail ? $('.back') : $('.company.selected');
    focus?.focus({preventScroll:true});
  } else if (['prev','forward'].includes(action)) {
    const trigger = $('[data-act="'+action+'"]');
    (trigger?.disabled?$('.arrows button:not(:disabled)'):trigger)?.focus({preventScroll:true});
  } else if(action==='approve'||action==='reject') {
    $('.decisions button')?.focus({preventScroll:true});
  }
}

document.addEventListener('click', event=>{
  const btn=event.target.closest('button[data-act]');
  if(btn&&!btn.disabled) act(btn.dataset.act,btn);
});
document.addEventListener('change', event=>{
  if (event.target.id!=='filter') return;
  filter=event.target.value; detail=false; message='';
  render(); $('#filter').focus({preventScroll:true});
});
document.addEventListener('submit', event=>{
  event.preventDefault();
  const values=new FormData(event.target);
  start({batch:values.get('batch'), query:values.get('query').trim(),
    tokens:Number(values.get('tokens')), cost:Number(values.get('cost'))});
  dialog.close();
  message=`<b>Run complete.</b> ${run.jobs.size} companies · ${pending().length} need review · ${run.ledger.size} delivered.`;
  save(); render(); window.scrollTo(0,0);
});
document.addEventListener('keydown',event=>{
  if(dialog.open) return;
  if(event.key==='Escape' && mobile.matches && detail) act('back');
  if(!event.target.closest('.company')||!['ArrowUp','ArrowDown'].includes(event.key))return;
  event.preventDefault();
  const buttons = [...document.querySelectorAll('.company')];
  const index=buttons.indexOf(event.target)+(event.key==='ArrowUp'?-1:1);
  if(buttons[index]) buttons[index].click();
});
restore();
render();

