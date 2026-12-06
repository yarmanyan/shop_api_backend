"""
Модуль моделей данных для приложения автоматизации закупок.

Версия: v_1.0
Описание: Содержит описание всех моделей, используемых в проекте.
Реализованы кастомная модель пользователя (авторизация по email),
справочники магазинов, категорий, товаров и их параметров,
а также сущности для корзины, заказов и подтверждения email.
"""

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.utils.translation import gettext_lazy as _
from django_rest_passwordreset.tokens import get_token_generator

# Статусы заказа. Используем choices для валидации на уровне БД.
STATE_CHOICES = (
    ('basket', 'Статус корзины'),
    ('new', 'Новый'),
    ('confirmed', 'Подтвержден'),
    ('assembled', 'Собран'),
    ('sent', 'Отправлен'),
    ('delivered', 'Доставлен'),
    ('canceled', 'Отменен'),
)

# Типы пользователей: магазин (поставщик) или покупатель.
USER_TYPE_CHOICES = (
    ('shop', 'Магазин'),
    ('buyer', 'Покупатель'),
)


class UserManager(BaseUserManager):
    """
    Менеджер для создания пользователей (логин по email).
    """
    use_in_migrations = True  # Нужно для сериализации менеджера в миграциях.

    def _create_user(self, email, password, **extra_fields):
        """Создает и сохраняет пользователя с указанным email и паролем."""
        if not email:  # Email обязателен, так как он используется для входа.
            raise ValueError('The given email must be set')
        email = self.normalize_email(email)  # Приводим email к нижнему регистру.
        user = self.model(email=email, **extra_fields)  # Создаем экземпляр модели.
        user.set_password(password)  # Хешируем пароль.
        user.save(using=self._db)  # Сохраняем в текущую БД.
        return user

    def create_user(self, email, password=None, **extra_fields):
        """Создает обычного пользователя."""
        # По умолчанию обычный пользователь не имеет прав администратора.
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        """Создает суперпользователя (для админки)."""
        # Принудительно устанавливаем права администратора.
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """
    Кастомная модель пользователя.
    Логин происходит по email, но username оставлен для совместимости.
    """
    REQUIRED_FIELDS = []  # При создании суперпользователя запрашиваем только email и пароль.
    objects = UserManager()  # Подключаем кастомный менеджер.
    USERNAME_FIELD = 'email'  # Указываем, что логин — это email.
    email = models.EmailField(_('email address'), unique=True)  # Email уникален.
    company = models.CharField(verbose_name='Компания', max_length=40, blank=True)  # Поле для поставщика.
    position = models.CharField(verbose_name='Должность', max_length=40, blank=True)  # Поле для поставщика.
    username_validator = UnicodeUsernameValidator()  # Валидатор для username.
    username = models.CharField(
        _('username'),
        max_length=150,
        help_text=_('Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.'),
        validators=[username_validator],
        error_messages={
            'unique': _("A user with that username already exists."),
        },
    )
    is_active = models.BooleanField(
        _('active'),
        default=False,  # По умолчанию пользователь неактивен до подтверждения email.
        help_text=_('Designates whether this user should be treated as active.'),
    )
    type = models.CharField(verbose_name='Тип пользователя', choices=USER_TYPE_CHOICES, max_length=5, default='buyer')

    def __str__(self):
        # Строковое представление пользователя для админки и логов.
        return f'{self.first_name} {self.last_name} ({self.email})'

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = "Список пользователей"
        ordering = ('email',)  # Сортировка по умолчанию.


class Shop(models.Model):
    """
    Магазин (поставщик).
    Связан с пользователем типа 'shop'.
    """
    name = models.CharField(max_length=50, verbose_name='Название')
    url = models.URLField(verbose_name='Ссылка', null=True, blank=True)  # Ссылка на сайт магазина (опционально).
    user = models.OneToOneField(User, verbose_name='Пользователь', blank=True, null=True, on_delete=models.CASCADE)  # Владелец магазина.
    state = models.BooleanField(verbose_name='статус получения заказов', default=True)  # Флаг: принимает ли магазин заказы.

    class Meta:
        verbose_name = 'Магазин'
        verbose_name_plural = "Список магазинов"
        ordering = ('-name',)

    def __str__(self):
        return self.name


