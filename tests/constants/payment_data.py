# The DEV payment service approves exactly one card; any other expiration date is rejected as INVALID_CARD.
APPROVED_CARD_NUMBER = "4242424242424242"
APPROVED_CARD_HOLDER = "Test User"
APPROVED_CARD_EXPIRATION = "12/25"
APPROVED_CARD_CVC = 123

PAYMENT_CARD = {
    "cardNumber": APPROVED_CARD_NUMBER,
    "cardHolder": APPROVED_CARD_HOLDER,
    "expirationDate": APPROVED_CARD_EXPIRATION,
    "securityCode": APPROVED_CARD_CVC,
}
REJECTED_PAYMENT_CARD = {**PAYMENT_CARD, "expirationDate": "12/30"}
PAYMENT_TICKETS_AMOUNT = 2
