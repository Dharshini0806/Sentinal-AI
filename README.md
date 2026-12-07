# Sentinel AI — Federated Cross-Bank Agentic Mule Intelligence

**Track:** FinTech & Secure Banking (India Real-Time Rails: UPI / IMPS / NEFT & FIU-IND STR)

Sentinel AI is an agentic fraud investigation platform enabling competing banks to collaboratively detect cross-bank mule networks in real time **without exposing raw customer PII**.

## Phase 2 Multi-Agent Intelligence Architecture
- **Real Gemini Reasoning:** Every specialist agent and the Decision Orchestrator run on **Gemini (`gemini-2.5-flash` / `gemini-2.5-pro`)** using function calling (`tools`) and strict structured JSON outputs (`responseMimeType: "application/json"` + `responseSchema`). No hardcoded or simulated reasoning.
- **6 Self-Describing Agents:** Each agent exposes its **Goal**, **System Prompt**, **Input Schema**, **Output Schema**, and **Tool List** via `/api/agents` and the UI **Agent Spec Inspector**.
- **Shared Investigation Blackboard:** All agents communicate exclusively via `InvestigationBlackboard` (`backend/agents/blackboard.py`), posting `PLAN_DISPATCH`, `TOOL_OBSERVATION`, `AGENT_FINDING`, `CHALLENGE`, `REBUTTAL`, and `CONFIDENCE_VERDICT` messages.
- **Dynamic Planning Orchestrator:** `AGENT_ORCH` inspects the live Blackboard and dynamically selects the next specialist or challenge step.
- **Mandatory Evidence Grounding:** Every reasoning step and Blackboard message validates `evidence_references` against real `tx_token`, `acct_token`, `device_token`, or `graph_metric` IDs.

## Quick Start

```bash
cd /home/dharshini/.gemini/antigravity/scratch/sentinel-ai
export GEMINI_API_KEY="your-gemini-api-key"
python3 -m backend.server
```

Open `http://127.0.0.1:8080` in your browser. You can also configure or update your Gemini API Key directly from the **Configure Gemini Key** button in the top bar.

## Run Automated Tests

```bash
python3 tests/test_sentinel.py
```
