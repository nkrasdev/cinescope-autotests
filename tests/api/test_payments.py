import allure
import pytest

from tests.constants.endpoints import NON_EXISTENT_ID, NON_EXISTENT_USER_ID
from tests.constants.payment_data import PAYMENT_CARD, PAYMENT_TICKETS_AMOUNT, REJECTED_PAYMENT_CARD
from tests.models.movie_models import Movie
from tests.models.payment_models import PaymentError, PaymentResponse, PaymentResult, PaymentsPage, PaymentStatus
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.decorators import allure_test_details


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


@allure.epic("Платежи")
@allure.feature("Оплата и история платежей")
class TestPayments:
    @allure_test_details(
        story="Оплата билетов",
        title="Пользователь оплачивает билеты тестовой картой",
        description="API возвращает 201 и статус SUCCESS. В истории один платёж за фильм, а сумма равна цене билета, умноженной на количество.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_payment_success(self, logged_in_user, created_movie):
        api_manager, user_id = logged_in_user

        with allure.step("Оплатить билеты тестовой картой"):
            response = api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=201)
        assert assert_model(response, PaymentResult).status == PaymentStatus.SUCCESS

        with allure.step("Сверить статус, количество билетов и сумму в истории платежей"):
            payments = assert_model(api_manager.payment_api.get_current_user_payments(expected_status=200), list)
            _assert_single_payment(payments, user_id=user_id, movie=created_movie, status=PaymentStatus.SUCCESS)

    @allure_test_details(
        story="Оплата билетов",
        title="API отклоняет платёж по карте с неверным сроком действия",
        description="API возвращает 400. В истории пользователя сохраняется один платёж со статусом INVALID_CARD.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_payment_with_rejected_card(self, logged_in_user, created_movie):
        api_manager, user_id = logged_in_user
        payment_payload = _payment_payload(created_movie.id, card=REJECTED_PAYMENT_CARD)

        with allure.step("Оплатить билеты картой с неверным сроком действия"):
            response = api_manager.payment_api.create_payment(payment_payload, expected_status=400)
        assert assert_model(response, PaymentError).payment_status == PaymentStatus.INVALID_CARD

        with allure.step("Проверить статус INVALID_CARD и сумму в истории платежей"):
            payments = assert_model(api_manager.payment_api.get_current_user_payments(expected_status=200), list)
            _assert_single_payment(payments, user_id=user_id, movie=created_movie, status=PaymentStatus.INVALID_CARD)

    @allure_test_details(
        story="Права доступа",
        title="Гость не может оплатить билеты",
        description="Запрос на оплату без токена возвращает 401.",
    )
    def test_create_payment_unauthorized(self, api_manager, created_movie):
        with allure.step("Оплатить билеты без токена"):
            response = api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="История платежей",
        title="Администратор видит платёж пользователя по его ID",
        description="Запрос по ID пользователя возвращает оплаченные билеты с верной суммой и статусом SUCCESS.",
    )
    def test_admin_get_user_payments(self, logged_in_user, admin_api_manager, created_movie):
        api_manager, user_id = logged_in_user
        with allure.step("Оплатить билеты от имени пользователя"):
            api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=201)

        with allure.step("Запросить платежи пользователя от имени администратора"):
            response = admin_api_manager.payment_api.get_user_payments(user_id=user_id, expected_status=200)

        with allure.step("Сверить данные платежа в истории пользователя"):
            payments = assert_model(response, list)
            _assert_single_payment(payments, user_id=user_id, movie=created_movie, status=PaymentStatus.SUCCESS)

    @allure_test_details(
        story="История платежей",
        title="Администратор видит новый платёж в общем списке",
        description="Среди 20 последних платежей есть один платёж пользователя за выбранный фильм с верной суммой и статусом SUCCESS.",
    )
    def test_admin_get_all_payments(self, logged_in_user, admin_api_manager, created_movie):
        api_manager, user_id = logged_in_user
        with allure.step("Оплатить билеты от имени пользователя"):
            api_manager.payment_api.create_payment(_payment_payload(created_movie.id), expected_status=201)

        with allure.step("Запросить последние 20 платежей всех пользователей"):
            response = admin_api_manager.payment_api.get_all_payments(
                params={"createdAt": "desc", "pageSize": 20}, expected_status=200
            )

        with allure.step("Найти платёж в общем списке и сверить его данные"):
            payments_page = assert_model(response, PaymentsPage)
            assert payments_page.count >= len(payments_page.payments)
            _assert_single_payment(
                payments_page.payments, user_id=user_id, movie=created_movie, status=PaymentStatus.SUCCESS
            )


