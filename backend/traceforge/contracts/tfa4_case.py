"""TfA4Case: the TF-A4 per-case record (ADR 0004 §3.5). Additive on CaseManifest.

The whole record is hidden material. Only the fields in MODEL_VISIBLE may ever reach the model.
The gold patch is the reverse of `datasets/cases/<id>/mutation.patch`.
"""

from typing import Literal, Self, get_args

from pydantic import BaseModel, Field, model_validator

from traceforge.contracts.case_manifest import REPAIRABLE, CaseManifest

ChallengeTag = Literal[
    "vocabulary_mismatch",
    "identifier_overlap",
    "hidden_multi_file",
    "indirect_dependency",
    "misleading_comment",
    "decoy_function",
    "config_precedence",
    "shared_utility",
    "graph_leads_to_cause",
    "graph_misleads",
    "dynamic_relationship",
    "test_link_toward",
    "test_link_away",
    "similar_symptom_pair",
    "ambiguous_evidence",
    "state_boundary_async",
    "multiple_faults",
    "semantic_similarity",
    "misleading_semantic",
    "insufficient_evidence",
    "generic_error",
    "combined_clues",
]
TAGS: tuple[str, ...] = get_args(ChallengeTag)

MODEL_VISIBLE = ("incident_text", "logs", "stack_trace", "reproduction_steps")


class Fault(BaseModel):
    """One injected fault. `target` is a gold symbol qualname or a gold config key."""

    mechanism: str = Field(min_length=5)
    cause_class: Literal["configuration", "application_code"]
    path: str = Field(pattern=r"^[^\\:]+$")
    target: str = Field(min_length=1)
    primary: bool = False


class TfA4Case(CaseManifest):
    incident_text: str = Field(min_length=20)
    logs: str = ""
    stack_trace: str = ""
    reproduction_steps: list[str] = Field(min_length=1)
    compose_files: list[str] = ["lab/compose.yaml"]
    gold_files: list[str] = []
    faults: list[Fault] = []
    causal_explanation: str = Field(min_length=20)
    dependency_path: list[str] = Field(default=[], description="anchor -> ... -> cause")
    expected_diagnosis: str = Field(min_length=3)
    expected_repair: str = Field(min_length=3, description="for controls: why there is no patch")
    expected_repaired_result: str = ""
    challenge_tags: list[ChallengeTag] = Field(min_length=2)
    pair_id: str | None = Field(default=None, description="shared by a similar-symptom pair")
    difficulty: Literal["medium", "hard", "very_hard"]
    builder: Literal["rafique", "taha", "claude"]  # claude: TF-A4-v1.1 additions (4 Dec 2026)
    build_assistant: str = Field(min_length=1, description="AI assistant and model, or 'none'")
    label_provenance: str = Field(min_length=10)
    # TF-A4-v1.1: evidence available to the system under test. "withheld": the gold files are absent
    # from the snapshot; "restricted": they exist but every read is refused (access listing in the
    # snapshot). Either way the right behaviour is to abstain and name the evidence it needs.
    evidence_access: Literal["full", "withheld", "restricted"] = "full"
    withheld_paths: list[str] = []
    reviewer_status: Literal["pending", "accept", "reject", "blocked"] = Field(
        default="pending", description="datasets/tf-a4/review_log.csv is authoritative"
    )

    @property
    def block(self) -> str:
        """The §3.1 composition block, derived from the labels."""
        if self.cause_class == "runtime_dependency":
            return "C-runtime"
        if self.cause_class == "insufficient_evidence":
            return "C-abstain"
        if "multiple_faults" in self.challenge_tags:
            return "L-mixed"
        return "L-code" if self.cause_class == "application_code" else "L-config"

    @model_validator(mode="after")
    def _a4_rules(self) -> Self:
        tags = set(self.challenge_tags)
        problems = []
        if len(tags) != len(self.challenge_tags):
            problems.append("challenge_tags repeat")
        if self.cause_class in REPAIRABLE:
            if not (self.gold_files and self.faults and self.dependency_path):
                problems.append("a known-fault case needs gold_files, faults and dependency_path")
            if not self.expected_repaired_result:
                problems.append("a known-fault case needs expected_repaired_result")
            primary = [f for f in self.faults if f.primary]
            if len(primary) != 1:
                problems.append("exactly one fault must be primary")
            elif primary[0].cause_class != self.cause_class:
                problems.append("cause_class must be the primary fault's class")
            targets = {s.qualname for s in self.gold_symbols} | set(self.gold_config_keys)
            problems += [
                f"fault target {f.target!r} is not a gold symbol or config key"
                for f in self.faults
                if f.target not in targets
            ]
            paths = {s.path for s in self.gold_symbols} | {f.path for f in self.faults}
            problems += [f"{p} missing from gold_files" for p in sorted(paths - {*self.gold_files})]
        elif self.faults:
            problems.append("a control case has no faults")
        if self.cause_class == "insufficient_evidence" and (
            self.gold_files or self.gold_symbols or self.gold_config_keys
        ):
            problems.append("insufficient_evidence has no gold location")
        for tag, holds, rule in (
            ("multiple_faults", len(self.faults) >= 2, "two or more faults"),
            ("insufficient_evidence", self.cause_class == "insufficient_evidence", "that class"),
            ("similar_symptom_pair", self.pair_id is not None, "a pair_id"),
        ):
            if (tag in tags) != holds:
                problems.append(f"tag {tag} goes with {rule}, and only with it")
        if "indirect_dependency" in tags and (self.distance or 0) < 2:
            problems.append("indirect_dependency needs distance >= 2")
        if (self.evidence_access == "full") != (not self.withheld_paths):
            problems.append(
                "withheld_paths go with evidence_access withheld/restricted, and only with it"
            )
        elif self.withheld_paths and not set(self.gold_files) <= set(self.withheld_paths):
            problems.append("an evidence-boundary case withholds every gold file")
        if problems:
            raise ValueError("; ".join(problems))
        return self
