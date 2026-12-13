# Robot-System

**Запускайте языковые модели на CPU и проверяйте программы робота в виртуальной машине.**

**Model Server** подключает OpenCode к модели на Ubuntu VM. **Training VM** помогает дообучить совместимую модель на CPU и проверить результат. В симуляторе можно испытать команды камеры и привода, а в **Robot X** — загрузить систему и восстановить чек-лист с заметками. В **Viewfinder Studio** выбирается нужный сценарий. Панель открывается в браузере на Linux x86‑64, каждый режим работает в своей VM.

[Скачать Studio](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-rc.7/Viewfinder-Studio-linux-x86_64.zip) · [Краткий тур](https://zoriyai.github.io/Robot-System/ru/tour/) · [Презентация](https://zoriyai.github.io/Robot-System/ru/) · [Быстрый старт](#первый-запуск-в-браузере) · [Документация](docs/README.ru.md) · [English](README.md) · [Некоммерческая лицензия](LICENSE)

[Руководство пользователя](docs/USER-GUIDE.md) · [Выбрать сценарий](https://zoriyai.github.io/Robot-System/ru/#use-cases) · [Model Server и OpenCode](docs/MODEL-SERVER.ru.md) · [Симулятор и MCP](docs/ROBOT-SIMULATION.md) · [Дообучение на CPU](docs/CPU-TRAINING.md) · [Загрузка Robot X](docs/QUICKSTART.md)


[Какие проблемы решает Robot-System](https://zoriyai.github.io/Robot-System/ru/#user-problems) · [Публичная дорожная карта](docs/PUBLIC-ROADMAP.md) · [Как выбираем исправления](docs/PROBLEM-DRIVEN.ru.md) · [Недельный статус](monitoring/status.ru.md)

[![Экран Viewfinder Studio с реальным чек-листом и заметкой Robot X](docs/assets/studio-showcase.webp)](https://zoriyai.github.io/Robot-System/ru/#studio-update)

**Запуск модели без выхода VM в интернет.** Model Server выполнил 12 CPU-запросов в VM QEMU/KVM с сетью только через loopback. Для OpenCode оставьте доступ по SSH к виртуалке и отдельно проверьте сетевые разрешения инструментов клиента. В панели указано, когда интернет нужен при настройке. [Таблица подключений](docs/MODEL-SERVER.ru.md#когда-виртуалке-нужен-интернет) · [Протокол](docs/MODEL-SERVER-NETWORK-RESULTS.json)

**Перенос обученного адаптера.** Проверьте соответствие базы Qwen2.5, сохраните модель в GGUF и загрузите её в Model Server. На контрольных запросах маршрутизации результат вырос с 3 до 10 правильных ответов из 12. [Инструкция](docs/ADAPTER-EXPORT.md) · [Протокол](docs/ADAPTER-EXPORT-RESULTS.json)

**Дообучение и симулятор.** Viewfinder Studio оценивает время до окончания шагов оптимизатора по текущим замерам, в том числе в долгих запусках. Для известных отказов симулятора она объясняет причину и показывает, как её повторить. [Время обучения](docs/CPU-TRAINING.md#оцените-сколько-ещё-будет-идти-обучение) · [Повторить отказ](docs/ROBOT-SIMULATION.md#повторите-отказ-в-симуляторе)

**Практическая проверка · Печать Луны.** Qwen3.8‑27B на CPU-ноде за Main написала часть боевых правил оригинальной браузерной стратегии. Иллюстрацию щитоносца сделали через Huihui 9B и ComfyUI на RTX 5090. В отчёте описаны обрыв первого ответа, его продолжение и прохождение трёх секторов касаниями в Chromium. В игре четыре вида построек и управляемые герои трёх классов с навыками и улучшениями за опыт. Перед волной видно состав врагов и возможную награду. За добытое золото можно улучшать башни прямо в бою. Коснитесь башни, чтобы под картой увидеть её уровень, цену и сколько золота не хватает. [Отчёт и замеры](https://zoriyai.github.io/Robot-System/play/moonward/notes.html) · [Играть](https://zoriyai.github.io/Robot-System/play/moonward/) · [Исходники](examples/beaconline/)

## Первый запуск в браузере

[Скачайте ZIP выпуска](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-rc.7/Viewfinder-Studio-linux-x86_64.zip), распакуйте и выполните в этой папке.

~~~bash
./start-studio.sh
~~~

Откройте **Рабочее место**, запустите Robot X, добавьте задачу и после завершения откройте ту же сессию. В разделе **Установка** можно импортировать ISO или подготовить учебную VM.

[Инструкция Studio](docs/STUDIO.md) · [Готовый ISO](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-rc.7/Robot-X-x86_64.iso) · [Обсудить проект](https://github.com/ZoriyAI/Robot-System/discussions)

## Что можно запустить

| Режим | Проверенная среда | Что попробовать |
| --- | --- | --- |
| **Robot X** | QEMU/UEFI с KVM или эмуляцией TCG | Запустите ядро через UEFI и откройте консоль ring 3. Сохраните чек-лист, заметки и описание сеанса на диске VirtIO и проверьте их после новой загрузки. |
| **Training VM** | Ubuntu в QEMU/KVM | Выберите объём памяти, дообучите Qwen2.5 через LoRA на CPU и проверьте качество после загрузки сохранённого адаптера. |
| **Симулятор робота** | Отдельная виртуальная машина Ubuntu в QEMU/KVM | Проверьте действия виртуальной камеры и привода через API. В тесте Huihui выбрала новое разрешение камеры, а симулятор применил режим и отклонил выход привода за границы рабочей зоны. |
| **Model Server** | Ubuntu 24.04 в QEMU/KVM, от 32 ГиБ | Соберите библиотеку GGUF, запустите одну модель на CPU и подключите OpenCode по SSH. [Руководство](docs/MODEL-SERVER.ru.md) |

Кандидат выпуска проверен на Linux x86‑64 и QEMU. Каждый из четырёх режимов запускается в отдельной виртуальной машине. Проверки на физическом роботе и в VMware Workstation запланированы отдельно. [Архитектура](docs/ARCHITECTURE.md) · [Дорожная карта](docs/ROADMAP.md)

### Model Server

Выберите профиль сервера моделей в Viewfinder Studio и QEMU‑виртуалку от 32 ГиБ. В замерах beta.5 на 32 ГиБ и 4 vCPU Qwen3‑4B ускорилась с **13,66 до 22,28 токена/с** на повторяющемся JSON с N‑gram. Все двенадцать ответов совпали с эталоном. В отдельной лабораторной VM с 64 ГиБ Nemotron 3.5 Bolt 74B‑A9B выдала 5,51 токена/с на коротком CPU‑тесте. [Установка и OpenCode](docs/MODEL-SERVER.ru.md) · [Графики и замеры Linux](docs/MODEL-SERVER-DESIGN.ru.md)

В более раннем прогоне Codex Luna и OpenCode с локальной GPU‑моделью получили одинаковую задачу по восстановлению журнала камеры. В записи видны чтение файлов, правка и проверки. Luna прошла **10/10** независимых проверок, локальный OpenCode — **9/10**. [Параллельный прогон в GIF](docs/assets/model-agent-comparison.ru.gif) · [Условия и результат CPU‑прогона](docs/MODEL-SERVER-DESIGN.ru.md#одна-задача-в-codex-luna-и-opencode)

**Задача с инструментами OpenCode.** Qwen3.8‑27B Q4_K_M прочитала файлы, сделала правку и прошла тест в 3 из 3 сессий OpenCode через Main и одну ноду KVM с 32 ГиБ. Итоговый ответ пришёл в 2 из 3 сессий. Сессии с итоговым ответом заняли 260,8–291,9 с. [Задача, замеры и правка](docs/OPENCODE-CPU-TOOL-TASK-RESULTS.json)

**Домашняя и облачная ноды через один Main.** Домашняя нода с 32 ГиБ и арендованная CPU-нода с 16 ГиБ отдают две модели через один API. Main сам открывает и восстанавливает исходящее SSH-соединение. [Пример работы ботов](https://zoriyai.github.io/Robot-System/ru/#cluster-cloud-assistants) · [Подключение ноды по IP](docs/MODEL-CLUSTER.md#подключение-ноды-по-ip-из-main) · [Замеры](docs/CLUSTER-CLOUD-ASSISTANTS-RESULTS.json)

**Добавьте ноду или бота из панели Main.** Сверьте SSH‑ключ, выберите Model Server или ZeroClaw и откройте чат в панели. На арендованной Ubuntu с 16 ГиБ Model Server подключился за 13,63 с. При запущенной модели установка Bot Node заняла 27,96 с, восстановление канала — 6,32 с. [Как подключить ноду](docs/MODEL-CLUSTER.md#добавление-ноды-из-панели-main) · [Ubuntu без ISO](docs/MODEL-SERVER.ru.md#установка-на-образ-провайдера-без-iso) · [Замеры в облаке](docs/MAIN-PANEL-BOT-NODE-RESULTS.json)

## Что нового в Release Candidate 2

- На витрине в первом экране телефона видны реальный Studio и кнопка скачивания. Быстрый старт поднят в оба README.
- В Model Server появился следующий шаг по текущему состоянию. Панель различает добавление модели, запуск, экспорт OpenCode и проверку первого запроса. [Руководство](docs/MODEL-SERVER.ru.md)
- Если запрос не помещается в контекст, панель показывает число токенов в запросе OpenCode и предел движка. [Как разобраться](docs/MODEL-SERVER.ru.md#проверьте-запросы-из-клиента)

[Ранние выпуски](docs/RELEASE-HIGHLIGHTS.ru.md) · [Все изменения](docs/CHANGELOG.ru.md)

## Как это работает

**Robot X.** Добавляем задачу, сохраняем заметку и запускаем систему заново с того же диска. Robot X восстанавливает отметку, описание сеанса и заметку.

[![Терминал Robot X: добавление задачи, запись заметки и восстановление после холодной загрузки](docs/assets/robot-x-preview.ru.gif)](docs/DEMONSTRATIONS.md#robot-x--сохранить-работу-и-восстановить-её)

**Дообучение через LoRA на CPU.** Виртуальная машина Ubuntu с 20 ГиБ памяти и 4 vCPU дообучила Qwen2.5‑0.5B за **47,156 с**, затем заново загрузила адаптер. Число правильных ответов на отложенной выборке выросло с **14 до 24 из 32**.

[![Дообучение Qwen2.5 на CPU: команда запуска, четыре эпохи, время 47,156 секунды и 24 правильных ответа из 32](docs/assets/cpu-lora-preview.ru.gif)](docs/DEMONSTRATIONS.md#cpu-lora--обучить-и-повторно-загрузить-адаптер)

[Команды и результаты](docs/DEMONSTRATIONS.md) · [Таблицы и методика](docs/BENCHMARKS.md) · [Интерактивная презентация](https://zoriyai.github.io/Robot-System/ru/)

[MCP → Robot X](docs/DEMONSTRATIONS.md#mcp-и-robot-x--восстановить-итог-задания)

На первом экране презентации можно переключаться между реальными экранами Robot X и Model Server. На телефоне Model Server показывает свой вертикальный экран и ссылку на запись импорта. При смене языка открытый раздел сохраняется. [Презентация](https://zoriyai.github.io/Robot-System/ru/) · [Видео о задании MCP](https://zoriyai.github.io/Robot-System/ru/#workflow)

### Чек-лист после холодной загрузки

На скриншоте счётчик после повторного открытия того же диска гостя в Studio. [Руководство Studio и проверка](docs/STUDIO.md#проверка-нового-интерфейса) · [Обновлённая витрина](https://zoriyai.github.io/Robot-System/ru/#studio-update)

[![Studio открыла диск Robot X и показывает одну из четырёх завершённых задач](docs/assets/studio-update.png)](https://zoriyai.github.io/Robot-System/ru/#studio-update)

### Экраны загрузки

В презентации можно пройти семь этапов запуска и восстановления по сообщениям UART. Экраны переключаются с клавиатуры. Анимацию можно отключить. [Открыть экраны](https://zoriyai.github.io/Robot-System/ru/#boot)

[![Семь этапов загрузки и экран восстановления журнала](docs/assets/boot-flow.png)](https://zoriyai.github.io/Robot-System/ru/#boot)

## Первый запуск из терминала

Нужны Linux x86‑64, GCC, GNU binutils, QEMU/KVM, OVMF и доступ к /dev/kvm. [Требования и ожидаемые маркеры](docs/QUICKSTART.md)

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

Скрипт дважды запускает Robot X. Сначала он записывает состояние, затем проверяет его после повторной загрузки с того же диска. Для ручной работы с консолью используйте `python3 -B boot_kernel.py --interactive`. [Подготовка виртуальной машины Ubuntu](docs/QUICKSTART.md#учебная-vm)

## Замеры дообучения на CPU

| Модель | RAM виртуальной машины | Время | Пик RSS | Ответы до → после |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5‑0.5B | 20 ГиБ | 49,232 с | 3,34 ГиБ | 14 → 24 из 32 |
| Qwen2.5‑0.5B | 30 ГиБ | 57,422 с | 3,28 ГиБ | 14 → 24 из 32 |
| Qwen2.5‑0.5B | 50 ГиБ | 44,722 с | 3,26 ГиБ | 14 → 24 из 32 |
| Qwen2.5‑1.5B | 50 ГиБ | 147,575 с | 9,19 ГиБ | 10 → 26 из 32 |
| Qwen2.5‑0.5B (повторы из Studio) | 20 ГиБ | 49,668–59,860 с | 3,27–3,57 ГиБ | 14 → 24 из 32 |
| Qwen2.5‑0.5B (зависимости беты) | 20 ГиБ | 47,155 с | 3,97 ГиБ | 14 → 24 из 32 |

Все тесты выполнены на 4 vCPU и по 32 шага. В последней колонке указано число правильных ответов на 32 командах из отложенной выборки. [Скорость и функция потерь](docs/BENCHMARKS.md) · [Таблица CSV](docs/CPU-LORA.csv) · [Результаты в JSON](docs/CPU-TRAINING-RESULTS.json)

## Участие и лицензия

[История изменений](docs/CHANGELOG.ru.md) · [Правила выпуска](docs/RELEASING.md) · [Задания, навыки и MCP](docs/ROBOT-AGENTS.md)

[Задачи для участников](docs/PUBLIC-ROADMAP.md) · [Как участвовать](docs/CONTRIBUTING.ru.md) · [Сообщить о проблеме](https://github.com/ZoriyAI/Robot-System/issues) · [Сообщить об уязвимости](docs/CONTRIBUTING.ru.md#сообщить-об-уязвимости)

Сопровождение проекта ведёт [ZoriyAI](https://github.com/ZoriyAI). Если вам интересны эксперименты с загрузкой ОС и обучением на CPU, поставьте звезду, чтобы сохранить проект. [Лицензия](LICENSE) требует предварительного письменного разрешения правообладателя на коммерческое использование, включая внутреннюю работу в бизнесе. [Сторонние компоненты](NOTICE.md)

[Динамика производительности по версиям](https://zoriyai.github.io/Robot-System/ru/#release-performance) · [Привязка результатов к релизам](docs/RELEASE-PERFORMANCE.json)
