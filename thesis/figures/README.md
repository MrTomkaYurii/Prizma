# Рисунки диплома

Кожен рисунок будує скрипт; числа беруться зі звітів (`reports/`) або з матриці робіт — нічого не вводиться вручну.
Стиль: Times New Roman, чорний текст, великий кегль, 250 dpi, білий фон.

| Скрипт | Рисунки | Звідки дані |
|---|---|---|
| `make_figs_ch1.py` | `fig1_1 … fig1_12` (розділ 1: огляд) | `review_matrix.json`, `_build/bib.js` (**потребує Node.js**) |
| `make_figs_ch2.py` | `fig2_1 … fig2_4` (розділ 2: модель SQI) | ілюстративні симуляції з фіксованим зерном |
| `make_figs_ch3.py` | `fig3_1 … fig3_6` (розділ 3: ядро — H3, H4, природні пари, SQI-E) | `reports/m1_translation`, `reports/m3_sqi_e`, `reports/m1_text` |
| `make_figs_concept.py` | `figC_1 … figC_3` (концепція) | схеми |
| `make_figs_app.py` | `figA_*` (застосунок) | схеми |

```
python thesis/figures/make_figs_ch3.py
```

⚠ `make_figs_ch1.py` на початку **видаляє всі `fig1_*.png`**, а потім викликає Node.js для читання `bib.js` —
запускати лише там, де Node.js є в PATH. Без Node.js перемальовувати окремі рисунки так:
`python -c "import make_figs_ch1 as m; m.fig_taxonomy()"` (з цієї теки).

Після зміни рисунка документ .docx треба перезібрати (`thesis/_build`), інакше в ньому лишиться стара версія.
