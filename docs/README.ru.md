# Документация Robot-System

[English documentation](README.md) · [О проекте](../README.ru.md) · [Презентация](https://zoriyai.github.io/Robot-System/ru/) · [Обсуждения](https://github.com/ZoriyAI/Robot-System/discussions)

Выберите задачу в [описании четырёх режимов](https://zoriyai.github.io/Robot-System/ru/#use-cases). Там видно, что нужно для запуска, какой результат можно проверить и что означают термины. Для первого запуска откройте [Studio](STUDIO.md) или [команды терминала](QUICKSTART.md).

| Задача | Руководство |
| --- | --- |
| Запустить Robot X или подготовить Ubuntu для дообучения | [Быстрый старт](QUICKSTART.md) |
| Открыть виртуальную машину и проверить её состояние | [Viewfinder Studio](STUDIO.md) |
| Собрать загрузочный образ или установить Robot X из ISO | [Установка из ISO](ISO.md) |
| Посмотреть записи и повторить проверки | [Демонстрации](DEMONSTRATIONS.md) |
| Разобраться в ядре, журнале и назначении виртуальных машин | [Архитектура](ARCHITECTURE.md) |
| Управлять виртуальным устройством через HTTP | [Симулятор и HTTP API](ROBOT-SIMULATION.md) |
| Отправить задание или вызвать навык по MCP | [Задания, навыки и MCP](ROBOT-AGENTS.md) |
| Дообучить модель на CPU | [Руководство по дообучению](CPU-TRAINING.md) |
| Продолжить прерванное дообучение | [Восстановление через Studio и CLI](CPU-TRAINING.md#как-продолжить-прерванное-дообучение-на-cpu) · [Результаты проверки](LORA-RECOVERY-RESULTS.json) |
| Запустить модель на CPU и подключить OpenCode | [Model Server](MODEL-SERVER.ru.md) · [Замеры скорости](MODEL-SERVER-DESIGN.ru.md) |
| Добавить модель из каталога, по ссылке Hugging Face или из файла GGUF | [Загрузка моделей](MODEL-SERVER.ru.md#загрузка-и-запуск-моделей) · [Сценарий на витрине](https://zoriyai.github.io/Robot-System/ru/#model-server) |
| Сверить измерения | [Методика и таблицы](BENCHMARKS.md) · [CSV](CPU-LORA.csv) · [JSON](CPU-TRAINING-RESULTS.json) |
| Посмотреть планы и выбрать задачу | [Дорожная карта](ROADMAP.md) · [Задачи для участников](PUBLIC-ROADMAP.md) |
| Проверить файлы выпуска и повторить сборку | [Процесс выпуска](RELEASING.md) |

## Названия в руководствах

- **Robot-System** — проект и репозиторий со всеми четырьмя режимами работы.
- **Viewfinder Studio** — графическое рабочее место и установщик. В инструкциях для краткости используется Studio.
- **Robot X** — отдельная система с собственным ядром и консолью. Её диск состояния `state.img` хранит чек-лист, заметки и описание сеанса.
- **Model Server** — сервер моделей на Ubuntu с llama.cpp. GGUF хранятся на диске виртуальной машины, а запросы обслуживает одна активная модель.
