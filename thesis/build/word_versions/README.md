# Друкована й електронна версії записки з Word-файлу автора

Записку автор веде у Word (`ДИПЛОМ/1_Записка_SQI-L_<дата>.docx`, правки — режимом рецензування). Дві версії для здачі:
сірі рисунки (`thesis/figures/acad_gray`) — для чорно-білого друку; кольорові (`thesis/figures/acad_color`) — для
репозиторію й антиплагіату. Рисунки розділу 4 беруться з `thesis/figures/acad` (у сірій версії — переведені в сірий).

```
python accept_all.py Записка.docx прийнята.docx            # прийняти всі правки
python figswap.py прийнята.docx друк.docx gray              # замінити рисунки (зіставлення за вмістом, скани публікацій не чіпає)
python figswap.py прийнята.docx електронна.docx color
soffice --headless --convert-to pdf друк.docx              # PDF (LibreOffice; Word на машині немає)
python tocfix.py друк.docx друк.pdf write                  # номери сторінок змісту — за PDF, потім ще раз soffice
```
Шляхи до тек рисунків у `figswap.py` — абсолютні (`C:/Prizma-main/...`).
