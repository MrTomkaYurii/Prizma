::: {custom-style="Заголовок структурний"}
Анотація
:::

[[Розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за ознаками політичних маніпуляцій – тема дослівно за наказом]] // Кваліфікаційна робота освітнього ступеня «Магістр» // Томка Юрій Ярославович // Тернопільський національний технічний університет імені Івана Пулюя, факультет комп'ютерно-інформаційних систем і програмної інженерії, кафедра комп'ютерних наук, група [[СНнм-6_]] // Тернопіль, 2026 // С. [[N]], рис. [[N]], табл. [[N]], слайдів [[N]], додатків [[N]], джерел [[N]].

Ключові слова: маніпулятивні техніки, надійність джерел, мовне зміщення, нейромережевий конвеєр, Telegram, донавчання на перекладах, емпірико-баєсова агрегація, SQI-E.

Робота присвячена розробленню гібридного нейромережевого конвеєра, який виявляє маніпулятивні техніки в окремих публікаціях і на цій основі оцінює надійність новинного джерела так, щоб оцінка відображала поведінку самого джерела, а не мову публікацій, склад подій чи обсяг даних. Проаналізовано методи виявлення маніпулятивних технік і оцінювання джерел, визначено чинники, що спотворюють рейтинг джерела, сформульовано гіпотези. Запропоновано індекс SQI-E з поправками на мову й подію і конвеєр із шести блоків, зібрано корпус каналів Telegram і онлайн-видань, обґрунтовано вибір датасетів і моделей. Навчено моделі конвеєра (детектор технік Gemma 2-2B з LoRA – macro-F1 0,468 на закритому тесті UNLP 2025), встановлено мовне зміщення детектора і зменшено його донавчанням на перекладах (розрив хибних спрацювань 24,4 → 7,4 в. п.); залежність рейтингу джерел від мови зменшено (ефект мови 0,131 → 0,048) без погіршення розрізнення зовнішніх еталонних груп; створено програмну систему з живим конвеєром. Розглянуто питання охорони праці та безпеки в надзвичайних ситуаціях.

Об'єкт дослідження – процес автоматизованого виявлення маніпулятивного впливу в новинах і оцінювання надійності їх джерел.

Предмет дослідження – нейромережеві моделі виявлення маніпулятивних технік і методи агрегації їх оцінок до рівня джерела.

::: {custom-style="Заголовок структурний"}
Abstract
:::

[[Development of a Hybrid Neural Network Pipeline for Assessing the Reliability of News Sources by Signs of Political Manipulation]] // Qualification thesis for the Master's degree // Yurii Tomka // Ternopil Ivan Puluj National Technical University, Faculty of Computer Information Systems and Software Engineering, Department of Computer Science, group [[SNnm-6_]] // Ternopil, 2026 // P. [[N]], fig. [[N]], tables [[N]], slides [[N]], appendices [[N]], references [[N]].

Key words: manipulation techniques, source reliability, language bias, neural network pipeline, Telegram, translation augmentation, empirical Bayes aggregation, SQI-E.

The thesis develops a hybrid neural network pipeline that detects manipulation techniques in individual publications and on this basis assesses the reliability of a news source so that the score reflects the behaviour of the source itself rather than the language of publications, the composition of events or the amount of data. Methods for detecting manipulation techniques and assessing sources are analysed, the factors that distort a source rating are identified, and hypotheses are formulated. The SQI-E index with language and event adjustments and a six-block pipeline are proposed, a corpus of Telegram channels and online media is collected, and the choice of datasets and models is justified. The pipeline models are trained (the Gemma 2-2B detector with LoRA reaches macro-F1 0.468 on the closed UNLP 2025 test), the language bias of the detector is established and reduced by translation augmentation (the false-positive gap falls from 24.4 to 7.4 percentage points); the dependence of the source rating on language is reduced (language effect 0.131 → 0.048) without loss of separation between external reference groups; a software system with a live pipeline is built. Occupational safety and safety in emergencies are considered.

Object of research: the process of automated detection of manipulative influence in news and assessment of the reliability of news sources.

Subject of research: neural network models for detecting manipulation techniques and methods for aggregating their scores to the source level.
