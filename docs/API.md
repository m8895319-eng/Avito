# API AVITO AI DEAL FINDER

Базовый URL: `http://localhost:8000/api` · OpenAPI: `http://localhost:8000/docs` · Health: `GET /api/health`.

Если задан `AVITO_API_TOKEN`, все `/api/*` маршруты, кроме health, требуют заголовок `Authorization: Bearer <token>`. Пустой token оставляет локальный API без аутентификации; для удалённого доступа используйте непустой случайный ключ и HTTPS.

## Объявления
| Метод | Путь | Описание |
|---|---|---|
| GET | `/listings?category=&brand=&group=tech\|clothing&min_price=&max_price=&min_savings_pct=&min_rating=&risk_level=&region=&condition=&query=&favorites_only=&sort=rating\|savings\|savings_pct\|price_asc\|price_desc\|new&limit=&offset=` | Лента с фильтрами и сортировкой |
| POST | `/listings` | Создать объявление и выполнить локальный анализ |
| GET | `/listings/{id}` | Детали: история цен, сравнения, избранное |
| PATCH | `/listings/{id}` | Обновить поля и переанализировать |
| DELETE | `/listings/{id}` | Удалить объявление и связанные данные |
| POST | `/listings/{id}/reanalyze` | Переанализ |
| POST | `/listings/{id}/price` | Обновить цену, сохранить историю и уведомить о снижении |
| POST | `/listings/{id}/favorite` | Переключить избранное |
| POST | `/listings/import-url` | Публичные OG/meta-теги ссылки; защищённые/private URL не обходятся |
| POST | `/listings/import-file` | CSV/JSON импорт (multipart) |
| POST | `/listings/reanalyze-all` | Переанализ всех объявлений |

## Мониторинг и уведомления
| Метод | Путь | Описание |
|---|---|---|
| GET/POST | `/watchlists` | Список / создать |
| PATCH/DELETE | `/watchlists/{id}` | Обновить / удалить |
| POST | `/watchlists/{id}/check` | Проверить локальные совпадения |
| POST | `/monitor/run` | Ручная проверка watchlist'ов и истории цен |
| POST | `/maintenance/cleanup` | Очистить локальные журналы старше retention-периодов |
| GET | `/notifications` | Уведомления (+ unread) |
| POST | `/notifications/{id}/read`, `/notifications/read-all` | Прочитать |
| GET | `/push/public-key` | Публичный VAPID key (private key не раскрывается) |
| POST | `/push/subscribe` | Сохранить Web Push subscription |
| POST | `/push/unsubscribe` | Отвязать subscription по endpoint |

## Поиск, каталог, история, аналитика
| Метод | Путь | Описание |
|---|---|---|
| POST | `/search/natural` | Запрос естественным языком → фильтры + локальные результаты |
| GET | `/search/history` | История запросов |
| GET/POST/DELETE | `/saved-filters` | Сохранённые фильтры |
| GET/POST/DELETE | `/categories`, `/brands` | Просмотр / добавление / удаление категорий и брендов |
| GET | `/history` | История событий изменения цены |
| GET | `/analytics` | Статистика и ценовые ряды |
| GET/POST | `/settings` | Настройки (секреты API не раскрываются) |
| POST | `/settings/test-telegram` | Тест Telegram |
| POST/DELETE | `/seed-demo`, `/demo`, `/data` | Демо-данные / удаление демо / полная очистка |

## Пример: создать объявление
```bash
curl -X POST localhost:8000/api/listings \
  -H 'Content-Type: application/json' \
  -d '{"title":"iPhone 14 Pro 256 GB","price":25000,"description":"Отличное состояние, аккумулятор 91%","region":"Москва","url":"https://www.avito.ru/..."}'
```

Ответ включает `market_price`, `savings`, `savings_pct`, `confidence`, `rating`, `risk_level`, `risk_reasons`, `photo_analysis`, `ai_opinion`. Если нет точных аналогов, `market_price` — `null`, а `confidence` — `low`.
