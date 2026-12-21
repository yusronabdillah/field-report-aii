# 06 — Afterwalk (Wellfound) Application Pitch & Talking Points

Dokumen khusus untuk melamar posisi **AI Engineer / Data Scientist – Generative AI & Agentic AI at Afterwalk** (`https://afterwalkai.com`) melalui Wellfound.

---

## 1. Wellfound Application Note (Copy-Paste Ready, < 150 Words)

Hi Afterwalk team,

I'm a Full-Stack & AI Engineer based in Indonesia (UTC+7 — very close to India time zone) and I'd love to join Afterwalk to build your multimodal field-reporting workflows.

Because your role focuses on turning messy field notes, photos, and voice memos into structured reports—and evaluating output reliability—I put together a working Python prototype (**FieldReport AI**) to show how I approach this problem:

- **4-Step Agentic Pipeline:** Transcribes voice memos, inspects site photos, merges them with field notes into a strict **Pydantic JSON schema**, and runs a `QualityGuard` step to catch missing data or **cross-modal contradictions** (e.g., audio says "looks normal" while a photo shows a leak/scorch mark).
- **Eval & Error Analysis Harness:** Benchmarks `baseline_v1` vs `strict_v2` across 12 labeled field cases (schema pass rate, severity accuracy, and conflict catch rate) so prompt/workflow iterations are driven by data.

Repo: `[LINK_GITHUB_KAMU]`  
Live Demo: `[LINK_LIVE_DEMO_KAMU]`

Happy to walk through the architecture or build a quick task for your team!

Best,  
**Muhammad Yusron Abdillah**

---

## 2. Poin Penting untuk Interview Afterwalk

1. **Why Structured Outputs (Pydantic) Matter:**
   *"Field teams don't want a wall of chat text—they need reliable JSON fields (asset ID, severity, action items) that feed directly into databases and PDFs. Enforcing a strict Pydantic contract catches malformed outputs before users ever see them."*
2. **Handling Messy Multimodal Inputs:**
   *"In real field work, technicians rush. Sometimes the voice memo contradicts the photo, or they forget to mention the asset ID. Instead of silently guessing, my `QualityGuard` agent flags the conflict and generates specific follow-up questions."*
3. **How I Evaluate & Iterate on AI Quality:**
   *"Rather than eyeballing 2 examples, I keep a labeled eval set of edge cases—incomplete notes, conflicting modalities, noisy descriptions—and measure schema validity, severity accuracy, and conflict recall after every prompt or workflow change."*
