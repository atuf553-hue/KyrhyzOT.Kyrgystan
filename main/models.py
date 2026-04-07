from django.db import models


class Product(models.Model):
    CATEGORY_CHOICES = [
        ('coal', 'Уголь'),
        ('wood', 'Дрова'),
        ('briket', 'Брикеты'),
    ]

    name = models.CharField(max_length=150, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание (для страницы товара)')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, verbose_name='Категория')
    icon = models.CharField(max_length=5, default='🔥', verbose_name='Иконка')
    price = models.PositiveIntegerField(verbose_name='Цена (сом)')
    unit = models.CharField(max_length=30, default='тонна', verbose_name='Единица измерения')
    stock_quantity = models.PositiveIntegerField(default=0, verbose_name='Остаток на складе')
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['id']

    def __str__(self):
        return self.name


class Customer(models.Model):
    full_name = models.CharField(max_length=150, verbose_name='ФИО')
    phone = models.CharField(max_length=30, verbose_name='Телефон')
    email = models.EmailField(blank=True, verbose_name='Email')
    region = models.CharField(max_length=120, blank=True, verbose_name='Область/регион')
    address = models.CharField(max_length=255, verbose_name='Адрес доставки')
    comment = models.TextField(blank=True, verbose_name='Комментарий')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'
        ordering = ['-id']

    def __str__(self):
        return f'{self.full_name} ({self.phone})'


class Order(models.Model):
    STATUS_NEW = 'new'
    STATUS_PROCESSING = 'processing'
    STATUS_DELIVERY = 'delivery'
    STATUS_DONE = 'done'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_NEW, 'Новый'),
        (STATUS_PROCESSING, 'В обработке'),
        (STATUS_DELIVERY, 'В доставке'),
        (STATUS_DONE, 'Выполнен'),
        (STATUS_CANCELLED, 'Отменен'),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='orders', verbose_name='Клиент')
    total_amount = models.PositiveIntegerField(default=0, verbose_name='Сумма заказа (сом)')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW, verbose_name='Статус')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-id']

    def __str__(self):
        return f'Заказ #{self.id}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name='Заказ')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name='Товар')
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')
    unit_price = models.PositiveIntegerField(verbose_name='Цена за единицу (сом)')
    line_total = models.PositiveIntegerField(verbose_name='Сумма позиции (сом)')

    class Meta:
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Позиции заказа'

    def __str__(self):
        return f'{self.product.name} x {self.quantity}'
