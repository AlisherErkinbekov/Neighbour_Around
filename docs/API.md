# API

Базовый адрес — тот же, с которого открыт сайт, например `https://volunteer-calls.onrender.com`.
Интерактивная документация, где можно попробовать запросы: `/api/docs`.

Ошибки проверки данных приходят так (код 422):

```json
{ "error": "Нужен номер Кыргызстана: он начинается с +996.", "field": "phone" }
```

## Служебное

| Метод | Путь               | Что делает |
|-------|--------------------|------------|
| GET   | `/api/health`      | `{"ok": true, "version": "1.0.0"}` |
| POST  | `/api/phone/check` | проверить номер: `{"phone": "0555 12 34 56"}` → `{"valid": true, "e164": "+996555123456", "display": "+996 555 123 456", "kind": "mobile", "error": null}` |

## Волонтёры

При регистрации сервер выдаёт `token`. Его нужно передавать в заголовке `X-Volunteer-Token`.

| Метод  | Путь                 | Что делает |
|--------|----------------------|------------|
| POST   | `/api/volunteers`    | регистрация → `{"token": "...", "volunteer": {...}}` |
| GET    | `/api/volunteers/me` | свой профиль |
| PUT    | `/api/volunteers/me` | изменить профиль |
| DELETE | `/api/volunteers/me` | удалить свои данные |

Тело запроса для регистрации и изменения профиля:

```json
{
  "name": "Айпери Токтогулова",
  "phone": "0555 12-34-56",
  "districts": ["len", "sve"],
  "help": ["food", "meds", "doc", "home", "car", "talk"],
  "days": [{"on": true, "from": "18:00", "to": "21:00"}, "… всего 7 дней, с понедельника"],
  "lang": "ky",
  "consent": true
}
```

Районы: `len` — Ленинский, `okt` — Октябрьский, `sve` — Свердловский, `per` — Первомайский.
Номер сохраняется в едином виде `+996XXXXXXXXX`.

## Заявки

| Метод  | Путь              | Кто может | Что делает |
|--------|-------------------|-----------|------------|
| GET    | `/api/calls?status=open&district=len` | все | список заявок; `status`: `all`, `open`, `new`, `work`, `done` |
| POST   | `/api/calls`      | волонтёр или оператор (`X-Operator-Key`) | новая заявка |
| PATCH  | `/api/calls/{id}` | волонтёр | `{"status": "work"}` взять, `"done"` выполнено, `"new"` вернуть |
| DELETE | `/api/calls/{id}` | волонтёр | удалить только что созданную заявку (первые 10 минут) |

Если заявку уже взял другой волонтёр, `PATCH` со `status: "work"` вернёт **409**.

Новая заявка (например, из телефонии):

```json
{
  "name": "Галина Петровна",
  "phone": "+996 555 10 22 31",
  "category": "pens",
  "need": "Закончились лекарства от давления",
  "district": "okt",
  "place": "6-й микрорайон",
  "address": "дом 14, кв. 37",
  "urgent": true,
  "lat": 42.825, "lon": 74.625
}
```

`category`: `pens` — пенсионер, `inv` — человек с инвалидностью.
Если `lat` и `lon` не указаны, сайт поставит точку по названию микрорайона (`place`) или по району.

## Нуждающиеся

Токен из регистрации передаётся в заголовке `X-Recipient-Token`.

| Метод  | Путь | Что делает |
|--------|------|------------|
| POST   | `/api/recipients` | регистрация; с заголовком `X-Coordinator-Key` — сразу «подтверждён звонком» |
| GET    | `/api/recipients/me` | свой профиль и свои просьбы |
| DELETE | `/api/recipients/me` | удалить свои данные |
| POST   | `/api/recipients/me/calls` | новая просьба `{"need": "...", "urgent": true}` (не больше 3 открытых) |
| POST   | `/api/recipients/me/calls/{id}/thanks` | «спасибо» волонтёру после выполнения |

```json
{
  "name": "Галина Петровна", "phone": "0555 10 22 31", "pin": "11203195800045",
  "disability": null, "doc_photo": "data:image/jpeg;base64,...",
  "district": "okt", "place": "6-й микрорайон", "address": "дом 14, кв. 37",
  "trusted_name": "Жанара", "trusted_phone": "0700 77 11 00",
  "registered_by": "self", "consent": true
}
```

## Волонтёры: обучение и проверка

| Метод | Путь | Что делает |
|-------|------|------------|
| POST  | `/api/volunteers/me/training` | ответы теста `{"answers": [1,2,0,2,1]}`; 4 из 5 — сдан |
| POST  | `/api/volunteers/me/photo` | фото документа `{"photo": "data:image/jpeg;base64,..."}` |
| GET   | `/api/leaderboard` | рейтинг команд и волонтёров |
| GET   | `/api/stats` | цифры для заглавной |

Статусы волонтёра: `new` → `trained` (тест сдан) → `review` (фото загружено) → `verified` или `rejected`.
Брать заявки (`PATCH /api/calls/{id}` со `status: "work"`) может только `verified`, иначе ответ **403**.

## Координатор

Пароль — в переменной окружения `COORDINATOR_PASSWORD`, передаётся в заголовке `X-Coordinator-Key`.

| Метод | Путь | Что делает |
|-------|------|------------|
| POST  | `/api/coord/login` | проверить пароль `{"password": "..."}` |
| GET   | `/api/coord/queue` | кто ждёт проверки (с фото), заявки партнёров, сводка |
| POST  | `/api/coord/recipients/{id}` | `{"decision": "approve", "level": "call"}` или `"doc"`; `{"decision": "reject"}` |
| POST  | `/api/coord/volunteers/{id}` | `{"decision": "approve"}` или `{"decision": "reject"}` |

## Семьи и партнёры

`POST /api/leads` — `{"kind": "family" | "company" | "gov", "name": "...", "contact": "+7 916 ... или e-mail", "org": "...", "message": "...", "consent": true}`.

## Вход

`POST /api/login` — `{"phone": "0555 12 34 56", "password": "..."}` → `{"role": "volunteer", "token", "volunteer"}`
или `{"role": "recipient", "token", "recipient"}`. Неверный пароль — **401**, после 5 ошибок за 10 минут — **429**.

Пароль (`password`, минимум 6 символов) обязателен в `POST /api/volunteers` и `POST /api/recipients`
(кроме регистрации координатором). Сменить: `PUT /api/volunteers/me` с полем `password`
или `POST /api/recipients/me/password`. Выход — просто удалить токен в браузере.
