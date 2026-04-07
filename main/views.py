from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q
from django.db import transaction
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render

from .models import Customer, Order, OrderItem, Product


def _get_cart(request):
    return request.session.setdefault('cart', {})


def _cart_count(cart):
    return sum(cart.values())


def _base_context(request):
    return {'cart_count': _cart_count(_get_cart(request))}


def home(request):
    stats = {
        'products_count': Product.objects.filter(is_active=True).count(),
        'regions_count': 7,
        'support_hours': '8–22',
    }
    stats['orders_count'] = Order.objects.count()
    context = {'active_page': 'home', 'home_stats': stats, **_base_context(request)}
    return render(request, 'main/home.html', context)


def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    related = (
        Product.objects.filter(is_active=True, category=product.category)
        .exclude(pk=product.pk)
        .order_by('name')[:4]
    )
    context = {
        'active_page': 'catalog',
        'product': product,
        'related_products': related,
        **_base_context(request),
    }
    return render(request, 'main/product_detail.html', context)


def about(request):
    context = {'active_page': 'about', **_base_context(request)}
    return render(request, 'main/about.html', context)


def delivery_info(request):
    context = {'active_page': 'delivery', **_base_context(request)}
    return render(request, 'main/delivery.html', context)


def _digits_only(s):
    return ''.join(c for c in (s or '') if c.isdigit())


def _phones_match(stored_phone, entered_phone):
    """Сопоставление номеров: достаточно совпадения по последним 9 цифрам."""
    a = _digits_only(stored_phone)
    b = _digits_only(entered_phone)
    if not b or len(b) < 6:
        return False
    if len(b) >= 9:
        tail = b[-9:]
        return a.endswith(tail) or (len(a) >= 9 and b.endswith(a[-9:]))
    return a.endswith(b) or b.endswith(a)


def catalog(request):
    products = Product.objects.filter(is_active=True)
    q = request.GET.get('q', '').strip()
    cat = request.GET.get('cat', '').strip()
    sort = request.GET.get('sort', 'name')
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    valid_cats = {c[0] for c in Product.CATEGORY_CHOICES}
    if cat in valid_cats:
        products = products.filter(category=cat)
    if sort == 'price_asc':
        products = products.order_by('price', 'name')
    elif sort == 'price_desc':
        products = products.order_by('-price', 'name')
    else:
        products = products.order_by('name')
    context = {
        'active_page': 'catalog',
        'products': products,
        'search_q': q,
        'filter_cat': cat,
        'sort_by': sort,
        'category_choices': Product.CATEGORY_CHOICES,
        **_base_context(request),
    }
    return render(request, 'main/catalog.html', context)


def order_lookup(request):
    """Проверка статуса заказа по номеру и телефону (без входа в аккаунт)."""
    order = None
    lookup_error = None
    if request.method == 'POST':
        raw_id = request.POST.get('order_id', '').strip()
        phone = request.POST.get('phone', '').strip()
        if not raw_id or not phone:
            lookup_error = 'Укажите номер заказа и телефон, указанный при оформлении.'
        else:
            try:
                oid = int(raw_id)
            except ValueError:
                lookup_error = 'Номер заказа должен быть числом.'
            else:
                try:
                    order = Order.objects.select_related('customer').prefetch_related(
                        'items__product'
                    ).get(id=oid)
                except Order.DoesNotExist:
                    lookup_error = 'Заказ с таким номером не найден.'
                else:
                    if not _phones_match(order.customer.phone, phone):
                        order = None
                        lookup_error = 'Телефон не совпадает с данными заказа. Проверьте номер.'
    context = {
        'active_page': 'order',
        'order': order,
        'lookup_error': lookup_error,
        **_base_context(request),
    }
    return render(request, 'main/order_lookup.html', context)


def contacts(request):
    context = {'active_page': 'contacts', **_base_context(request)}
    return render(request, 'main/contacts.html', context)


def dashboard_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None and user.is_staff:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, 'Неверный логин/пароль или нет доступа к панели.')

    return render(request, 'main/dashboard_login.html')


def dashboard_logout(request):
    logout(request)
    messages.success(request, 'Вы вышли из админ-панели.')
    return redirect('dashboard_login')


@login_required(login_url='dashboard_login')
def update_order_status(request, order_id):
    if request.method != 'POST':
        return redirect('dashboard')
    if not request.user.is_staff:
        messages.error(request, 'Только администратор может менять статус заказа.')
        return redirect('dashboard')

    status = request.POST.get('status', '').strip()
    allowed_statuses = {
        Order.STATUS_DONE,
        Order.STATUS_DELIVERY,
        Order.STATUS_CANCELLED,
    }
    if status not in allowed_statuses:
        messages.error(request, 'Недопустимый статус.')
        return redirect('dashboard')

    order = get_object_or_404(Order, id=order_id)
    order.status = status
    order.save(update_fields=['status'])
    messages.success(request, f'Статус заказа #{order.id} обновлен.')
    return redirect('dashboard')


