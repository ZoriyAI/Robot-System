# Quick start · Первый запуск

[English](QUICKSTART.en.md) · [Документация](README.ru.md)

[Документация](README.ru.md) · [Архитектура](ARCHITECTURE.md) · [Измерения CPU](CPU-TRAINING.md)

Для графического запуска откройте [Viewfinder Studio](STUDIO.md). Если у вас уже есть ISO, используйте [инструкцию по установке в VM](ISO.md).

## Robot X

Используйте Linux x86‑64, Python 3.12 или новее, GCC, GNU binutils, QEMU, qemu-img и OVMF. Для теста нужен доступ к /dev/kvm. Скрипт создаёт EFI-образ и диск журнала внутри .runs и использует их в двух отдельных гостях.

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

На Linux x86-64 без доступа к KVM выполните `python3 -B boot_kernel.py --accel tcg`. Эмуляция TCG используется также в [проверках GitHub](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml). В артефакт `robot-x-tcg-evidence` входят UART и отчёт о двух холодных запусках.

Признаки успеха в консоли и итоговом result.json:

- ROBOT_USER_SYSCALL cpl=3 и ROBOT_CONSOLE_READY.
- Первый гость сохраняет контрольное событие, отмеченный пункт и заметку.
- Второй гость читает тот же диск. В отчёте поля startup_checklist, session и memory равны true.

### Ручная консоль

~~~bash
python3 -B boot_kernel.py --interactive
~~~

Новый диск получает начальный список из [BOOT_CHECKLIST.md](../BOOT_CHECKLIST.md). Укажите --instructions PATH для собственного файла со строками вида "- [ ] Задача".

| Команда | Действие |
| --- | --- |
| checklist | Показать стартовый список и отметки |
| task-add ТЕКСТ | Добавить пункт |
| done НОМЕР | Отметить пункт выполненным |
| remember ТЕКСТ / memory | Сохранить или прочитать заметку |
| checkpoint ТЕКСТ / resume | Записать или прочитать описание сессии |
| help / ticks / probe / exit | Справка, таймер, проверка защиты памяти, выход |

Ctrl+C завершает гостевой QEMU. Возьмите путь Guest state disk из вывода и повторно откройте созданный state.img:

~~~bash
python3 -B boot_kernel.py --interactive --state-disk .runs/ПРОГОН/state.img
~~~

### Перенос памяти и новая версия чек-листа

Остановите сессию. Для переноса создайте новую копию старого диска. Команда печатает путь к получившемуся `state.img`.

~~~bash
python3 -B boot_kernel.py --grow-state .runs/ПРОГОН/state.img
python3 -B boot_kernel.py --import-checklist .runs/ПРОГОН/state.img --instructions новый-чеклист.md
~~~

Импорт сохраняет существующие задачи, заметки и контекст. В одну копию каждый файл чек-листа можно импортировать один раз. Новый диск можно открыть командой `--interactive --state-disk` или из списка сессий Studio, если копия создана в её интерфейсе.

### Только сборка

~~~bash
python3 -B install.py robot-x
~~~

## Учебная VM

Нужны Python, QEMU и xorriso. В качестве основы используется Ubuntu Cloud Image amd64 в формате qcow2. Загрузите образ и SHA256SUMS из одного официального выпуска. [Ubuntu Minimal для QEMU](https://cloud-images.ubuntu.com/minimal/releases/noble/release/) · [Ubuntu Server для VMware](https://cloud-images.ubuntu.com/noble/current/)

| Целевой профиль | Стандартное расположение образа и SHA256SUMS | Контроллер |
| --- | --- | --- |
| QEMU | .images/ubuntu-24.04-minimal-cloudimg-amd64.img | VirtIO |
| VMware | .images/vmware/noble-server-cloudimg-amd64.img | AHCI/SATA |

~~~bash
python3 -B install.py training-vm --ram-gib 30 --vcpus 4 --disk-gib 32
python3 -B install.py training-vm --hypervisor vmware --ram-gib 50 --vcpus 4
~~~

Установщик печатает путь к каталогу прогона. В нём находятся VMDK, seed.iso и profile.json. Для профиля VMware добавляется training.vmx. Для собственного образа передайте --ubuntu-image PATH. При необходимости передайте открытый SSH-ключ через --ssh-key PATH.

Чтобы запустить готовый offline LoRA-пакет в QEMU, передайте --lora-payload PATH --run. Составление пакета с зафиксированной версией модели, зависимости и интерпретация result.json описаны в [руководстве CPU training](CPU-TRAINING.md). Стандартный Ubuntu VMDK с SATA проверен в QEMU. Нативная проверка зависит от наличия VMware Workstation.
## Повторить сквозной сценарий через MCP

В Studio откройте **Утилиты и замеры → Проверка симулятора**, включите **Вызвать навык по MCP и восстановить итог в Robot X** и запустите проверку. Отчёт покажет ID задания, режим камеры и checkpoint после холодной загрузки. Без флажка Huihui команда выбирается заранее, а гостевые операции, MCP и журнал работают в реальных VM. [GIF и квитанция](DEMONSTRATIONS.md#mcp-и-robot-x--восстановить-итог-задания)
