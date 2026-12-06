"""
API Views для приложения backend.

Версия: v_1.0
Описание: Реализованы view для просмотра каталога товаров.
Список товаров поддерживает фильтрацию и пагинацию.
Детали товара доступны по ID.
"""

from rest_framework import generics, permissions, filters
from .models import ProductInfo
from .serializers import ProductInfoSerializer


class ProductInfoListView(generics.ListAPIView):
    """
    Список предложений товаров с фильтрацией и пагинацией.
    Доступен без аутентификации.
    """
    serializer_class = ProductInfoSerializer
    # Каталог открыт для всех.
    permission_classes = [permissions.AllowAny]

    # Пагинация берётся из настроек (10 записей).

    def get_queryset(self):
        """Возвращает queryset с применёнными фильтрами."""
        queryset = ProductInfo.objects.select_related('product', 'shop').prefetch_related(
            'product_parameters__parameter'
        ).all()

        # Фильтр по категории (id категории)
        category_id = self.request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(product__category_id=category_id)

        # Фильтр по магазину (id магазина)
        shop_id = self.request.query_params.get('shop')
        if shop_id:
            queryset = queryset.filter(shop_id=shop_id)

        # Поиск по названию продукта (частичное совпадение, без учёта регистра)
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(product__name__icontains=search)

        # Фильтр по минимальной цене
        min_price = self.request.query_params.get('min_price')
        if min_price:
            queryset = queryset.filter(price__gte=min_price)

        # Фильтр по максимальной цене
        max_price = self.request.query_params.get('max_price')
        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        # Фильтр: только товары в наличии
        in_stock = self.request.query_params.get('in_stock')
        if in_stock and in_stock.lower() == 'true':
            queryset = queryset.filter(quantity__gt=0)

        return queryset


class ProductInfoDetailView(generics.RetrieveAPIView):
    """
    Детали конкретного предложения товара по ID.
    Доступен без аутентификации.
    """
    queryset = ProductInfo.objects.select_related('product', 'shop').prefetch_related(
        'product_parameters__parameter'
    )
    serializer_class = ProductInfoSerializer
    permission_classes = [permissions.AllowAny]