@allure.epic("Платежи")
@allure.feature("Оплата и история платежей")
class TestPaymentErrors:
    @allure_test_details(
        story="Оплата билетов",
        title="Пользователь не может оплатить билеты на несуществующий фильм",
        description="Если в каталоге нет фильма с таким ID, API возвращает 404.",
    )
    def test_create_payment_movie_not_found(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Оплатить билеты на фильм с неизвестным ID"):
            response = api_manager.payment_api.create_payment(_payment_payload(NON_EXISTENT_ID), expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Данные платежа",
        title="API отклоняет платёж {case}",
        description="API возвращает 400 и указывает поле с ошибкой. История платежей остаётся пустой.",
    )
    @pytest.mark.parametrize(
        ("case", "invalid_field", "invalid_value"),
        [
            pytest.param("за ноль билетов", "amount", 0, id="zero-amount"),
            pytest.param("за отрицательное количество билетов", "amount", -1, id="negative-amount"),
            pytest.param("без данных карты", "card", None, id="no-card"),
        ],
    )
    def test_create_payment_bad_request(self, logged_in_user, created_movie, case, invalid_field, invalid_value):
        api_manager, _ = logged_in_user

        with allure.step(f"Отправить платёж {case}"):
            response = api_manager.payment_api.create_payment(
                _payment_payload(created_movie.id, **{invalid_field: invalid_value}), expected_status=400
            )
        assert invalid_field in assert_error_response(response, 400).message_text

        with allure.step("Проверить, что история платежей пуста"):
            assert api_manager.payment_api.get_current_user_payments(expected_status=200) == []

    @allure_test_details(
        story="Права доступа",
        title="Гость не может открыть историю своих платежей",
        description="Запрос GET /user без токена возвращает 401.",
    )
    def test_get_current_user_payments_unauthorized(self, api_manager):
        with allure.step("Запросить историю платежей без токена"):
            response = api_manager.payment_api.get_current_user_payments(expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Права доступа",
        title="Гость не может получить платежи по ID пользователя",
        description="Без токена API возвращает 401 даже для неизвестного ID.",
    )
    def test_get_user_payments_by_id_unauthorized(self, api_manager):
        with allure.step("Запросить платежи по ID пользователя без токена"):
            response = api_manager.payment_api.get_user_payments(user_id=NON_EXISTENT_USER_ID, expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может запросить платежи по ID",
        description="Даже если пользователь указывает свой ID, запрос без прав администратора возвращает 403.",
    )
    def test_get_user_payments_by_id_forbidden(self, logged_in_user):
        api_manager, user_id = logged_in_user
        with allure.step("Запросить платежи по собственному ID с ролью USER"):
            response = api_manager.payment_api.get_user_payments(user_id=user_id, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="История платежей",
        title="API возвращает 404 при запросе платежей несуществующего пользователя",
        description="Администратор запрашивает историю платежей по ID, которому не соответствует ни одна учётная запись.",
    )
    def test_get_user_payments_by_id_not_found(self, admin_api_manager):
        with allure.step("Запросить платежи по неизвестному ID пользователя"):
            response = admin_api_manager.payment_api.get_user_payments(
                user_id=NON_EXISTENT_USER_ID, expected_status=404
            )
        assert_error_response(response, 404)

    @allure_test_details(
        story="Права доступа",
        title="Гость не может получить общий список платежей",
        description="Запрос GET /find-all без токена возвращает 401.",
    )
    def test_get_all_payments_unauthorized(self, api_manager):
        with allure.step("Запросить все платежи без токена"):
            response = api_manager.payment_api.get_all_payments(expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может получить общий список платежей",
        description="Запрос GET /find-all без прав администратора возвращает 403.",
    )
    def test_get_all_payments_forbidden(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Запросить все платежи с ролью USER"):
            response = api_manager.payment_api.get_all_payments(expected_status=403)
        assert_error_response(response, 403)


@allure.epic("Платежи")
@allure.feature("Поиск платежей")
class TestPaymentQueries:
    @allure_test_details(
        story="Фильтры платежей",
        title="API возвращает только платежи со статусом {status}",
        description="Список платежей непустой. Статус каждого платежа совпадает со значением фильтра.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("status", [PaymentStatus.SUCCESS, PaymentStatus.INVALID_CARD], ids=lambda s: s.value)
    def test_get_all_payments_filter_by_status(self, admin_api_manager, status):
        with allure.step(f"Запросить платежи со статусом {status}"):
            response = admin_api_manager.payment_api.get_all_payments(
                params={"status": status.value}, expected_status=200
            )

        with allure.step("Проверить статус каждого платежа"):
            payments_page = assert_model(response, PaymentsPage)
            assert payments_page.payments, f"На стенде должны быть платежи со статусом {status}"
            assert {payment.status for payment in payments_page.payments} == {status}

    @allure_test_details(
        story="Пагинация",
        title="API возвращает пять платежей на первой странице",
        description="При pageSize=5 число страниц соответствует общему числу платежей с округлением вверх.",
        severity=allure.severity_level.MINOR,
    )
    def test_get_all_payments_with_pagination(self, admin_api_manager):
        page_size = 5
        query_params = {"page": 1, "pageSize": page_size}
        with allure.step("Запросить первую страницу из пяти платежей"):
            response = admin_api_manager.payment_api.get_all_payments(params=query_params, expected_status=200)

        with allure.step("Проверить размер, номер и общее число страниц"):
            payments_page = assert_model(response, PaymentsPage)
            assert len(payments_page.payments) == page_size
            assert payments_page.page == 1
            assert payments_page.page_size == page_size
            assert payments_page.page_count == -(-payments_page.count // page_size)
