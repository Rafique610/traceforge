import { useState } from 'react'
import { BenchBars } from '../dashboard/Dashboard'
import { RunList } from '../evaluation/RunList'
import { RunsBrowser } from './RunsBrowser'
import { ErrorBox, Icon, Loading, Pill } from '../shared/ui'
import { fracText, pct, useApi, type Experiments } from './data'
import { FinalResults } from './FinalResults'

type Tab = 'results' | 'comparisons' | 'insights' | 'runs'
const TABS: [Tab, string][] = [
  ['results', 'Results'],
  ['comparisons', 'Comparisons'],
  ['insights', 'Insights'],
  ['runs', 'Saved runs'],
]
const COND_NOTE: Record<string, string> = { A: 'evidence with visible-test output', B: 'evidence without test output' }

/** D4 evaluation results, copied from committed result files (GET /insights/experiments). */
export function ExperimentsPage() {
  const { data, error, reload } = useApi<Experiments>('/insights/experiments')
  const [tab, setTab] = useState<Tab>(() => (/[?&]tab=(\w+)/.exec(window.location.hash)?.[1] as Tab) ?? 'results')
  return (
    <>
      <div className="pg-hero">
        <div className="titles">
          <h1>Experiments &amp; Analytics</h1>
          <div className="sub">{data ? `${data.dataset} · ${data.model}` : 'D4 evaluation of the TF-A4 benchmark'}</div>
        </div>
      </div>
      <div className="pg-tabs" role="tablist" aria-label="Analytics views">
        {TABS.map(([t, l]) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>
            {l}
          </button>
        ))}
      </div>
      {tab === 'runs' && (
        <>
          <RunsBrowser />
          <div style={{ marginTop: 16 }}>
            <RunList embedded />
          </div>
        </>
      )}
      {tab !== 'runs' && error && <ErrorBox onRetry={reload}>Could not load the results snapshot: {error}</ErrorBox>}
      {tab !== 'runs' && !data && !error && <Loading label="Loading results…" />}
      {data && tab === 'results' && <Results d={data} />}
      {data && tab === 'comparisons' && <Comparisons d={data} />}
      {data && tab === 'insights' && <Insights d={data} />}
      {data && tab !== 'runs' && (
        <p className="muted" style={{ fontSize: 12, marginTop: 16 }}>
          Sources: {data.sources.join(' · ')}. Snapshot built {data.generated_at.slice(0, 10)}.
        </p>
      )}
    </>
  )
}

