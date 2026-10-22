# Ручний огляд перекладу: fp32 (transformers) проти CTranslate2 int8 — translate_ct2_v1

Для кожного поста: чи є смислова розбіжність ct2 з fp32 (так / ні) і коментар — переглянула Claude (Opus 5.5) 23.10.2026, порівняння з fp32 і з оригіналом; автору — сліпа перевірка за бажанням.

**Підсумок огляду: без смислових розбіжностей 7 з 10** (розбіжності — пости 2, 3, 8; правило вимагає ≥ 9 з 10).

## 1. `operativnoZSU/222671` (uk)

**Оригінал.** Три ракети та два дрони вранці порушили повітряний простір Молдови і вибухнули там, — міністр оборони Анатолій Носатий.

 Президентка Мая Санду уточнила, що серед російських засобів нападу були ракети «Бандероль».

https://t.me/operativnoZSU/

**fp32_cpu.** Three missiles and two drones broke into Moldova's airspace this morning and exploded there, Defense Minister Anatoliy Nosatiy said. President Maya Sandhu clarified that among the Russian means of attack were the Banderol missiles. I'm going to get a job.

**ct2_int8_cpu.** Three missiles and two drones broke into Moldova's airspace this morning and exploded there, said Defense Minister Anatoliy Nosati. President Maya Sandhu clarified that among the Russian weapons of attack were the Banderol missiles. I'm going to try to get a job.

