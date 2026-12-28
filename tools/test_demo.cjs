// Run with node --test tools/test_demo.cjs. Expected usage comes from export_demo.py.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const read = name => readFileSync(join(__dirname, '..', 'docs', name), 'utf8');
const Run = vm.runInNewContext([read('packets.js'), read('workflow.js'), 'LeadRun'].join('\n'));
const statuses = run => Array.from(run.jobs.values(), job => job.status);

test('sample matches the Python CLI after search and alias deduplication', () => {
  const run = new Run({ batch: 'sample' });
  assert.equal(run.discovery.length, 5);
  assert.equal(run.discovery.filter(item => item.matched).length, 4);
  assert.equal(run.discovery.filter(item => item.duplicate).length, 1);
  assert.deepEqual(statuses(run), ['delivered', 'review', 'rejected']);
  assert.deepEqual({ ...run.usage }, { calls: 6, tokens: 7373, cost: 14746 });
});

test('third-party claims skip judging, denials fail and even a 5/6 plan needs review', () => {
  const run = new Run({ batch: 'checks' });
  assert.deepEqual(statuses(run), ['quarantined', 'rejected', 'review']);
  assert.deepEqual({ ...run.usage }, { calls: 5, tokens: 6244, cost: 12488 });
  const foreign = run.jobs.get('mallowfinch.example');
  assert.equal(foreign.reason, 'subject_unverified');
  assert.equal(foreign.verdict, null);
  assert.equal(run.jobs.get('silverbobbin.example').verdict.score, 5);
  assert.equal(run.decide(foreign.domain, true), false);
  assert.equal(run.ledger.size, 0);
});

test('manual decisions survive replay and only delivered companies enter the CSV', () => {
  const run = new Run();
  assert.deepEqual({ ...run.usage }, { calls: 11, tokens: 13617, cost: 27234 });
  assert.equal(run.decide('copperthistle.example', true), true);
  assert.equal(run.decide('silverbobbin.example', false), true);
  assert.equal(run.decide('silverbobbin.example', true), false);
  const csv = run.csv();
  const rows = csv.trimEnd().split('\r\n');
  assert.equal(rows.length, 3);
  assert.match(rows[1], /^"Lattice Kite",.*,"automatic"$/);
  assert.match(rows[2], /^"Copper Thistle",.*,"human"$/);
  assert.deepEqual({ ...run.run() }, { reused: 6, calls: 0, delivered: 0 });
  assert.equal(run.ledger.size, 2);
  assert.equal(run.jobs.get('silverbobbin.example').status, 'rejected');
  assert.equal(run.csv(), csv);
  assert.deepEqual({ ...run.usage }, { calls: 11, tokens: 13617, cost: 27234 });
});

for (const limit of [{ tokens: 3000 }, { cost: 5046 }]) {
  test(`reserve before each call under ${JSON.stringify(limit)}`, () => {
    const run = new Run(limit);
    assert.deepEqual(statuses(run), ['delivered', ...Array(5).fill('budget_exhausted')]);
    assert.deepEqual({ ...run.usage }, { calls: 2, tokens: 2523, cost: 5046 });
  });
}

test('a denied judge reservation retains the extraction but blocks delivery', () => {
  const run = new Run({ batch: 'sample', cost: 5045 });
  const first = run.jobs.get('latticekite.example');
  assert.equal(first.status, 'budget_exhausted');
  assert.ok(first.finding);
  assert.equal(first.verdict, null);
  assert.deepEqual({ ...run.usage }, { calls: 2, tokens: 2262, cost: 4524 });
  assert.equal(run.ledger.size, 0);
});

test('an unmatched query spends nothing', () => {
  const run = new Run({ query: 'tangerines' });
  assert.equal(run.jobs.size, 0);
  assert.deepEqual({ ...run.usage }, { calls: 0, tokens: 0, cost: 0 });
});
