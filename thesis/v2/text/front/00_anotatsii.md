::: {custom-style="Заголовок структурний"}
Анотація
:::

[[Розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за ознаками політичних маніпуляцій – тема дослівно за наказом]] // Кваліфікаційна робота освітнього ступеня «Магістр» // Томка Юрій Ярославович // Тернопільський національний технічний університет імені Івана Пулюя, факультет комп'ютерно-інформаційних систем і програмної інженерії, кафедра комп'ютерних наук, група [[СНнм-6_]] // Тернопіль, 2026 // С. [[N]], рис. [[N]], табл. [[N]], слайдів [[N]], додатків [[N]], джерел [[N]].

Ключові слова: маніпулятивні техніки, надійність джерел, мовне зміщення, нейромережевий конвеєр, Telegram, донавчання на перекладах, емпірико-баєсова агрегація, SQI-E.

Робота присвячена розробленню гібридного нейромережевого конвеєра і методу оцінювання надійності новинних джерел за ознаками маніпуляцій, у якому поведінку джерела відокремлено від складу висвітлюваних подій, мови публікацій та обсягу даних. Проаналізовано методи виявлення маніпулятивних технік і оцінювання джерел, сформульовано прогалину й гіпотези. Побудовано модель спостереження оцінки джерела, запропоновано індекс SQI-E і тест мовного ярлика детектора, обґрунтовано вибір датасетів і моделей. Навчено моделі конвеєра (детектор технік Gemma 2-2B з LoRA – macro-F1 0,468 на закритому тесті UNLP 2025), підтверджено й усунено мовний ярлик детектора, індекс SQI-E підвищив розрізнення еталонних груп джерел з AUC 0,929 до 0,952; створено програмну систему з живим конвеєром. Розглянуто питання охорони праці та безпеки в надзвичайних ситуаціях.

Об'єкт дослідження – процес автоматизованого виявлення маніпулятивного впливу в новинних публікаціях і оцінювання надійності їх джерел.

Предмет дослідження – методи й нейромережеві моделі виявлення маніпулятивних технік та агрегації їх оцінок до рівня джерела з поправкою на склад подій і мову.

::: {custom-style="Заголовок структурний"}
Annotation
:::

[[Development of a Hybrid Neural Network Pipeline for Assessing the Reliability of News Sources by Signs of Political Manipulation]] // Qualification thesis for the Master's degree // Yurii Tomka // Ternopil Ivan Puluj National Technical University, Faculty of Computer Information Systems and Software Engineering, Department of Computer Science, group [[SNnm-6_]] // Ternopil, 2026 // P. [[N]], fig. [[N]], tables [[N]], slides [[N]], appendices [[N]], references [[N]].

Key words: manipulation techniques, source reliability, language bias, neural network pipeline, Telegram, translation augmentation, empirical Bayes aggregation, SQI-E.

The thesis develops a hybrid neural network pipeline and a method for assessing the reliability of news sources by signs of manipulation that separates source behaviour from the composition of covered events, the language of publications and the amount of data. Methods for detecting manipulation techniques and assessing sources are analysed, and the research gap and hypotheses are formulated. An observation model of the source score is built, the SQI-E index and a language shortcut test for the detector are proposed, and the choice of datasets and models is justified. The pipeline models are trained (the Gemma 2-2B detector with LoRA reaches macro-F1 0.468 on the closed UNLP 2025 test), the language shortcut of the detector is confirmed and removed, and SQI-E raises the separation of reference source groups from AUC 0.929 to 0.952; a software system with a live pipeline is built. Occupational safety and safety in emergencies are considered.

Object of research: the process of automated detection of manipulative influence in news publications and assessment of the reliability of their sources.

Subject of research: methods and neural network models for detecting manipulation techniques and aggregating their scores to the source level with adjustment for event composition and publication language.
