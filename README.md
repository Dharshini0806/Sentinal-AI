# Sentinel AI
### Privacy-Preserving Federated Multi-Agent Platform for Cross-Bank Mule Account Detection

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![License](https://img.shields.io/badge/License-MIT-orange)
![Status](https://img.shields.io/badge/Status-Hackathon%20Prototype-success)

---

## Overview

Sentinel AI is a privacy-preserving fraud intelligence platform designed to detect cross-bank mule account networks without exposing sensitive customer information.

Traditional fraud detection systems operate within a single financial institution, making it difficult to identify fraudsters who distribute transactions across multiple banks. Sentinel AI enables secure collaboration through federated intelligence while ensuring that raw customer data never leaves participating banks.

The platform combines multi-agent AI reasoning, explainable AI, graph-based relationship analysis, and privacy-preserving data sharing to assist investigators in identifying suspicious financial networks.

---

## Problem Statement

Financial fraud involving mule accounts has become increasingly sophisticated. Criminals spread transactions across multiple financial institutions, making individual bank investigations ineffective.

Current challenges include:

- Limited visibility across institutions
- Privacy regulations restricting customer data sharing
- Slow manual investigations
- Lack of explainable fraud reasoning
- Difficulty detecting coordinated mule networks

Sentinel AI addresses these challenges through collaborative AI-powered investigation while maintaining customer privacy.

---

# Key Features

- Federated cross-bank fraud intelligence
- Privacy-preserving collaboration
- Multi-agent AI investigation workflow
- Graph-based transaction analysis
- Explainable AI reasoning
- Risk scoring for suspicious accounts
- Interactive investigation dashboard
- REST API architecture
- Modular backend design

---

# System Architecture

```
                  ┌────────────────────┐
                  │   Bank A,BankB
                     Bank C            │
                  └────────┬───────────┘
                           │
                  Privacy-Preserving
                     Intelligence
                           │
                  ┌────────▼───────────┐
                  │    Sentinel AI     │
                  │ Multi-Agent Engine │
                  └────────┬───────────┘
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
 Decision Agent     Risk Agent        Explanation Agent
        │                  │                  │
        └──────────────────┼──────────────────┘
                           │
                  Investigation Dashboard
                           │
                    Fraud Investigator
```

---

# Technology Stack

## Backend

- Python
- FastAPI
- Pydantic

## Frontend

- React
- JavaScript
- HTML
- CSS

## AI Components

- Multi-Agent Architecture
- Explainable AI
- Graph Reasoning
- Federated Intelligence

---

# Repository Structure

```
Sentinel-AI
│
├── backend/
│   ├── api/
│   ├── agents/
│   ├── models/
│   └── services/
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── components/
│
├── tests/
│
├── README.md
└── .gitignore
```

---

# Getting Started

## Clone Repository

```bash
git clone https://github.com/Dharshini0806/Sentinel-AI.git
cd Sentinel-AI
```

---

## Backend Setup

```bash
cd backend

python -m venv venv

source venv/bin/activate

pip install -r requirements.txt

uvicorn main:app --reload
```

---

## Frontend Setup

```bash
cd frontend

npm install

npm start
```

---

# Project Workflow

1. Transaction data is received.
2. Privacy-preserving features are extracted.
3. AI agents collaboratively analyze suspicious activity.
4. Graph relationships between accounts are constructed.
5. Risk scores are generated.
6. Explainable reasoning is produced.
7. Investigators receive actionable insights.

---

# Future Enhancements

- Real-time streaming analysis
- Federated Learning integration
- Graph Neural Networks
- LLM-assisted investigation reports
- Blockchain audit logging
- Production deployment on Kubernetes

---

# Team
**Tech Snippers**
 1.Dharshini K
 2.Nagasundhari A
 3.Priya P
 4.Hemalatha S


Hackathon Project

---

# License

This project is released under the MIT License.

---

# Acknowledgements

Built as a hackathon prototype exploring privacy-preserving AI techniques for secure financial fraud detection.