@login_required(login_url='dashboard_login')
def admin_dashboard(request):
    if not request.user.is_staff:
        messages.error(request, 'Доступ к админ-панели только для администратора.')
        return redirect('home')

    monthly_raw = (
        Order.objects.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(
            total=Count('id'),
            done=Count('id', filter=Q(status=Order.STATUS_DONE)),
            delivery=Count('id', filter=Q(status=Order.STATUS_DELIVERY)),
            cancelled=Count('id', filter=Q(status=Order.STATUS_CANCELLED)),
        )
        .order_by('month')
    )

    month_names = {
        1: 'Янв', 2: 'Фев', 3: 'Мар', 4: 'Апр', 5: 'Май', 6: 'Июн',
        7: 'Июл', 8: 'Авг', 9: 'Сен', 10: 'Окт', 11: 'Ноя', 12: 'Дек',
    }
    monthly_stats = [
        {
            'label': f"{month_names[item['month'].month]} {item['month'].year}",
            'total': item['total'],
            'done': item['done'],
            'delivery': item['delivery'],
            'cancelled': item['cancelled'],
        }
        for item in monthly_raw
        if item['month'] is not None
    ]

    totals = Order.objects.aggregate(
        total_orders=Count('id'),
        done_orders=Count('id', filter=Q(status=Order.STATUS_DONE)),
        delivery_orders=Count('id', filter=Q(status=Order.STATUS_DELIVERY)),
        cancelled_orders=Count('id', filter=Q(status=Order.STATUS_CANCELLED)),
    )

    recent_orders = Order.objects.select_related('customer').order_by('-created_at')[:12]

    context = {
        'active_page': 'dashboard',
        'monthly_stats': monthly_stats,
        'recent_orders': recent_orders,
        **totals,
        **_base_context(request),
    }
    return render(request, 'main/dashboard.html', context)


def add_to_cart(request, product_id):
    if request.method != 'POST':
        return redirect('catalog')

    product = get_object_or_404(Product, id=product_id, is_active=True)
    cart = _get_cart(request)
    key = str(product.id)
    current_qty = cart.get(key, 0)
    if current_qty < product.stock_quantity:
        cart[key] = current_qty + 1
        messages.success(request, f'Товар "{product.name}" добавлен в корзину.')
    else:
        messages.error(request, f'Недостаточно остатка на складе для "{product.name}".')
    request.session.modified = True
    return redirect('catalog')


def remove_from_cart(request, product_id):
    if request.method != 'POST':
        return redirect('cart')

    cart = _get_cart(request)
    cart.pop(str(product_id), None)
    request.session.modified = True
    return redirect('cart')


def cart_view(request):
    cart = _get_cart(request)
    ids = [int(pid) for pid in cart.keys()]
    products = Product.objects.filter(id__in=ids, is_active=True)
    product_map = {p.id: p for p in products}

    items = []
    total = 0
    for pid, qty in cart.items():
        product = product_map.get(int(pid))
        if not product:
            continue
        capped_qty = min(qty, product.stock_quantity)
        if capped_qty != qty:
            cart[pid] = capped_qty
            request.session.modified = True
        line_total = product.price * capped_qty
        total += line_total
        items.append({'product': product, 'qty': capped_qty, 'line_total': line_total})

    context = {
        'active_page': '',
        'cart_items': items,
        'cart_total': total,
        **_base_context(request),
    }
    return render(request, 'main/cart.html', context)


@transaction.atomic
def checkout(request):
    if request.method != 'POST':
        return redirect('cart')

    cart = _get_cart(request)
    if not cart:
        messages.error(request, 'Корзина пуста.')
        return redirect('cart')

    full_name = request.POST.get('full_name', '').strip()
    phone = request.POST.get('phone', '').strip()
    email = request.POST.get('email', '').strip()
    region = request.POST.get('region', '').strip()
    address = request.POST.get('address', '').strip()
    comment = request.POST.get('comment', '').strip()

    if not full_name or not phone or not address:
        messages.error(request, 'Заполните обязательные поля: ФИО, телефон и адрес.')
        return redirect('cart')

    ids = [int(pid) for pid in cart.keys()]
    products = Product.objects.select_for_update().filter(id__in=ids, is_active=True)
    product_map = {p.id: p for p in products}

    prepared_items = []
    for pid, qty in cart.items():
        product = product_map.get(int(pid))
        if not product:
            continue
        if qty > product.stock_quantity:
            messages.error(request, f'Недостаточно товара "{product.name}" на складе.')
            return redirect('cart')
        prepared_items.append((product, qty))

    if not prepared_items:
        messages.error(request, 'Не удалось оформить заказ: корзина пуста.')
        return redirect('cart')

    customer = Customer.objects.create(
        full_name=full_name,
        phone=phone,
        email=email,
        region=region,
        address=address,
        comment=comment,
    )
    order = Order.objects.create(customer=customer, total_amount=0)

    total = 0
    for product, qty in prepared_items:
        line_total = product.price * qty
        total += line_total
        OrderItem.objects.create(
            order=order,
            product=product,
            quantity=qty,
            unit_price=product.price,
            line_total=line_total,
        )
        product.stock_quantity -= qty
        product.save(update_fields=['stock_quantity'])

    order.total_amount = total
    order.save(update_fields=['total_amount'])
    request.session['cart'] = {}
    request.session.modified = True
    messages.success(request, f'Заказ #{order.id} оформлен. Мы свяжемся с вами.')
    return redirect('cart')
