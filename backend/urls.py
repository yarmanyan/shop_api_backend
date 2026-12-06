"""
Маршруты для приложения backend.

Версия: v_1.0
Описание: Подключение view каталога товаров.
"""

from django.urls import path
from .views import ProductInfoListView, ProductInfoDetailView

urlpatterns = [
    # Список всех предложений товаров
    path('products/', ProductInfoListView.as_view(), name='product-list'),
    # Детали конкретного предложения по ID
    path('products/<int:pk>/', ProductInfoDetailView.as_view(), name='product-detail'),
]