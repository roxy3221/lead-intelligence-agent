// The Python exporter supplies the offline model responses and reservation amounts.
// Each browser session owns its decisions. No database or API key is shared.
const LeadRun = (() => {
  const domainKey = value => value.toLowerCase().replace(/^(www\.)+/, '').replace(/\.$/, '');
  const price = 2; // microdollars per reserved unit, matching the mock
  const defaults = { batch: 'full', query: 'office', tokens: 30000, cost: 90000 };
  const dataSets = { full: PACKETS, sample: PACKETS.slice(0, 5), checks: PACKETS.slice(5) };

  function route(verdict) {
    if (!verdict.commitment || verdict.score < 3) return 'rejected';
    return verdict.commitment === 2 && verdict.score >= 5 ? 'delivered' : 'review';
  }

  class Run {
    constructor(options = {}) {
      const config = { ...defaults, ...options };
      if (!Object.hasOwn(dataSets, config.batch) || typeof config.query !== 'string'
          || config.query.length > 120 || ![config.tokens, config.cost].every(
            n => Number.isSafeInteger(n) && n >= 0 && n <= 1000000)) {
        throw new Error('Choose a valid batch, keyword and budget.');
      }
      this.config = Object.freeze(config);
      this.inputs = dataSets[config.batch];
      this.jobs = new Map();
      this.ledger = new Map();
      this.usage = { calls: 0, tokens: 0, cost: 0 };
      this.attempts = [];
      this.run();
    }

    reserve(units) {
      const u = this.usage;
      if (u.tokens + units > this.config.tokens || u.cost + units * price > this.config.cost) {
        return false;
      }
      u.tokens += units;
      u.cost += units * price;
      u.calls++;
      return true;
    }

    deliver(job, source) {
      if (this.ledger.has(job.domain)) return;
      job.status = 'delivered';
      this.ledger.set(job.domain, { job, source });
    }

    evaluate(row, domain) {
      const job = {
        name: row.name, domain, evidence: row.evidence, status: 'budget_exhausted',
        reason: 'reservation_denied', finding: null, verdict: null, decision: null, units: []
      };
      if (!this.reserve(row.extractTokens)) return job;
      job.units.push(row.extractTokens);
      if (!row.finding) {
        job.status = 'quarantined';
        job.reason = row.reason;
        return job;
      }
      job.finding = row.finding;
      if (!this.reserve(row.judgeTokens)) return job;
      job.units.push(row.judgeTokens);
      job.verdict = row.verdict;
      job.status = route(row.verdict);
      job.reason = null;
      if (job.status === 'delivered') this.deliver(job, 'automatic');
      return job;
    }

    run() {
      const term = this.config.query.toLowerCase().trim();
      const seen = new Set();
      const calls = this.usage.calls, count = this.ledger.size;
      let reused = 0;
      this.discovery = this.inputs.map(row => {
        const key = domainKey(row.domain);
        const matched = [row.name, key, row.evidence].join(' ').toLowerCase().includes(term);
        const result = { name: row.name, domain: row.domain, evidence: row.evidence, matched,
          duplicate: matched && seen.has(key) };
        if (!matched || result.duplicate) return result;
        seen.add(key);
        if (this.jobs.has(key)) reused++;
        else this.jobs.set(key, this.evaluate(row, key));
        return result;
      });
      const result = { reused, calls: this.usage.calls - calls, delivered: this.ledger.size - count };
      this.attempts.push(result);
      return result;
    }

    decide(domain, approve) {
      const job = this.jobs.get(domain);
      if (!job || job.status !== 'review' || typeof approve !== 'boolean') return false;
      job.decision = approve ? 'approved' : 'rejected';
      if (approve) this.deliver(job, 'human');
      else job.status = 'rejected';
      return true;
    }

    csv() {
      const rows = [['Company', 'Domain', 'Signal', 'Source evidence', 'Score (0-6)', 'Approved by']];
      for (const { job, source } of this.ledger.values()) {
        rows.push([job.name, job.domain, job.finding.signal, job.evidence, job.verdict.score, source]);
      }
      return rows.map(row => row.map(x => '"' + String(x).replaceAll('"', '""') + '"').join(',')).join('\r\n') + '\r\n';
    }
  }
  Run.defaults = defaults;
  return Run;
})();
