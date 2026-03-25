# TradeHub Pro - Hosted Marketplace Edition

This project now includes:
- Django authentication
- Product catalog and detail pages
- M-Pesa STK Push checkout with webhook callback structure
- License key generation after successful payment
- Buyer dashboard with orders, subscriptions, license keys, and downloads
- Staff-only admin analytics page
- Deployment configuration for Render

## Local setup
1. Create and activate a virtual environment.
2. Install packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your values.
4. Run:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```

## Deployment
This repo includes `render.yaml`, `build.sh`, `Procfile`, and production settings support via environment variables.

## Required secrets before live launch
- `DJANGO_SECRET_KEY`
- `DATABASE_URL`
- `MPESA_CONSUMER_KEY`
- `MPESA_CONSUMER_SECRET`
- `MPESA_SHORTCODE`
- `MPESA_PASSKEY`
- `MPESA_CALLBACK_URL`
- `ALLOWED_HOSTS`
- `CSRF_TRUSTED_ORIGINS`

## Notes
- Card/Stripe environment variables are included but not wired into checkout routes yet.
- M-Pesa remains the active payment path in this build.
- Upload each product's file in Django admin using `deliverable_file`.
