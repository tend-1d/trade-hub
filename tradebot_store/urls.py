from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('products/', views.product_list, name='product_list'),
    path('products/<slug:slug>/', views.product_detail, name='product_detail'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/analytics/', views.admin_analytics, name='admin_analytics'),
    path('checkout/<slug:slug>/', views.checkout, name='checkout'),
    path('checkout/<int:checkout_id>/status/', views.checkout_status, name='checkout_status'),
    path('payments/mpesa/callback/', views.mpesa_callback, name='mpesa_callback'),
    path('downloads/<int:product_id>/', views.download_product, name='download_product'),
    path('contact/', views.contact, name='contact'),
]
