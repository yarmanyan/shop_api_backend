"""
API Views для приложения backend.

Версия: v_1.6
Описание: Реализованы views для каталога товаров, регистрации, входа,
подтверждения email, работы с корзиной, контактами и заказами, импорт товара,
обновление статуса заказа.
"""
import requests
import yaml
from yaml import Loader

from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import authenticate, get_user_model
from django.core.mail import send_mail
from django.conf import settings
from .models import Shop, Category, Product, ProductInfo, Parameter, ProductParameter
from .serializers import PartnerUpdateSerializer
from .serializers import OrderStatusUpdateSerializer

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

class PartnerUpdateView(APIView):
    """
    Обновление прайса поставщика.
    Доступно только пользователям с типом 'shop'.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # Проверяем тип пользователя: только магазины могут обновлять прайс.
        if request.user.type != 'shop':
            return Response(
                {'status': 'error', 'message': 'Только для магазинов.'},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = PartnerUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        url = serializer.validated_data['url']

        # Скачиваем YAML-файл по URL.
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()  # Проверяем статус-код (200 OK)
            data = yaml.load(response.content, Loader=Loader)
        except requests.RequestException:
            return Response(
                {'status': 'error', 'message': 'Не удалось скачать файл по указанному URL.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except yaml.YAMLError:
            return Response(
                {'status': 'error', 'message': 'Некорректный формат YAML.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Проверяем, что в данных есть необходимые ключи.
        if not data or 'shop' not in data or 'categories' not in data or 'goods' not in data:
            return Response(
                {'status': 'error', 'message': 'В файле отсутствуют необходимые поля (shop, categories, goods).'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Получаем или создаём магазин для текущего пользователя.
        shop, _ = Shop.objects.get_or_create(name=data['shop'], user=request.user)

        # Обрабатываем категории.
        for category in data['categories']:
            category_object, _ = Category.objects.get_or_create(
                id=category['id'],
                defaults={'name': category['name']}
            )
            category_object.shops.add(shop)

        # Обрабатываем товары.
        for item in data['goods']:
            # Получаем или создаём продукт (абстрактный).
            product, _ = Product.objects.get_or_create(
                name=item['name'],
                category_id=item['category']
            )

            # Обновляем или создаём предложение товара (ProductInfo).
            product_info, created = ProductInfo.objects.update_or_create(
                external_id=item['id'],
                shop=shop,
                product=product,
                defaults={
                    'model': item.get('model', ''),
                    'price': item['price'],
                    'price_rrc': item['price_rrc'],
                    'quantity': item['quantity'],
                }
            )

            # Обрабатываем параметры товара.
            for name, value in item.get('parameters', {}).items():
                parameter, _ = Parameter.objects.get_or_create(name=name)
                ProductParameter.objects.update_or_create(
                    product_info=product_info,
                    parameter=parameter,
                    defaults={'value': str(value)}
                )

        return Response(
            {'status': 'ok', 'message': 'Прайс успешно обновлён.'},
            status=status.HTTP_200_OK
        )

class OrderStatusUpdateView(APIView):
    """
    Частичное обновление заказа (смена статуса).
    Доступно только пользователям с типом 'shop'.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        # Проверяем, что пользователь — поставщик.
        if request.user.type != 'shop':
            return Response(
                {'status': 'error', 'message': 'Только для магазинов.'},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = OrderStatusUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        new_state = serializer.validated_data['state']

        # Ищем заказ по ID.
        try:
            order = Order.objects.exclude(state='basket').get(id=pk)
        except Order.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Заказ не найден.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Проверяем, что в заказе есть товары текущего поставщика.
        # Это гарантирует, что поставщик не сможет менять чужие заказы.
        if not order.ordered_items.filter(product_info__shop__user=request.user).exists():
            return Response(
                {'status': 'error', 'message': 'У вас нет товаров в этом заказе.'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Меняем статус.
        order.state = new_state
        order.save()

        # Отправляем email клиенту.
        send_mail(
            subject=f'Статус заказа №{order.id} изменён',
            message=f'Здравствуйте, {order.user.first_name}!\n\n'
                    f'Статус вашего заказа №{order.id} изменён на: {order.get_state_display()}.\n\n'
                    f'Спасибо, что пользуетесь нашим сервисом!',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.user.email],
            fail_silently=True,
        )

        return Response(
            {'status': 'ok', 'message': f'Статус заказа изменён на "{order.get_state_display()}".'},
            status=status.HTTP_200_OK
        )