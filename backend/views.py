"""
API Views для приложения backend.

Версия: v_1.1
Описание: Реализованы view для просмотра каталога товаров.
Список товаров поддерживает фильтрацию и пагинацию.
view для регистрации, входа и подтверждения email
Детали товара доступны по ID.
"""


from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate, get_user_model
from django.core.mail import send_mail
from django.conf import settings

from .models import ProductInfo, ConfirmEmailToken
from .serializers import (
    ProductInfoSerializer,
    RegisterSerializer,
    LoginSerializer,
    ConfirmEmailSerializer,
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
            # Создаём токен подтверждения email.
            token = ConfirmEmailToken.objects.create(user=user)
            # Формируем ссылку для подтверждения (для удобства).
            confirm_link = f"http://localhost:8000/api/confirm-email/?key={token.key}"
            # Отправляем письмо (выведется в консоль WSL).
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
                token.delete()  # Токен одноразовый.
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
