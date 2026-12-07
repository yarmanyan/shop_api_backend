"""
Сериализаторы для приложения backend.

Версия: v_1.1
Описание: Сериализаторы для моделей ProductInfo и ProductParameter, для регистрации, входа и подтверждения email.
Используются для вывода информации о товарах в API.
"""

from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import ProductInfo, ProductParameter, Parameter, ConfirmEmailToken

User = get_user_model()


class ParameterSerializer(serializers.ModelSerializer):
    """Сериализатор для параметра товара."""
    class Meta:
        model = Parameter
        fields = ['name']


class ProductParameterSerializer(serializers.ModelSerializer):
    """Сериализатор для значения параметра."""
    parameter = ParameterSerializer(read_only=True)

    class Meta:
        model = ProductParameter
        fields = ['parameter', 'value']


class ProductInfoSerializer(serializers.ModelSerializer):
    """Сериализатор для предложения товара (каталог)."""
    product_name = serializers.CharField(source='product.name', read_only=True)
    category = serializers.CharField(source='product.category.name', read_only=True)
    shop_name = serializers.CharField(source='shop.name', read_only=True)
    parameters = ProductParameterSerializer(source='product_parameters', many=True, read_only=True)

    class Meta:
        model = ProductInfo
        fields = ['id', 'product_name', 'category', 'shop_name', 'price', 'price_rrc', 'quantity', 'model', 'parameters']


class RegisterSerializer(serializers.ModelSerializer):
    """Сериализатор для регистрации нового пользователя."""
    # Пароль только на запись (не будет выводиться в ответе).
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'password', 'username']
        extra_kwargs = {
            'username': {'required': True},
            'email': {'required': True},
            'first_name': {'required': True},
            'last_name': {'required': True},
        }

    def create(self, validated_data):
        # Создаём пользователя с is_active=False (до подтверждения email).
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            username=validated_data['username'],
            is_active=False  # Пользователь неактивен до подтверждения.
        )
        return user


class LoginSerializer(serializers.Serializer):
    """Сериализатор для входа (email + пароль)."""
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ConfirmEmailSerializer(serializers.Serializer):
    """Сериализатор для подтверждения email (токен)."""
    key = serializers.CharField()