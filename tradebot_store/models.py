from datetime import timedelta
import secrets
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Product(models.Model):
    PRODUCT_TYPES = [
        ('bot', 'Trading Bot'),
        ('software', 'Automated Software'),
        ('indicator', 'Indicator'),
        ('service', 'Managed Service'),
    ]
    BILLING_TYPES = [
        ('one_time', 'One-Time Purchase'),
        ('subscription', 'Subscription'),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    short_description = models.CharField(max_length=255)
    description = models.TextField()
    product_type = models.CharField(max_length=20, choices=PRODUCT_TYPES, default='bot')
    billing_type = models.CharField(max_length=20, choices=BILLING_TYPES, default='one_time')
    price = models.DecimalField(max_digits=10, decimal_places=2)
    monthly_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    deliverable_file = models.FileField(upload_to='deliverables/', blank=True, null=True)
    performance_summary = models.TextField(help_text='High-level performance notes, disclaimers, and highlights.')
    risk_disclosure = models.TextField(blank=True, help_text='Mandatory customer-facing risk disclosure for this product.')
    win_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    drawdown = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    markets_supported = models.CharField(max_length=200, blank=True)
    active = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-featured', '-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class MpesaCheckout(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    phone_number = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    merchant_request_id = models.CharField(max_length=120, blank=True)
    checkout_request_id = models.CharField(max_length=120, unique=True)
    mpesa_receipt_number = models.CharField(max_length=120, blank=True)
    transaction_date = models.CharField(max_length=30, blank=True)
    result_code = models.CharField(max_length=20, blank=True)
    result_desc = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    callback_payload = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.product.title} / {self.phone_number} / {self.status}'


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    checkout = models.OneToOneField(MpesaCheckout, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_provider = models.CharField(max_length=50, default='mpesa')
    payment_reference = models.CharField(max_length=255, blank=True)
    buyer_phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Order #{self.pk} - {self.user.username} - {self.product.title}'


class Subscription(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('trial', 'Trial'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='trial')
    started_at = models.DateTimeField(auto_now_add=True)
    renews_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-started_at']
        unique_together = ('user', 'product')

    def __str__(self):
        return f'{self.user.username} / {self.product.title} / {self.status}'

    @property
    def is_current(self):
        if self.status != 'active':
            return False
        return not self.renews_at or self.renews_at >= timezone.now()


class LicenseKey(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    key = models.CharField(max_length=64, unique=True, blank=True)
    active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('user', 'product')

    def save(self, *args, **kwargs):
        if not self.key:
            self.key = secrets.token_hex(16).upper()
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        if not self.active:
            return False
        return not self.expires_at or self.expires_at >= timezone.now()

    def __str__(self):
        return f'{self.product.title} / {self.user.username}'


class DownloadLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    downloaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-downloaded_at']

    def __str__(self):
        return f'{self.user.username} / {self.product.title} / {self.downloaded_at:%Y-%m-%d %H:%M}'


class ContactInquiry(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=180)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} - {self.subject}'
