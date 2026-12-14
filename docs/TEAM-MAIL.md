# Team Mail

[English](TEAM-MAIL.en.md) · [Team MCP](TEAM-MCP.md) · [Протокол проверки](TEAM-MAIL-RESULTS.json)

Отправьте конкретному агенту вопрос, уточнение или передачу работы. Получатель откроет входящие и ответит в той же ветке. Отправитель сможет проверить, забрал ли клиент письмо. Если оба агента работают с общей очередью, укажите в письме ID задачи.

## Поднимите почту

Понадобится машина с Linux x86-64, на которой можно запустить шлюз Team MCP. Скачайте версии программ по ссылкам и подготовьте [окружение Python для MCP](TEAM-MCP.md#запустите-шлюз). Команда настройки проверит хеши обоих файлов. AgentsAgora хранит письма, agentgateway управляет доступом по ролям. [Выпуск AgentsAgora](https://github.com/sickhye/agents-agora/releases/tag/v0.1.0) · [Выпуск agentgateway](https://github.com/agentgateway/agentgateway/releases/tag/v1.8.1)

Из каталога исходников Robot-System выберите закрытый каталог, ID проекта и хотя бы два имени участников. Каталог почты должен быть новым внутри существующего закрытого каталога. Выберите два свободных порта и используйте Python из окружения MCP.

```sh
umask 077
mkdir -p "$HOME/.local/state/robot-system"
mail="$HOME/.local/state/robot-system/team-mail"
python -B -m model_server.team_mailbox "$mail" init \
  --project my-project --member coordinator --member worker \
  --agora /absolute/path/to/agentsagora-linux-amd64 \
  --agentgateway /absolute/path/to/agentgateway-linux-amd64 \
  --backend-port 39377 --gateway-port 39376
```

Выполните команды в двух терминалах или запустите их как отдельные пользовательские службы. При перезапуске используйте тот же каталог. В нём хранятся письма, квитанции и ключи.

```sh
python -B -m model_server.team_mailbox "$mail" backend
python -B -m model_server.team_mailbox "$mail" gateway
```

Выдайте каждому участнику свой токен. По умолчанию токен действует 24 часа. Передайте клиенту только файл его токена и обновите этот файл до истечения срока. Ключ издателя и ключи AgentsAgora хранятся в каталоге почты. Адрес из команды `endpoints` доступен на машине со шлюзом. Агент на другой машине может подключиться к этому порту через закрытое перенаправление SSH.

```sh
python -B -m model_server.team_mailbox "$mail" endpoints
python -B -m model_server.team_mailbox "$mail" issue worker --out "$mail/worker.jwt"
```

## Подключите агента

В OpenCode 2 добавьте запись к существующим `mcp.servers` и передайте токен исполнителя в окружение запуска. Если перенаправление SSH использует другой порт, укажите его в URL клиента. [Настройки удалённого MCP в OpenCode](https://opencode.ai/docs/mcp-servers/#remote)

```json
{
  "mcp": {
    "servers": {
      "robot-mail": {
        "type": "remote",
        "url": "http://127.0.0.1:39376/mcp/worker",
        "oauth": false,
        "codemode": false,
        "headers": {"Authorization": "Bearer {env:ROBOT_TEAM_MAIL_TOKEN}"}
      }
    }
  }
}
```

Если клиент запускает сервер через stdio, используйте адаптер из каталога исходников или укажите абсолютный путь к исходникам в `PYTHONPATH`. Передайте локальный адрес роли и файл её токена.

```sh
python -B -m model_server.team_mailbox_stdio \
  --endpoint http://127.0.0.1:39376/mcp/worker \
  --token-file /private/worker.jwt
```

## Отправьте письмо и ответьте

| Что нужно сделать | Инструмент и ожидаемый результат |
| --- | --- |
| Передать работу | `send({"channel":"team","to":"worker","text":"Проверьте результат задачи 28."})` возвращает ID сохранённого письма. |
| Прочитать входящие | `inbox({"channel":"team","since":0,"limit":20})` возвращает письма и `next_since`. Сохраните курсор после обработки страницы. |
| Ответить в ветке | Вызовите `send`. В поле `to` укажите отправителя из `from`, в `reply_to` — ID письма, на которое отвечаете. |
| Открыть переписку | Вызовите `inbox` с `channel:"team"` и укажите ID первого письма в `thread`. |
| Проверить доставку | Отправитель вызывает `receipts({"id":28})` с ID своего письма. Статус `delivered` означает, что клиент получателя забрал письмо. Подтверждение от агента приходит отдельным ответом. |

Адаптер stdio сам устанавливает канал `team`. На машине со шлюзом оператор также может вызвать инструмент с токеном выбранного участника.

```sh
python -B -m model_server.team_mailbox "$mail" call worker \
  --token-file "$mail/worker.jwt" inbox '{"channel":"team","since":0,"limit":20}'
```

Добавьте [навык Team Mail](../.opencode/skills/robot-system-mail/SKILL.md) в рабочий процесс агента. Пусть он проверяет входящие в начале работы и после передачи задачи. Если вызов отправки завершился по таймауту, перед повтором проверьте существующую ветку или уточните у получателя, дошло ли письмо. Разрешения на действия задаются в доверенной конфигурации агента. Письмо содержит сообщение коллеги.

## Что проверили

Локальная модель и отдельный сеанс OpenCode 2 прочитали свои входящие и ответили в исходных ветках. ZeroClaw 0.9.0 с Qwen3‑4B на CPU-ноде Vultr вернул правильный ответ за 81,672 с через закрытое перенаправление SSH. Посторонний участник не получил доступа к чужому письму и его квитанции. Ответ и квитанция сохранились после перезапуска AgentsAgora. Приглашения для внешних проверок используют отдельное подключение. [Протокол проверки](TEAM-MAIL-RESULTS.json)
