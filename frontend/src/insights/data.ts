import { useCallback, useEffect, useState } from 'react'
import { apiGet, errorMessage } from '../shared/api'

/** Read-only snapshots served by GET /insights/* (built from committed result files). */

export interface Frac {
  n: number
  of: number
  rate: number | null
}

export interface Condition {
  id: string
  label: string
  cases: number
  verified: Frac
  diagnosis: Frac
  recall10: Frac
  mrr: number
  abstained: number
  controls: Frac | null
  by_control?: Record<string, string>
  tokens_in: number
  tokens_out: number
  requests: number
}

export interface Paired {
  comparison: string
  n: number
  a_rate: number
  b_rate: number
  a_only: number
  b_only: number
  p_exact: number
  /** RC2 comparisons: exact McNemar p shown for information only (not a pre-specified test). */
  descriptive?: boolean
}

export interface Experiments {
  generated_at: string
  sources: string[]
  model: string
  dataset: string
  conditions: Condition[]
  paired: Paired[]
  interaction: { mean: number; ci95: [number, number]; n: number }
  config_cases: Record<string, Record<string, string>>
  replicates: Record<string, unknown> & { verified_count_per_replicate: number[]; cases_with_3_runs: number }
  robustness: Record<string, Record<string, number>>
  retrieval: { method: string; condition: string; r1: number; r5: number; r10: number; r10_ci: [number, number]; mrr: number }[]
  ablations: { arm: string; 'R@1': number; 'R@10': number; MRR: number; 'dR@10'?: number; 'dR@10_ci95'?: [number, number]; dMRR?: number; dMRR_ci95?: [number, number]; lost_hits?: number; gained_hits?: number }[]
  taxonomy: {
    categories: Record<string, { label: string; cases: number }>
    funnel: Record<string, number>
    strata: Record<string, string>
  }
  cost: { requests: number; failure_rate: number; p50_s: number; p95_s: number; total_usd: number; per_request_usd: number; fallback: number }
  rc2_targeted?: Rc2Targeted
  limitations: string[]
}

export interface Rc2Targeted {
  condition: string
  note: string
  phase_a: { cases: number; after_verified: number; gained: string[]; gained_also_verified_in_an_earlier_condition: string[]; gained_never_verified_before: string[]; still_unverified: Record<string, string> }
  phase_b_verified_sample: { cases: number; after_verified: number; lost: string[] }
  phase_b_controls: { cases: number; correct_before: number; correct_after: number }
  paired_ordinary: { cases: number; gained: number; lost: number }
  noise_reference: { gained: number; lost: number; flip_rate_unverified_to_verified: number | null }
  projection_not_measured?: { point: number; noise_adjusted_point: number; range_using_95ci_of_loss_rate: [number, number]; note: string }
  cost: { cases_run: number; requests: number; list_price_usd: number }
  full_rc2?: {
    cases: number; ordinary: number; ordinary_verified: number; ordinary_verified_final_run_rc1: number
    gained_vs_final: string[]; lost_vs_final: string[]; wilson95_verified_fraction: [number, number]
    diagnosis_correct_ordinary: number; controls: number; controls_diagnosis_correct: number
    controls_diagnosis_correct_final_run: number; caveat: string
  }
  replicates_rc2?: { cases_with_three_runs: number; ordinary_cases: number; verified_per_run: Record<string, number>; cases_verified_in_3_of_3: number; cases_changing_status_between_runs: number }
  d6_round2?: {
    outputs: number
    trust: { n: number; exact: number; cohen_kappa: number; bootstrap95: [number, number] }
    criteria: Record<string, { n: number; exact: number; within_1: number; quadratic_weighted_kappa: number }>
    note: string
  }
  dev_split_rc2?: { cases: number; ordinary: number; ordinary_verified: number; controls: number; controls_diagnosis_correct: number; note: string }
}

export interface RepoSymbol {
  id: string
  kind: string
  name: string
  start: number | null
  end: number | null
}

export interface RepoFile {
  path: string
  lines: number
  symbols: RepoSymbol[]
  in_graph: boolean
}

export interface IncrementalStep {
  step: string
  graph: { reparsed: number; from_cache: number; python_files: number }
  graph_build_s: number
  chunks: number
  index_sync: { new: number; modified: number; deleted: number; moved: number; unchanged: number; texts_embedded: number; reused: number; edge_only_updates: number }
  index_sync_s: number
  verify_problems: number
}

export interface Repository {
  generated_at: string
  repository: string
  services: string[]
  graph_stats: { nodes: number; edges: number; python_files: number; build_s: number }
  files: RepoFile[]
  file_edges: { from: string; to: string; types: Record<string, number> }[]
  symbol_edges: { from: string; to: string; type: string; provenance?: string }[]
  index: {
    live: { model: string; dims: number; chunks: number; indexed_at: string; commit: string } | null
    measured_incremental: { embedding_model: string; steps: IncrementalStep[]; note: string } | null
    not_indexed: { toml_files: string[]; note: string }
  }
}

export interface DemoCase {
  case_id: string
  incident_id: string
  why: string
  service: string
  title: string
  incident_text: string
  logs: string[] | string | null
  stack_trace: string
  difficulty: string | null
  challenge_tags: string[]
  fault_family: string | null
  recorded: boolean
  run: { condition: string; provider: string; model: string; started_at: string; tokens_in: number; tokens_out: number; latency_ms: number }
  outcome: string | null
  diagnosis_class: string | null
  ground_truth: {
    cause_class: string
    gold_files: string[]
    gold_symbols: string[]
    gold_config_keys: string[]
    dependency_path: string[]
    distance: number | null
  }
}

export interface SystemInfo {
  version: string
  env: string
  showcase: boolean
  db: string
  incidents_by_state: Record<string, number>
  incidents_total: number
  model_calls_enabled: boolean
  llm_provider: string
  retrieval: string
  /** Distinct incidents that ever entered each state (audit trail), e.g. VERIFIED before review. */
  incidents_ever_reached: Record<string, number>
  reviews_by_decision: Record<string, number>
  recent_events: { incident_id: string; event_type: string; actor: string; to_state: string | null; created_at: string | null }[]
}

export interface Loaded<T> {
  data: T | null
  error: string | null
  reload: () => void
}

export function useApi<T>(path: string): Loaded<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [key, setKey] = useState(0)
  useEffect(() => {
    let live = true
    setError(null)
    apiGet<T>(path)
      .then((d) => live && setData(d))
      .catch((e) => live && setError(errorMessage(e)))
    return () => {
      live = false
    }
  }, [path, key])
  const reload = useCallback(() => setKey((k) => k + 1), [])
  return { data, error, reload }
}

export const pct = (r: number | null | undefined, digits = 1) => (r == null ? '—' : `${(r * 100).toFixed(digits)}%`)
export const fracText = (f: Frac | null) => (f ? `${f.n}/${f.of}` : '—')
