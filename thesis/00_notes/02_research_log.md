# Журнал пошуку

## 2026-10-05 — Сесія 1: аналітичний огляд
**Мета:** зібрати джерела для розділу 1, визначити межі MVP.

**Де шукали:** ACL Anthology (SemEval, UNLP 2025/2026, EMNLP, ACL Findings), CVF Open Access (CVPR/ICCV/WACV), arXiv, ICLR proceedings, AAAI ICWSM, USENIX, ACM DL, Crossref API (верифікація DOI/сторінок), українські фахові видання (РІУ, «Кібербезпека: освіта, наука, техніка», DSpace ХАІ), звіти EEAS, Internews, «Рейтинг».

**Пошукові запити (основні):** propaganda / persuasion techniques detection; UNLP shared task manipulation; multimodal misinformation out-of-context; AI-generated image detection benchmark; news media factuality bias profiling; Telegram propaganda coordinated; виявлення дезінформації пропаганди Telegram.

**Результат:** 61 джерело у `bib.js`, з них 46 PDF у `01_literature/pdf`. Верифікація: ✅ — більшість (звірено з першоджерелом або Crossref), 🟡 — веб-ресурси/звіти, ⚪ — препринти arXiv (позначено).

**Ключові знахідки:**
1. UNLP 2025 — перший відкритий UA бенчмарк маніпуляцій у Telegram (9 557 постів). Найкращий macro-F1 = 0.494 ⇒ задача далека від розв'язаної.
2. Мультимодальні OOC-методи вчать схожість, а не фактичність (WACV 2025) ⇒ потрібна обережна інтерпретація.
3. LLM-рейтинги джерел лише помірно узгоджуються з експертами (ρ≈0.50) ⇒ потрібен власний калібрований індекс.
4. UA бракує: OOC-датасету та еталонних рейтингів Telegram-каналів.

**Відкриті питання (перевірити пізніше):**
- [ ] Точний науковий ступінь у дисертації Падалко Г. А. (2025, ХАІ).
- [ ] Номер тому CEUR для ProfIT AI 2024 (Bazdyrev).
- [ ] Чи доступний датасет SemEval-2023 T3 (видається на запит організаторами).
- [ ] Методичні вимоги ТНТУ до оформлення (варіант ДСТУ 8302, поля, шрифт).
