# tg-declutter

**Локальный open-source инструмент для наведения порядка в каналах и чатах Telegram: безопасный предпросмотр и контролируемая очистка.**

**Языки:** [English](README.md) | Русский

> Вайбкодженный open-source проект.

## Что делает

`tg-declutter` помогает:

- выгрузить список каналов, супергрупп и обычных групп;
- построить план «оставить / выйти»;
- проверить его перед любыми действиями;
- выходить из выбранных чатов партиями с паузами;
- останавливаться при FloodWait Telegram.

Инструмент **не удаляет** каналы или группы у других людей. Он только выходит из них с вашего аккаунта.

## Важно

Проект не связан с Telegram официально.

Массовые действия с пользовательским аккаунтом могут ограничиваться Telegram. Инструмент использует партии и паузы и останавливается при FloodWait, но временные ограничения всё равно возможны.

## Безопасность

- нет backend;
- нет телеметрии;
- нет bot token;
- API-ключи и Telegram-сессия хранятся только локально;
- вход выполняется по QR;
- облачный пароль 2FA не печатается и не сохраняется приложением.

Локальные данные по умолчанию хранятся в:

```text
~/.tg-declutter
```

На Windows обычно:

```text
C:\Users\<имя>\.tg-declutter
```

Session-файл — это фактически доступ к аккаунту. Не отправляйте его никому и удаляйте после использования:

```bash
tg-declutter logout
```

## Установка

Нужен Python 3.10+.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e .
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Получение API-ключей

1. Откройте `https://my.telegram.org`.
2. Войдите по номеру телефона.
3. Откройте **API development tools**.
4. Создайте приложение.
5. Скопируйте `api_id` и `api_hash`.

Создайте локальный конфиг:

```bash
tg-declutter init-config
```

Откройте показанный `.env` и заполните:

```env
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=your_api_hash
```

Не публикуйте эти значения.

## Использование

### Вход

```bash
tg-declutter login
```

Отсканируйте QR в Telegram:

```text
Telegram → Настройки → Устройства → Подключить устройство
```

### Сканирование

```bash
tg-declutter scan
```

Это read-only операция. Она создаёт:

- `scan_latest.json`;
- `scan_latest.csv`;
- `scan_latest.txt`.

Личные чаты не включаются.

### Построение плана

```bash
tg-declutter plan
```

По умолчанию сохраняются:

- чаты в пользовательских папках;
- закреплённые чаты;
- чаты, где вы владелец;
- чаты, где вы админ.

Архив по умолчанию не защищается. Если нужно оставить архивные:

```bash
tg-declutter plan --keep-archived
```

Ручные исключения по номерам из `scan_latest.txt`:

```bash
tg-declutter plan --exclude "1,4-8,15,100-120"
```

Исключения по ключевым словам без учёта регистра:

```bash
tg-declutter plan --keep-keyword "этаж" --keep-keyword "работа"
```

Результат:

- `plan_keep_latest.txt` — что останется;
- `plan_leave_latest.txt` — кандидаты на выход;
- `plan_latest.json` — машинный план.

Обязательно проверьте `plan_leave_latest.txt`.

Важно: номера относятся к конкретному snapshot-скану. Если перезапустить `scan`, порядок может измениться.

### Dry-run выхода

```bash
tg-declutter leave
```

Ничего не изменяет.

### Реальный выход

Начинайте консервативно:

```bash
tg-declutter leave --execute --confirm LEAVE --max-actions 20
```

Пример более длинного запуска:

```bash
tg-declutter leave --execute --confirm LEAVE --max-actions 100 --batch-size 20 --delay 5 --batch-pause 30
```

При FloodWait запуск остановится. Нужно подождать указанное Telegram время.

### Выход из локальной сессии

```bash
tg-declutter logout
```

Это отзывает сессию на стороне Telegram и удаляет локальные session-файлы.

## Текущие ограничения MVP

- пока нет GUI;
- пока нет интерактивного выбора галочками;
- нет отдельной очистки зависших legacy-диалогов;
- нет экспорта истории чатов.

## Разработка

```bash
python -m unittest discover -s tests
python -m compileall -q src tests
```

## Лицензия

MIT. См. [LICENSE](LICENSE).
