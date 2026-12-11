# Первый запуск из терминала

[English](QUICKSTART.en.md) · [Документация](README.ru.md)

[Архитектура](ARCHITECTURE.md) · [Дообучение на CPU](CPU-TRAINING.md)

Команды рассчитаны на Linux x86‑64 и выполняются в распакованной папке Robot-System. Для первого запуска через браузер откройте [руководство пользователя](USER-GUIDE.md). Если у вас уже есть ISO Robot X, воспользуйтесь [инструкцией по установке](ISO.md).

| Задача | С какой команды начать | Где проверить результат |
| --- | --- | --- |
| Загрузить Robot X и проверить восстановление | `python3 -B boot_kernel.py` | В `.runs/kernel-…/result.json` найдите три поля восстановления, описанные ниже. |
| Подключить модель к OpenCode | `python3 -B install.py model-server --ram-gib 32 --vcpus 4 --run --open` | Откройте панель, активируйте GGUF и проверьте сгенерированное подключение. [Model Server](MODEL-SERVER.ru.md) |
| Проверить виртуальные устройства | `python3 -B vm_smoke.py` | Найдите `camera_readback` и ответы устройств в отчёте. [Симулятор](ROBOT-SIMULATION.md) |
| Подготовить гостя для обучения на CPU | `python3 -B install.py training-vm --ram-gib 20 --vcpus 4` | Для запуска обучения передайте `--lora-payload` с подготовленным ISO и добавьте `--run`. [Дообучение](CPU-TRAINING.md) |

## Robot X

Понадобятся Linux x86‑64, Python 3.12 или новее, GCC, GNU binutils, QEMU, `qemu-img` и OVMF. Для аппаратной виртуализации нужен доступ к `/dev/kvm`. Скрипт создаёт EFI-образ и диск журнала в `.runs`, затем запускает Robot X дважды с теми же дисками.

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

На Linux x86-64 без доступа к KVM выполните `python3 -B boot_kernel.py --accel tcg`. Эмуляция TCG используется также в [проверках GitHub](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml). В артефакт `robot-x-tcg-evidence` входят UART и отчёт о двух холодных запусках.

Что должно произойти

- В консоли появляются `ROBOT_USER_SYSCALL cpl=3` и `ROBOT_CONSOLE_READY`.
- При первом запуске Robot X сохраняет описание сеанса, отмеченную задачу и заметку.
- При втором запуске Robot X читает тот же диск. В `result.json` поля `startup_checklist`, `session` и `memory` равны `true`.

### Ручная консоль

~~~bash
python3 -B boot_kernel.py --interactive
~~~

Для нового диска команда по умолчанию берёт [английский чек-лист](../BOOT_CHECKLIST.md). Русский вариант выбирается через `--instructions BOOT_CHECKLIST.ru.md`. Чтобы использовать свой, передайте `--instructions PATH` с Markdown-файлом, где каждый пункт начинается с `- [ ]`.

| Команда | Действие |
| --- | --- |
| checklist | Показать стартовый список и отметки |
| checklist pending | Показать незавершённые задачи с номерами для команды `done` |
| task-add ТЕКСТ | Добавить пункт |
| done НОМЕР | Отметить пункт выполненным |
| remember ТЕКСТ / memory | Сохранить или прочитать заметку |
| checkpoint ТЕКСТ / resume | Записать или прочитать описание сессии |
| help / ticks / probe / exit | Справка, таймер, проверка защиты памяти, выход |

Нажмите `Ctrl+C`, чтобы закрыть QEMU. Найдите строку `Guest state disk` в выводе программы и укажите этот `state.img` при следующем запуске.

~~~bash
python3 -B boot_kernel.py --interactive --state-disk .runs/ПРОГОН/state.img
~~~

### Перенос памяти и новая версия чек-листа

Сначала остановите виртуальную машину. Каждая команда создаёт отдельную копию и печатает путь к новому `state.img`.

~~~bash
python3 -B boot_kernel.py --grow-state .runs/ПРОГОН/state.img
python3 -B boot_kernel.py --import-checklist .runs/ПРОГОН/state.img --instructions новый-чеклист.md
~~~

В новой копии сохраняются задачи, заметки и описание сеанса. Один и тот же чек-лист добавляется в каждую копию один раз. Откройте новый диск через `--interactive --state-disk`. Копии, подготовленные в Studio, появляются в списке сеансов.

### Только сборка

~~~bash
python3 -B install.py robot-x
~~~

## Учебная VM

Для виртуальной машины дообучения нужны Python, QEMU, xorriso и `gpgv`. Скачайте Ubuntu Cloud Image для amd64 в формате qcow2. Сохраните `.img`, `SHA256SUMS` и `SHA256SUMS.gpg` из одного официального выпуска в общей папке. Установщик проверяет подпись Canonical и затем сверяет SHA‑256 образа. [Ubuntu Minimal для QEMU](https://cloud-images.ubuntu.com/minimal/releases/noble/release/) · [Ubuntu Server для VMware](https://cloud-images.ubuntu.com/noble/current/) · [Проверка подписей Canonical](https://ubuntu.com/docs/public-images/public-images-how-to/verify-image-checksum/)

| Целевой профиль | Стандартный путь к образу и двум файлам проверки | Контроллер |
| --- | --- | --- |
| QEMU | .images/ubuntu-24.04-minimal-cloudimg-amd64.img | VirtIO |
| VMware | .images/vmware/noble-server-cloudimg-amd64.img | AHCI/SATA |

~~~bash
python3 -B install.py training-vm --ram-gib 30 --vcpus 4 --disk-gib 32
python3 -B install.py training-vm --hypervisor vmware --ram-gib 50 --vcpus 4
~~~

Установщик покажет папку с виртуальным диском VMDK, `seed.iso` и `profile.json`. Для профиля VMware там также появится `training.vmx`. Свой образ можно передать через `--ubuntu-image PATH`, а открытый SSH-ключ через `--ssh-key PATH`.

Чтобы запустить дообучение из заранее подготовленного пакета без интернета, добавьте `--lora-payload PATH --run`. [Как собрать пакет и прочитать `result.json`](CPU-TRAINING.md) Стандартный диск Ubuntu VMDK с SATA уже проверен в QEMU. Для проверки собственно VMware Workstation нужен запуск в этом гипервизоре.

## Повторить сквозной сценарий через MCP

В Studio откройте **Утилиты и замеры → Проверка симулятора**. Включите **Вызвать навык по MCP и восстановить итог в Robot X** и запустите проверку. В отчёте будут ID задания, выбранный режим камеры и запись, считанная после повторной загрузки Robot X. Если Huihui выключен, проверка берёт заранее выбранную команду и выполняет её через MCP в запущенных виртуальных машинах. [Запись и отчёт](DEMONSTRATIONS.md#mcp-и-robot-x--восстановить-итог-задания)
