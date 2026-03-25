from django.contrib import admin
from django.db.models import Sum, Count
from .models import ContactInquiry, DownloadLog, LicenseKey, Order, Product, Subscription, MpesaCheckout


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('title', 'product_type', 'billing_type', 'price', 'active', 'featured', 'created_at')
    list_filter = ('product_type', 'billing_type', 'active', 'featured')
    search_fields = ('title', 'short_description', 'description')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'product', 'amount', 'status', 'payment_provider', 'payment_reference', 'created_at')
    list_filter = ('status', 'payment_provider', 'created_at')
    search_fields = ('user__username', 'product__title', 'payment_reference', 'buyer_phone')


@admin.register(MpesaCheckout)
class MpesaCheckoutAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'product', 'phone_number', 'amount', 'status', 'checkout_request_id', 'mpesa_receipt_number', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('phone_number', 'checkout_request_id', 'merchant_request_id', 'mpesa_receipt_number')
    readonly_fields = ('callback_payload',)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'status', 'started_at', 'renews_at')
    list_filter = ('status', 'started_at')
    search_fields = ('user__username', 'product__title')


@admin.register(LicenseKey)
class LicenseKeyAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'key', 'active', 'expires_at', 'created_at')
    list_filter = ('active', 'created_at')
    search_fields = ('user__username', 'product__title', 'key')


@admin.register(DownloadLog)
class DownloadLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'downloaded_at', 'ip_address')
    list_filter = ('downloaded_at',)
    search_fields = ('user__username', 'product__title', 'ip_address', 'user_agent')


@admin.register(ContactInquiry)
class ContactInquiryAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at')
    search_fields = ('name', 'email', 'subject', 'message')
