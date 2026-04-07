from django.contrib import admin
from .models import Customer, Order, OrderItem, Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'unit', 'stock_quantity', 'is_active')
    list_filter = ('category', 'is_active', 'stock_quantity')
    search_fields = ('name', 'description')
    fields = ('name', 'description', 'category', 'icon', 'price', 'unit', 'stock_quantity', 'is_active')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'unit_price', 'line_total')
    can_delete = False


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'phone', 'region', 'created_at')
    search_fields = ('full_name', 'phone', 'address')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'total_amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('id', 'customer__full_name', 'customer__phone')
    inlines = [OrderItemInline]
