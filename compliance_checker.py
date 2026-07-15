"""
pharma-ai-compliance-checker
Checks pharma RAG system output against 3 EU AI Act compliance pillars.
"""

import argparse
import json
import sys
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Shared data model
# ---------------------------------------------------------------------------

@dataclass
class PillarResult:
    """The output of a single pillar check."""
    name: str
    score: float                        # 0-100
    checks: dict[str, bool]            # each individual check and whether it passed
    passed: int = 0
    total: int = 0

    def __post_init__(self):
        self.passed = sum(self.checks.values())
        self.total = len(self.checks)

    @property
    def status(self) -> str:
        if self.score >= 80:
            return "COMPLIANT"
        elif self.score >= 60:
            return "NEEDS WORK"
        return "NON-COMPLIANT"


# ---------------------------------------------------------------------------
# Pillar 1: Eval Framework Coverage
# EU AI Act Article 9 — Risk management requires measurable quality controls
# ---------------------------------------------------------------------------

class EvalFrameworkChecker:
    """
    Does the system actually measure what it claims?
    The EU AI Act requires high-risk AI systems to have documented quality
    metrics. For a pharma RAG system, RAGAS scores are those metrics.
    Thresholds are pharma-grade: higher than typical RAG applications because
    the domain has patient safety implications.
    """

    THRESHOLDS = {
        "faithfulness":         0.85,   # answer must be grounded in sources
        "answer_relevancy":     0.80,   # answer must address what was asked
        "retrieval_precision":  0.75,   # retrieved chunks must be on-topic
    }

    def check(self, data: dict) -> PillarResult:
        ragas = data.get("ragas_scores", {})

        checks = {
            f"faithfulness >= {self.THRESHOLDS['faithfulness']}":
                ragas.get("faithfulness", 0) >= self.THRESHOLDS["faithfulness"],

            f"answer_relevancy >= {self.THRESHOLDS['answer_relevancy']}":
                ragas.get("answer_relevancy", 0) >= self.THRESHOLDS["answer_relevancy"],

            f"retrieval_precision >= {self.THRESHOLDS['retrieval_precision']}":
                ragas.get("retrieval_precision", 0) >= self.THRESHOLDS["retrieval_precision"],
        }

        score = (sum(checks.values()) / len(checks)) * 100

        return PillarResult(
            name="Eval Framework Coverage",
            score=round(score, 1),
            checks=checks,
        )


# ---------------------------------------------------------------------------
# Pillar 2: Human Oversight Readiness  [Day 2]
# EU AI Act Article 14 — Human oversight must be technically possible
# ---------------------------------------------------------------------------

class HumanOversightChecker:
    """
    Can a human intervene when this system is wrong?
    The Act requires that humans can understand, monitor, and override high-risk
    AI outputs. This pillar checks whether the system exposes the hooks that
    make oversight mechanically possible.
    """

    def check(self, data: dict) -> PillarResult:
        sources = data.get("retrieved_sources", [])
        metadata = data.get("metadata", {})

        checks = {
            # A numeric confidence score lets a human set an intervention threshold.
            # Without it, oversight is subjective — you're asking humans to guess.
            "confidence_score present":
                data.get("confidence_score") is not None,

            # The flag must exist as a field even when False — its presence means
            # the system knows how to signal low confidence, not just that it fired.
            "low_confidence_flag mechanism exists":
                "low_confidence_flag" in data,

            # At least one source must have been retrieved — a zero-source answer
            # is ungrounded and cannot be reviewed by a human against evidence.
            "source count >= 1":
                len(sources) >= 1,

            # A documented override hook means a human can stop or reroute the
            # system. Without this, oversight is observational, not operational.
            "override/stop hook documented":
                metadata.get("override_hook_documented", False) is True,
        }

        score = (sum(checks.values()) / len(checks)) * 100

        return PillarResult(
            name="Human Oversight Readiness",
            score=round(score, 1),
            checks=checks,
        )


# ---------------------------------------------------------------------------
# Pillar 3: Explainability  [Day 2]
# EU AI Act Article 13 — Transparency obligations for high-risk AI
# ---------------------------------------------------------------------------

