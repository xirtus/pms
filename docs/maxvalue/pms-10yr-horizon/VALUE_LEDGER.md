# MAXVALUE Portfolio Ledger — 10-Year Perfected PMS Vision Compressed Into `NOW`

- **Anchor Commit:** `6fd85a7` (`origin/main`, Mean ECHOGRAM Living-Emptiness Score **`91.54 / 100`**, **`12/12 CLEAN`**, *Feels So Good* 15 s **`97.36 / 100 CLEAN`**).
- **Goal:** Compress the 10-year, fully-funded peak of Physical Modeling Synthesis into high-EV, executable `NOW` waves grounded in real 2024–2026 physics papers, open-source solvers, and strict CC0/cleanroom discipline.

---

## 1. The 10-Year Best-Case Perfected Tool (Peak Architecture)

After 10 years of world-class acoustics R&D, PMS is no longer "a software synthesizer" — it is an **Inverse-Physics Acoustic Compiler & Living Virtuoso Twin**:

1. **Audio-to-Physics Compiler ("Drop Any 5 s Recording → 10 KB Pure-Rust Instrument"):**
   - Feed any dry recording of a rare instrument (1715 Stradivarius, 1958 Selmer Mark VI, custom brass bell) → differentiable modal/waveguide solvers + ECHOGRAM negative-space profiling automatically invert bore geometry, plate modes, nonlinear exciter asymmetry, and air-turbulence slope into a zero-sample, deterministic Rust struct (`< 1%` CPU, `< 10 KB`).
2. **True 3D Spherical Directivity + Coupled Concert-Hall Waveguide:**
   - Every instrument radiates frequency-dependent 3D multipole directivity into a real-time coupled hall + virtual microphone array (move a virtual U87/ribbon mic around the bell or f-hole and hear physically exact off-axis timbre & room coupling).
3. **Biomechanical Virtuoso Player Brain (Zero-Sample Human Phrasing):**
   - Any raw MIDI/MusicXML score is performed by a physical player model (lung pressure, embouchure fatigue, bow-arm inertia, fingerboard shift-slides, catch-breaths, phrase rubato) that passes blind ABX tests against both concert soloists and machine detectors (`ECHOGRAM` + `Soma-Audio-JEPA`).
4. **Port-Hamiltonian Energy-Passive Core:**
   - Every nonlinear junction (lip-bore, reed-lay, Helmholtz stick-slip, hammer-string-soundboard) is energy-passive by construction — mathematically incapable of numerical blow-up, zipper artifacts, or platform drift across CPU/WASM/CLAP/VST3/SexOS.
5. **Acoustic Luthier CAD ↔ Sound Loop:**
   - Edit physical bore flare, tonehole geometry, or wood-plate thickness and audition it live via compiled impedance/modal tables, exporting CNC/3D-printable geometry.

---

## 2. Live 2024–2026 Research, Papers, Solvers & Datasets to Tap Now

| Resource | Type | License / Usage Rule | Exact Leverage for PMS |
|---|---|---|---|
| **DiffSound** (`arXiv:2409.13486`, SIGGRAPH) | Paper | Academic prior | Differentiable modal sound rendering & inverse material/geometry recovery from audio |
| **Differentiable Planar String & Nonlinear Plate Sim** (`arXiv:2407.05516`; DAFx/arXiv 2025 JAX) | Papers | Academic prior | Gradient-based inverse modeling of nonlinear von Kármán plates & strings from real recordings |
| **Scavone (2025, DAFx/arXiv)** — PINNs & PI-DeepONets for Bowed-String Friction | Paper | Academic prior | Solving non-smooth stick-slip friction & parameter generalization across bow force/speed |
| **OpenWInD** (`openwind.inria.fr`, `pip install openwind`, INRIA Makutu) | Solver | GPL-3.0 (**offline study/table generation only** — never link into Rust runtime!) | Exact visco-thermal Transfer Matrix & Spectral FEM bore/tonehole/valve input impedance for brass & woodwinds |
| **PyPHS** (`github.com/pyphs/pyphs`) | Solver | Open-source (**offline symbolic design**) | Port-Hamiltonian energy-passive nonlinear exciter & resonator formulation |
| **TU Berlin 32-Mic Directivity DB** (Ackermann et al., *JAES* 2024) | Dataset | CC BY-NC 4.0 (**offline physics study only**, never bundle WAVs) | 41 instruments × 32-mic anechoic spherical radiation (SOFA/OpenDAFF) |
| **Aalto Anechoic + PHENICX-Anechoic & BYU Directivity** | Datasets | Academic (**offline study only**) | Anechoic multi-mic solo phrases with aligned note onsets/offsets |
| **VSCO 2 CE, Univ. of Iowa MIS, Musopen CC0, Freesound CC0** | Datasets | **CC0 / Public Domain** | Safe provenance for public demos, regression benchmarks & continuous solo auditions |

---

## 3. Ranked Expected-Value Portfolio (`NOW` Waves)

`EV = (User_Impact × Ecosystem_Unlock × Ship_Probability) / Critical_Path_Cost`

| Rank | Move | Skill | Impact | Eco | Prob | Cost | **EV** | Concrete Deliverable |
|---|---|---|---:|---:|---:|---:|---:|---|
| **1** | **5-Family Continuous-Solo Blind ABX Showcase + Live WASM Studio Rebuild** | `amok` | 5 | 4 | 5 | 2 | **50.0** | Full 95 s *Feels So Good* + Bach Cello + Bach Violin + Jazz Sax + Classical Guitar rendered via `phrase_hygiene.py` (`95+ CLEAN`) + randomized interactive **Blind ABX Test HTML** + rebuilt `docs/pms-studio/pms_rt.wasm` |
| **2** | **Audio-to-PMS Inverse-Physics Compiler v1 (`tools/sysid/audio_to_pms.py`)** | `moonshot` + `megawave` | 5 | 5 | 4 | 2.5 | **40.0** | Drop *any* dry 3–10 s WAV → auto-extracts modal poles, exciter asymmetry, and ECHOGRAM negative-space silk profile → outputs a compilable pure-Rust PMS preset struct |
| **3** | **Offline `OpenWInD` Bore-Impedance Benchmark Probe (`tools/sysid/openwind_probe.py`)** | `moonshot` | 4 | 4 | 4 | 2 | **32.0** | Falsifiable micro-bench comparing true visco-thermal bore impedance of Bb Flugelhorn, Trumpet, Clarinet, and Saxophone vs current Rust waveguides to find next physical leaps |
| **4** | **Real-Time Biomechanical Virtuoso MIDI Layer (`src/virtuoso.rs`)** | `megawave` + `kintsugi` | 5 | 5 | 4 | 3 | **33.3** | Port `phrase_hygiene` + embouchure/bow-arm inertia + automatic phrase catch-breaths into pure Rust so *any* raw MIDI file automatically plays like a live human soloist |
| **5** | **3D Multipole Acoustic Directivity & Virtual Mic Stage (`src/directivity.rs`)** | `kintsugi` + `amok` | 4 | 4 | 4 | 3 | **21.3** | Frequency-dependent 3D bell/body radiation (informed by TU Berlin / BYU radiation physics) coupled to virtual mic angle/distance in `pms-studio` |