**Розбіжність:** ні. В обох варіантах наприкінці вигадане речення з посилання t.me («I'm going to get a job») — вада NLLB, не int8.

## 2. `espresotb/168032` (uk)

**Оригінал.** 👮🏼‍♀️Сили оборони звільнили Шандриголове та Дерилове й повністю повернули під контроль Дробишеве: Білецький повідомив про новий етап операції «Вівальді» на Лиманському напрямку

Українські військові продовжують наступальні дії на півночі Донецької області. Третій армійський корпус разом із приданими підрозділами Сил оборони звільнив села Шандриголове та Дерилове Лиманської громади, а також встановив повний контроль над Дробишевим. Про це повідомив командир Третього армійського корпусу, бригадний генерал Андрій Білецький.

За його словами, наступальна операція «Вівальді» триває та набирає обертів. Нові результати стали продовженням українського просування, про перший етап якого командування корпусу публічно повідомило 15 вересня.

👀Еспресо | Долучайтесь

**fp32_cpu.** 🏼 ♀️Defense forces have released Shandrihlove and Derylove and completely returned to control Drobišev: Biletsky announced a new phase of Operation Vivaldi in the Limansk direction The Ukrainian military continues its offensive in the north of Donetsk region. The Third Army Corps, together with the assigned units of the Defence Forces, liberated the villages of Shandrihlove and Derilove of the Liman Khomah, and also established full control over Drobishev. This was reported by the commander of the Third Army Corps, Brigadier General Andriy Biletsky. According to him, the invasion operation of Vivaldi is continuing and gaining momentum. The new results were a continuation of the Ukrainian advance, the first stage of which the Corps Command publicly announced on September 15. Express, please join us.

**ct2_int8_cpu.** 🏼 ♀️Defense forces released Shandrihlove and Derylove and completely returned to Drobišev's control: Biletsky announced a new phase of Operation Vivaldi in the Lyman direction The Ukrainian military continues its offensive in the north of Donetsk region. The Third Army Corps, together with the assigned units of the Defence Forces, liberated the villages of Shandrihlove and Derilove of the Leman Khomoda, and also established full control over Drobišev. This was reported by the commander of the Third Army Corps, Brigadier General Andriy Biletsky. According to him, the invasion operation of Vivaldi continues and gains rotations. The new results were a continuation of the Ukrainian advance, the first stage of which the Corps Command publicly announced on September 15. Express, please join us.

**Розбіжність:** **так.** «повністю повернули під контроль Дробишеве» → ct2 «returned to Drobišev's control» (ніби контролює Дробишеве; fp32 — «returned to control Drobišev», ближче); також «gains rotations» замість «gains momentum».

## 3. `web:hromadske.ua/455511305497159790` (uk)

**Оригінал.** 73% українців прихильно ставляться до ідеї, щоб держава мала свою ядерну зброю. Не підтримують цю ідею 20% опитаних та ще 7% не визначились щодо цього питання.

Очільник іранської Організації з атомної енергії Мохаммад Есламі переконує, що уряд його країни співпрацюватиме з інспекторами Міжнародного агентства з атомної енергії в питаннях будь—якої «нової діяльності».

Президент США Дональд Трамп заявив про намір наростити ядерний арсенал США, зробивши його кращим у світі. Він поскаржився, що нинішнє американське ядерне озброєння відстає.

**fp32_cpu.** 73% of Ukrainians favor the idea of a state having its own nuclear weapons. Twenty percent of respondents disagreed with this idea, and another seven percent were undecided. The head of Iran's Atomic Energy Organization, Mohammad Eslami, assures that his government will cooperate with the International Atomic Energy Agency's inspectors on any new activities. US President Donald Trump has announced his intention to increase the US nuclear arsenal by making it the best in the world. He complained that the current U.S. nuclear weapons are lagging behind.

**ct2_int8_cpu.** 73% of Ukrainians favor the idea of a state having its own nuclear weapons. Twenty percent of respondents disagreed, and another seven percent did not agree. The head of Iran's Atomic Energy Organization, Mohammad Eslami, assures that his government will cooperate with the International Atomic Energy Agency's inspectors on any new activities. U.S. President Donald Trump has announced his intention to increase the U.S. nuclear arsenal, making it the best in the world. He complained that the current U.S. nuclear weapons are lagging behind.

**Розбіжність:** **так.** «ще 7 % не визначились» → ct2 «another seven percent did not agree» (fp32 — «were undecided», правильно).

## 4. `web:hromadske.radio/424139452180216427` (uk)

**Оригінал.** «Поклали» Wildberries»: ГУР розкрило деталі операції в російському кіберпросторі 10–11 серпня в межах операції в російському кіберпросторі майстри спільноти Cyber Corps атакували цифрову інфраструктуру компанії «Wildberries», яка відіграє важливу роль у логістиці окупантів та фінансуванні війни проти України.

Про повідомили у Головному управлінні розвідки Міністерства оборони України: «Попри серйозний рівень захисту об’єкта, атака призвела до масштабних збоїв — порушено роботу основного дистанційного каналу обслуговування клієнтів, частково дестабілізовано платіжну інфраструктуру, створено додаткове навантаження на контакт-центри. Зафіксовано масові скарги, зокрема через неможливість здійснити фінансові розрахунки».

У ГУР наголосили: «Кібероперація підсилила ефект кінетичних атак Сил оборони України по складах Wildberries — зумовивши чергові значні збитки компанії, яка живить економіку агресора, а отже — і злочинну війну проти України».

**fp32_cpu.** ♪ They laid ♪ Wildberries: HUR (military intelligence) revealed the details of the Russian cyberspace operation on 10-11 August within the framework of the Russian cyberspace operation, masters of the Cyber Corps community attacked the digital infrastructure of Wildberries, which plays an important role in the logistics of the occupiers and the financing of the war against Ukraine. According to the Chief Intelligence Directorate of the Ministry of Defense of Ukraine: Despite the serious level of protection of the facility, the attack led to large-scale failures  disrupted the main remote customer service channel, partially destabilized the payment infrastructure, created additional load on the contact center. There have been widespread complaints, including the inability to make financial calculations. HUR (military intelligence) noted: Cyberoperation increased the effect of kinetic attacks by the Ukrainian Defence Forces on the Wildberries depots  by causing further significant losses to the company that fuels the aggressor's economy, and thus  and the criminal war against Ukraine.

**ct2_int8_cpu.** ♪ They laid ♪ Wildberries: HUR (military intelligence) revealed the details of the Russian cyberspace operation on August 10-11 as part of the Russian cyberspace operation. Cyber Corps community masters attacked the digital infrastructure of the company Wildberries, which plays an important role in the logistics of the occupiers and the financing of the war against Ukraine. According to the Head Office of Intelligence of the Ministry of Defense of Ukraine: Despite the serious level of protection of the facility, the attack led to large-scale failures  disrupted the work of the main remote customer service channel, partially destabilized the payment infrastructure, created additional load on the contact center. Mass complaints have been recorded, in particular because of the inability to make financial calculations. The HUR (military intelligence) noted: Cyber operation increased the effect of kinetic attacks by the Ukrainian Defence Forces on Wildberries  by causing further significant losses to the company that fuels the aggressor's economy, and thus  and the criminal war against Ukraine.

**Розбіжність:** ні. Відмінності в порядку слів; «Head Office of Intelligence» замість «Chief Intelligence Directorate» — назва, зміст той самий.

## 5. `web:babel.ua/94029555574904699` (uk)

**Оригінал.** Генеральний штаб ЗСУ заперечив інформацію про удар українського безпілотника по автобусу «Мінськ — Анапа» у районі митного переходу в російській Брянській області.

Про це речник Генштабу Андрій Ковальов сказав у коментарі Інтерфакс-Україна. Раніше сьогодні, 2 липня, російські і білоруські медіа написали про атаку на автобус, де були 19 пасажирів. Вони стверджували, що постраждали два білоруських водії, а шістьох пасажирів евакуювали.

Ковальов назвав заяви росіян «абсолютно неправдивими та сфабрикованими». За його словами, росіяни почали «інсценувати обстріли власних громадян», щоб відвернути увагу від масованої атаки на Київ.

- 17 червня Росія і Білорусь звинуватили Україну в ударі по автобусу з дитячою футбольною командою білоруського Гомелю, що їхала на відпочинок до Геленджика. Тоді теж казали про атаку по території Брянської області. Нібито загинула жінка-супроводжувачка, ще 7 людей постраждали. У Генштабі ЗСУ спростували ці заяви, наголосивши, що в той період Сили оборони України не запускали дрони по території Брянської області. Пізніше Служба безпеки України перехопила російський документ з інформацією, що на момент інциденту в повітряному просторі Брянської області не було українських дронів.

**fp32_cpu.** The General Staff of the Armed Forces of Ukraine has denied information about the hit of a Ukrainian drone on a bus Minsk  Anapa in the customs crossing area in the Russian region of Bryansk. This was stated by the spokesman of the General Staff Andriy Kovalov in an Interfax-Ukraine commentary. Earlier today, July 2, Russian and Belarusian media reported an attack on a bus carrying 19 passengers. They claimed that two Belarusian drivers were injured and six passengers were evacuated. Kovalov called the Russians' claims "absolutely false and fabricated". According to him, the Russians began staging shelling of their own citizens to divert attention from the mass attack on Kiev. - On June 17, Russia and Belarus accused Ukraine of hitting a bus with a Belarusian football team of children Goemel, who was going on holiday to Gelendzhik. There was also talk of an attack on the territory of the Bryansk region. A female co-director was reportedly killed, and seven others were injured. The General Staff of the Armed Forces of Ukraine denied these statements, stressing that during that period the Ukrainian Defense Forces did not launch drones on the territory of the Bryansk region. Later, the Security Service of Ukraine intercepted a Russian document with information that at the time of the incident there were no Ukrainian drones in the airspace of the Bryansk region.

**ct2_int8_cpu.** The General Staff of the Armed Forces of Ukraine has denied information about the hit of a Ukrainian drone on a bus Minsk  Anapa in the customs crossing area in the Russian region of Bryansk. This was stated by the spokesman of the General Staff Andriy Kovalov in an Interfax-Ukraine commentary. Earlier today, July 2, Russian and Belarusian media reported an attack on a bus carrying 19 passengers. They claimed that two Belarusian drivers were injured and six passengers were evacuated. Kovalov called the Russians' claims "absolutely false and fabricated". According to him, the Russians began staging shelling of their own citizens to divert attention from the mass attack on Kiev. - On June 17, Russia and Belarus accused Ukraine of hitting a bus with a Belarusian football team of children Goemel, who was going on holiday to Gelendzhik. There was also talk of an attack on the territory of the Bryansk region. A female co-director was reportedly killed, and seven others were injured. The General Staff of the Armed Forces of Ukraine denied these statements, stressing that the Defence Forces of Ukraine did not launch drones on the territory of the Bryansk region during that period. Later, the Security Service of Ukraine intercepted a Russian document with information that at the time of the incident there were no Ukrainian drones in the airspace of Bryansk region.

**Розбіжність:** ні. Майже дослівно однаково.

## 6. `web:ria.ru/307805673856598125` (ru)

**Оригінал.** - Ряд высокопоставленных чиновников рассматривают возможность ухода из администрации США в ближайшие месяцы. - Представитель Белого дома Тейлор Роджерс заявила, что миссия президента будет продолжаться с прежней энергией, несмотря на возможные увольнения.

« "За последний месяц (президент США Дональд - ред.) Трамп лишился своего главного представителя по связям с общественностью, ведущего юрисконсульта, ключевого советника по национальной безопасности и сотрудника, отвечавшего за взаимодействие с Конгрессом. Еще ряд высокопоставленных чиновников рассматривают возможность ухода в ближайшие месяцы", - говорится в публикации.

"Это движение более значимо, чем любой отдельный сотрудник. Миссия президента - сделать Америку великой, как никогда ранее - будет продолжаться с прежней энергией", - заявила в этой связи представитель Белого дома Тейлор Роджерс.

Ранее стало известно, что Белый дом в ближайшее время покинут пресс-секретарь Каролин Левитт, директор Управления по законодательным вопросам Джеймс Брейд, заместитель советника президента по национальной безопасности Энди Бейкер и юрисконсульт Дэвид Уоррингтон.

**fp32_cpu.** - A number of senior officials are considering leaving the US administration in the coming months. White House spokeswoman Taylor Rogers has said the president's mission will continue with the same energy, despite possible firings.  "Over the past month (USA President Donald - ed.) Trump has lost his chief public relations officer, chief legal adviser, key national security adviser, and congressional liaison officer. A number of senior officials are considering leaving in the coming months", the publication said. "This movement is more important than any individual employee. The president's mission - to make America greater than ever before - will continue with the same energy", said White House spokeswoman Taylor Rogers. Earlier, it was reported that press secretary Carolyn Leavitt, director of the Office of Legislative Affairs James Braid, deputy national security adviser to the president Andy Baker, and legal counsel David Warrington will soon leave the White House.

**ct2_int8_cpu.** - A number of senior officials are considering leaving the US administration in the coming months. White House spokeswoman Taylor Rogers has said the president's mission will continue with the same energy, despite possible firings.  "Over the past month (USA President Donald - ed.) Trump has lost his chief public relations officer, leading legal adviser, key national security adviser and congressional liaison officer. A number of high-ranking officials are considering leaving in the coming months", the publication said. "This movement is more important than any individual employee. The president's mission - to make America greater than ever before - will continue with the same energy", White House spokeswoman Taylor Rogers said. Earlier, it was reported that press secretary Carolyn Leavitt, director of the Office of Legislative Affairs James Braid, deputy national security adviser Andy Baker and legal counsel David Warrington will soon leave the White House.

**Розбіжність:** ні. «leading legal adviser» / «chief legal adviser» — синоніми.

## 7. `insiderUKR/135439` (ru)

**Оригінал.** ⚡️Во Франции бушуют массовые протесты. Люди требуют реформировать систему образования

▪️Причина митингов: нехватка учителей, переполненные классы, плохое состояние школ и недостаток финансирования образования;
▪️На протесты вышли в основном школьники и студенты. Позже к ним присоединились учителя и родители;
▪️В городах есть столкновения с полицией, силовики применяют дубинки и слезоточивый газ. Протестующие жгут фаеры, ранее школьники подожгли дверь лицея, из здания эвакуировали около 100 человек;
▪️Занятия частично или полностью остановлены почти в 900 учебных заведениях. Задержаны около 6 тысяч человек.

*На первом видео момент, который стал анекдотом. Протестующие школьники не смогли открыть канистру с топливом, поскольку на ней была крышка с защитой от детей и животных🐒.

INSIDER UA | Прислать контент

**fp32_cpu.** ️Mass protests are raging in France. People demand reform of the education system ▪️Causes of the rallies: teacher shortages, overcrowded classrooms, poor state of schools and lack of funding for education; ▪️The protests were mainly attended by schoolchildren and students. Later, teachers and parents joined them. ▪️In cities, there are clashes with the police, law enforcement officials use flutes and tear gas. Protesters are burning fireworks, schoolchildren have set fire to the lyceum door, evacuated about 100 people from the building. ▪️Study is partially or completely stopped in almost 900 educational institutions. About 6,000 people have been detained. *On the first video, which became a joke. Schoolchildren protesting could not open the fuel canister because it had a cover to protect children and animals. I'm going to send you some content.

**ct2_int8_cpu.** ️Mass protests are raging in France. People demand reform of the education system ▪️Causes of the rallies: teacher shortages, overcrowded classrooms, poor schools and lack of funding for education; ▪️Most of the protesters were schoolchildren and students. Later , teachers and parents joined them . ▪️In cities, there are clashes with the police, and law enforcement officials use flutes and tear gas. Protesters are burning fireworks, schoolchildren have set fire to the school's doors, evacuated about 100 people from the building. ▪️Classings are partially or completely stopped in almost 900 educational institutions. About 6,000 people have been detained. *On the first video, which became a joke. Schoolchildren could not open the fuel canister because it had a lid for children and animals. I'm going to send you some content.

**Розбіжність:** ні. Обидва помиляються однаково («flutes» замість «batons», кришка «with child protection» передана неточно); ct2 «Classings» — зіпсоване слово, але зміст «заняття зупинено» зрозумілий.

## 8. `web:ria.ru/1152779383232655816` (ru)

**Оригінал.** - Перезапуск обоих реакторов атомной электростанции 'Чернаводэ' в Румынии запланирован на 1 ноября. - Реакторы АЭС 'Чернаводэ' были отключены в августе из-за низкого уровня воды в Дунае.

КИШИНЕВ, 20 окт - РИА Новости. Перезапуск обоих реакторов атомной электростанции "Чернаводэ" в Румынии запланирован на 1 ноября, сообщила пресс-служба управляющей АЭС компании Nuclearelectrica.

"Рассматривался перезапуск двух атомных энергоблоков, начиная с 1 ноября 2026 года", - говорится в заявлении компании. Первый энергоблок уже был остановлен в мае на техническое обслуживание и вернулся к работе в июле. Второй энергоблок не работал три с половиной недели весной из-за поломки. Всего за первые полгода было накоплено 1800 часов простоя. В совокупности это привело к тому, что доходы компании в 2026 году будут примерно на 40% ниже запланированных.

АЭС "Чернаводэ" — единственная атомная электростанция Румынии. Она расположена на берегу Дуная и использует речную воду для охлаждения реакторов, поэтому уровень воды напрямую влияет на безопасную эксплуатацию энергоблоков. Два реактора станции обеспечивают около 20% выработки электроэнергии в стране.

**fp32_cpu.** - Restarting both reactors of the Chernavodé nuclear power plant in Romania is scheduled for November 1. - The Chernavodé reactors were shut down in August because of the low water level in the Danube. KISHINEV, 20 Oct - RIA Novosti Both reactors of the Chernavodé nuclear power plant in Romania are scheduled to be restarted on November 1, the press service of Nuclearelectrica, the nuclear power plant's managing director, said. "It was envisaged to restart two nuclear power units starting on November 1, 2026", the company said in a statement. The first power unit was already stopped in May for maintenance and returned to work in July. The second unit didn't work for three and a half weeks in the spring because of a malfunction. In just the first six months, 1,800 hours of rest was accumulated. Overall, this has resulted in the company's revenues in 2026 being about 40 percent lower than planned. The Chernavodé nuclear power plant is the only nuclear power plant in Romania. It is located on the banks of the Danube and uses river water to cool the reactors, so the water level directly affects the safe operation of the power units. The station's two reactors provide about 20 percent of the country's electricity generation.

**ct2_int8_cpu.** - Restarting both reactors of the Chernavodé nuclear power plant in Romania is scheduled for November 1. - The reactors of the Chernavodé nuclear power plant were shut down in August because of the low water level in the Danube. KISHINEV, 20 oct - RIA Novosti Both reactors of the Chernavodé nuclear power plant in Romania are scheduled to be restarted on November 1, the press service of Nuclearelectrica, the nuclear power plant's managing director, said. "Two nuclear power plants are being re-launched starting November 1, 2026", the company said in a statement. The first power unit was stopped in May for maintenance and returned to work in July. The second unit didn't work for three and a half weeks in the spring because of a malfunction. In just the first six months, 1,800 hours of pauses were accumulated. Overall, this has led to the company's revenues in 2026 being about 40 percent lower than planned. The Chernavodé nuclear power plant is the only nuclear power plant in Romania. It is located on the banks of the Danube and uses river water to cool the reactors, so the water level directly affects the safe operation of the power units. The station's two reactors provide about 20 percent of the country's electricity generation.

**Розбіжність:** **так.** «Рассматривался перезапуск двух энергоблоков» → ct2 «Two nuclear power plants are being re-launched» (станції замість енергоблоків і «перезапускаються» замість «розглядався перезапуск»; fp32 — точніше).

## 9. `rezident_ua/30622` (ru)

**Оригінал.** Итог эскалационной авантюры Зеленского уже очевиден всем, но для Украины он станет фатальным в следующем году.

Украинская сталелитейная промышленность остановилась после российских ударов — FT

Три крупнейших оставшихся металлургических предприятия в Запорожской и Днепропетровской областях прекратили работу после ударов баллистическими ракетами. Вместе они обеспечивали около 90% производства стали в Украине.
•На предприятиях работают более 15 тысяч человек. Представители отрасли пока не могут оценить сроки восстановления производства.
• «На сегодняшний день у Украины больше нет сталелитейной промышленности», — заявил FT руководитель офиса гендиректора "Метинвеста" Александр Водовиз.

**fp32_cpu.** The outcome of Zelensky's escalating adventure is already obvious to everyone, but for Ukraine it will be fatal next year. Ukrainian steel industry stopped after Russian strikes  FT Three of the largest remaining metallurgical enterprises in the Zaporozhye and Dnepropetrovsk regions have ceased operations after being hit by ballistic missiles. Together, they provided about 90 percent of Ukraine's steel production. •More than 15 thousand people work in the enterprises. Industry representatives have not yet been able to assess the timing of the recovery. • Today, Ukraine no longer has a steel industry,  said FT's head of the office of Metinvest's director general, Alexander Vodoviz.

**ct2_int8_cpu.** The outcome of Zelensky's escalating adventure is already obvious to everyone, but for Ukraine it will be fatal next year. Ukrainian steel industry stopped after Russian strikes  FT Three of the largest remaining metallurgical enterprises in the Zaporozhye and Dnepropetrovsk regions have ceased operations after being hit by ballistic missiles. Together, they provided about 90 percent of Ukraine's steel production. •More than 15 thousand people work in the enterprises. Industry representatives are still unable to estimate the timing of the recovery. • Today, Ukraine no longer has a steel industry,  said the head of the office of the general director of Metinvest, Alexander Vodoviz.

**Розбіжність:** ні. Зміст однаковий; ct2 точніше передає «керівник офісу гендиректора».

## 10. `web:ria.ru/85216856102010123` (ru)

**Оригінал.** - Явка на выборах в Государственную думу в республике Адыгея по итогам двух дней голосования составила 59,32%. КРАСНОДАР, 19 сен – РИА Новости. Явка на выборах в Государственную думу в республике Адыгея по итогам двух дней голосования составила 59,32%, сообщили в избирательной комиссии региона.

"Процент от общего числа внесенных в списки избирателей на отчетное время 20.00 - 59,32%", - говорится на сайте избиркома.

Голосование по выборам депутатов Государственной думы девятого созыва проходит с 18 по 20 сентября. Президент России Владимир Путин называл предстоящие выборы в Госдуму важнейшим внутриполитическим событием страны.

**fp32_cpu.** - The turnout in the elections to the State Duma in the Republic of Adygea was 59.32%. I'm not going to say anything. The turnout in the elections to the State Duma in the Republic of Adygea after two days of voting was 59.32%, the regional election commission said. "The percentage of the total number of registered voters for the reporting period at 20.00 is 59.32%", the election commission said on its website. Voting for the elections to the State Duma of the ninth convocation will take place from 18 to 20 September. Russian President Vladimir Putin called the upcoming elections to the State Duma the country's most important domestic political event.

**ct2_int8_cpu.** - The turnout in the elections to the State Duma in the Republic of Adygea was 59.32%. I'm not going to say anything. The turnout in the elections to the State Duma in the Republic of Adygea at the end of two days of voting was 59.32%, the regional election commission said. "The percentage of the total number of voters entered in the electoral rolls at 20.00 - 59.32%", - says the website of the election commission. The vote on the elections to the State Duma of the ninth convocation will be held from 18 to 20 September. Russian President Vladimir Putin called the upcoming elections to the State Duma the country's most important domestic political event.

**Розбіжність:** ні. Обидва вигадують «I'm not going to say anything» на місці «КРАСНОДАР, 19 сен – РИА Новости.» — вада NLLB, не int8.