class Category(models.Model):
    """
    Категория товаров. Может быть связана с несколькими магазинами.
    """
    name = models.CharField(max_length=40, verbose_name='Название')
    shops = models.ManyToManyField(Shop, verbose_name='Магазины', related_name='categories', blank=True)  # Одна категория может быть у разных магазинов.

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = "Список категорий"
        ordering = ('-name',)

    def __str__(self):
        return self.name


class Product(models.Model):
    """
    Абстрактный продукт (без привязки к магазину и цене).
    """
    name = models.CharField(max_length=80, verbose_name='Название')
    category = models.ForeignKey(Category, verbose_name='Категория', related_name='products', blank=True, on_delete=models.CASCADE)  # Привязка к категории.

    class Meta:
        verbose_name = 'Продукт'
        verbose_name_plural = "Список продуктов"
        ordering = ('-name',)

    def __str__(self):
        return self.name


class ProductInfo(models.Model):
    """
    Конкретное предложение товара от магазина.
    Содержит цену, количество и внешний ID.
    """
    model = models.CharField(max_length=80, verbose_name='Модель', blank=True)  # Модель товара (например, iPhone XS).
    external_id = models.PositiveIntegerField(verbose_name='Внешний ИД')  # ID товара в системе поставщика.
    product = models.ForeignKey(Product, verbose_name='Продукт', related_name='product_infos', blank=True, on_delete=models.CASCADE)
    shop = models.ForeignKey(Shop, verbose_name='Магазин', related_name='product_infos', blank=True, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(verbose_name='Количество')  # Доступное количество на складе.
    price = models.PositiveIntegerField(verbose_name='Цена')  # Цена продажи.
    price_rrc = models.PositiveIntegerField(verbose_name='Рекомендуемая розничная цена')  # Рекомендуемая цена (для сравнения).
    # Поля аудита: позволяют отслеживать время создания и обновления записи.
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')  # Заполняется автоматически при создании.
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')  # Обновляется при каждом сохранении.

    class Meta:
        verbose_name = 'Информация о продукте'
        verbose_name_plural = "Информационный список о продуктах"
        constraints = [
            # Уникальность: один и тот же товар от одного магазина с одним external_id.
            models.UniqueConstraint(fields=['product', 'shop', 'external_id'], name='unique_product_info'),
        ]

    def __str__(self):
        return f'{self.product.name} - {self.shop.name} ({self.price} руб.)'


class Parameter(models.Model):
    """
    Имя параметра (например, "Цвет", "Диагональ").
    """
    name = models.CharField(max_length=40, verbose_name='Название')

    class Meta:
        verbose_name = 'Имя параметра'
        verbose_name_plural = "Список имен параметров"
        ordering = ('-name',)

    def __str__(self):
        return self.name


class ProductParameter(models.Model):
    """
    Значение параметра для конкретного предложения товара.
    """
    product_info = models.ForeignKey(ProductInfo, verbose_name='Информация о продукте', related_name='product_parameters', blank=True, on_delete=models.CASCADE)
    parameter = models.ForeignKey(Parameter, verbose_name='Параметр', related_name='product_parameters', blank=True, on_delete=models.CASCADE)
    value = models.CharField(verbose_name='Значение', max_length=100)  # Значение параметра (например, "черный").

    class Meta:
        verbose_name = 'Параметр'
        verbose_name_plural = "Список параметров"
        constraints = [
            # Уникальность: у одного предложения не может быть двух одинаковых параметров.
            models.UniqueConstraint(fields=['product_info', 'parameter'], name='unique_product_parameter'),
        ]


class Contact(models.Model):
    """
    Контакт пользователя (адрес доставки).
    ФИО и email берутся из связанной модели User.
    """
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='contacts', blank=True, on_delete=models.CASCADE)
    city = models.CharField(max_length=50, verbose_name='Город')
    street = models.CharField(max_length=100, verbose_name='Улица')
    house = models.CharField(max_length=15, verbose_name='Дом', blank=True)  # Номер дома (опционально).
    structure = models.CharField(max_length=15, verbose_name='Корпус', blank=True)  # Корпус (опционально).
    building = models.CharField(max_length=15, verbose_name='Строение', blank=True)  # Строение (опционально).
    apartment = models.CharField(max_length=15, verbose_name='Квартира', blank=True)  # Квартира (опционально).
    phone = models.CharField(max_length=20, verbose_name='Телефон')  # Контактный телефон.

    class Meta:
        verbose_name = 'Контакты пользователя'
        verbose_name_plural = "Список контактов пользователя"

    def __str__(self):
        return f'{self.city} {self.street} {self.house}'


