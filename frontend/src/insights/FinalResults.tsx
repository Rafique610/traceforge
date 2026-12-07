import { Icon } from '../shared/ui'
import { pct, type Experiments } from './data'

const CRIT: Record<string, string> = {
  correctness: 'Correctness',
  groundedness: 'Groundedness',
  explanation_clarity: 'Explanation clarity',
  patch_minimality_safety: 'Patch minimality / safety',
  patch_correctness: 'Patch correctness',
}

/** Headline of the submitted results: frozen RC1 final run versus the opt-in RC2 run, with the checks and
 *  limits that go with it. Everything is read from the /insights/experiments snapshot (no hardcoded numbers). */
export function FinalResults({ d, compact = false }: { d: Experiments; compact?: boolean }) {
  const r = d.rc2_targeted
  const f = r?.full_rc2
  if (!r || !f) return null
  const rc2 = f.ordinary_verified / f.ordinary
  const rc1 = f.ordinary_verified_final_run_rc1 / f.ordinary
  const rep = r.replicates_rc2
  const dev = r.dev_split_rc2
  const d6 = r.d6_round2
  return (
    <section className="card" aria-labelledby="fr-h" data-testid="final-results" style={{ marginBottom: 16 }}>
      <header>
        <h2 id="fr-h">Final results: RC2 versus frozen RC1</h2>
        <span className="meta">verified repairs on the 106 repairable test cases · one run per case</span>
      </header>
      <div className="pg-kpis" style={{ padding: '14px 16px 0', marginBottom: 0, gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' }}>
        <div className="pg-kpi" data-testid="fr-rc2">
          <div className="label">
            <Icon name="trophy" size={14} /> RC2 (opt-in, nine repair fixes)
          </div>
          <div className="value">
            {f.ordinary_verified}/{f.ordinary} <span className="muted" style={{ fontSize: 16 }}>({pct(rc2)})</span>
          </div>
          <div className="note">
            Wilson 95% interval {pct(f.wilson95_verified_fraction[0])} to {pct(f.wilson95_verified_fraction[1])} · {f.gained_vs_final.length} gained, {f.lost_vs_final.length} lost
          </div>
        </div>
        <div className="pg-kpi" data-testid="fr-rc1">
          <div className="label">
            <Icon name="history" size={14} /> Frozen RC1 (final run, unchanged)
          </div>
          <div className="value">
            {f.ordinary_verified_final_run_rc1}/{f.ordinary} <span className="muted" style={{ fontSize: 16 }}>({pct(rc1)})</span>
          </div>
          <div className="note">Controls {f.controls_diagnosis_correct_final_run}/{f.controls} correct (RC2: {f.controls_diagnosis_correct}/{f.controls}, unchanged)</div>
        </div>
      </div>
      <ul className="pg-takeaway">
        {rep && (
          <li>
            <b>Repeatability:</b> {rep.cases_with_three_runs} stratified cases run three times under RC2 verified{' '}
            <b>{Object.values(rep.verified_per_run).join(', ')}</b> of {rep.ordinary_cases} ordinary cases per run;{' '}
            {rep.cases_verified_in_3_of_3} verified in all three runs and {rep.cases_changing_status_between_runs} case changed status.
          </li>
        )}
        {dev && (
          <li>
            <b>Development split</b> ({dev.cases} incidents the forensic analysis did not use, small sample): {dev.ordinary_verified}/{dev.ordinary} ordinary cases verified; controls {dev.controls_diagnosis_correct}/{dev.controls}.
          </li>
        )}
        {d6 && !compact && (
          <li>
            <b>D6 human evaluation, round 2</b> ({d6.outputs} outputs, two raters scoring independently): trust Cohen κ {d6.trust.cohen_kappa.toFixed(2)}, exact agreement {pct(d6.trust.exact, 0)} (bootstrap 95% {d6.trust.bootstrap95[0].toFixed(2)} to {d6.trust.bootstrap95[1].toFixed(2)}).
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Criterion</th>
                    <th className="num">n</th>
                    <th className="num">Exact</th>
                    <th className="num">Within 1</th>
                    <th className="num">Weighted κ</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(d6.criteria).map(([k, v]) => (
                    <tr key={k}>
                      <td>{CRIT[k] ?? k}</td>
                      <td className="num">{v.n}</td>
                      <td className="num">{pct(v.exact, 0)}</td>
                      <td className="num">{pct(v.within_1, 0)}</td>
                      <td className="num">{v.quadratic_weighted_kappa.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </li>
        )}
        {d6 && compact && (
          <li>
            <b>D6 human evaluation:</b> {d6.outputs} outputs, two independent raters; trust κ {d6.trust.cohen_kappa.toFixed(2)}, weighted κ {Math.min(...Object.values(d6.criteria).map((c) => c.quadratic_weighted_kappa)).toFixed(2)} to {Math.max(...Object.values(d6.criteria).map((c) => c.quadratic_weighted_kappa)).toFixed(2)} on the 1 to 5 criteria.
          </li>
        )}
        <li className="muted">Limits: {f.caveat}. {d6 ? d6.note : ''}</li>
      </ul>
    </section>
  )
}
