import allure
import pytest

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.constants.payment_data import PAYMENT_CARD, PAYMENT_TICKETS_AMOUNT, REJECTED_PAYMENT_CARD
from tests.models.movie_models import Movie
from tests.models.payment_models import PaymentError, PaymentResponse, PaymentResult, PaymentsPage, PaymentStatus
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.decorators import allure_test_details

NON_EXISTENT_USER_ID = "00000000-0000-0000-0000-000000000000"


def _payment_payload(movie_id: int, **overrides: object) -> dict[str, object]:
    return {"movieId": movie_id, "amount": PAYMENT_TICKETS_AMOUNT, "card": PAYMENT_CARD} | overrides


def _assert_single_payment(
    payments: list[PaymentResponse], *, user_id: str, movie: Movie, status: PaymentStatus
) -> PaymentResponse:
    movie_payments = [payment for payment in payments if payment.movie_id == movie.id]
    assert len(movie_payments) == 1, f"Ожидался один платёж за фильм {movie.id}, найдено {len(movie_payments)}"
    payment = movie_payments[0]
    assert payment.user_id == user_id
    assert payment.status == status
    assert payment.amount == PAYMENT_TICKETS_AMOUNT
    assert payment.total == movie.price * PAYMENT_TICKETS_AMOUNT, "Сумма платежа должна быть равна цене × количество"
    return payment


