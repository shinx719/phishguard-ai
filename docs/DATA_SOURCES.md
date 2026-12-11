# Реестр источников данных (RU/EN)

Реестр ведётся по ТЗ «расширение модели на русский язык». Для каждого источника указаны
происхождение записей (`real_native` — реальные сообщения на исходном языке, `translated` —
машинный перевод, `synthetic` — сгенерированные или шаблонные, `unknown` — происхождение не
подтверждено) и решение об использовании. Английские источники подробно описаны в
[`DATASETS.md`](DATASETS.md), здесь они приведены кратко.

Дата проверки всех записей: **2026-12-10/11**. Проверка шла через публичные API Hugging Face,
Zenodo и Mendeley Data, через поиск в сети (Google Scholar, CyberLeninka, Habr, Kaggle и
GitHub — по выдаче поисковой системы) и через ручной просмотр карточек и образцов данных.
Сами данные в Git не добавляются: их загружает `scripts/download_data.py`, контрольные суммы
закреплены в `ml/configs/datasets.json`.

## 1. Используемые источники

| Источник | Ссылка / автор | Лицензия | Язык | Происхождение | Записей в источнике | После очистки | Роль |
|---|---|---|---|---|---|---|---|
| Phishing Email Curated Datasets (Nazario, Nigerian Fraud, SpamAssassin, Enron и др.) | [Zenodo 8339691](https://zenodo.org/records/8339691), Champa, Rabbi, Zibran | CC BY 4.0 | en | real_native | см. DATASETS.md | 25 858 | обучение/валидация/тест EN |
| SMS Phishing Dataset (ham + smishing) | [Mendeley f45bkkt8pr](https://data.mendeley.com/datasets/f45bkkt8pr/1), Mishra, Soni | CC BY 4.0 | en | real_native | 5 971 | 5 285 | обучение/валидация/тест EN |
| Машинный перевод выборки EN-корпуса | `scripts/translate_corpus.py`, модель [Helsinki-NLP/opus-mt-en-ru](https://huggingface.co/Helsinki-NLP/opus-mt-en-ru) (Apache-2.0, ревизия `bb09c99`) | производная от CC BY 4.0 | ru | **translated** | 8 487 (выборка) | 8 341 (111 остались латиницей, 35 дубликатов) | обучение/валидация/тест RU |
| alt-gnome/telegram-spam, метка `not_spam` | [Hugging Face](https://huggingface.co/datasets/alt-gnome/telegram-spam), ревизия `af298cd` | CC0 1.0 | ru | real_native ¹ | 14 400 | 13 315 (кириллица) | **только оценка** ложных срабатываний |
| zhiznmart-spam-classification, метка 0 | [Hugging Face](https://huggingface.co/datasets/necrasov-ilya/zhiznmart-spam-classification), Илья Некрасов, ревизия `2e34554` | CC BY 4.0 | ru | **unknown** ² | 2 953 | 2 517 | только оценка, отчитывается отдельно |
| Спам-части двух наборов выше | те же | те же | ru | real_native / unknown | 9 706 | 8 572 (кириллица) | только диагностика: спам ≠ фишинг |

¹ Карточка набора не содержит описания. Происхождение из реального Telegram-чата
сообществ ALT Linux выведено по содержанию сообщений (вопросы о дистрибутиве, ядре, пакетах)
и не подтверждено автором набора.

² Автор указывает, что сообщения взяты из чата одного филиала магазина и обезличены. Однако
легитимная часть сильно шаблонна: у 223 сообщений первые слова «Есть ли», у 142 — «Сколько
стоит»; встречаются фразы вида «Испеките гречка, пожалуйста». Похоже на аугментацию по шаблонам,
поэтому происхождение помечено как `unknown`, и в итоговых выводах набор не используется как
«реальные русские сообщения».

### Почему реальные русские данные используются только для оценки

В открытом доступе не найдено реальных русскоязычных **фишинговых** сообщений с подтверждённой
лицензией (раздел 2). Если обучать модель на реальных русских легитимных сообщениях и
переведённых фишинговых, класс начнёт определяться стилем текста («живой» русский или
машинный перевод), а не признаками фишинга. Поэтому реальные русские сообщения остаются
независимой выборкой: они показывают долю ложных срабатываний на настоящих русских текстах.
Проверить полноту (recall) на настоящем русском фишинге они не позволяют.

## 2. Рассмотренные и отклонённые источники

| Источник | Лицензия | Язык | Происхождение | Причина отказа |
|---|---|---|---|---|
| [Abdurohman/fraudlens-ru-v1](https://huggingface.co/datasets/Abdurohman/fraudlens-ru-v1) | CC BY 4.0 | ru | пересказы | Посты антифрод-каналов **о** мошеннических схемах, а не сами сообщения; легитимного класса нет. По ТЗ пересказы нельзя использовать как исходные сообщения |
| [dokster/adaption-scam-dataset-ru-en-v1](https://huggingface.co/datasets/dokster/adaption-scam-dataset-ru-en-v1) | Apache-2.0 | ru, en | synthetic | Сообщения сгенерированы по шаблонам; генерация не может быть основным источником |
| [Nachammai41/underserved-persona_conditioned-fraud-*](https://huggingface.co/Nachammai41) | CC BY 4.0 | разные | synthetic | Сгенерированы LLM |
| [DmitryKRX/anti_spam_ru](https://huggingface.co/datasets/DmitryKRX/anti_spam_ru) | Apache-2.0 | ru | translated | Машинный перевод UCI SMS Spam Collection («Идите до Джуронг-Пойнт…»), разметка «спам», а не «фишинг» |
| [vichetkao/Scam_Message_9_Language](https://huggingface.co/datasets/vichetkao/Scam_Message_9_Language) | MIT | 9 языков | вероятно translated | Доступ закрыт (gated), происхождение не описано, разметка spam/ham |
| [dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset](https://huggingface.co/datasets/dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset) и копии | GPL | многоязычный | translated | Перевод UCI SMS Spam; русская часть не подтверждена; спам |
| [ruSpamModels/russian-spam-detection](https://huggingface.co/datasets/ruSpamModels/russian-spam-detection), [benzlokzik/russian-spam-fork](https://huggingface.co/datasets/benzlokzik/russian-spam-fork), [AugustLight/telegram_spam_ru](https://huggingface.co/datasets/AugustLight/telegram_spam_ru) | CC BY-NC 4.0 | ru | смешанное | Спам, а не фишинг; некоммерческая лицензия; форк включает тот же набор alt-gnome |
| [FredZhang7/all-scam-spam](https://huggingface.co/datasets/FredZhang7/all-scam-spam) | Apache-2.0 | en и др. | смешанное | Спам; русских фишинговых сообщений нет |
| [oscarwu/ScamWorld](https://huggingface.co/datasets/oscarwu/ScamWorld) | CC BY-NC 4.0 | разные | real | Веб-сайты, а не сообщения |
| Rastenis et al., *Multi-Language Spam/Phishing Classification by Email Body Text*, Electronics 10(6):668, 2021 ([doi:10.3390/electronics10060668](https://doi.org/10.3390/electronics10060668)) | не указана | en, ru, lt | translated | По заявлению авторов, русская часть — машинный перевод SpamAssassin/Nazario. Публичной ссылки на данные в статье нет: «Dataset used in this experiment is available» без адреса |
| [Mendeley 6yv6nhk92n](https://data.mendeley.com/datasets/6yv6nhk92n/1), *Tri-Class Multilingual Phishing Email Dataset* | CC BY 4.0 | en, no, ar | translated | Русского языка нет |
| [Morpheus0007/SMS-Guard](https://github.com/Morpheus0007/SMS-Guard) | лицензии нет | ru, ky | не описано | Лицензия не указана, ~250 сообщений, происхождение не описано |
| [timsmaylov/sms-fraud-uz](https://github.com/timsmaylov/sms-fraud-uz) | — | uz, ru | synthetic | Данные генерируются скриптом `generate_data.py` |
| Корпус русских SMS Е. С. Сироткиной (автореферат МГУ, 2012) | — | ru | real_native | Личная переписка, не фишинг; не опубликован как набор данных |
| Материалы Securelist, блога Kaspersky, Positive Technologies, F.A.C.C.T., Банка России, МВД, Habr, Т—Ж | авторское право | ru | пересказы / скриншоты | Публикуют описания схем и единичные скриншоты, а не наборы данных. Перенос текстов в обучающую выборку нарушил бы авторское право и требование ТЗ о пересказах. Используются только в теоретической части курсовой |
| Zenodo: Roman Urdu, Turkish, Arabic, Bangla, Uzbek SMS-наборы | CC BY 4.0 | другие языки | real | Не русский язык |

Поиск по Zenodo (запросы «phishing russian», «фишинг», «smishing», «russian sms», «spam
russian») и Hugging Face (фильтр `language:ru`, запросы spam, sms, telegram, scam, fraud,
mail, email) не нашёл других русскоязычных наборов фишинговых сообщений.

## 3. Независимый тест на реальных русских сообщениях

Целевые 200–500 реальных русских сообщений (фишинговых и легитимных) из открытых источников
собрать нельзя. Нужны добровольцы, которые передадут свои сообщения с согласия. Порядок сбора
и формат описаны в [`data/external/README.md`](../data/external/README.md). Такие данные хранятся
только локально, в Git не попадают, а оценка выполняется скриптом
`scripts/evaluate_external.py`. Пока такой оценки нет, в интерфейсе и API сохраняется
предупреждение об ограничениях для русского языка.
