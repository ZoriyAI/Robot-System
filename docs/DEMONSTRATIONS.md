# Демонстрации Robot-System

[English](DEMONSTRATIONS.en.md) · [Документация](README.ru.md)

[Быстрый старт](QUICKSTART.md) · [Studio](STUDIO.md) · [Установка из ISO](ISO.md) · [Данные демонстраций в JSON](DEMONSTRATION-RESULTS.json)

Записи Robot X и дообучения от 11 декабря 2026 года сделаны в QEMU/KVM. В роликах сокращены паузы. Пути к папкам приведены как примеры, а результаты и контрольные суммы взяты из отчётов этих проверок.

## Первый запуск Studio и восстановление после выключения

Короткий тур собран из реальных экранов Chromium на Linux. Studio проверила готовность KVM, запустила Robot X, записала задачу, заметку и описание сессии. После завершения новая VM прочитала их с того же диска. В отдельном свежем сеансе проверен русскоязычный чек-лист. Длительность ролика 20 секунд, установка и запуск занимают своё время.

[GIF](assets/studio-first-launch.ru.gif) · [MP4](assets/studio-first-launch.mp4) · [JSON](STUDIO-FIRST-LAUNCH-RESULTS.json)

## Robot X · Сохранить работу и восстановить её

Нажмите **Запустить новую сессию** в [Studio](STUDIO.md) или откройте консоль Robot X командой `python3 -B boot_kernel.py --interactive`. В первой записи мы добавили задачу, сохранили заметку и отметили выполнение.

~~~text
robot> task-add Проверка 40156092
saved #4
robot> remember Заметка 40156092
saved #5
robot> checkpoint Сессия 40156092
saved #6
robot> done 4
saved #7
~~~

Повторно откройте тот же диск в Studio или укажите `--state-disk .runs/<run>/state.img`. При загрузке видны отметка и описание сеанса. Команда `memory` возвращает сохранённую заметку.

~~~text
[x] #4 Проверка 40156092
resume: Сессия 40156092
robot> memory
memory: Заметка 40156092
~~~

[Холодная загрузка и восстановление в GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

## CPU LoRA · Обучить и повторно загрузить адаптер

Актуальная запись Viewfinder Studio показывает этапы из реального запуска в Training VM с 20 ГиБ. Счётчики в браузере и выгрузке совпали: 24 шага и 5 544 входных токена. Паузы между кадрами сокращены. [Новая GIF](assets/studio-training-live.ru.gif) · [MP4](assets/studio-training-live.ru.mp4) · [Отчёт](STUDIO-TRAINING-LIVE-RESULTS.json)

Подготовьте ISO с Qwen2.5‑0.5B по [руководству по дообучению](CPU-TRAINING.md). Запустите виртуальную машину с 20 ГиБ памяти и четырьмя vCPU.

~~~bash
python3 -B install.py training-vm --ram-gib 20 --vcpus 4 \
  --run --lora-payload /path/to/lora-cpu.iso
~~~

Запись показывает четыре эпохи и 32 шага. Дообучение заняло **47,156 с** при **180,7 входных токена/с**. После загрузки сохранённого адаптера число правильных ответов выросло с **14 до 24 из 32**. [Параметры этого запуска](DEMONSTRATION-RESULTS.json) · [Сводные замеры](BENCHMARKS.md)

## MCP и Robot X · Восстановить итог задания

[![Вызов камеры через MCP, виртуальный останов и холодное восстановление задания Robot X](assets/mcp-workflow-preview.ru.gif)](WORKFLOW-RESULTS.json)

В Studio откройте **Утилиты и замеры → Проверка симулятора**. Выберите **Вызвать навык по MCP и восстановить итог в Robot X**. Для работы с локальной моделью поставьте флажок Huihui. Нужны образ Ubuntu, QEMU/KVM и Python SDK для MCP. Studio использует установленный SDK или запускает проверку с зависимостями через `uv`.

~~~bash
python3 -B vm_smoke.py --integrated --ollama
~~~

Studio вызвала навык `camera-640x480.r1` по MCP. Камера перешла с 320×240 на 640×480. Симулятор построил маршрут на 1,2 м. После останова привод оставался на 0 м, а следующая команда движения получила `409`. Robot X записал ID задания и результат. После загрузки с того же диска он восстановил чек-лист, заметку и описание сеанса. [Отчёт проверки](WORKFLOW-RESULTS.json)

Тот же сценарий можно повторить с заранее выбранной командой. GitHub Actions сравнивает ответы и публикует `workflow-evidence`.

~~~bash
python3 -B vm_smoke.py --integrated --accel tcg \
  --check-workflow docs/WORKFLOW-RESULTS.json --workflow-output .runs/workflow-evidence.json
~~~

## Сервер моделей. Добавление и запуск GGUF

Запись показывает выбор модели, проверку места на диске и оценку памяти, загрузку трёх частей GGUF и запуск новой модели. [Посмотреть на телефоне](https://zoriyai.github.io/Robot-System/ru/#model-server) · [GIF](assets/model-server-import-preview.ru.gif) · [Отчёт проверки](MODEL-IMPORT-RESULTS.json)

[Настройка панели](assets/model-server-setup-preview.ru.gif) · [Обычная генерация и N‑gram](assets/model-server-speed-preview.ru.gif) · [Одна задача у двух агентов](assets/model-agent-comparison.ru.gif) · [Замеры](MODEL-SERVER-DESIGN.ru.md)


## Восстановление консоли Robot X

В ролике показан текст реального сеанса QEMU/KVM. Видны сохранённые данные, контролируемое исключение в тестовой сборке, обычная команда после восстановления и останов при повторном исключении. Паузы в записи подогнаны для чтения. [Смотреть MP4](https://zoriyai.github.io/Robot-System/robot-x-console-recovery.mp4) · [Открыть GIF](https://zoriyai.github.io/Robot-System/robot-x-console-recovery.gif) · [Результаты QEMU](ROBOT-X-CONSOLE-RECOVERY-RESULTS.json)

## Как витрина использует JavaScript

| Раздел | Как устроено взаимодействие |
| --- | --- |
| Studio и Robot X | Реальные скриншоты и записи загружаются как обычные медиа. Motion mini отмечает смену активного экрана или этапа загрузки по действию пользователя. |
| Model Server | Chart.js сравнивает замеренные варианты с разным числом потоков. График запускается при открытии сравнения. Список с числами и пропусками встроен в HTML. |
| OpenCode и Training VM | В замерах OpenCode переключаются полное время и самый длинный запрос. У замеров обучения видны числа в HTML и штатные элементы управления видео. |
| Кластер | Этапы выбираются вручную, рядом можно запустить GIF. Переходы Motion mini учитывают отключение анимации. |
| Навигация | В статической витрине используются обычные ссылки, раскрывающиеся блоки, переключение языка и переход к разделу по адресу. |

Витрина включает локальную копию библиотек. В последней выгрузке GitHub было ноль зарегистрированных просмотров и клонирований. У посещаемости, скорости модели и замеров обучения разные источники. [Интеграция Chart.js](https://www.chartjs.org/docs/latest/getting-started/integration.html) · [Motion animate](https://motion.dev/docs/animate) · [Витрина](https://zoriyai.github.io/Robot-System/ru/)
