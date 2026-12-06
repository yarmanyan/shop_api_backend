"""
Настройки Django-проекта для автоматизации закупок.

Версия: v_1.1
Описание: Базовые настройки проекта, подключение приложений,
настройка DRF (аутентификация, права, пагинация), email и локализация.
"""

from pathlib import Path
import os

# Базовые пути проекта
BASE_DIR = Path(__file__).resolve().parent.parent

# СЕКРЕТНЫЙ КЛЮЧ (в реальном проекте выносится в .env)
SECRET_KEY = 'django-insecure-@9#f$g^h&j*k(l_m_n+o=p[q]r{s}t:u;v<w>x,y.z/0!1@2#3'

# Режим отладки (в продакшене False)
DEBUG = True

# Разрешенные хосты. Для разработки в WSL и доступа с localhost.
ALLOWED_HOSTS = ['*']  # В продакшене нужно указать конкретные домены.

# Установленные приложения
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Сторонние библиотеки
    'rest_framework',  # Django REST Framework
    'rest_framework.authtoken',  # Аутентификация по токенам
    'django_rest_passwordreset',  # Восстановление пароля через API

    # Наше приложение
    'backend',
]

# Middleware (стандартный набор)
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Главный URL-конфиг
ROOT_URLCONF = 'orders.urls'

# Шаблоны (стандартные)
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# WSGI-приложение
WSGI_APPLICATION = 'orders.wsgi.application'

# База данных (PostgreSQL в WSL)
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

# Валидация паролей (стандартные проверки Django)
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Локализация
LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Moscow'
USE_I18N = True
USE_TZ = True

# Статические файлы
STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

# Тип первичного ключа по умолчанию
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Кастомная модель пользователя (указываем, что используем свою)
AUTH_USER_MODEL = 'backend.User'

# --- Настройки Django REST Framework ---
REST_FRAMEWORK = {
    # Аутентификация по токену (для большинства запросов)
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
    ],
    # По умолчанию все эндпоинты требуют аутентификации
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    # Пагинация: стандартная, по 10 записей на страницу
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
    # Формат ответа — JSON (по умолчанию)
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
}

# --- Настройки email ---
# Используем консольный бэкенд: письма выводятся в терминал WSL.
# В продакшене нужно заменить на SMTP (например, Gmail).
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
EMAIL_HOST = 'smtp.example.com'  # Понадобится при переходе на реальный SMTP.
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your_email@example.com'
EMAIL_HOST_PASSWORD = 'your_password'
DEFAULT_FROM_EMAIL = 'noreply@shop-api.com'