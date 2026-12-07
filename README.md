# Дипломный проект профессии «Python-разработчик: расширенный курс».
# Backend-приложение для автоматизации закупок

REST API для сервиса заказа товаров в розничной сети. Позволяет покупателям просматривать каталог товаров от разных поставщиков, добавлять их в корзину и оформлять заказы. Поставщики могут загружать прайс-листы, управлять статусами заказов и получать уведомления о новых заказах.

---

## Стек технологий

- **Python 3.14**
- **Django 5.2** (LTS)
- **Django REST Framework** — для построения API
- **PostgreSQL** — база данных
- **django-rest-passwordreset** — восстановление пароля
- **PyYAML** — парсинг YAML-файлов для импорта товаров
- **requests** — скачивание прайс-листов по URL

---

## Структура проекта

```text
## Структура проекта

diplom/
├── backend/                # Основное приложение
│   ├── migrations/         # Миграции БД
│   ├── admin.py            # Настройки админки
│   ├── apps.py             # Конфигурация приложения
│   ├── models.py           # Модели данных
│   ├── serializers.py      # Сериализаторы DRF
│   ├── views.py            # API views
│   ├── urls.py             # Маршруты приложения
│   └── ...
├── orders/                 # Настройки проекта
│   ├── __init__.py
│   ├── asgi.py             # ASGI-конфигурация
│   ├── settings.py         # Конфигурация Django
│   ├── urls.py             # Главные маршруты
│   └── wsgi.py             # WSGI-конфигурация
├── manage.py               # Утилита управления Django
├── requirements.txt        # Зависимости проекта
├── shop1.yaml              # Пример прайс-листа (для теста)
├── shop2.yaml              # Пример прайс-листа (для теста)
├── README.md               # Документация
└── .gitignore              # Исключения для Git
```

## Инструкция по запуску

### 1. Требования

- **ОС:** Linux (рекомендуется) или Windows с WSL2 (Ubuntu)
- **Python 3.10+** (рекомендуется 3.14)
- **PostgreSQL 14+** (установленный локально или в WSL)
- **Git**

### 2. Клонирование репозитория

```bash
git clone https://github.com/yarmanyan/shop_api_backend.git
cd shop_api_backend
```

### 3. Создание виртуального окружения

    python3 -m venv .venv
    source .venv/bin/activate       # Linux / WSL
    # .venv\Scripts\activate        # Windows (без WSL)

### 4. Установка зависимостей

    pip install -r requirements.txt

### 5. Настройка базы данных

Убедитесь, что PostgreSQL запущен. Создайте пользователя и базу:

    CREATE USER diplom_user WITH PASSWORD 'diplom_password';
    CREATE DATABASE diplom_db OWNER diplom_user;
    ALTER USER diplom_user CREATEDB;

### 6. Настройка `settings.py`

Проверьте, что в `orders/settings.py` указаны корректные данные для подключения к БД:

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': 'diplom_db',
            'USER': 'diplom_user',
            'PASSWORD': 'diplom_password',
            'HOST': 'localhost',
            'PORT': '5432',
        }
    }

### 7. Применение миграций

    python manage.py migrate

### 8. Создание суперпользователя (для админки)

    python manage.py createsuperuser

### 9. Запуск сервера

    python manage.py runserver 0.0.0.0:8000

API будет доступен по адресу: `http://localhost:8000/api/`

---

## Роли пользователей

### Покупатель (`type='buyer'`)

- Регистрация и подтверждение email
- Авторизация (получение токена)
- Просмотр каталога товаров с фильтрацией
- Добавление товаров в корзину
- Создание контактов (адресов доставки)
- Оформление заказа
- Просмотр списка своих заказов и их деталей

### Поставщик (`type='shop'`)

- Всё, что доступно покупателю (кроме оформления заказа)
- Загрузка прайс-листа через YAML-файл по URL
- Включение/отключение приёма заказов (флаг `state` у магазина)
- Изменение статуса заказов, в которых есть его товары
- Получение накладных на email при новых заказах

---

## 📡 Основные эндпоинты

| Метод | URL | Описание |
|-------|-----|----------|
| POST | `/api/register/` | Регистрация |
| POST | `/api/confirm-email/` | Подтверждение email |
| POST | `/api/login/` | Вход (получение токена) |
| POST | `/api/password_reset/` | Запрос на сброс пароля |
| GET | `/api/products/` | Каталог товаров (с фильтрами) |
| GET | `/api/products/{id}/` | Детали товара |
| GET/POST/DELETE | `/api/basket/` | Корзина |
| DELETE | `/api/basket/{id}/` | Удаление позиции из корзины |
| GET/POST | `/api/contacts/` | Контакты (адреса доставки) |
| DELETE | `/api/contacts/{id}/` | Удаление контакта |
| GET/POST | `/api/orders/` | Список заказов / оформление заказа |
| GET | `/api/orders/{id}/` | Детали заказа |
| PATCH | `/api/orders/{id}/status/` | Смена статуса заказа (для поставщика) |
| POST | `/api/partner/update/` | Импорт прайса (для поставщика) |

---

## 🧪 Примеры запросов

### Регистрация

    curl -X POST http://localhost:8000/api/register/ \
    -H "Content-Type: application/json" \
    -d '{"first_name": "Иван", "last_name": "Иванов", "email": "ivan@example.com", "password": "password123", "username": "ivan"}'

### Вход

    curl -X POST http://localhost:8000/api/login/ \
    -H "Content-Type: application/json" \
    -d '{"email": "ivan@example.com", "password": "password123"}'

### Получение каталога товаров

    curl -X GET "http://localhost:8000/api/products/?search=iPhone&in_stock=true" \
    -H "Authorization: Token <ваш_токен>"

### Добавление товара в корзину

    curl -X POST http://localhost:8000/api/basket/ \
    -H "Authorization: Token <ваш_токен>" \
    -H "Content-Type: application/json" \
    -d '{"product_info": 1, "quantity": 2}'

### Оформление заказа

    curl -X POST http://localhost:8000/api/orders/ \
    -H "Authorization: Token <ваш_токен>" \
    -H "Content-Type: application/json" \
    -d '{"contact": 1}'

---

## Отправка email

По умолчанию используется `console.EmailBackend` — письма выводятся в консоль, где запущен сервер. Для отправки реальных писем замените в `settings.py`:

    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = 'smtp.example.com'
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = 'your_email@example.com'
    EMAIL_HOST_PASSWORD = 'your_password'

---

## 💻 Автор

Дипломный проект курса «Python-разработчик: расширенный курс» (Нетология).

GitHub: [@yarmanyan](https://github.com/yarmanyan)