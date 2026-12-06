"""
Сериализаторы для приложения backend.

Версия: v_1.0
Описание: Сериализаторы для моделей ProductInfo и ProductParameter.
Используются для вывода информации о товарах в API.
"""

from rest_framework import serializers
from .models import ProductInfo, ProductParameter, Parameter


class ParameterSerializer(serializers.ModelSerializer):
    """Сериализатор для параметра товара (например, "Цвет: черный")."""

    class Meta:
        model = Parameter
        fields = ['name']


class ProductParameterSerializer(serializers.ModelSerializer):
    """Сериализатор для значения параметра, привязанного к товару."""
    # Вкладываем имя параметра, чтобы фронтенд получил сразу и ключ, и значение.
    parameter = ParameterSerializer(read_only=True)

    class Meta:
        model = ProductParameter
        fields = ['parameter', 'value']


class ProductInfoSerializer(serializers.ModelSerializer):
    """
    Сериализатор для предложения товара.
    Включает данные о продукте, магазине и характеристиках.
    """
    # Название продукта (из связанной модели Product)
    product_name = serializers.CharField(source='product.name', read_only=True)
    # Категория продукта
    category = serializers.CharField(source='product.category.name', read_only=True)
    # Название магазина (поставщика)
    shop_name = serializers.CharField(source='shop.name', read_only=True)
    # Список характеристик товара
    parameters = ProductParameterSerializer(source='product_parameters', many=True, read_only=True)

    class Meta:
        model = ProductInfo
        fields = [
            'id',
            'product_name',
            'category',
            'shop_name',
            'price',
            'price_rrc',
            'quantity',
            'model',
            'parameters',
        ]