"""
API Views для приложения backend.

Версия: v_1.4
Описание: Реализованы views для каталога товаров, регистрации, входа,
подтверждения email, работы с корзиной, контактами и заказами.
"""

from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import authenticate, get_user_model
from django.core.mail import send_mail
from django.conf import settings

from .models import (
    ProductInfo,
    ConfirmEmailToken,
    Order,
    OrderItem,
    Contact
)
from .serializers import (
    ProductInfoSerializer,
    RegisterSerializer,
    LoginSerializer,
    ConfirmEmailSerializer,
    BasketSerializer,
    AddToBasketSerializer,
    ContactSerializer,
    OrderSerializer,
    ConfirmOrderSerializer,
)

User = get_user_model()


# --- КАТАЛОГ ТОВАРОВ ---

class ProductInfoListView(generics.ListAPIView):
    """Список предложений товаров с фильтрацией и пагинацией."""
    serializer_class = ProductInfoSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = ProductInfo.objects.select_related('product', 'shop').prefetch_related(
            'product_parameters__parameter'
        ).all()
        category_id = self.request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(product__category_id=category_id)
        shop_id = self.request.query_params.get('shop')
        if shop_id:
            queryset = queryset.filter(shop_id=shop_id)
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(product__name__icontains=search)
        min_price = self.request.query_params.get('min_price')
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        max_price = self.request.query_params.get('max_price')
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        in_stock = self.request.query_params.get('in_stock')
        if in_stock and in_stock.lower() == 'true':
            queryset = queryset.filter(quantity__gt=0)
        return queryset


class ProductInfoDetailView(generics.RetrieveAPIView):
    """Детали конкретного предложения товара."""
    queryset = ProductInfo.objects.select_related('product', 'shop').prefetch_related(
        'product_parameters__parameter'
    )
    serializer_class = ProductInfoSerializer
    permission_classes = [permissions.AllowAny]


# --- РЕГИСТРАЦИЯ И АВТОРИЗАЦИЯ ---