class Order(models.Model):
    """
    Заказ (или корзина, если state='basket').
    """
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='orders', blank=True, on_delete=models.CASCADE)
    dt = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')  # Дата и время оформления заказа.
    state = models.CharField(verbose_name='Статус', choices=STATE_CHOICES, max_length=15)  # Текущий статус заказа.
    contact = models.ForeignKey(Contact, verbose_name='Контакт', blank=True, null=True, on_delete=models.CASCADE)  # Адрес доставки (может быть пустым для корзины).

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = "Список заказов"
        ordering = ('-dt',)  # Сначала новые заказы.

    def __str__(self):
        return f'Заказ №{self.id} от {self.dt.strftime("%Y-%m-%d %H:%M")}'

    @property
    def total_sum(self):
        """
        Вычисляет общую сумму заказа.
        Суммирует стоимость каждой позиции (цена * количество).
        """
        # Проходим по всем позициям заказа и умножаем цену на количество.
        return sum(item.quantity * item.product_info.price for item in self.ordered_items.all())


class OrderItem(models.Model):
    """
    Позиция заказа (конкретное предложение товара и количество).
    """
    order = models.ForeignKey(Order, verbose_name='Заказ', related_name='ordered_items', blank=True, on_delete=models.CASCADE)
    product_info = models.ForeignKey(ProductInfo, verbose_name='Информация о продукте', related_name='ordered_items', blank=True, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(verbose_name='Количество')  # Сколько единиц товара заказано.

    class Meta:
        verbose_name = 'Заказанная позиция'
        verbose_name_plural = "Список заказанных позиций"
        constraints = [
            # Уникальность: в одном заказе не может быть двух одинаковых предложений (лучше увеличить quantity).
            models.UniqueConstraint(fields=['order_id', 'product_info'], name='unique_order_item'),
        ]


class ConfirmEmailToken(models.Model):
    """
    Токен для подтверждения email при регистрации.
    Генерируется автоматически при создании записи.
    """
    class Meta:
        verbose_name = 'Токен подтверждения Email'
        verbose_name_plural = 'Токены подтверждения Email'

    @staticmethod
    def generate_key():
        """Генерирует уникальный ключ токена."""
        # Используем генератор токенов из django-rest-passwordreset.
        return get_token_generator().generate_token()

    user = models.ForeignKey(User, related_name='confirm_email_tokens', on_delete=models.CASCADE, verbose_name=_("The User which is associated to this password reset token"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("When was this token generated"))  # Дата генерации токена.
    key = models.CharField(_("Key"), max_length=64, db_index=True, unique=True)  # Уникальный ключ.

    def save(self, *args, **kwargs):
        """Автоматически генерирует ключ, если он не задан."""
        if not self.key:
            self.key = self.generate_key()
        return super(ConfirmEmailToken, self).save(*args, **kwargs)

    def __str__(self):
        return f"Token for user {self.user.email}"