# Robot X и CPU LoRA · Примеры работы

[English](DEMONSTRATIONS.en.md) · [Документация](README.ru.md)

[Быстрый старт](QUICKSTART.md) · [Studio](STUDIO.md) · [Установочный ISO](ISO.md) · [Исходные значения двух записей](DEMONSTRATION-RESULTS.json)

GIF от 11 декабря 2026 года смонтированы по выводу реальных гостей QEMU/KVM. Паузы сокращены, локальные пути заменены на примеры. Контрольные суммы и числа получены из соответствующих прогонов.

## Robot X · Сохранить работу и восстановить её

Нажмите **Запустить новую сессию** в [Studio](STUDIO.md) или откройте гостевую консоль командой `python3 -B boot_kernel.py --interactive`. Ниже сокращённая расшифровка первой записи.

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

Повторно откройте тот же диск через Studio или передачей `--state-disk .runs/<run>/state.img`. После холодной загрузки видны отметка и контекст. Команда `memory` вернула ту же заметку.

~~~text
[x] #4 Проверка 40156092
resume: Сессия 40156092
robot> memory
memory: Заметка 40156092
~~~

[Холодная загрузка и восстановление в GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

## CPU LoRA · Обучить и повторно загрузить адаптер

Подготовьте ISO с Qwen2.5‑0.5B по [руководству по обучению](CPU-TRAINING.md). Запустите гостя с 20 ГиБ RAM и четырьмя vCPU.

~~~bash
python3 -B install.py training-vm --ram-gib 20 --vcpus 4 \
  --run --lora-payload /path/to/lora-cpu.iso
~~~

В записи четыре фактические эпохи и 32 шага. Время обучения **47,156 с**, скорость **180,7 входных токена/с**. После загрузки сохранённого адаптера точность составила **24 из 32** против **14 из 32** до обучения. Параметры и хеши этой демонстрации опубликованы в JSON. Основная серия замеров описывает свои условия и повторы отдельно. [Замеры и методика](BENCHMARKS.md)
## MCP и Robot X · Восстановить итог задания

[![Вызов камеры через MCP, виртуальный останов и холодное восстановление задания Robot X](assets/mcp-workflow-preview.gif)](WORKFLOW-RESULTS.json)

В Studio из beta.5 откройте **Утилиты и замеры → Проверка симулятора**. Выберите **Вызвать навык по MCP и восстановить итог в Robot X**. Для запуска с локальным Huihui включите его флажок. Нужны Ubuntu-образ, QEMU/KVM и Python SDK MCP. Studio использует установленный SDK или загружает зависимости через `uv` для этого прогона.

~~~bash
python3 -B vm_smoke.py --integrated --ollama
~~~

В проверенном прогоне Studio вызвала навык `camera-640x480.r1` через MCP. Режим изменился с 320×240 на 640×480. Виртуальный привод рассчитал план на 1,2 м. После операторского останова привод стоял на 0 м, следующая команда движения вернула HTTP 409. Robot X записал ID задания и краткий итог. При новой загрузке с тем же диском гость восстановил чек-лист, заметку и checkpoint. [Квитанция Studio](WORKFLOW-RESULTS.json)

Из актуальных исходников можно выполнить тот же сценарий с фиксированной командой. CI проверяет эти результаты и публикует `workflow-evidence`.

~~~bash
python3 -B vm_smoke.py --integrated --accel tcg \
  --check-workflow docs/WORKFLOW-RESULTS.json --workflow-output .runs/workflow-evidence.json
~~~

## Model Server · Настройка и сравнение

[Настройка живой панели](assets/model-server-setup-preview.gif) · [Сравнение режимов N‑gram](assets/model-server-speed-preview.gif) · [Парный прогон агентов](assets/model-agent-comparison.gif) · [Результаты](MODEL-SERVER-DESIGN.ru.md)
