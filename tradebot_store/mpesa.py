import base64
import datetime
import requests
from django.conf import settings


class MpesaError(Exception):
    pass



def get_base_url():
    if settings.MPESA_ENV == 'live':
        return 'https://api.safaricom.co.ke'
    return 'https://sandbox.safaricom.co.ke'



def get_access_token():
    missing = [
        name for name, value in [
            ('MPESA_CONSUMER_KEY', settings.MPESA_CONSUMER_KEY),
            ('MPESA_CONSUMER_SECRET', settings.MPESA_CONSUMER_SECRET),
            ('MPESA_SHORTCODE', settings.MPESA_SHORTCODE),
            ('MPESA_PASSKEY', settings.MPESA_PASSKEY),
            ('MPESA_CALLBACK_URL', settings.MPESA_CALLBACK_URL),
        ] if not value
    ]
    if missing:
        raise MpesaError('Missing M-Pesa configuration: ' + ', '.join(missing))

    url = f"{get_base_url()}/oauth/v1/generate?grant_type=client_credentials"
    response = requests.get(
        url,
        auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET),
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    token = data.get('access_token')
    if not token:
        raise MpesaError('Unable to get M-Pesa access token.')
    return token



def generate_password(timestamp):
    raw = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    return base64.b64encode(raw.encode()).decode()



def stk_push(phone_number, amount, account_reference, transaction_desc):
    token = get_access_token()
    timestamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    url = f"{get_base_url()}/mpesa/stkpush/v1/processrequest"
    headers = {'Authorization': f'Bearer {token}'}
    payload = {
        'BusinessShortCode': settings.MPESA_SHORTCODE,
        'Password': generate_password(timestamp),
        'Timestamp': timestamp,
        'TransactionType': 'CustomerPayBillOnline',
        'Amount': int(float(amount)),
        'PartyA': phone_number,
        'PartyB': settings.MPESA_SHORTCODE,
        'PhoneNumber': phone_number,
        'CallBackURL': settings.MPESA_CALLBACK_URL,
        'AccountReference': account_reference[:12],
        'TransactionDesc': transaction_desc[:13],
    }
    response = requests.post(url, json=payload, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()
