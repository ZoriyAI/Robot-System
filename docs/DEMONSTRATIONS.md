# Robot X и CPU LoRA · Примеры работы

[English](DEMONSTRATIONS.en.md) · [Документация](README.ru.md)

[Быстрый старт](QUICKSTART.md) · [Studio](STUDIO.md) · [Установочный ISO](ISO.md) · [Исходные значения двух записей](DEMONSTRATION-RESULTS.json)

Обе GIF от 11 декабря 2026 года смонтированы из вывода реальных гостей QEMU/KVM. Паузы сокращены, локальные пути заменены на примеры. Контрольные суммы и числа получены из соответствующих прогонов.

## Robot X · Сохранить работу и восстановить её

Нажмите **Запустить новую сессию** в [Studio](STUDIO.md) или откройте гостевую консоль командой `python3 -B boot_kernel.py --interactive`. Ниже сокращённая расшифровка первой записи.

~~~text
robot> task-add Verify camera
saved #4
robot> remember Virtual camera checked
saved #5
robot> checkpoint Resume camera checks
saved #6
robot> done 4
saved #7
~~~

Повторно откройте тот же диск через Studio или передачей `--state-disk .runs/<run>/state.img`. После холодной загрузки видны отметка и контекст. Команда `memory` вернула ту же заметку.

~~~text
[x] #4 Verify camera
resume: Resume camera checks
robot> memory
memory: Virtual camera checked
~~~

[Холодная загрузка и восстановление в GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

## CPU LoRA · Обучить и повторно загрузить адаптер

Подготовьте ISO с Qwen2.5‑0.5B по [руководству по обучению](CPU-TRAINING.md). Запустите гостя с 20 ГиБ RAM и четырьмя vCPU.

~~~bash
python3 -B install.py training-vm --ram-gib 20 --vcpus 4 \
  --run --lora-payload /path/to/lora-cpu.iso
~~~

В записи четыре фактические эпохи и 32 шага. Время обучения **45,958 с**, скорость **185,4 входных токена/с**. После загрузки сохранённого адаптера точность составила **24 из 32** против **14 из 32** до обучения. Параметры и хеши этой демонстрации опубликованы в JSON. Основная серия замеров описывает свои условия и повторы отдельно. [Замеры и методика](BENCHMARKS.md)
