# GeekMagic Carousel

Тема для 240×240 GeekMagic с прошивкой smalltv-mod и локальный мост на Mac. Тема меняет пять страниц по 15 секунд: дневник myBabyDiary, время и погода, лимиты Codex, встречи Exchange и статистика спринта Jira. В интерфейсе устройства это одна тема Daily Carousel.

## Сборка

Нужны macOS с Command Line Tools, Python 3.11+, CMake и исходники [smalltv-mod](https://github.com/giovi321/smalltv-mod) с инструментом сборки тем. Использовалась версия прошивки 3.15.0. Подготовьте зависимости нативного сборщика темы согласно разделу Theme Packages в документации smalltv-mod.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install 'git+https://github.com/click6067-ship-it/token-tv.git@37091f82472dcdad62f6e1d3a840ee57872dc6ff'
export SMALLTV_SOURCE=/path/to/smalltv-mod
export GEEKMAGIC_DIARY_TITLE='Мой дневник'
python tools/build_theme.py MAC_IP
```

Сборка создаёт `build/Daily Carousel.stheme`. Загрузите файл через раздел тем GeekMagic и выберите Daily Carousel. Встроенный адрес Mac задаётся при сборке.

## Локальные источники

- `GEEKMAGIC_DIARY_PROFILE` — имя профиля в myBabyDiary. Сборщик Realm читает временный APFS-снимок, открытый только для чтения.
- `GEEKMAGIC_EWS_URL` — адрес Exchange EWS. Используется имеющийся Kerberos-сеанс macOS. Учитываются назначенные встречи по времени, включая экземпляры повторяющихся событий. Отклонённые, отменённые и события на весь день исключаются.
- `GEEKMAGIC_WEATHER_URL` — HTTPS-запрос Open-Meteo с текущими `temperature_2m,apparent_temperature,weather_code`.
- `GEEKMAGIC_AFF_URL` — адрес существующего HTTP-счётчика Jira. Ответ содержит поля `sprint`, `period`, `completion`, `progress`, `to_do`, `in_progress`, `review`, `testing`. Мост использует готовые агрегаты.
- `GEEKMAGIC_TZ` — часовой пояс IANA, по умолчанию `Europe/Moscow`.
- Лимиты Codex читаются через активный вход в Codex CLI.

Для myBabyDiary соберите помощник с Realm Core 14.14.0. Если при сборке с новым Apple Clang в `src/realm/util/cli_args.cpp` не найден `std::strtol`, добавьте в этот файл `#include <cstdlib>`.

```sh
cmake -S reader -B build -DCMAKE_BUILD_TYPE=Release -DREALM_CORE_SOURCE=/path/to/realm-core-14.14.0
cmake --build build --target baby-diary-reader
python carousel.py MAC_IP GEEKMAGIC_IP
```

Мост слушает TCP 8796 на адресе Mac и принимает запросы с IP дисплея и самого Mac. Настройки и значения источников задавайте локально.
