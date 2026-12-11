# Как участвовать в Robot-System

[English](../CONTRIBUTING.md) · [Документация](README.ru.md) · [Дорожная карта](ROADMAP.md)

В задачах, обсуждениях и pull request можно писать на русском или английском.

1. [Посмотрите архитектуру](ARCHITECTURE.md) и определите, к какому режиму относится изменение.
2. [Опишите проблему пользователя](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml). Укажите первый шаг, на котором возникла ошибка, и как её повторить. В предложении решения дайте ссылку на проблему и способ проверить, что она ушла.
3. Подготовьте pull request от `main`. Добавьте краткое описание, команды и результаты выполненных проверок. Для изменений ядра и запуска приложите очищенный журнал QEMU. Для замеров укажите ревизию модели, vCPU, объём памяти, время, пиковый RSS и выборку оценки.
4. В Git храните исходники и проверяемые результаты. Образы VM, веса, ключи и полные журналы машины держите отдельно. При добавлении сторонних материалов укажите источник и условия использования. [Лицензия проекта](../LICENSE) · [Как выпустить версию](RELEASING.md)

## Первый pull request

Создайте форк Robot-System на GitHub. Подставьте имя своего аккаунта вместо `YOUR_ACCOUNT`. Для правки создайте отдельную рабочую папку со своей веткой. Это оставит под рукой существующую копию проекта.

~~~bash
git clone https://github.com/YOUR_ACCOUNT/Robot-System.git
cd Robot-System
git remote add upstream https://github.com/ZoriyAI/Robot-System.git
git fetch upstream main
git worktree add -b docs/clarify-setup ../robot-system-clarify-setup upstream/main
cd ../robot-system-clarify-setup
git status --short --branch
~~~

Исправьте файл, просмотрите разницу и выполните проверки затронутого сценария. В примере добавляем одно английское руководство. Если изменение касается обоих языков, добавьте и соответствующую русскую правку.

~~~bash
git diff --check
git add docs/QUICKSTART.en.md
git diff --cached --check
git diff --cached --stat
git commit -m "Clarify the first Robot X launch"
git push -u origin HEAD
~~~

Откройте pull request из своей ветки в `ZoriyAI/Robot-System:main`. По шаблону добавьте ссылку на проблему и команды проверки. Если GitHub просит обновить ветку, в рабочей папке получите и влейте `upstream/main`, разберите конфликты и повторите затронутые проверки. [Git worktree](https://git-scm.com/docs/git-worktree)

## Как разобрать упавшую проверку Actions

В pull request откройте упавшую проверку и найдите первый шаг с ошибкой. Сохраните ссылку на прогон, номер попытки, первую содержательную ошибку и коммит исходников из журнала сборки. В метаданных прогона pull request может быть SHA ветки, а в журнале сборки — коммит тестового слияния GitHub. В сборке по тегу сверяйте `source_commit` отчёта с коммитом, на который указывает тег.

~~~bash
robot_run=REPLACE_WITH_RUN_ID
robot_attempt=1
robot_evidence=$(mktemp -d)
gh run view "$robot_run" -R ZoriyAI/Robot-System --json attempt,headSha,headBranch,url
gh run view "$robot_run" -R ZoriyAI/Robot-System --attempt "$robot_attempt" --log-failed > "$robot_evidence/failed.log"
~~~

Просмотрите журнал перед отправкой. Приложите короткий фрагмент без личных путей и ключей. При временном сбое сопровождающий может выбрать **Re-run failed jobs**. Повтор использует ветку или тег и коммит исходного события. Правку кода проверяют на новом коммите. [Повтор задач GitHub Actions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)

## Как отменить влитое изменение

Откройте новый PR для отката. Если на странице влитого PR доступна кнопка **Revert**, используйте её. Для одиночного обычного коммита `git revert COMMIT_SHA` в свежей ветке создаёт обратный коммит. Повторите затронутые проверки и дайте ссылку на исходный PR. Опубликованные выпуски и теги нужны тем, кто воспроизводит прежнее состояние. [Git revert](https://git-scm.com/docs/git-revert) · [Как выпустить версию](RELEASING.md)

## Сообщить об уязвимости

Используйте [закрытую форму GitHub](https://github.com/ZoriyAI/Robot-System/security/advisories/new). Укажите компонент, точный коммит или тег, шаги наблюдения и ожидаемое поведение. Передачу ключей, идентификаторов физического робота и полных журналов согласуйте с сопровождающим. Для испытаний на реальном устройстве нужна отдельная разрешённая площадка. [Security policy](../SECURITY.md)

## Общение в проекте

Обсуждайте технические решения по существу и подтверждайте замечания фактами. Оскорбления, угрозы, травля и публикация чужих личных данных недопустимы. О нарушениях сообщайте [сопровождающему](https://github.com/ZoriyAI) лично. [Code of conduct](../CODE_OF_CONDUCT.md)

[Как выбираем исправления](PROBLEM-DRIVEN.ru.md) · [Недельный статус](../monitoring/status.ru.md)
