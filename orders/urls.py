"""
Главный URL-конфиг проекта.

Версия: v_1.0
Описание: Подключение маршрутов приложения backend и админки Django.
"""

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    # Подключаем все маршруты из backend (префикс /api/)
    path('api/', include('backend.urls')),
]