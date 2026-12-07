"""
Маршруты для приложения backend.

Версия: v_1.6
Описание: Подключение всех view для каталога, аутентификации,
корзины, контактов, заказов, импорта и смены статуса заказа.
"""

from django.urls import path, include
from .views import (
    ProductInfoListView,
    ProductInfoDetailView,
    RegisterView,
    ConfirmEmailView,
    LoginView,
    BasketView,
    BasketItemView,
    ContactListView,
    ContactDetailView,
    OrderListView,
    OrderDetailView,
    PartnerUpdateView,
    OrderStatusUpdateView,
)

urlpatterns = [
    # Каталог товаров
    path('products/', ProductInfoListView.as_view(), name='product-list'),
    path('products/<int:pk>/', ProductInfoDetailView.as_view(), name='product-detail'),

    # Регистрация и авторизация
    path('register/', RegisterView.as_view(), name='register'),
    path('confirm-email/', ConfirmEmailView.as_view(), name='confirm-email'),
    path('login/', LoginView.as_view(), name='login'),

    # Восстановление пароля
    path('password_reset/', include('django_rest_passwordreset.urls', namespace='password_reset')),

    # Корзина
    path('basket/', BasketView.as_view(), name='basket'),
    path('basket/<int:pk>/', BasketItemView.as_view(), name='basket-item'),

    # Контакты
    path('contacts/', ContactListView.as_view(), name='contact-list'),
    path('contacts/<int:pk>/', ContactDetailView.as_view(), name='contact-detail'),

    # Заказы
    path('orders/', OrderListView.as_view(), name='order-list'),
    path('orders/<int:pk>/', OrderDetailView.as_view(), name='order-detail'),
    path('orders/<int:pk>/status/', OrderStatusUpdateView.as_view(), name='order-status-update'),

    # Импорт товаров
    path('partner/update/', PartnerUpdateView.as_view(), name='partner-update'),
]