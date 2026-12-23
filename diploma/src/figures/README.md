# Рисунки записки та презентації

| Тека | Що |
|---|---|
| `src/figs.py` | основний генератор рисунків записки → `acad/` |
| `src/base/` | спільний стиль (`_acad.py`, `_style.py`, `_style_v1.py`, `_style.iuml`, `_palette.md`), базові схеми й графіки (`acad/`), вихідні коди за розділами (`ch1/`…`ch3/`) |
| `acad/` | рисунки записки (PNG) |
| `slides/` | рисунки слайдів |
| `publications/` | скани публікацій |

```powershell
C:\prizma\.venv\Scripts\python.exe diploma/src/figures/src/figs.py
```

Окремі рисунки з `src/base/chN/` (`.dot`, `.puml`, `.py`) будує `diploma/src/build/render_figures.py chN [назва]` → `diploma/src/figures/chN/`.
Числа беруться лише зі звітів `reports/` (коментар `# src:`). Старі рисунки — `_archive/thesis_figures_old/` (поза git).
Після зміни рисунка перезібрати версії записки з Word автора (`diploma/src/build/word_versions/make_versions.py`): рисунки `acad_gray` / `acad_color` підставляються за вмістом.
