# DataPrivacy360 Scanner

Локальный сканер PII для [DataPrivacy360](https://dataprivacy360.ru). Анализирует
структуру и сэмплы значений в ваших источниках данных, классифицирует поля как
персональные данные и **отправляет в DP360 только метаданные** — никаких
значений в наш SaaS не уходит.

## Privacy promise

Что **уходит** в DP360:

```json
{
  "source": "postgres://localhost/crm",
  "scan_id": "uuid",
  "scanner_version": "0.1.0",
  "findings": [
    {
      "asset": "public.users.email",
      "pii_type": "EMAIL",
      "confidence": 0.99,
      "evidence": {
        "method": "regex+column_name",
        "sample_count": 100,
        "matched_count": 98
      }
    }
  ]
}
```

Что **никогда не уходит:**
- Сами значения полей (имена, email, телефоны и т.п.).
- Полные строки таблицы.
- Образцы значений в любом виде, включая хеши.

Код открыт — проверьте сами в `dp360_scanner/uploader.py`.

## Установка

```bash
pip install dp360-scanner
```

Или через Docker:

```bash
docker run --rm dp360/scanner --help
```

## Использование

### 1. Получите токен

Залогиньтесь в DP360 → Настройки → Discovery agent → «Сгенерировать токен».
Сохраните токен (показывается **один раз**).

### 2. Запустите сканирование

PostgreSQL:

```bash
dp360-scan --token DP360_DISCOVERY_TOKEN \
  --target "postgres://user:pass@host:5432/dbname" \
  --schema public
```

MySQL:

```bash
dp360-scan --token DP360_DISCOVERY_TOKEN \
  --target "mysql://user:pass@host:3306/dbname"
```

SQLite (локальный файл):

```bash
dp360-scan --token DP360_DISCOVERY_TOKEN \
  --target "sqlite:///path/to/database.db"
```

CSV-файлы в папке:

```bash
dp360-scan --token DP360_DISCOVERY_TOKEN \
  --target "file:///var/data/exports"
```

### Опции

- `--api https://dataprivacy360.ru/api/v1` — переопределить URL DP360.
- `--sample-size 100` — сколько строк сэмплировать на колонку (default 100).
- `--dry-run` — выполнить сканирование, вывести findings в stdout, **не отправлять**.
- `--output findings.json` — сохранить результат в файл.

## Поддерживаемые источники

| Источник | Префикс target | Статус |
|---|---|---|
| PostgreSQL | `postgres://` | ✓ |
| MySQL | `mysql://` | ✓ |
| SQLite | `sqlite:///` | ✓ |
| CSV-папка | `file:///` | ✓ |
| MS SQL Server | `mssql://` | планируется |
| MongoDB | `mongodb://` | планируется |
| Excel | `file:///*.xlsx` | планируется |

## Лицензия

MIT.
