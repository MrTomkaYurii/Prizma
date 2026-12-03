::: {custom-style="Заголовок структурний"}
Анотація
:::

Гібридний нейромережевий метод оцінювання надійності новинних джерел за ознаками маніпулятивного впливу з корекцією подієвого та мовного зміщення // Кваліфікаційна робота освітнього ступеня «Магістр» // Томка Юрій Ярославович // Тернопільський національний технічний університет імені Івана Пулюя, факультет комп'ютерно-інформаційних систем і програмної інженерії, кафедра комп'ютерних наук, група СНмд-61 // Тернопіль, 2026 // С. 91, рис. – 34, табл. – 40, кресл. – 31, додат. – 5, бібліогр. – 74.

Ключові слова: маніпулятивні техніки, надійність джерел, мовне зміщення, нейромережевий конвеєр, Telegram, донавчання на перекладах, емпірико-баєсова агрегація, SQI-E.

Кваліфікаційна робота присвячена розробці гібридного нейромережевого методу оцінювання надійності новинних джерел за ознаками маніпулятивного впливу з корекцією подієвого та мовного зміщення. В першому розділі кваліфікаційної роботи проаналізовано методи виявлення маніпулятивних технік і оцінювання джерел, визначено чинники, що спотворюють рейтинг джерела, сформульовано гіпотези. В другому розділі кваліфікаційної роботи запропоновано індекс SQI-E з поправками на мову й подію та конвеєр із шести блоків, описано корпус каналів Telegram і онлайн-видань, обґрунтовано вибір датасетів і моделей.

В третьому розділі кваліфікаційної роботи описано навчання моделей конвеєра (детектор технік Gemma 2-2B з LoRA – macro-F1 0,468 на закритому тесті UNLP 2025) і програмну систему з живим конвеєром. Проаналізовано мовне зміщення детектора: донавчання на перекладах зменшило розрив хибних спрацювань на тих самих нейтральних текстах з 18,4 до 0,8 в. п., а ефект мови в рейтингу джерел – з 0,131 до 0,063; поправку на подію застосовано лише до подій, висвітлених обома мовами, бо на одномовних подіях вона віднімала поведінку групи джерел. Розрізнення зовнішніх еталонних груп змінилося незначуще й зберігається після перекладу публікацій каналів однією мовою. Об'єкт дослідження: процес автоматизованого виявлення маніпулятивного впливу в новинах і оцінювання надійності їх джерел. Предмет дослідження: нейромережеві моделі виявлення маніпулятивних технік і методи агрегації їх оцінок до рівня джерела.

::: {custom-style="Заголовок структурний"}
Annotation
:::

Hybrid Neural Network Method for Assessing the Reliability of News Sources by Signs of Manipulative Influence with Correction of Event and Language Bias // Qualification thesis for the Master's degree // Yurii Tomka // Ternopil Ivan Puluj National Technical University, Faculty of Computer Information Systems and Software Engineering, Department of Computer Science, group SNmd-61 // Ternopil, 2026 // P. 91, fig. – 34, tables – 40, posters – 31, annexes – 5, ref. – 74.

Key words: manipulation techniques, source reliability, language bias, neural network pipeline, Telegram, translation augmentation, empirical Bayes aggregation, SQI-E.

Thesis is devoted to the development of a hybrid neural network method for assessing the reliability of news sources by signs of manipulative influence with correction of event and language bias. The first chapter analyses methods for detecting manipulation techniques and assessing sources, identifies the factors that distort a source rating and formulates the hypotheses. The second chapter proposes the SQI-E index with language and event adjustments and a six-block pipeline, describes the corpus of Telegram channels and online media and justifies the choice of datasets and models.

The third chapter describes the training of the pipeline models (the Gemma 2-2B detector with LoRA reaches macro-F1 0.468 on the closed UNLP 2025 test) and the software system with a live pipeline. Training on translations reduced the false-positive gap between the languages on the same neutral texts from 18.4 to 0.8 percentage points and the language effect in the source rating from 0.131 to 0.063; the event adjustment is applied only to events covered in both languages, because on single-language events it removed the behaviour of the source group. The separation of external reference groups changed insignificantly and persists after translating the channels' posts into one language. Object of research: the process of automated detection of manipulative influence in news and assessment of the reliability of news sources. Subject of research: neural network models for detecting manipulation techniques and methods for aggregating their scores to the source level.
