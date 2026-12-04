# GeekMagic Carousel

Тема для 240×240 GeekMagic с прошивкой smalltv-mod и локальный мост на Mac. Тема меняет пять страниц по 10 секунд: дневник myBabyDiary, время и погода, лимиты Codex, встречи Exchange и статистика спринта Jira. В интерфейсе устройства это одна тема Daily Carousel.

## Быстрый запуск на Mac

Один раз создайте окружение и скопируйте настройки:

```sh
python3 -m venv .venv
.venv/bin/python3 -m pip install -r requirements.txt
cp .env.example .env
```

В `.env` укажите адреса Mac и дисплея и настройки источников. Если Python с установленными зависимостями уже есть, укажите его путь в `GEEKMAGIC_PYTHON`. Для запуска имеющегося локального счётчика Jira задайте путь к нему в `GEEKMAGIC_JIRA_SCRIPT`. Скрипт счётчика должен принимать два аргумента в порядке «IP Mac, IP дисплея» и обслуживать `GEEKMAGIC_AFF_URL`. Для уже работающего счётчика достаточно указать его URL.

Запускайте `./start.command` из Терминала. Пока окно открыто, мост и запущенный им счётчик работают. После перезагрузки Mac запустите команду снова. Если Daily Carousel уже установлена и адрес Mac сохранился, её можно сразу использовать.

## Сборка

Нужны macOS с Command Line Tools, Python 3.11+, CMake и исходники [smalltv-mod](https://github.com/giovi321/smalltv-mod) с инструментом сборки тем. Использовалась версия прошивки 3.15.0. Подготовьте зависимости нативного сборщика темы согласно разделу Theme Packages в документации smalltv-mod.

```sh
source .venv/bin/activate
export SMALLTV_SOURCE=/path/to/smalltv-mod
export GEEKMAGIC_DIARY_TITLE='Мой дневник'
python tools/build_theme.py MAC_IP
```

Сборка создаёт `build/Daily Carousel.stheme`. Загрузите файл через раздел тем GeekMagic и выберите Daily Carousel. Встроенный адрес Mac задаётся при сборке.

## Локальные источники

- `GEEKMAGIC_DIARY_PROFILE` — имя профиля в myBabyDiary. Помощник Realm открывает базу только для чтения.
- `GEEKMAGIC_EWS_URL` — адрес Exchange EWS. Используется имеющийся Kerberos-сеанс macOS. Учитываются назначенные встречи по времени, включая экземпляры повторяющихся событий. Отклонённые, отменённые и события на весь день исключаются.
- `GEEKMAGIC_WEATHER_URL` — HTTPS-запрос Open-Meteo с текущими `temperature_2m,apparent_temperature,weather_code`.
- `GEEKMAGIC_AFF_URL` — адрес существующего HTTP-счётчика Jira. Ответ содержит поля `sprint`, `period`, `completion`, `progress`, `to_do`, `in_progress`, `review`, `testing`. Мост использует готовые агрегаты.
- `GEEKMAGIC_TZ` — часовой пояс IANA, по умолчанию `Europe/Moscow`.
- Лимиты Codex читаются через активный вход в Codex CLI.

Для myBabyDiary соберите помощник с Realm Core 14.14.0. Если при сборке с новым Apple Clang в `src/realm/util/cli_args.cpp` не найден `std::strtol`, добавьте в этот файл `#include <cstdlib>`.

```sh
cmake -S reader -B build -DCMAKE_BUILD_TYPE=Release -DREALM_CORE_SOURCE=/path/to/realm-core-14.14.0
cmake --build build --target baby-diary-reader
```

Мост слушает TCP 8796 на адресе Mac и принимает запросы с IP дисплея и самого Mac. Настройки и значения источников задавайте локально.