class RegisterView(APIView):
    """Регистрация нового пользователя с отправкой письма."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            token = ConfirmEmailToken.objects.create(user=user)
            confirm_link = f"http://localhost:8000/api/confirm-email/?key={token.key}"
            send_mail(
                subject='Подтверждение регистрации',
                message=f'Здравствуйте, {user.first_name}!\n\n'
                        f'Ваш токен подтверждения: {token.key}\n'
                        f'Или перейдите по ссылке: {confirm_link}\n\n'
                        f'Спасибо за регистрацию!',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
            return Response(
                {'status': 'ok', 'message': 'Пользователь создан. Проверьте email для подтверждения.'},
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ConfirmEmailView(APIView):
    """Подтверждение email по токену."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ConfirmEmailSerializer(data=request.data)
        if serializer.is_valid():
            key = serializer.validated_data['key']
            try:
                token = ConfirmEmailToken.objects.get(key=key)
                user = token.user
                user.is_active = True
                user.save()
                token.delete()
                return Response({'status': 'ok', 'message': 'Email подтверждён. Теперь вы можете войти.'})
            except ConfirmEmailToken.DoesNotExist:
                return Response({'status': 'error', 'message': 'Неверный или устаревший токен.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    """Вход по email и паролю, возвращает токен."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']
            user = authenticate(request, email=email, password=password)
            if user is not None:
                if not user.is_active:
                    return Response(
                        {'status': 'error', 'message': 'Email не подтверждён. Проверьте почту.'},
                        status=status.HTTP_403_FORBIDDEN
                    )
                token, _ = Token.objects.get_or_create(user=user)
                return Response({'status': 'ok', 'token': token.key})
            return Response(
                {'status': 'error', 'message': 'Неверный email или пароль.'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# --- КОРЗИНА ---

class BasketView(APIView):
    """Просмотр, добавление, удаление и очистка корзины."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Получить текущую корзину пользователя."""
        basket, _ = Order.objects.get_or_create(user=request.user, state='basket')
        serializer = BasketSerializer(basket)
        return Response(serializer.data)

    def post(self, request):
        """Добавить товар в корзину (или увеличить количество)."""
        serializer = AddToBasketSerializer(data=request.data)
        if serializer.is_valid():
            product_info_id = serializer.validated_data['product_info']
            quantity = serializer.validated_data['quantity']

            try:
                product_info = ProductInfo.objects.get(id=product_info_id)
            except ProductInfo.DoesNotExist:
                return Response(
                    {'status': 'error', 'message': 'Товар не найден.'},
                    status=status.HTTP_404_NOT_FOUND
                )

            basket, _ = Order.objects.get_or_create(user=request.user, state='basket')
            order_item, created = OrderItem.objects.get_or_create(
                order=basket,
                product_info=product_info,
                defaults={'quantity': quantity}
            )

            if not created:
                order_item.quantity += quantity
                order_item.save()

            return Response(
                {'status': 'ok', 'message': 'Товар добавлен в корзину.'},
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """Очистить корзину (удалить все позиции)."""
        basket, _ = Order.objects.get_or_create(user=request.user, state='basket')
        basket.ordered_items.all().delete()
        return Response({'status': 'ok', 'message': 'Корзина очищена.'})


class BasketItemView(APIView):
    """Удаление конкретной позиции из корзины."""
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        """Удалить позицию по ID."""
        try:
            item = OrderItem.objects.get(
                id=pk,
                order__user=request.user,
                order__state='basket'
            )
            item.delete()
            return Response({'status': 'ok', 'message': 'Позиция удалена.'})
        except OrderItem.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Позиция не найдена.'},
                status=status.HTTP_404_NOT_FOUND
            )


# --- КОНТАКТЫ ---

class ContactListView(APIView):
    """
    Просмотр списка контактов и добавление нового контакта.
    Доступно только авторизованным пользователям.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Получить список контактов текущего пользователя."""
        contacts = Contact.objects.filter(user=request.user)
        serializer = ContactSerializer(contacts, many=True)
        return Response(serializer.data)

    def post(self, request):
        """Добавить новый контакт."""
        serializer = ContactSerializer(data=request.data)
        if serializer.is_valid():
            # Привязываем контакт к текущему пользователю.
            serializer.save(user=request.user)
            return Response(
                {'status': 'ok', 'message': 'Контакт добавлен.'},
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ContactDetailView(APIView):
    """Удаление конкретного контакта."""
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        """Удалить контакт по ID."""
        try:
            # Ищем контакт, который принадлежит текущему пользователю.
            contact = Contact.objects.get(id=pk, user=request.user)
            contact.delete()
            return Response({'status': 'ok', 'message': 'Контакт удалён.'})
        except Contact.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Контакт не найден.'},
                status=status.HTTP_404_NOT_FOUND
            )


# --- ЗАКАЗЫ ---

class OrderListView(APIView):
    """
    Список заказов пользователя (кроме корзины) и создание нового заказа.
    Доступно только авторизованным пользователям.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Получить список оформленных заказов (state != 'basket')."""
        orders = Order.objects.filter(user=request.user).exclude(state='basket').prefetch_related(
            'ordered_items__product_info__product',
            'ordered_items__product_info__shop'
        ).select_related('contact')
        serializer = OrderSerializer(orders, many=True)
        return Response(serializer.data)

    def post(self, request):
        """
        Подтвердить заказ: корзина переходит в статус confirmed,
        привязывается контакт, отправляются письма клиенту и поставщикам.
        """
        serializer = ConfirmOrderSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        contact_id = serializer.validated_data['contact']

        # Проверяем, что контакт существует и принадлежит пользователю.
        try:
            contact = Contact.objects.get(id=contact_id, user=request.user)
        except Contact.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Контакт не найден.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Получаем корзину пользователя.
        try:
            basket = Order.objects.get(user=request.user, state='basket')
        except Order.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Корзина пуста.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Проверяем, что в корзине есть товары.
        if not basket.ordered_items.exists():
            return Response(
                {'status': 'error', 'message': 'Корзина пуста.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Оформляем заказ: меняем статус и привязываем контакт.
        basket.state = 'confirmed'
        basket.contact = contact
        basket.save()

        # Отправляем письмо клиенту (подтверждение заказа).
        send_mail(
            subject='Подтверждение заказа',
            message=f'Здравствуйте, {request.user.first_name}!\n\n'
                    f'Ваш заказ №{basket.id} на сумму {basket.total_sum} руб. подтверждён.\n'
                    f'Адрес доставки: {contact.city}, {contact.street}, {contact.house}.\n\n'
                    f'Спасибо за покупку!',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[request.user.email],
            fail_silently=True,
        )

        # Отправляем накладные поставщикам (у каждого магазина свой список товаров).
        # Группируем позиции по магазинам.
        shops_items = {}
        for item in basket.ordered_items.select_related('product_info__shop__user'):
            shop = item.product_info.shop
            # Проверяем, что у магазина есть привязанный пользователь и у него есть email
            if shop.user and shop.user.email:
                email = shop.user.email
                if email not in shops_items:
                    shops_items[email] = []
                shops_items[email].append(item)

        for email, items in shops_items.items():
            # Формируем текст накладной для поставщика.
            items_text = '\n'.join(
                f'- {item.product_info.product.name} (кол-во: {item.quantity}, цена: {item.product_info.price} руб.)'
                for item in items
            )
            send_mail(
                subject=f'Новый заказ №{basket.id}',
                message=f'Поступил новый заказ №{basket.id}.\n\n'
                        f'Товары:\n{items_text}\n\n'
                        f'Контакт клиента: {contact.phone}',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=True,
            )

        return Response(
            {'status': 'ok', 'message': 'Заказ оформлен.', 'order_id': basket.id},
            status=status.HTTP_201_CREATED
        )


class OrderDetailView(APIView):
    """Детали конкретного заказа."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        """Получить детали заказа по ID."""
        try:
            order = Order.objects.filter(user=request.user).exclude(state='basket').get(id=pk)
            serializer = OrderSerializer(order)
            return Response(serializer.data)
        except Order.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Заказ не найден.'},
                status=status.HTTP_404_NOT_FOUND
            )