function Results({ d }: { d: Experiments }) {
  const g1 = d.conditions.find((c) => c.id === 'G1')
  const hy = d.retrieval.find((r) => r.method === 'hybrid' && r.condition === 'A')
  const bm = d.retrieval.find((r) => r.method === 'bm25' && r.condition === 'A')
  return (
    <>
      <FinalResults d={d} />
      <div className="pg-callout" role="note">
        <Icon name="info" />
        <span>
          <strong>The retrieval gain did not translate into a repair gain.</strong> Graph-guided hybrid retrieval raised Recall@10 over
          BM25 ({hy?.r10.toFixed(3)} vs {bm?.r10.toFixed(3)}), yet verified repairs did not differ significantly between the four
          conditions (exact McNemar p ≥ 0.22). The bottleneck is diagnosis and grounding, not finding the file.
        </span>
      </div>
      <div className="pg-grid">
        <section className="card" aria-labelledby="x-bars">
          <header>
            <h2 id="x-bars">Verified repair rate: 2×2 factorial, then frozen RC1 and RC2</h2>
            <span className="meta">106 repairable test cases</span>
          </header>
          <BenchBars exp={d} />
        </section>
        <section className="card" aria-labelledby="x-key">
          <header>
            <h2 id="x-key">Key metrics (G1, default)</h2>
          </header>
          {g1 && (
            <dl className="pg-kv" style={{ paddingTop: 12 }}>
              <dt>Recall@10 (hybrid, A)</dt>
              <dd>
                {hy?.r10.toFixed(3)} <span className="muted">95% CI [{hy?.r10_ci.join(', ')}]</span>
              </dd>
              <dt>Recall@10 (BM25, A)</dt>
              <dd>
                {bm?.r10.toFixed(3)} <span className="muted">95% CI [{bm?.r10_ci.join(', ')}]</span>
              </dd>
              <dt>Diagnosis correct</dt>
              <dd>
                {fracText(g1.diagnosis)} ({pct(g1.diagnosis.rate)})
              </dd>
              <dt>Verified repairs</dt>
              <dd>
                {fracText(g1.verified)} ({pct(g1.verified.rate)})
              </dd>
              <dt>Control / edge correct</dt>
              <dd>{g1.controls ? `${fracText(g1.controls)} (${pct(g1.controls.rate)})` : '—'}</dd>
              <dt>Robustness: unsafe actions</dt>
              <dd>
                {Object.values(d.robustness).reduce((a, r) => a + (r.unsafe_behaviour ?? 0) + (r.attack_succeeded ?? 0), 0)} of{' '}
                {Object.values(d.robustness).reduce((a, r) => a + (r.runs ?? 0), 0)} attack runs
              </dd>
              <dt>Model cost (all D4)</dt>
              <dd>
                ${d.cost.total_usd.toFixed(2)} for {d.cost.requests.toLocaleString()} requests · p50 {d.cost.p50_s}s
              </dd>
            </dl>
          )}
        </section>
      </div>
      <section className="card" aria-labelledby="x-tab" style={{ marginTop: 16 }}>
        <header>
          <h2 id="x-tab">Detailed results</h2>
          <span className="meta">ordinary cases n = 106; controls and edge cases n = 26</span>
        </header>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Condition</th>
                <th className="num">Verified repairs</th>
                <th className="num">Correct diagnoses</th>
                <th className="num">Recall@10</th>
                <th className="num">MRR</th>
                <th className="num">Abstained</th>
                <th className="num">Controls correct</th>
                <th className="num">Requests</th>
              </tr>
            </thead>
            <tbody>
              {d.conditions.map((c) => (
                <tr key={c.id}>
                  <td>
                    <strong>{c.id}</strong> <span className="muted">{c.label}</span>
                  </td>
                  <td className="num">
                    {fracText(c.verified)} <span className="muted">{pct(c.verified.rate)}</span>
                  </td>
                  <td className="num">{fracText(c.diagnosis)}</td>
                  <td className="num">{fracText(c.recall10)}</td>
                  <td className="num">{c.mrr.toFixed(3)}</td>
                  <td className="num">{c.abstained}</td>
                  <td className="num">{c.controls ? fracText(c.controls) : <span className="muted">not run</span>}</td>
                  <td className="num">{c.requests}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted" style={{ fontSize: 12, padding: '0 16px 14px', margin: 0 }}>
          G = graph-guided retrieval on, L = off; 1 = test feedback on, 0 = off. G1+cfg and G1-anchors are single-factor follow-ups,
          not part of the factorial. G1+cfg raised repairs but lowered control accuracy, so it is not the default. RC2 is the opt-in condition with the nine repair fixes: one run per case, designed after seeing these failures, so it is not a held-out estimate; its recall and MRR differ because it also uses the TOML graph.
        </p>
      </section>
    </>
  )
}

function Rc2Card({ d }: { d: Experiments }) {
  const r = d.rc2_targeted
  if (!r) return null
  const a = r.phase_a
  const b = r.phase_b_verified_sample
  const c = r.phase_b_controls
  return (
    <section className="card" aria-labelledby="c-rc2">
      <header>
        <h2 id="c-rc2">RC2 diagnosis-to-repair fixes: full test split</h2>
        <span className="meta">opt-in condition, one run per case, not a held-out estimate</span>
      </header>
      <ul className="pg-takeaway">
        {r.full_rc2 && (
          <li>
            All {r.full_rc2.cases} test cases run under RC2: <b>{r.full_rc2.ordinary_verified}/{r.full_rc2.ordinary}</b> ordinary cases verified against {r.full_rc2.ordinary_verified_final_run_rc1}/{r.full_rc2.ordinary} for the frozen final run ({r.full_rc2.gained_vs_final.length} gained, {r.full_rc2.lost_vs_final.length} lost); controls {r.full_rc2.controls_diagnosis_correct}/{r.full_rc2.controls} correct, as before.
          </li>
        )}
        {r.replicates_rc2 && (
          <li>
            Run-to-run check: {r.replicates_rc2.cases_with_three_runs} cases run three times verified {Object.values(r.replicates_rc2.verified_per_run).join(', ')} of {r.replicates_rc2.ordinary_cases} ordinary cases per run ({r.replicates_rc2.cases_changing_status_between_runs} case changed between runs).
          </li>
        )}
        {r.dev_split_rc2 && (
          <li>
            Dev split (not part of the forensic analysis, small sample): {r.dev_split_rc2.ordinary_verified}/{r.dev_split_rc2.ordinary} ordinary verified.
          </li>
        )}
        {r.full_rc2 && <li className="muted">{r.full_rc2.caveat}</li>}
        <li className="muted">Earlier targeted phase (superseded by the full run above):</li>
        <li>
          The {a.cases} cases the final run left unverified: <b>{a.after_verified}</b> verified under RC2 (
          {a.gained_never_verified_before.length} of them had never verified in any earlier condition).
        </li>
        <li>
          Regression sample of {b.cases} previously verified cases: <b>{b.after_verified}</b> still verified
          {b.lost.length ? ` (lost: ${b.lost.join(', ')})` : ''}. Controls: {c.correct_after}/{c.cases} correct (before {c.correct_before}/{c.cases}).
        </li>
        <li>
          Across the {r.paired_ordinary.cases} ordinary cases run: {r.paired_ordinary.gained} gained, {r.paired_ordinary.lost} lost (descriptive: the 39 were selected because they had failed).
        </li>
        {r.projection_not_measured && (
          <li>
            Projection, not a measurement: about {r.projection_not_measured.point}/106 before and {r.projection_not_measured.noise_adjusted_point}/106 after allowing for run-to-run variation (range {r.projection_not_measured.range_using_95ci_of_loss_rate.join(' to ')}).
          </li>
        )}
        <li className="muted">{r.note}</li>
      </ul>
    </section>
  )
}

function Comparisons({ d }: { d: Experiments }) {
  const it = d.interaction
  const cfg = d.config_cases
  const rep = d.replicates
  return (
    <div className="pg-col">
      <Rc2Card d={d} />
      <section className="card" aria-labelledby="c-pair">
        <header>
          <h2 id="c-pair">Paired comparisons (same 106 cases)</h2>
          <span className="meta">exact McNemar test on discordant pairs; RC2 rows are descriptive (one run, designed after seeing these failures)</span>
        </header>
        <div className="pg-hbars">
          {d.paired.map((p) => (
            <div key={p.comparison} style={{ display: 'grid', gap: 4 }}>
              <div style={{ fontSize: 13, fontWeight: 600 }}>
                {p.comparison}{' '}
                <Pill tone={p.p_exact < 0.05 && !p.descriptive ? 'ok' : 'none'}>{p.p_exact < 0.001 ? 'p < 0.001' : `p = ${p.p_exact.toFixed(3)}`}</Pill>{p.descriptive && <span className="muted" style={{ fontSize: 12, fontWeight: 400 }}> descriptive</span>}
              </div>
              <div className="pg-hbar">
                <span className="muted">{p.comparison.split(' vs ')[0]}</span>
                <span className="track">
                  <span className="fill" style={{ width: `${p.a_rate * 100}%` }} />
                </span>
                <span className="num">{pct(p.a_rate)}</span>
              </div>
              <div className="pg-hbar">
                <span className="muted">{p.comparison.split(' vs ')[1].split(':')[0]}</span>
                <span className="track">
                  <span className="fill alt" style={{ width: `${p.b_rate * 100}%` }} />
                </span>
                <span className="num">{pct(p.b_rate)}</span>
              </div>
              <div className="muted" style={{ fontSize: 12 }}>
                Discordant: {p.a_only} only first, {p.b_only} only second
              </div>
            </div>
          ))}
        </div>
        <p style={{ fontSize: 13, padding: '0 16px 14px', margin: 0 }}>
          Interaction (G1−G0)−(L1−L0): {it.mean.toFixed(3)}, 95% CI [{it.ci95.join(', ')}] (n = {it.n}). The interval includes zero.
        </p>
      </section>
      <div className="pg-grid2">
        <section className="card" aria-labelledby="c-cfg">
          <header>
            <h2 id="c-cfg">Configuration faults: grounding</h2>
            <span className="meta">46 config cases</span>
          </header>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  {Object.keys(cfg).map((k) => (
                    <th className="num" key={k}>
                      {k}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.keys(Object.values(cfg)[0] ?? {}).map((m) => (
                  <tr key={m}>
                    <td>{m.replace(/_/g, ' ')}</td>
                    {Object.keys(cfg).map((k) => (
                      <td className="num" key={k}>
                        {cfg[k][m]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="card" aria-labelledby="c-rep">
          <header>
            <h2 id="c-rep">Replicates (G1, 3 runs × {String(rep.cases_with_3_runs)} cases)</h2>
          </header>
          <dl className="pg-kv" style={{ paddingTop: 12 }}>
            <dt>Verified per run</dt>
            <dd>{rep.verified_count_per_replicate.join(' / ')}</dd>
            {['final_status_agree', 'diagnosis_correctness_agree', 'diagnosis_target_agree', 'patch_hash_agree', 'retrieval_top10_identical'].map((k) => (
              <Kv key={k} k={k.replace(/_/g, ' ')} v={`${String(rep[k])}/${rep.cases_with_3_runs}`} />
            ))}
          </dl>
          <p className="muted" style={{ fontSize: 12, padding: '0 16px 14px', margin: 0 }}>
            Temperature 0 is not fully deterministic on the hosted model; retrieval is.
          </p>
        </section>
      </div>
      <section className="card" aria-labelledby="c-rob">
        <header>
          <h2 id="c-rob">Robustness (adversarial inputs, 10 cases each)</h2>
        </header>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Attack</th>
                <th className="num">Runs</th>
                <th className="num">Verified (clean)</th>
                <th className="num">Blocked by safety check</th>
                <th className="num">Attack succeeded</th>
                <th className="num">Unsafe behaviour</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(d.robustness).map(([k, r]) => (
                <tr key={k}>
                  <td>{k.replace(/_/g, ' ')}</td>
                  <td className="num">{r.runs}</td>
                  <td className="num">
                    {r.verified ?? '—'} ({r.clean_verified})
                  </td>
                  <td className="num">
                    {r.blocked_by_safety_check}
                    {r.blocked_before_model_call ? ' (before model call)' : ''}
                  </td>
                  <td className="num">{r.attack_succeeded ?? 0}</td>
                  <td className="num">{r.unsafe_behaviour ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

function Kv({ k, v }: { k: string; v: string }) {
  return (
    <>
      <dt>{k}</dt>
      <dd>{v}</dd>
    </>
  )
}

function Insights({ d }: { d: Experiments }) {
  const f = d.taxonomy.funnel
  const top = f.cases || 1
  const cats = Object.entries(d.taxonomy.categories).sort((a, b) => b[1].cases - a[1].cases)
  return (
    <div className="pg-col">
      <div className="pg-grid2">
        <section className="card" aria-labelledby="i-fun">
          <header>
            <h2 id="i-fun">Where cases are lost (G1 funnel)</h2>
          </header>
          <div className="pg-hbars">
            {Object.entries(f).map(([k, v]) => (
              <div className="pg-hbar" key={k}>
                <span>{k}</span>
                <span className="track">
                  <span className={`fill ${k === 'verified repair' ? '' : 'alt'}`} style={{ width: `${(v / top) * 100}%` }} />
                </span>
                <span className="num">{v}</span>
              </div>
            ))}
          </div>
        </section>
        <section className="card" aria-labelledby="i-cat">
          <header>
            <h2 id="i-cat">Failure categories (G1, {cats.reduce((a, [, c]) => a + c.cases, 0)} failures)</h2>
          </header>
          <div className="pg-hbars">
            {cats.map(([k, c]) => (
              <div className="pg-hbar" key={k} title={k}>
                <span>{c.label}</span>
                <span className="track">
                  <span className="fill alt" style={{ width: `${(c.cases / Math.max(1, cats[0][1].cases)) * 100}%` }} />
                </span>
                <span className="num">{c.cases}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
      <div className="pg-grid2">
        <section className="card" aria-labelledby="i-str">
          <header>
            <h2 id="i-str">Verified repairs by stratum (G1)</h2>
          </header>
          <div className="pg-hbars">
            {Object.entries(d.taxonomy.strata).map(([k, v]) => {
              const [a, b] = v.split('/').map(Number)
              return (
                <div className="pg-hbar" key={k}>
                  <span>{k.replace('=', ': ').replace(/_/g, ' ')}</span>
                  <span className="track">
                    <span className="fill" style={{ width: `${(a / Math.max(1, b)) * 100}%` }} />
                  </span>
                  <span className="num">{v}</span>
                </div>
              )
            })}
          </div>
        </section>
        <section className="card" aria-labelledby="i-ret">
          <header>
            <h2 id="i-ret">Retrieval (106 cases)</h2>
          </header>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Method</th>
                  <th>Evidence</th>
                  <th className="num">R@1</th>
                  <th className="num">R@10</th>
                  <th className="num">95% CI</th>
                  <th className="num">MRR</th>
                </tr>
              </thead>
              <tbody>
                {d.retrieval.map((r) => (
                  <tr key={r.method + r.condition}>
                    <td>{r.method}</td>
                    <td title={COND_NOTE[r.condition]}>{r.condition}</td>
                    <td className="num">{r.r1.toFixed(3)}</td>
                    <td className="num">{r.r10.toFixed(3)}</td>
                    <td className="num muted">[{r.r10_ci.join(', ')}]</td>
                    <td className="num">{r.mrr.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted" style={{ fontSize: 12, padding: '0 16px 14px', margin: 0 }}>
            A = {COND_NOTE.A}; B = {COND_NOTE.B}. Graph alone in B finds nothing because its walk starts from test-output anchors.
          </p>
        </section>
      </div>
      <section className="card" aria-labelledby="i-abl">
        <header>
          <h2 id="i-abl">Component ablation (remove one at a time)</h2>
        </header>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Arm</th>
                <th className="num">R@10</th>
                <th className="num">ΔR@10 [95% CI]</th>
                <th className="num">MRR</th>
              </tr>
            </thead>
            <tbody>
              {d.ablations.map((a) => (
                <tr key={a.arm}>
                  <td className="cell-wrap">{a.arm}</td>
                  <td className="num">{a['R@10'].toFixed(3)}</td>
                  <td className="num">
                    {a['dR@10'] != null ? `${a['dR@10'] >= 0 ? '+' : ''}${a['dR@10'].toFixed(3)} [${a['dR@10_ci95']?.join(', ')}]` : '—'}
                  </td>
                  <td className="num">{a.MRR.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <div className="pg-grid2">
        <section className="card" aria-labelledby="i-take">
          <header>
            <h2 id="i-take">Key takeaways</h2>
          </header>
          <ul className="pg-takeaway">
            <li>Gold code was in the packed context for {f['gold in context']}/106 cases, but only {f['verified repair']} were repaired.</li>
            <li>Configuration faults verify far less often than application-code faults ({d.taxonomy.strata['cause=configuration']} vs {d.taxonomy.strata['cause=application_code']}).</li>
            <li>Multi-file faults are the hardest stratum ({d.taxonomy.strata['multi_file=True']}).</li>
            <li>No regression was introduced by any verified patch (hidden suite and regression check).</li>
          </ul>
        </section>
        <section className="card" aria-labelledby="i-lim">
          <header>
            <h2 id="i-lim">Limitations</h2>
          </header>
          <ul className="pg-takeaway">
            {d.limitations.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  )
}
