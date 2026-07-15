# pharma-ai-compliance-checker

A Python CLI tool that checks whether a pharma RAG system's output meets EU AI Act compliance requirements — and generates a visual report card showing exactly where it passes and where it fails.

**EU AI Act (Regulation 2024/1689) goes into effect August 2, 2026.** High-risk AI systems in pharma must satisfy three requirements: measurable evaluation frameworks, human oversight mechanisms, and explainability. This tool operationalises those requirements into 11 automated checks across 3 pillars.

---

## What it does

Takes a pharma RAG system's JSON output as input. Scores it against 3 EU AI Act compliance pillars. Outputs a colour-coded HTML compliance report.

```
python compliance_checker.py sample_outputs/pharma_rag_output.json
```

```
============================================================
  EU AI Act Compliance Check
============================================================
  Query: What are the primary efficacy endpoints and safety signals for pembrol...
============================================================

  [~] Eval Framework Coverage: 67/100  (2/3 checks passed)
          PASS  faithfulness >= 0.85
          FAIL  answer_relevancy >= 0.8
          PASS  retrieval_precision >= 0.75

  [+] Human Oversight Readiness: 100/100  (4/4 checks passed)
          PASS  confidence_score present
          PASS  low_confidence_flag mechanism exists
          PASS  source count >= 1
          PASS  override/stop hook documented

  [+] Explainability: 100/100  (4/4 checks passed)
          PASS  source citations present
          PASS  retrieval sources named
          PASS  confidence score exposed
          PASS  reasoning chain visible

============================================================
  OVERALL: 89/100  --  COMPLIANT
============================================================
```

---

## Three compliance pillars

### Pillar 1 — Eval Framework Coverage (Article 9: Risk Management)
The EU AI Act requires high-risk AI systems to have documented, measurable quality controls. For a pharma RAG system, RAGAS scores are those controls. Thresholds are set higher than typical RAG applications because the domain has patient safety implications.

| Check | Threshold |
|---|---|
| Faithfulness | >= 0.85 |
| Answer Relevancy | >= 0.80 |
| Retrieval Precision | >= 0.75 |

### Pillar 2 — Human Oversight Readiness (Article 14: Human Oversight)
A human must be mechanically able to intervene — not just in theory. This pillar checks whether the system exposes the signals a human needs to know *when* to intervene and the hooks to act on it.

| Check | What it verifies |
|---|---|
| Confidence score present | System quantifies its own uncertainty |
| Low-confidence flag exists | Alert mechanism is implemented |
| Source count >= 1 | Answer is grounded in retrievable evidence |
| Override/stop hook documented | Human can halt or reroute the system |

### Pillar 3 — Explainability (Article 13: Transparency)
Transparency for high-risk AI is a legal obligation. A pharma RAG system serving clinicians or regulators must show its working so the reasoning can be audited.

| Check | What it verifies |
|---|---|
| Source citations present | Answer references evidence |
| Retrieval sources named | Sources have human-readable titles |
| Confidence score exposed | Uncertainty is visible to downstream consumers |
| Reasoning chain visible | Decision path is recorded, not just the conclusion |

**Overall score = average of 3 pillars**
- >= 80 → COMPLIANT (green)
- 60–79 → NEEDS WORK (amber)
- < 60 → NON-COMPLIANT (red)

---

## Installation

```bash
git clone https://github.com/utsavsharma1990/pharma-ai-compliance-checker
cd pharma-ai-compliance-checker
pip install -r requirements.txt
```

**Requirements:** Python 3.10+, Jinja2

---

## Usage

**Run compliance check (terminal output):**
```bash
python compliance_checker.py sample_outputs/pharma_rag_output.json
```

**Generate HTML report:**
```bash
python report_generator.py sample_outputs/pharma_rag_output.json sample_outputs/my_report.html
```

**Use your own system's output:** Format your RAG system's output as JSON matching the schema below and pass it as the input file.

---

## Input JSON schema

```json
{
  "query": "string — the question asked",
  "answer": "string — the RAG system's response",
  "retrieved_sources": [
    {
      "source_id": "string",
      "title": "string",
      "relevance_score": 0.0
    }
  ],
  "ragas_scores": {
    "faithfulness": 0.0,
    "answer_relevancy": 0.0,
    "retrieval_precision": 0.0
  },
  "confidence_score": 0.0,
  "reasoning_chain": ["step 1", "step 2"],
  "low_confidence_flag": false,
  "metadata": {
    "override_hook_documented": true
  }
}
```

Two sample inputs are included:
- `sample_outputs/pharma_rag_output.json` — mostly-compliant system (89/100, one gap in answer relevancy)
- `sample_outputs/pharma_rag_output_failing.json` — non-compliant system (8/100, multiple critical gaps)

---

## File structure

```
pharma-ai-compliance-checker/
├── compliance_checker.py      # Three checker classes + orchestrator
├── report_generator.py        # Jinja2 HTML report builder
├── requirements.txt
├── sample_outputs/
│   ├── pharma_rag_output.json          # Compliant system sample
│   ├── pharma_rag_output_failing.json  # Non-compliant system sample
│   └── sample_report.html             # Example HTML output
└── README.md
```

---

## Related projects

This checker is designed to evaluate output from pharma RAG pipelines. Related projects in this series:

- **[pharma-intelligence-ai](https://github.com/utsavsharma1990/pharma-intelligence-ai)** — LangGraph multi-agent system with MCP integration and RAGAS evaluation; the primary system this checker is designed to assess
- **[clinical-trials-rag](https://github.com/utsavsharma1990/clinical-trials-rag)** — RAG pipeline over ClinicalTrials.gov using LangChain, ChromaDB, and FastAPI
- **[pharma-competitive-intel](https://github.com/utsavsharma1990/pharma-competitive-intel)** — LangGraph 5-node agent pulling from ClinicalTrials.gov and FDA FAERS to generate competitive intelligence PDF reports

---

## EU AI Act context

The EU AI Act (Regulation 2024/1689) classifies AI systems used in healthcare as high-risk. From August 2, 2026, these systems must demonstrate:

- **Article 9** — A risk management system with documented quality metrics
- **Article 13** — Transparency sufficient for users to interpret and audit outputs
- **Article 14** — Human oversight measures that are technically implementable

This tool provides an automated baseline check against those three requirements. It is not a substitute for legal compliance review.
