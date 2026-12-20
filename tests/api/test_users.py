import allure
import pytest

from tests.constants.endpoints import CURRENT_USER_ENDPOINT, NON_EXISTENT_USER_ID
from tests.models.response_models import ErrorResponse, UsersPage
from tests.models.user_models import UpdatedUser, User
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.data_generator import UserDataGenerator
from tests.utils.decorators import allure_test_details


@allure.epic("Пользователи")
@allure.feature("Управление пользователями")
class TestUsers:
    @allure_test_details(
        story="Создание пользователя",
        title="Администратор создаёт пользователя с ролью USER",
        description="В ответе совпадают email и ФИО. Учётная запись подтверждена и доступна без блокировки.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_admin_create_user(self, admin_user_factory):
        with allure.step("Создать пользователя от имени администратора"):
            created_user = admin_user_factory.create()

        with allure.step("Сверить данные, роль и состояние учётной записи"):
            assert created_user.user.email == created_user.credentials.email
            assert created_user.user.full_name == created_user.credentials.full_name
            assert created_user.user.roles == ["USER"]
            assert created_user.user.verified
            assert not created_user.user.banned

    @allure_test_details(
        story="Поиск пользователя",
        title="Администратор находит пользователя по email",
        description="Данные в ответе совпадают с данными созданной учётной записи.",
    )
    def test_get_user_by_email(self, admin_api_manager, admin_user_factory):
        with allure.step("Создать пользователя"):
            created_user = admin_user_factory.create()

        with allure.step("Запросить пользователя по email"):
            fetched_user = admin_api_manager.users_api.get_user(
                created_user.credentials.email,
                expected_status=200,
            )

        with allure.step("Сравнить найденный профиль с созданным"):
            assert assert_model(fetched_user, User) == created_user.user

    @allure_test_details(
        story="Список пользователей",
        title="По умолчанию API возвращает первых 10 пользователей",
        description="Запрос без параметров возвращает страницу 1 размером 10 записей. Общее число пользователей больше 10.",
    )
    def test_get_users_list(self, admin_api_manager):
        with allure.step("Запросить список пользователей без параметров"):
            response = admin_api_manager.users_api.get_users(expected_status=200)

        with allure.step("Сверить число пользователей и параметры страницы"):
            users_page = assert_model(response, UsersPage)
            assert users_page.page == 1
            assert users_page.page_size == 10
            assert len(users_page.users) == 10, "На стенде больше 10 пользователей — первая страница должна быть полной"
            assert users_page.count > 10

    @allure_test_details(
        story="Удаление пользователя",
        title="Пользователь удаляет свою учётную запись",
        description="API возвращает 200. Если администратор повторяет удаление по тому же ID, API возвращает 404.",
    )
    def test_user_can_delete_self(self, logged_in_user, admin_api_manager, registered_user_factory):
        api_manager, user_id = logged_in_user

        with allure.step("Удалить свою учётную запись"):
            api_manager.users_api.delete_user(user_id, expected_status=200)
            registered_user_factory.mark_deleted(user_id)

        with allure.step("Повторить удаление от имени администратора"):
            response = admin_api_manager.users_api.delete_user(user_id, expected_status=404)
            assert_error_response(response, 404)

    @allure_test_details(
        story="Удаление пользователя",
        title="API возвращает профиль удалённого пользователя",
        description="В ответе на удаление есть данные пользователя с тем же ID, что и в запросе.",
    )
    @pytest.mark.xfail(
        reason="DELETE /user/{id} возвращает 200 без тела, хотя Swagger описывает UserResponse",
        raises=pytest.fail.Exception,
        strict=True,
    )
    def test_delete_user_returns_profile(self, logged_in_user, registered_user_factory):
        api_manager, user_id = logged_in_user
        with allure.step("Удалить свою учётную запись"):
            deleted_user = api_manager.users_api.delete_user(user_id, expected_status=200)
            registered_user_factory.mark_deleted(user_id)

        with allure.step("Сверить ID в ответе с ID пользователя"):
            if deleted_user is None:
                pytest.fail("В ответе нет данных удалённого пользователя")
            assert assert_model(deleted_user, User).id == user_id

    @allure_test_details(
        story="Редактирование пользователя",
        title="Администратор блокирует пользователя",
        description="После изменения и при повторном запросе профиля поле banned равно true.",
    )
    def test_admin_edit_user(self, admin_api_manager, admin_user_factory):
        created_user = admin_user_factory.create()
        update_payload = {"roles": ["USER"], "verified": True, "banned": True}

        with allure.step("Заблокировать пользователя"):
            updated_user = admin_api_manager.users_api.edit_user(
                user_id=created_user.user.id,
                user_data=update_payload,
                expected_status=200,
            )

        assert assert_model(updated_user, UpdatedUser).banned

        with allure.step("Запросить профиль и проверить блокировку"):
            fetched_user = admin_api_manager.users_api.get_user(created_user.user.id, expected_status=200)
        assert assert_model(fetched_user, User).banned

    @allure_test_details(
        story="Список пользователей",
        title="API возвращает только пользователей с ролью {role}",
        description="В списке есть пользователи, и у каждого в поле roles указана выбранная роль.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("role", ["USER", "ADMIN"])
    def test_get_users_filter_by_role(self, admin_api_manager, role):
        query_params = {"roles": role}
        with allure.step(f"Запросить пользователей с ролью {role}"):
            response = admin_api_manager.users_api.get_users(params=query_params, expected_status=200)

        with allure.step("Проверить роли всех пользователей в списке"):
            users_page = assert_model(response, UsersPage)
            assert users_page.users
            for user in users_page.users:
                assert role in user.roles, f"У пользователя {user.id} отсутствует роль {role}"

    @allure_test_details(
        story="Список пользователей",
        title="API возвращает пять пользователей на первой странице",
        description="При pageSize=5 в ответе указаны номер страницы 1 и размер страницы 5.",
        severity=allure.severity_level.MINOR,
    )
    def test_get_users_with_pagination(self, admin_api_manager):
        page_size = 5
        query_params = {"page": 1, "pageSize": page_size}
        with allure.step("Запросить первую страницу из пяти пользователей"):
            response = admin_api_manager.users_api.get_users(params=query_params, expected_status=200)

        with allure.step("Сверить размер и номер страницы"):
            users_page = assert_model(response, UsersPage)
            assert len(users_page.users) == page_size
            assert users_page.page == 1
            assert users_page.page_size == page_size


@allure.epic("Пользователи")
@allure.feature("Управление пользователями")
class TestUserErrors:
    @allure_test_details(
        story="Удаление пользователя",
        title="Пользователь не может удалить чужую учётную запись",
        description="Если пользователь с ролью USER указывает чужой ID, API возвращает 403.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_user_cannot_delete_other_user(self, logged_in_user, admin_user_factory):
        api_manager, _ = logged_in_user
        target_user = admin_user_factory.create()

        with allure.step("Удалить чужую учётную запись с ролью USER"):
            response = api_manager.users_api.delete_user(
                target_user.user.id,
                expected_status=403,
            )
        assert_error_response(response, 403)

    @allure_test_details(
        story="Удаление пользователя",
        title="API отклоняет удаление несуществующего пользователя",
        description="Если учётной записи с таким ID нет, API возвращает 404.",
    )
    def test_delete_non_existent_user(self, admin_api_manager):
        with allure.step("Удалить пользователя с неизвестным ID"):
            response = admin_api_manager.users_api.delete_user(
                NON_EXISTENT_USER_ID,
                expected_status=404,
            )
            assert_error_response(response, 404)

    @allure_test_details(
        story="Поиск пользователя",
        title="Пользователь с ролью USER не может запросить профиль по ID",
        description="Даже если пользователь указывает свой ID, запрос без прав администратора возвращает 403.",
    )
    def test_get_user_forbidden(self, logged_in_user):
        api_manager, user_id = logged_in_user

        with allure.step("Запросить свой профиль по ID с ролью USER"):
            response = api_manager.users_api.get_user(user_id, expected_status=403)
            assert_error_response(response, 403)

    @allure_test_details(
        story="Список пользователей",
        title="Список пользователей недоступен с ролью USER",
        description="Запрос GET /user без прав администратора возвращает 403.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_get_users_forbidden_for_user(self, logged_in_user):
        api_manager, _ = logged_in_user

        with allure.step("Запросить список пользователей с ролью USER"):
            response = api_manager.users_api.get_users(expected_status=403)
            assert_error_response(response, 403)

    @allure_test_details(
        story="Данные профиля",
        title="API скрывает пароль в профиле текущего пользователя",
        description="В ответе GET /user/me отсутствует поле password.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="GET /user/me и GET /user возвращают хэш пароля в поле password", raises=AssertionError, strict=True
    )
    def test_current_user_response_does_not_expose_password(self, logged_in_user):
        api_manager, _ = logged_in_user

        with allure.step("Запросить профиль текущего пользователя"):
            response = api_manager.users_api.get(CURRENT_USER_ENDPOINT, expected_status=200)
        # Keep the actual user record (including the password hash) out of assertion reports.
        with allure.step("Проверить отсутствие поля password"):
            fields = set(response.json().keys())
            assert "password" not in fields

    @allure_test_details(
        story="Поиск пользователя",
        title="API возвращает 404 при запросе несуществующего пользователя",
        description="Администратор запрашивает профиль по ID, которому не соответствует ни одна учётная запись.",
    )
    @pytest.mark.xfail(
        reason="API возвращает 200 с пустым телом вместо 404 для несуществующего пользователя",
        raises=AssertionError,
        strict=True,
    )
    def test_get_non_existent_user(self, admin_api_manager):
        with allure.step("Запросить пользователя с неизвестным ID"):
            response = admin_api_manager.users_api.get_user(
                NON_EXISTENT_USER_ID,
                expected_status=404,
            )
            assert_error_response(response, 404)

    @allure_test_details(
        story="Создание пользователя",
        title="Гость не может создать пользователя через административный API",
        description="Запрос POST /user без токена возвращает 401.",
    )
    def test_create_user_unauthorized(self, api_manager, faker_instance):
        credentials, _ = UserDataGenerator.generate_user_payload(faker_instance)
        request_payload = credentials.model_dump(by_alias=True)
        request_payload.update({"verified": True, "banned": False})

        with allure.step("Создать пользователя без токена"):
            response = api_manager.users_api.create_user(
                user_data=request_payload,
                expected_status=401,
            )
            assert_error_response(response, 401)

    @allure_test_details(
        story="Создание пользователя",
        title="API отклоняет создание пользователя с занятым email",
        description="Если администратор повторно отправляет данные созданного пользователя, API возвращает 409.",
    )
    def test_create_user_duplicate_email(self, admin_api_manager, admin_user_factory):
        created_user = admin_user_factory.create()

        with allure.step("Создать второго пользователя с тем же email"):
            response = admin_api_manager.users_api.create_user(
                user_data=created_user.request_payload,
                expected_status=409,
            )
            assert_error_response(response, 409)

    @allure_test_details(
        story="Редактирование пользователя",
        title="API отклоняет строку в поле roles при изменении пользователя",
        description="Поле roles должно содержать массив. При передаче строки API возвращает 400.",
    )
    def test_edit_user_bad_request(self, admin_api_manager, admin_user_factory):
        created_user = admin_user_factory.create()
        invalid_update = {"roles": "INVALID_ROLE", "verified": True, "banned": False}

        with allure.step("Передать строку в поле roles"):
            response = admin_api_manager.users_api.edit_user(
                user_id=created_user.user.id,
                user_data=invalid_update,
                expected_status=400,
            )
            assert_error_response(response, 400)

    @allure_test_details(
        story="Редактирование пользователя",
        title="API отклоняет изменение несуществующего пользователя",
        description="Если учётной записи с таким ID нет, запрос PATCH возвращает 404.",
    )
    @pytest.mark.xfail(
        reason="PATCH /user/{id} с корректными полями возвращает 400 для неизвестного ID вместо 404",
        raises=pytest.fail.Exception,
        strict=True,
    )
    def test_edit_non_existent_user(self, admin_api_manager):
        with allure.step("Изменить пользователя с неизвестным ID"):
            response = admin_api_manager.users_api.edit_user(
                user_id=NON_EXISTENT_USER_ID,
                user_data={"roles": ["USER"], "verified": True, "banned": False},
                expected_status=None,
            )
            if isinstance(response, ErrorResponse) and response.status_code == 400:
                pytest.fail("Сервер отклонил корректные данные с кодом 400")
            assert_error_response(response, 404)
