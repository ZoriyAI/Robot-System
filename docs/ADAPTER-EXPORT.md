# Как использовать адаптер из Training VM в Model Server

[English](ADAPTER-EXPORT.en.md) · [Training VM](CPU-TRAINING.md) · [Model Server](MODEL-SERVER.ru.md)

Адаптер из Training VM можно сохранить вместе с базовой моделью в один GGUF и добавить его в Model Server. Проверенный вариант использует **Qwen2.5-0.5B-Instruct** ревизии `7ae557604adf67be50417f59c2c2f167def9a775` и стандартный LoRA ранга 8 для Q- и V-проекций. Возьмите папку `staging/model` с четырьмя файлами из того же пакета обучения.

## Проверьте совместимость

Перенесите на машину для конвертации результаты обучения и соответствующую базовую модель. В каталоге результатов должны лежать `result.json` и папка `adapter/`.

~~~bash
python3 -B training/export_adapter.py \
  --training-output /path/to/training-output \
  --base /path/to/payload/staging/model
~~~

При совпадении программа покажет `"status": "compatible"`, ревизию и SHA‑256 базы и адаптера. При расхождении она вернёт код 1 до создания файла для импорта. Команда работает локально и не обращается к Model Server.

## Экспортируйте проверенный адаптер

Возьмите чистый исходный код llama.cpp b13171 и соберите экспортёр. Установите зависимости конвертеров в отдельное окружение Python. В замере использовали CPU-версию PyTorch, зависимости обучения и SentencePiece 0.2.1. Файлы зависимостей входят в исходники закреплённой версии llama.cpp.

~~~bash
git clone --branch b13171 --depth 1 https://github.com/ggml-org/llama.cpp.git ../llama-b13171
cmake -S ../llama-b13171 -B ../llama-export-build \
  -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_TESTS=OFF
cmake --build ../llama-export-build --target llama-export-lora --parallel 4

python3 -m venv ../robot-export-venv
../robot-export-venv/bin/python -m pip install \
  -r ../llama-b13171/requirements/requirements-convert_hf_to_gguf.txt \
  -r ../llama-b13171/requirements/requirements-convert_lora_to_gguf.txt sentencepiece==0.2.1

../robot-export-venv/bin/python -B training/export_adapter.py \
  --training-output /path/to/training-output \
  --base /path/to/payload/staging/model \
  --llama-source ../llama-b13171 \
  --llama-export-lora ../llama-export-build/bin/llama-export-lora \
  --export-to ./qwen25-export
~~~

Укажите новый каталог на диске со свободными 3 ГиБ. В каталоге появятся базовая модель F16, преобразованный адаптер, итоговый `model-with-lora-f16.gguf`, журнал и протокол. В проверке итоговый GGUF занял 994 156 352 байта. Сохраните рядом `result.json` и `receipt.json`.

На панели выберите **Добавить модель → Локальный файл GGUF**, укажите `model-with-lora-f16.gguf`, задайте новое имя и активируйте модель. Базовую модель можно оставить в библиотеке для сравнения. [Руководство Model Server](MODEL-SERVER.ru.md) · [Закреплённая версия llama.cpp](https://github.com/ggml-org/llama.cpp/tree/b13171)

## Что проверено

На 12 отложенных запросах маршрутизации тот же Model Server правильно ответил на **3 из 12** с базовой моделью и на **10 из 12** с объединённой. Отдельный прогон через llama.cpp дал одинаковые ответы на все 12 примеров при подключении LoRA и при загрузке итогового GGUF. Проверка отклонила подменённый токенизатор базы. Активная модель Model Server осталась прежней. Эти результаты относятся к закреплённой модели и набору запросов маршрутизации. [Протокол замера](ADAPTER-EXPORT-RESULTS.json)
