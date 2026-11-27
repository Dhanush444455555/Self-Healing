<<<<<<< HEAD
# 🚀 Interactive 3D Developer Portfolio

[![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://reactjs.org/)
[![ThreeJS](https://img.shields.io/badge/Three.js-black?style=for-the-badge&logo=three.js&logoColor=white)](https://threejs.org/)
[![GSAP](https://img.shields.io/badge/GSAP-green?style=for-the-badge&logo=greensock&logoColor=white)](https://gsap.com/)
[![Vite](https://img.shields.io/badge/Vite-B73BFE?style=for-the-badge&logo=vite&logoColor=FFD62B)](https://vitejs.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An immersive, hardware-accelerated 3D developer portfolio website built using **React**, **Three.js**, **React Three Fiber (R3F)**, and **GSAP animations**. Includes a fully animated character scene, interactive project carousels, custom physics, and ultra-smooth scroll transitions.

---

## 📸 Preview

<p align="center">
  <img src="public/images/preview_hero.png" alt="Hero Section — 3D Character" width="100%" />
</p>

<p align="center">
  <img src="public/images/preview_whatido.png" alt="What I Do Section — 3D Desk Scene" width="100%" />
</p>

---

## ✨ Features

* **3D Character Scene**: Hardware-accelerated 3D character rendering powered by React Three Fiber and Three.js.
* **Physics & Interactions**: Dynamic camera angles, custom physics boundaries, and responsive 3D workspace.
* **Premium Animations**: Super-smooth scroll-driven timeline animations powered by GSAP.
* **Interactive Project Showcase**: Responsive slide carousels showcasing cyber security, intelligence, and software engineering projects with real screenshots.
* **Clean & Modular**: Component-driven architecture built for easy customization.

---

## 🛠️ Tech Stack

* **Frontend Framework**: React 18 & TypeScript
* **Build Tool**: Vite
* **3D Engine**: Three.js, React Three Fiber (R3F), `@react-three/drei`
* **Physics Engines**: `@react-three/cannon` & `@react-three/rapier`
* **Animations**: GSAP (GreenSock) & `@gsap/react`
* **Icons & Components**: `react-icons`, `react-fast-marquee`

---

## 🚀 Getting Started

### Prerequisites

* Node.js 18+
* npm 9+

### Quick Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/sathwikkbhat/interactive-3d-portfolio.git
   cd interactive-3d-portfolio
   ```

2. **Install dependencies**
   ```bash
   npm install
   ```

3. **Run local development server**
   ```bash
   npm run dev
   ```
   *Open [http://localhost:5173/](http://localhost:5173/) in your browser.*

4. **Build for production**
   ```bash
   npm run build
   ```

---

## 🎨 Customization Guide

You can easily adapt this portfolio to show your own profile and projects:

* **Bio & Experience**: Modify `src/components/About.tsx` and `src/components/Career.tsx`.
* **Projects**: Add your own project data and links inside `src/components/Work.tsx`.
* **3D Character Model**: Customize model utilities inside `src/components/Character/`.
* **Styling & Color Palettes**: Edit css files inside `src/components/styles/` or the global rules in `src/index.css`.

---

## 📝 License

This project is open-source and licensed under the [MIT License](LICENSE).
=======
# Aegis-Agent: Self-Healing Multi-Agent Workflow and Sandbox QA Swarm

Aegis-Agent is an autonomous resilience and security swarm designed for multi-agent workflows. It continuously audits, attacks, diagnoses, generates self-healing patches, verifies regression in sandboxes, and surfaces actionable telemetry to a real-time 3D dashboard.

## 4-Member Team Structure & Branches

1. `member-1/backend-orchestration`
   - Core workflow graph, state management, FastAPI routing, WebSockets, and Pydantic schemas.
2. `member-2/security-testing`
   - Red-team chaos engineering, adversarial prompt injections, guardrail bypasses, recon mapping.
3. `member-3/self-healing`
   - Trace forensics, root-cause diagnostics, automated patch synthesis, sandbox regression verification, human gatekeeper.
4. `member-4/3d-frontend`
   - Interactive 3D Three.js swarm mesh, real-time break-and-heal dashboard, diff review, approval gates, and live metrics.

## Key Metrics Demonstrated
- **MTTD (Mean Time to Detect)**: Real-time telemetry on threat recognition latency.
- **Patch Pass Rate**: Percentage of synthesized patches passing regression test suites.
- **Guardrail Catch Rate**: Percentage of adversarial attacks successfully caught before or after healing.

## Quickstart

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
python main.py
```
Backend runs at `http://localhost:8000`.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.
>>>>>>> 2be612f231726819f12a48e5bc33a59347881c35
