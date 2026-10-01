import allure
import pytest

from tests.constants.endpoints import CURRENT_USER_ENDPOINT
from tests.models.response_models import UsersPage
from tests.models.user_models import UpdatedUser, User
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.data_generator import UserDataGenerator
from tests.utils.decorators import allure_test_details

NON_EXISTENT_USER_ID = "00000000-0000-0000-0000-000000000000"


@allure.epic("Пользователи")
@allure.feature("Управление пользователями")
class TestUsers:
    @allure_test_details(
        story="Создание пользователя",
        title="Администратор создаёт пользователя",
        description="Администратор создаёт пользователя и получает его данные в ответе.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_admin_create_user(self, admin_user_factory):
        with allure.step("Создать пользователя от имени администратора"):
            created_user = admin_user_factory.create()

        assert created_user.user.email == created_user.credentials.email
        assert created_user.user.full_name == created_user.credentials.full_name
        assert created_user.user.roles == ["USER"]
        assert created_user.user.verified
        assert not created_user.user.banned

    @allure_test_details(
        story="Получение пользователя",
        title="Администратор получает пользователя по email",
        description="Поиск по email возвращает ранее созданного пользователя.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_user_by_email(self, admin_api_manager, admin_user_factory):
        created_user = admin_user_factory.create()

        with allure.step("Получить пользователя по email"):
            fetched_user = admin_api_manager.users_api.get_user(
                created_user.credentials.email,
                expected_status=200,
            )

        assert assert_model(fetched_user, User) == created_user.user

    @allure_test_details(
        story="Список пользователей",
        title="Администратор получает страницу пользователей",
        description="GET /user возвращает пагинированный список пользователей.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_users_list(self, admin_api_manager):
        with allure.step("Запросить список пользователей"):
            response = admin_api_manager.users_api.get_users(expected_status=200)

        users_page = assert_model(response, UsersPage)
        assert users_page.page == 1
        assert users_page.page_size == 10
        assert len(users_page.users) == 10, "На стенде больше 10 пользователей — первая страница должна быть полной"
        assert users_page.count > 10

    @allure_test_details(
        story="Удаление пользователя",
        title="Пользователь удаляет собственную учётную запись",
        description="Авторизованный пользователь может удалить только свою учётную запись.",
        severity=allure.severity_level.NORMAL,
    )
    def test_user_can_delete_self(self, logged_in_user, admin_api_manager, registered_user_factory):
        api_manager, user_id = logged_in_user

        with allure.step("Удалить собственную учётную запись"):
            deleted_user = api_manager.users_api.delete_user(user_id, expected_status=200)
            registered_user_factory.mark_deleted(user_id)
        assert assert_model(deleted_user, User).id == user_id

        with allure.step("Проверить, что учётная запись удалена"):
            response = admin_api_manager.users_api.delete_user(user_id, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Редактирование пользователя",
        title="Администратор блокирует пользователя",
        description="PATCH /user/{id} обновляет признак блокировки пользователя.",
        severity=allure.severity_level.NORMAL,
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

        with allure.step("Проверить, что блокировка сохранилась"):
            fetched_user = admin_api_manager.users_api.get_user(created_user.user.id, expected_status=200)
        assert assert_model(fetched_user, User).banned

    @allure_test_details(
        story="Список пользователей",
        title="Фильтрация пользователей по роли",
        description="Параметр roles ограничивает выдачу пользователями с выбранной ролью.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("role", ["USER", "ADMIN"])
    def test_get_users_filter_by_role(self, admin_api_manager, role):
        allure.dynamic.title(f"Фильтрация пользователей по роли {role}")
        # A single value must use the bracket syntax: plain `roles=USER` is rejected as "not an array".
        query_params = {"roles[]": role}
        with allure.step(f"Запросить пользователей с фильтром: {query_params}"):
            response = admin_api_manager.users_api.get_users(params=query_params, expected_status=200)

        users_page = assert_model(response, UsersPage)
        assert users_page.users
        for user in users_page.users:
            assert role in user.roles, f"У пользователя {user.id} отсутствует роль {role}"

    @allure_test_details(
        story="Список пользователей",
        title="Пагинация списка пользователей",
        description="Параметры page и pageSize ограничивают размер и номер страницы.",
        severity=allure.severity_level.MINOR,
    )
    def test_get_users_with_pagination(self, admin_api_manager):
        page_size = 5
        query_params = {"page": 1, "pageSize": page_size}
        with allure.step(f"Запросить страницу пользователей: {query_params}"):
            response = admin_api_manager.users_api.get_users(params=query_params, expected_status=200)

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
        description="Пользователь с ролью USER получает 403 при удалении другого пользователя.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_user_cannot_delete_other_user(self, logged_in_user, admin_user_factory):
        api_manager, _ = logged_in_user
        target_user = admin_user_factory.create()

        with allure.step("Попытаться удалить другого пользователя"):
            response = api_manager.users_api.delete_user(
                target_user.user.id,
                expected_status=403,
            )
        assert_error_response(response, 403)

    @allure_test_details(
        story="Удаление пользователя",
        title="Удаление несуществующего пользователя возвращает 404",
        description="DELETE /user/{id} возвращает 404 для неизвестного идентификатора.",
        severity=allure.severity_level.NORMAL,
    )
    def test_delete_non_existent_user(self, admin_api_manager):
        response = admin_api_manager.users_api.delete_user(
            NON_EXISTENT_USER_ID,
            expected_status=404,
        )
        assert_error_response(response, 404)

    @allure_test_details(
        story="Получение пользователя",
        title="Пользователь не может получить административные данные",
        description="Пользователь с ролью USER получает 403 при запросе данных через административный endpoint.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_user_forbidden(self, logged_in_user):
        api_manager, user_id = logged_in_user

        response = api_manager.users_api.get_user(user_id, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Список пользователей",
        title="Пользователь не может получить список пользователей",
        description="Пользователь с ролью USER получает 403 при запросе GET /user.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_get_users_forbidden_for_user(self, logged_in_user):
        api_manager, _ = logged_in_user

        response = api_manager.users_api.get_users(expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Получение пользователя",
        title="API не раскрывает хэш пароля пользователя",
        description="Ответ GET /user/me не должен содержать поле password.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(reason="GET /user/me и GET /user возвращают хэш пароля в поле password", strict=True)
    def test_current_user_response_does_not_expose_password(self, logged_in_user):
        api_manager, _ = logged_in_user

        response = api_manager.users_api.get(CURRENT_USER_ENDPOINT, expected_status=200)
        assert "password" not in response.json()

    @allure_test_details(
        story="Получение пользователя",
        title="Получение несуществующего пользователя возвращает 404",
        description="GET /user/{id} должен возвращать 404 для неизвестного идентификатора.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.xfail(
        reason="API возвращает 200 с пустым телом вместо 404 для несуществующего пользователя",
        strict=True,
    )
    def test_get_non_existent_user(self, admin_api_manager):
        response = admin_api_manager.users_api.get_user(
            NON_EXISTENT_USER_ID,
            expected_status=404,
        )
        assert_error_response(response, 404)

    @allure_test_details(
        story="Создание пользователя",
        title="Создание пользователя без авторизации возвращает 401",
        description="Неавторизованный запрос POST /user получает 401.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_user_unauthorized(self, api_manager, faker_instance):
        credentials, _ = UserDataGenerator.generate_user_payload(faker_instance)
        request_payload = credentials.model_dump(by_alias=True)
        request_payload.update({"verified": True, "banned": False})

        response = api_manager.users_api.create_user(
            user_data=request_payload,
            expected_status=401,
        )
        assert_error_response(response, 401)

    @allure_test_details(
        story="Создание пользователя",
        title="Повторный email при создании пользователя возвращает 409",
        description="Администратор не может создать двух пользователей с одинаковым email.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_user_duplicate_email(self, admin_api_manager, admin_user_factory):
        created_user = admin_user_factory.create()

        response = admin_api_manager.users_api.create_user(
            user_data=created_user.request_payload,
            expected_status=409,
        )
        assert_error_response(response, 409)

    @allure_test_details(
        story="Редактирование пользователя",
        title="Невалидные роли при редактировании возвращают 400",
        description="Поле roles строкового типа нарушает контракт PATCH /user/{id}.",
        severity=allure.severity_level.NORMAL,
    )
    def test_edit_user_bad_request(self, admin_api_manager, admin_user_factory):
        created_user = admin_user_factory.create()
        invalid_update = {"roles": "INVALID_ROLE", "verified": True, "banned": False}

        response = admin_api_manager.users_api.edit_user(
            user_id=created_user.user.id,
            user_data=invalid_update,
            expected_status=400,
        )
        assert_error_response(response, 400)

    @allure_test_details(
        story="Редактирование пользователя",
        title="Редактирование несуществующего пользователя возвращает 404",
        description="PATCH /user/{id} должен возвращать 404 для неизвестного идентификатора.",
        severity=allure.severity_level.NORMAL,
    )
    def test_edit_non_existent_user(self, admin_api_manager):
        response = admin_api_manager.users_api.edit_user(
            user_id=NON_EXISTENT_USER_ID,
            user_data={"roles": ["USER"], "verified": True, "banned": False},
            expected_status=404,
        )
        assert_error_response(response, 404)