@allure.epic("Оплата")
@allure.feature("Платежи")
class TestPayments:
    @allure_test_details(
        story="Создание оплаты",
        title="Проверка успешной оплаты",
        description="""
        Проверка, что пользователь может оплатить билеты тестовой картой.
        Шаги:
        1. Авторизованный пользователь отправляет платёж за существующий фильм.
        2. API отвечает 201 со статусом SUCCESS.
        3. Платёж появляется в списке платежей пользователя с суммой «цена × количество».
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_payment_success(self, logged_in_user, created_movie):
        api_manager, user_id = logged_in_user

        with allure.step("Создание платежа"):
            response = api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=201)
        assert assert_model(response, PaymentResult).status == PaymentStatus.SUCCESS

        with allure.step("Проверка платежа в списке платежей пользователя"):
            payments = assert_model(api_manager.payment_api.get_current_user_payments(expected_status=200), list)
            _assert_single_payment(payments, user_id=user_id, movie=created_movie, status=PaymentStatus.SUCCESS)

    @allure_test_details(
        story="Создание оплаты",
        title="Проверка отклонения оплаты невалидной картой",
        description="Проверка, что платёж картой, которую не принимает платёжный сервис, отклоняется со статусом INVALID_CARD.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_payment_with_rejected_card(self, logged_in_user, created_movie):
        api_manager, user_id = logged_in_user
        payment_payload = _payment_payload(created_movie.id, card=REJECTED_PAYMENT_CARD)

        with allure.step("Создание платежа отклоняемой картой"):
            response = api_manager.payment_api.create_payment(payment_payload, expected_status=400)
        assert assert_model(response, PaymentError).payment_status == PaymentStatus.INVALID_CARD

        with allure.step("Проверка, что неуспешный платёж сохранён в истории со статусом INVALID_CARD"):
            payments = assert_model(api_manager.payment_api.get_current_user_payments(expected_status=200), list)
            _assert_single_payment(payments, user_id=user_id, movie=created_movie, status=PaymentStatus.INVALID_CARD)

    @allure_test_details(
        story="Создание оплаты",
        title="Проверка ошибки оплаты без авторизации",
        description="Проверка, что без токена авторизации платеж не создается.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_payment_unauthorized(self, api_manager, created_movie):
        with allure.step("Создание платежа без авторизации"):
            response = api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка получения платежей пользователя администратором",
        description="Проверка, что администратор видит платёж конкретного пользователя по его ID.",
        severity=allure.severity_level.NORMAL,
    )
    def test_admin_get_user_payments(self, logged_in_user, admin_api_manager, created_movie):
        api_manager, user_id = logged_in_user
        api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=201)

        with allure.step("Запрос платежей пользователя администратором"):
            response = admin_api_manager.payment_api.get_user_payments(user_id=user_id, expected_status=200)

        payments = assert_model(response, list)
        _assert_single_payment(payments, user_id=user_id, movie=created_movie, status=PaymentStatus.SUCCESS)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка получения всех платежей администратором",
        description="Проверка, что администратор получает постраничный список платежей всех пользователей.",
        severity=allure.severity_level.NORMAL,
    )
    def test_admin_get_all_payments(self, logged_in_user, admin_api_manager, created_movie):
        api_manager, user_id = logged_in_user
        api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=201)

        with allure.step("Запрос последних платежей всех пользователей"):
            response = admin_api_manager.payment_api.get_all_payments(
                params={"createdAt": "desc", "pageSize": 20}, expected_status=200
            )

        payments_page = assert_model(response, PaymentsPage)
        assert payments_page.count >= len(payments_page.payments)
        _assert_single_payment(
            payments_page.payments, user_id=user_id, movie=created_movie, status=PaymentStatus.SUCCESS
        )


@allure.epic("Оплата")
@allure.feature("Платежи")
class TestPaymentErrors:
    @allure_test_details(
        story="Создание оплаты",
        title="Проверка ошибки оплаты для несуществующего фильма",
        description="Проверка, что API возвращает 404 при попытке оплатить несуществующий фильм.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_payment_movie_not_found(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Попытка создать платёж для несуществующего фильма"):
            response = api_manager.payment_api.create_payment(_payment_payload(NON_EXISTENT_ID), expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Создание оплаты",
        title="Проверка валидации тела запроса на оплату",
        description="Проверка, что платёж с невалидным количеством билетов или без карты отклоняется с ошибкой 400.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize(
        ("overrides", "invalid_field"),
        [({"amount": 0}, "amount"), ({"amount": -1}, "amount"), ({"card": None}, "card")],
        ids=["zero-amount", "negative-amount", "no-card"],
    )
    def test_create_payment_bad_request(self, logged_in_user, created_movie, overrides, invalid_field):
        api_manager, _ = logged_in_user
        allure.dynamic.title(f"Проверка валидации оплаты: невалидное поле '{invalid_field}'")

        with allure.step(f"Попытка создать платёж с {overrides}"):
            response = api_manager.payment_api.create_payment(
                _payment_payload(created_movie.id, **overrides), expected_status=400
            )
        assert invalid_field in assert_error_response(response, 400).message_text

        with allure.step("Проверка, что платёж не создан"):
            assert api_manager.payment_api.get_current_user_payments(expected_status=200) == []

    @allure_test_details(
        story="Получение платежей",
        title="Проверка ошибки получения платежей без авторизации",
        description="Проверка, что GET /user возвращает 401 без токена авторизации.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_current_user_payments_unauthorized(self, api_manager):
        with allure.step("Запрос платежей без авторизации"):
            response = api_manager.payment_api.get_current_user_payments(expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка ошибки получения платежей пользователя по ID без авторизации",
        description="Проверка, что GET /user/{userId} возвращает 401 без токена авторизации.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_user_payments_by_id_unauthorized(self, api_manager):
        with allure.step("Запрос платежей пользователя без авторизации"):
            response = api_manager.payment_api.get_user_payments(user_id=NON_EXISTENT_USER_ID, expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка ошибки получения платежей пользователя обычным пользователем",
        description="Проверка, что GET /user/{userId} возвращает 403 для пользователя без роли ADMIN.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_user_payments_by_id_forbidden(self, logged_in_user):
        api_manager, user_id = logged_in_user
        with allure.step("Попытка получить платежи по userId от имени обычного пользователя"):
            response = api_manager.payment_api.get_user_payments(user_id=user_id, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка ошибки получения платежей несуществующего пользователя",
        description="Проверка, что GET /user/{userId} возвращает 404 для несуществующего пользователя.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_user_payments_by_id_not_found(self, admin_api_manager):
        with allure.step("Запрос платежей несуществующего пользователя"):
            response = admin_api_manager.payment_api.get_user_payments(
                user_id=NON_EXISTENT_USER_ID, expected_status=404
            )
        assert_error_response(response, 404)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка получения всех платежей без авторизации",
        description="Проверка, что GET /find-all возвращает 401 без токена авторизации.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_all_payments_unauthorized(self, api_manager):
        with allure.step("Запрос всех платежей без авторизации"):
            response = api_manager.payment_api.get_all_payments(expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Получение платежей",
        title="Проверка ошибки получения всех платежей обычным пользователем",
        description="Проверка, что GET /find-all возвращает 403 для пользователя без роли ADMIN.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_all_payments_forbidden(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Запрос всех платежей от обычного пользователя"):
            response = api_manager.payment_api.get_all_payments(expected_status=403)
        assert_error_response(response, 403)


@allure.epic("Оплата")
@allure.feature("Поиск платежей")
class TestPaymentQueries:
    @allure_test_details(
        story="Фильтрация платежей",
        title="Проверка получения всех платежей с фильтром по статусу",
        description="Проверка, что фильтр status в GET /find-all возвращает платежи только выбранного статуса.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("status", [PaymentStatus.SUCCESS, PaymentStatus.INVALID_CARD], ids=lambda s: s.value)
    def test_get_all_payments_filter_by_status(self, admin_api_manager, status):
        allure.dynamic.title(f"Проверка фильтра платежей по статусу {status.value}")
        with allure.step(f"Запрос платежей с фильтром status={status.value}"):
            response = admin_api_manager.payment_api.get_all_payments(
                params={"status": status.value}, expected_status=200
            )

        payments_page = assert_model(response, PaymentsPage)
        assert payments_page.payments, f"На стенде должны быть платежи со статусом {status.value}"
        assert {payment.status for payment in payments_page.payments} == {status}

    @allure_test_details(
        story="Фильтрация платежей",
        title="Проверка получения всех платежей с пагинацией",
        description="Проверка, что параметры page и pageSize работают в GET /find-all.",
        severity=allure.severity_level.MINOR,
    )
    def test_get_all_payments_with_pagination(self, admin_api_manager):
        page_size = 5
        query_params = {"page": 1, "pageSize": page_size}
        with allure.step(f"Запрос платежей с пагинацией: {query_params}"):
            response = admin_api_manager.payment_api.get_all_payments(params=query_params, expected_status=200)

        payments_page = assert_model(response, PaymentsPage)
        assert len(payments_page.payments) == page_size
        assert payments_page.page == 1
        assert payments_page.page_size == page_size
        assert payments_page.page_count == -(-payments_page.count // page_size)
