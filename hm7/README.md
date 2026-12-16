# Superset

ДЗ 7. Дашборд `user23_taxi` в Apache Superset по данным NYC taxi, загруженным в Cloudberry в [ДЗ 6](../hm6/README.md)

![Дашборд user23_taxi](img/dashboard.png)

## Окружение

Свой экземпляр Superset 6.1.0 на общем хосте `team-05-en`, рядом с Cloudberry:

- сервер: `127.0.0.1:18123`, наружу не открыт, смотреть через SSH-туннель
- пользователь Superset: `user23` (Admin), пароль генерируется при установке и лежит в `~/superset-hw7/.env`
- метаданные Superset: SQLite `~/superset-hw7/superset.db`
- источник данных: Cloudberry `team-05-nn:5432/idp`, пользователь `team23`, пароль берётся из `~/.pgpass`

## Подключение

```bash
ssh team23@171.22.73.82
```

Открыть интерфейс с локальной машины:

```bash
ssh -N -L 18123:127.0.0.1:18123 team23@171.22.73.82
# http://127.0.0.1:18123/superset/dashboard/user23-taxi/
```

## Запуск

Каталог `hm7` скопировать на `team-05-en` (`rsync -a hm7/ team23@171.22.73.82:hm7/`) и выполнить:

```bash
cd hm7
./scripts/run.sh
```

`run.sh` по очереди вызывает:

- `setup.sh` — venv в `~/superset-hw7`, установка Superset, миграции базы метаданных, пользователь `user23`, `superset init`
- `start.sh` — gunicorn на `127.0.0.1:18123`, ждёт ответа `/health`
- `build.sh` — `scripts/dashboard.py`: через REST API создаёт подключение, датасеты, графики и дашборд
- `check.sh` — `scripts/dashboard.py --check`: сверяет данные каждого графика с прямым SQL в Cloudberry, отчёт пишется в `~/superset-hw7/check.log`

Остановить сервер: `./scripts/stop.sh`

Повторный запуск безопасен: venv и пользователь переиспользуются, подключение и датасеты обновляются, дашборд с графиками пересоздаётся

## Что в дашборде

Подключение `team23_cloudberry` и три датасета в схеме `team23`:

| Датасет | Тип | Содержимое |
|---|---|---|
| `team23_taxi` | таблица | поездки из ДЗ 6, 100 000 строк |
| `team23_daily` | таблица | витрина по дням из ДЗ 6 |
| `team23_taxi_zones` | SQL | `team23_taxi` JOIN `public.taxi_zones` по `pickup_zone_id = location_id` |

В виртуальном датасете у зоны 265 нет района, она подписана `Outside of NYC`, у зоны 264 нет названия — `Unknown`

Графики:

| Название | Тип | Датасет |
|---|---|---|
| Всего поездок | Big Number | `team23_taxi` |
| Выручка, $ | Big Number, `SUM(amount_cents) / 100` | `team23_taxi` |
| Поездки по перевозчикам | Pie | `team23_taxi` |
| Поездки по часам, 1–2 января 2024 | Line, шаг 1 час | `team23_taxi` |
| Поездки по районам | Bar, логарифмическая шкала | `team23_taxi_zones` |
| Топ-10 зон посадки | Table: поездки, выручка, средняя дистанция | `team23_taxi_zones` |
| Витрина team23_daily | Table | `team23_daily` |

На графике по часам фильтр `2024-01-01 : 2024-01-03`: в данных есть единичные поездки 2002, 2009 и 2023 года, они растянули бы ось времени

Значок предупреждения у «Топ-10 зон» — подсказка Superset, что достигнут лимит строк (10), так и задумано

## Результаты самопроверки

Проверено 15 декабря: `run.sh` завершился с кодом 0, все 7 графиков совпали с SQL в Cloudberry, в консоли браузера ошибок нет

```
Дашборд «user23_taxi» id=1, опубликован=True, графиков: 7

[OK] Всего поездок: 1 строк (Superset) / 1 строк (Cloudberry)
    100000

[OK] Выручка, $: 1 строк (Superset) / 1 строк (Cloudberry)
    3004380.42

[OK] Поездки по перевозчикам: 2 строк (Superset) / 2 строк (Cloudberry)
    2 | 77128
    1 | 22872

[OK] Поездки по часам, 1–2 января 2024: 39 строк (Superset) / 39 строк (Cloudberry)

[OK] Поездки по районам (лог. шкала): 8 строк (Superset) / 8 строк (Cloudberry)
    Manhattan | 84717
    Queens | 13464
    Brooklyn | 1087
    Unknown | 390
    Bronx | 191
    Outside of NYC | 118
    EWR | 29
    Staten Island | 4

[OK] Топ-10 зон посадки: 10 строк (Superset) / 10 строк (Cloudberry)
    JFK Airport | Queens | 8035 | 620416.07 | 15.64
    Penn Station/Madison Sq West | Manhattan | 4302 | 102142.93 | 2.6
    Midtown Center | Manhattan | 4073 | 103208.12 | 3.11
    LaGuardia Airport | Queens | 3879 | 238102.51 | 9.46
    Upper East Side South | Manhattan | 3360 | 63214.83 | 2.16
    ...

[OK] Витрина team23_daily: 6 строк (Superset) / 6 строк (Cloudberry)
    2024-01-01T00:00:00 | 70495 | 2142721.65 | 4.23
    2024-01-02T00:00:00 | 29491 | 861406.75 | 4.15
    ...

Проверка пройдена
```
