"""
Сериализаторы для приложения backend.

Версия: v_1.6
Описание: Сериализаторы для каталога товаров, регистрации, авторизации, контактов, заказов
подтверждения email и работы с корзиной, импорт товаров. Смена статуса заказа.
"""

from django.core.validators import RegexValidator
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from .models import (
    ProductInfo,
    ProductParameter,
    Parameter,
    Order,
    OrderItem,
    Contact,
    STATE_CHOICES
)

User = get_user_model()


# --- КАТАЛОГ ТОВАРОВ ---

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


# --- АУТЕНТИФИКАЦИЯ ---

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


# --- КОРЗИНА ---

class BasketItemSerializer(serializers.ModelSerializer):
    """Сериализатор для позиции в корзине."""
    product_info_id = serializers.IntegerField(source='product_info.id', read_only=True)
    product_name = serializers.CharField(source='product_info.product.name', read_only=True)
    shop_name = serializers.CharField(source='product_info.shop.name', read_only=True)
    price = serializers.IntegerField(source='product_info.price', read_only=True)
    total = serializers.SerializerMethodField()  # Вычисляемое поле: цена * количество

    class Meta:
        model = OrderItem
        fields = ['id', 'product_info_id', 'product_name', 'shop_name', 'price', 'quantity', 'total']

    def get_total(self, obj):
        """Сумма по позиции (цена * количество)."""
        return obj.quantity * obj.product_info.price


class BasketSerializer(serializers.ModelSerializer):
    """Сериализатор для корзины (заказ со статусом basket)."""
    items = BasketItemSerializer(source='ordered_items', many=True, read_only=True)
    total_sum = serializers.IntegerField(read_only=True)  # Общая сумма из модели Order

    class Meta:
        model = Order
        fields = ['id', 'items', 'total_sum']


class AddToBasketSerializer(serializers.Serializer):
    """Сериализатор для добавления товара в корзину."""
    product_info = serializers.IntegerField()  # ID предложения товара
    quantity = serializers.IntegerField(min_value=1)  # Количество (минимум 1)

class ContactSerializer(serializers.ModelSerializer):
    """Сериализатор для контакта (адреса доставки)."""
    # Валидатор для телефона: разрешаем цифры, пробелы, дефисы, плюс и скобки.
    phone = serializers.CharField(
        validators=[
            RegexValidator(
                regex=r'^\+?[\d\s\-\(\)]{10,20}$',
                message='Телефон должен содержать от 10 до 20 цифр и символов (+, -, пробел, скобки).'
            )
        ]
    )

    class Meta:
        model = Contact
        fields = ['id', 'city', 'street', 'house', 'structure', 'building', 'apartment', 'phone']
        # Поле user заполняется автоматически из request.user, поэтому его нет в списке.


class OrderItemSerializer(serializers.ModelSerializer):
    """Сериализатор для позиции заказа (с данными товара)."""
    product_name = serializers.CharField(source='product_info.product.name', read_only=True)
    shop_name = serializers.CharField(source='product_info.shop.name', read_only=True)
    price = serializers.IntegerField(source='product_info.price', read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ['id', 'product_name', 'shop_name', 'price', 'quantity', 'total']

    def get_total(self, obj):
        """Сумма по позиции (цена * количество)."""
        return obj.quantity * obj.product_info.price


class OrderSerializer(serializers.ModelSerializer):
    """Сериализатор для заказа (список и детали)."""
    items = OrderItemSerializer(source='ordered_items', many=True, read_only=True)
    contact = serializers.SerializerMethodField()
    total_sum = serializers.IntegerField(read_only=True)  # Из свойства модели Order
    status_display = serializers.CharField(source='get_state_display', read_only=True)

    class Meta:
        model = Order
        fields = ['id', 'dt', 'state', 'status_display', 'contact', 'items', 'total_sum']

    def get_contact(self, obj):
        """Выводим данные контакта (город, улица, телефон)."""
        if obj.contact:
            return {
                'id': obj.contact.id,
                'city': obj.contact.city,
                'street': obj.contact.street,
                'house': obj.contact.house,
                'phone': obj.contact.phone,
            }
        return None


class ConfirmOrderSerializer(serializers.Serializer):
    """Сериализатор для подтверждения заказа (передаём ID контакта)."""
    contact = serializers.IntegerField()  # ID контакта

class PartnerUpdateSerializer(serializers.Serializer):
    """Сериализатор для запроса на обновление прайса поставщика."""
    url = serializers.CharField()

    def validate_url(self, value):
        """Проверяем, что переданная строка — корректный URL."""
        validator = URLValidator()
        try:
            validator(value)
        except ValidationError:
            raise serializers.ValidationError('Некорректный URL.')
        return value

class OrderStatusUpdateSerializer(serializers.Serializer):
    """Сериализатор для обновления статуса заказа."""
    state = serializers.ChoiceField(choices=[choice[0] for choice in STATE_CHOICES])

    def validate_state(self, value):
        """Запрещаем менять статус корзины через этот эндпоинт."""
        if value == 'basket':
            raise serializers.ValidationError('Нельзя установить статус "корзина".')
        return value