import json
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.files.storage import default_storage
from django.db.models import Count, Sum
from django.http import FileResponse, HttpResponseBadRequest, JsonResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .forms import ContactForm, MpesaCheckoutForm, RegisterForm
from .models import DownloadLog, LicenseKey, MpesaCheckout, Order, Product, Subscription
from .mpesa import MpesaError, stk_push


DEFAULT_RISK_DISCLOSURE = (
    'Trading bots and automated trading software involve substantial financial risk. '
    'Past performance is not a guarantee of future results. You may lose part or all of your capital. '
    'Nothing on this site is financial advice, investment advice, or a guarantee of profitability. '
    'You are responsible for your broker selection, configuration, position sizing, stop-loss settings, '
    'legal compliance, and any trading decisions taken using this software.'
)


def home(request):
    featured_products = Product.objects.filter(active=True, featured=True)[:6]
    latest_products = Product.objects.filter(active=True)[:6]
    return render(request, 'tradebot_store/home.html', {
        'featured_products': featured_products,
        'latest_products': latest_products,
        'payment_contact_number': settings.PAYMENT_CONTACT_NUMBER,
    })


def product_list(request):
    products = Product.objects.filter(active=True)
    query = request.GET.get('q', '')
    kind = request.GET.get('type', '')
    if query:
        products = products.filter(title__icontains=query)
    if kind:
        products = products.filter(product_type=kind)
    return render(request, 'tradebot_store/product_list.html', {
        'products': products,
        'query': query,
        'kind': kind,
        'payment_contact_number': settings.PAYMENT_CONTACT_NUMBER,
    })


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, active=True)
    form = MpesaCheckoutForm()
    return render(request, 'tradebot_store/product_detail.html', {
        'product': product,
        'checkout_form': form,
        'payment_contact_number': settings.PAYMENT_CONTACT_NUMBER,
        'risk_disclosure': product.risk_disclosure or DEFAULT_RISK_DISCLOSURE,
    })


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Your account has been created successfully.')
        return redirect('dashboard')
    return render(request, 'tradebot_store/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.get_user()
        login(request, user)
        messages.success(request, 'Welcome back.')
        return redirect('dashboard')
    return render(request, 'tradebot_store/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')


@login_required
def dashboard(request):
    orders = Order.objects.filter(user=request.user).select_related('product')
    subscriptions = Subscription.objects.filter(user=request.user).select_related('product')
    license_keys = LicenseKey.objects.filter(user=request.user).select_related('product')
    downloads = DownloadLog.objects.filter(user=request.user).select_related('product')[:10]
    total_spend = orders.filter(status='paid').aggregate(total=Sum('amount'))['total'] or 0
    return render(request, 'tradebot_store/dashboard.html', {
        'orders': orders,
        'subscriptions': subscriptions,
        'license_keys': license_keys,
        'downloads': downloads,
        'total_spend': total_spend,
    })


@login_required
@require_POST
def checkout(request, slug):
    product = get_object_or_404(Product, slug=slug, active=True)
    form = MpesaCheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please enter a valid Safaricom phone number to continue.')
        return render(request, 'tradebot_store/product_detail.html', {
            'product': product,
            'checkout_form': form,
            'payment_contact_number': settings.PAYMENT_CONTACT_NUMBER,
            'risk_disclosure': product.risk_disclosure or DEFAULT_RISK_DISCLOSURE,
        }, status=400)

    phone_number = form.cleaned_data['phone_number']
    amount = product.monthly_price if product.billing_type == 'subscription' and product.monthly_price else product.price

    try:
        response = stk_push(
            phone_number=phone_number,
            amount=amount,
            account_reference=f'BOT{product.id}',
            transaction_desc=f'Buy {product.title}'[:13],
        )
    except MpesaError as exc:
        messages.error(request, str(exc))
        return redirect('product_detail', slug=product.slug)
    except Exception as exc:
        messages.error(request, f'Unable to initiate M-Pesa checkout: {exc}')
        return redirect('product_detail', slug=product.slug)

    checkout_request_id = response.get('CheckoutRequestID')
    merchant_request_id = response.get('MerchantRequestID', '')

    if not checkout_request_id:
        messages.error(request, f'Unexpected M-Pesa response: {response}')
        return redirect('product_detail', slug=product.slug)

    checkout = MpesaCheckout.objects.create(
        user=request.user,
        product=product,
        phone_number=phone_number,
        amount=Decimal(amount),
        merchant_request_id=merchant_request_id,
        checkout_request_id=checkout_request_id,
        result_desc=response.get('ResponseDescription', 'Checkout initiated.'),
        status='pending',
    )

    Order.objects.create(
        user=request.user,
        product=product,
        checkout=checkout,
        amount=Decimal(amount),
        status='pending',
        payment_provider='mpesa',
        payment_reference=checkout_request_id,
        buyer_phone=phone_number,
    )

    messages.success(request, 'An M-Pesa prompt has been sent to your phone. Complete payment on your handset to continue.')
    return redirect('checkout_status', checkout_id=checkout.id)


@login_required
@require_GET
def checkout_status(request, checkout_id):
    checkout = get_object_or_404(MpesaCheckout, id=checkout_id, user=request.user)
    return render(request, 'tradebot_store/checkout_status.html', {'checkout': checkout})


def _grant_access_for_successful_payment(checkout, order):
    expires_at = None
    if checkout.product.billing_type == 'subscription':
        renews_at = timezone.now() + timedelta(days=settings.DEFAULT_SUBSCRIPTION_DAYS)
        Subscription.objects.update_or_create(
            user=checkout.user,
            product=checkout.product,
            defaults={'status': 'active', 'renews_at': renews_at},
        )
        expires_at = renews_at

    LicenseKey.objects.update_or_create(
        user=checkout.user,
        product=checkout.product,
        defaults={'active': True, 'expires_at': expires_at},
    )


@csrf_exempt
@require_POST
def mpesa_callback(request):
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return HttpResponseBadRequest('Invalid JSON')

    stk_callback = payload.get('Body', {}).get('stkCallback', {})
    checkout_request_id = stk_callback.get('CheckoutRequestID')
    result_code = str(stk_callback.get('ResultCode', ''))
    result_desc = stk_callback.get('ResultDesc', '')

    if not checkout_request_id:
        return HttpResponseBadRequest('Missing CheckoutRequestID')

    try:
        checkout = MpesaCheckout.objects.get(checkout_request_id=checkout_request_id)
    except MpesaCheckout.DoesNotExist:
        return HttpResponseBadRequest('Unknown checkout request')

    checkout.result_code = result_code
    checkout.result_desc = result_desc
    checkout.callback_payload = payload

    order = Order.objects.filter(checkout=checkout).first()

    if result_code == '0':
        metadata = stk_callback.get('CallbackMetadata', {}).get('Item', [])
        metadata_map = {item.get('Name'): item.get('Value') for item in metadata if item.get('Name')}
        checkout.mpesa_receipt_number = str(metadata_map.get('MpesaReceiptNumber', ''))
        checkout.transaction_date = str(metadata_map.get('TransactionDate', ''))
        checkout.status = 'success'
        if order:
            order.status = 'paid'
            order.payment_reference = checkout.mpesa_receipt_number or checkout.checkout_request_id
            order.save(update_fields=['status', 'payment_reference'])
        _grant_access_for_successful_payment(checkout, order)
    else:
        checkout.status = 'failed'
        if order:
            order.status = 'failed'
            order.save(update_fields=['status'])

    checkout.save()
    return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Accepted'})


@login_required
@require_GET
def download_product(request, product_id):
    product = get_object_or_404(Product, id=product_id, active=True)
    paid_order = Order.objects.filter(user=request.user, product=product, status='paid').exists()
    valid_license = LicenseKey.objects.filter(user=request.user, product=product, active=True).exists()
    active_subscription = Subscription.objects.filter(user=request.user, product=product, status='active').exists()

    if not (paid_order or valid_license or active_subscription):
        raise Http404('Access denied.')
    if not product.deliverable_file:
        messages.error(request, 'No deliverable file has been uploaded for this product yet.')
        return redirect('dashboard')

    order = Order.objects.filter(user=request.user, product=product, status='paid').first()
    DownloadLog.objects.create(
        user=request.user,
        product=product,
        order=order,
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:1000],
    )
    return FileResponse(product.deliverable_file.open('rb'), as_attachment=True, filename=product.deliverable_file.name.split('/')[-1])