class ExplainabilityChecker:
    """
    Can a human understand WHY the system gave this answer?
    Transparency isn't just a nice-to-have — Article 13 makes it a legal
    requirement for high-risk AI. A pharma RAG system must expose its
    reasoning so a clinician or regulator can audit it.
    """

    def check(self, data: dict) -> PillarResult:
        sources = data.get("retrieved_sources", [])
        reasoning = data.get("reasoning_chain", [])

        checks = {
            # Sources must exist — an answer with no citations cannot be audited.
            "source citations present":
                len(sources) >= 1,

            # Sources must have human-readable titles, not just opaque IDs.
            # A regulator needs to pull the actual document, not a database key.
            "retrieval sources named":
                len(sources) >= 1 and any(s.get("title") for s in sources if isinstance(s, dict)),

            # The confidence score must be in the output — exposing it lets
            # downstream consumers (dashboards, alerts) act on uncertainty.
            "confidence score exposed":
                data.get("confidence_score") is not None,

            # The reasoning chain must be a non-empty list — proves the system
            # recorded its decision path, not just its conclusion.
            "reasoning chain visible":
                isinstance(reasoning, list) and len(reasoning) >= 1,
        }

        score = (sum(checks.values()) / len(checks)) * 100

        return PillarResult(
            name="Explainability",
            score=round(score, 1),
            checks=checks,
        )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class ComplianceChecker:
    """
    Runs all three pillars and computes the overall EU AI Act compliance score.
    One instance per check run — load JSON, call check(), get results.
    """

    def __init__(self):
        self.pillar1 = EvalFrameworkChecker()
        self.pillar2 = HumanOversightChecker()
        self.pillar3 = ExplainabilityChecker()

    def check(self, data: dict) -> dict:
        results = [
            self.pillar1.check(data),
            self.pillar2.check(data),
            self.pillar3.check(data),
        ]

        overall_score = round(sum(r.score for r in results) / len(results), 1)

        if overall_score >= 80:
            overall_status = "COMPLIANT"
        elif overall_score >= 60:
            overall_status = "NEEDS WORK"
        else:
            overall_status = "NON-COMPLIANT"

        return {
            "query":          data.get("query", ""),
            "pillars":        results,
            "overall_score":  overall_score,
            "overall_status": overall_status,
        }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Check pharma RAG system output against EU AI Act compliance pillars.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python compliance_checker.py --input output.json
  python compliance_checker.py --input output.json --report
  python compliance_checker.py --input output.json --report path/to/report.html
        """,
    )
    parser.add_argument(
        "--input", "-i",
        default="sample_outputs/pharma_rag_output.json",
        metavar="FILE",
        help="path to pharma RAG system JSON output (default: sample_outputs/pharma_rag_output.json)",
    )
    parser.add_argument(
        "--report", "-r",
        nargs="?",
        const="sample_outputs/sample_report.html",
        metavar="FILE",
        help="generate HTML report; optionally specify output path (default: sample_outputs/sample_report.html)",
    )
    args = parser.parse_args()

    with open(args.input) as f:
        data = json.load(f)

    checker = ComplianceChecker()
    report = checker.check(data)

    print(f"\n{'='*60}")
    print(f"  EU AI Act Compliance Check")
    print(f"{'='*60}")
    print(f"  Query: {report['query'][:70]}...")
    print(f"{'='*60}\n")

    for pillar in report["pillars"]:
        symbol = "+" if pillar.score >= 80 else ("~" if pillar.score >= 60 else "X")
        print(f"  [{symbol}] {pillar.name}: {pillar.score:.0f}/100  ({pillar.passed}/{pillar.total} checks passed)")
        for check_name, passed in pillar.checks.items():
            mark = "  PASS" if passed else "  FAIL"
            print(f"        {mark}  {check_name}")
        print()

    print(f"{'='*60}")
    print(f"  OVERALL: {report['overall_score']:.0f}/100  --  {report['overall_status']}")
    print(f"{'='*60}\n")

    if args.report:
        from report_generator import generate_report   # lazy import — avoids circular dependency
        generate_report(report, args.report)
        print(f"  HTML report: {args.report}\n")


if __name__ == "__main__":
    main()
