# Robot-System

[English](#start-with-a-task) · [Русский](#с-чего-начать) · [Releases](https://github.com/ZoriyAI/Robot-System/releases) · [License](https://github.com/ZoriyAI/Robot-System/blob/main/LICENSE)

## Start with a task

Robot-System is a Linux and QEMU project for running and fine-tuning language models on CPUs and checking robot software in virtual machines. Viewfinder Studio is the browser interface for setup and testing.

| I want to… | Workflow | Where to start |
| --- | --- | --- |
| Use a model in OpenCode on a computer without a GPU | **Model Server** runs the selected model in an Ubuntu VM. OpenCode stays on your computer. | [Connect and choose a model](https://github.com/ZoriyAI/Robot-System/blob/main/docs/MODEL-SERVER.md) |
| Adapt a model to my examples | **Training VM** runs CPU LoRA. Compare answers on a separate test set after training. | [Prepare data and train](https://github.com/ZoriyAI/Robot-System/blob/main/docs/CPU-TRAINING.en.md) |
| Check a robot action before attaching hardware | **Robot Simulator** exposes virtual devices through HTTP and MCP. | [Run the simulator](https://github.com/ZoriyAI/Robot-System/blob/main/docs/ROBOT-SIMULATION.en.md) |
| Boot Robot X and reopen my checklist | **Robot X** is the UEFI system with a CLI and a persistent state disk. | [Boot and recover the state disk](https://github.com/ZoriyAI/Robot-System/blob/main/docs/QUICKSTART.en.md) |

[English documentation](https://github.com/ZoriyAI/Robot-System/blob/main/docs/README.md) · [Interactive showcase](https://zoriyai.github.io/Robot-System/) · [64 GiB model benchmarks](https://zoriyai.github.io/Robot-System/#large-cpu-models) · [Roadmap and contributions](https://github.com/ZoriyAI/Robot-System/blob/main/docs/PUBLIC-ROADMAP.en.md)

## С чего начать

Robot-System позволяет запускать и дообучать языковые модели на CPU и проверять команды робота в виртуальных машинах. Viewfinder Studio — интерфейс настройки и проверок в браузере. Подтверждённые сценарии опубликованы для Linux и QEMU.

| Что нужно сделать | Режим | Инструкция |
| --- | --- | --- |
| Подключить OpenCode к модели без видеокарты | **Model Server** запускает выбранную модель в Ubuntu VM. OpenCode работает на вашем компьютере. | [Запуск модели и подключение](https://github.com/ZoriyAI/Robot-System/blob/main/docs/MODEL-SERVER.ru.md) |
| Дообучить модель на своих примерах | **Training VM** выполняет LoRA на CPU. Результат можно сверить на отдельной выборке. | [Подготовка данных и запуск](https://github.com/ZoriyAI/Robot-System/blob/main/docs/CPU-TRAINING.md) |
| Проверить команду до подключения устройств | **Robot Simulator** даёт доступ к виртуальным устройствам через HTTP и MCP. | [Симулятор и API](https://github.com/ZoriyAI/Robot-System/blob/main/docs/ROBOT-SIMULATION.md) |
| Загрузить Robot X и открыть чек-лист после перезапуска | **Robot X** — UEFI-система с консолью и диском состояния. | [Загрузка и восстановление](https://github.com/ZoriyAI/Robot-System/blob/main/docs/QUICKSTART.md) |

[Документация на русском](https://github.com/ZoriyAI/Robot-System/blob/main/docs/README.ru.md) · [Витрина для телефона](https://zoriyai.github.io/Robot-System/ru/) · [Тесты двух моделей в 64 ГиБ](https://zoriyai.github.io/Robot-System/ru/#large-cpu-models) · [Дорожная карта](https://github.com/ZoriyAI/Robot-System/blob/main/docs/PUBLIC-ROADMAP.md)