@staff_member_required
def admin_analytics(request):
    total_products = Product.objects.count()
    total_customers = Order.objects.values('user').distinct().count()
    paid_orders = Order.objects.filter(status='paid')
    total_revenue = paid_orders.aggregate(total=Sum('amount'))['total'] or 0
    monthly_revenue = paid_orders.filter(created_at__gte=timezone.now() - timedelta(days=30)).aggregate(total=Sum('amount'))['total'] or 0
    pending_orders = Order.objects.filter(status='pending').count()
    active_subscriptions = Subscription.objects.filter(status='active').count()
    top_products = paid_orders.values('product__title').annotate(total_sales=Count('id'), revenue=Sum('amount')).order_by('-total_sales')[:10]
    recent_downloads = DownloadLog.objects.select_related('user', 'product')[:10]
    return render(request, 'tradebot_store/admin_analytics.html', {
        'total_products': total_products,
        'total_customers': total_customers,
        'total_revenue': total_revenue,
        'monthly_revenue': monthly_revenue,
        'pending_orders': pending_orders,
        'active_subscriptions': active_subscriptions,
        'top_products': top_products,
        'recent_downloads': recent_downloads,
    })


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your inquiry has been received. We will contact you shortly.')
        return redirect('contact')
    return render(request, 'tradebot_store/contact.html', {'form': form})
