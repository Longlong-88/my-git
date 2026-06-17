"""单元测试: OrganizationService — 组织/成员/邀请/项目业务逻辑。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from src.data.models.invitation import InvitationModel
from src.data.models.organization import OrganizationModel
from src.data.models.organization_member import OrganizationMemberModel
from src.data.models.project import ProjectModel
from src.data.models.user import UserModel
from src.services.organization_service import OrganizationService


@pytest.fixture
def svc() -> OrganizationService:
    return OrganizationService()


@pytest.fixture
def mock_session() -> MagicMock:
    return MagicMock(spec=Session)


def _make_user(
    user_id: int = 1, is_superuser: bool = False,
    email: str = "test@example.com",
) -> UserModel:
    user = MagicMock(spec=UserModel)
    user.id = user_id
    user.is_superuser = is_superuser
    user.email = email
    user.username = "testuser"
    user.last_active_org_id = None
    return user


def _make_org(org_id: int = 1, name: str = "Test Org", slug: str = "test-org") -> MagicMock:
    org = MagicMock(spec=OrganizationModel)
    org.id = org_id
    org.name = name
    org.slug = slug
    org.description = None
    org.is_active = True
    org.max_members = 50
    org.max_projects = 200
    org.created_by = 1
    org.created_at = datetime.now(UTC)
    org.updated_at = datetime.now(UTC)
    return org


def _make_member_mock(role: str = "viewer", user_id: int = 1) -> MagicMock:
    m = MagicMock(spec=OrganizationMemberModel)
    m.role = role
    m.user_id = user_id
    m.org_id = 1
    m.id = 1
    return m


def _setup_query_first(mock_session: MagicMock, *return_values):
    """设置 session.query().filter().first() 链式调用的返回值序列。"""
    mocks = []
    for val in return_values:
        m = MagicMock()
        m.first.return_value = val
        mocks.append(m)
    mock_session.query.return_value.filter.side_effect = mocks
    # 对于需要 scalar 的调用, 默认返回 1
    mock_session.query.return_value.filter.return_value.scalar.return_value = 1


# ═══════════════════════════════════════════════════════════════════════════════
# 组织 CRUD
# ═══════════════════════════════════════════════════════════════════════════════


class TestCreateOrganization:
    """create_organization 测试。"""

    def test_creates_org_and_admin_member(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        mock_session.query.return_value.filter.return_value.first.return_value = None  # slug/name 不冲突
        mock_session.query.return_value.filter.return_value.scalar.return_value = 0

        _org = svc.create_organization(mock_session, user, "My Org", "my-org")

        assert mock_session.add.call_count == 2  # org + member
        assert mock_session.commit.called

    def test_duplicate_slug_raises_conflict(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        mock_session.query.return_value.filter.return_value.first.return_value = _make_org()

        from src.api.exceptions import ConflictError
        with pytest.raises(ConflictError, match="已被使用"):
            svc.create_organization(mock_session, user, "Org", "existing-slug")


class TestGetOrganization:
    """get_organization 测试。"""

    def test_org_not_found_raises(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        mock_session.query.return_value.filter.return_value.first.return_value = None
        user = _make_user()
        from src.api.exceptions import ResourceNotFoundError
        with pytest.raises(ResourceNotFoundError, match="不存在"):
            svc.get_organization(mock_session, user, 999)

    def test_superuser_can_access_any_org(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        org = _make_org()
        mock_session.query.return_value.filter.return_value.first.return_value = org
        user = _make_user(is_superuser=True)
        result = svc.get_organization(mock_session, user, 1)
        assert result == org

    def test_non_member_raises_permission_denied(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        _setup_query_first(mock_session, _make_org(), None)  # org ok, membership None

        from src.api.exceptions import PermissionDeniedError
        with pytest.raises(PermissionDeniedError, match="无权访问"):
            svc.get_organization(mock_session, user, 1)


# ═══════════════════════════════════════════════════════════════════════════════
# 成员管理 (使用 patch.object 直接 mock get_user_org_role)
# ═══════════════════════════════════════════════════════════════════════════════


class TestMemberManagement:
    """成员管理测试。"""

    def test_add_member_success(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        with patch.object(svc, "get_user_org_role", return_value="admin"), \
             patch.object(svc, "get_organization", return_value=_make_org()):
            # target user query → exists, existing member → None, count → 1
            mock_session.query.return_value.filter.return_value.first.side_effect = [
                _make_user(user_id=2), None,
            ]
            mock_session.query.return_value.filter.return_value.scalar.return_value = 1

            svc.add_member(mock_session, user, 1, 2, "viewer")
            assert mock_session.commit.called

    def test_cannot_add_duplicate_member(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        with patch.object(svc, "get_user_org_role", return_value="admin"), \
             patch.object(svc, "get_organization", return_value=_make_org()):
            mock_session.query.return_value.filter.return_value.first.side_effect = [
                _make_user(user_id=2), _make_member_mock(),
            ]

            from src.api.exceptions import ConflictError
            with pytest.raises(ConflictError, match="已是组织成员"):
                svc.add_member(mock_session, user, 1, 2, "viewer")

    def test_non_admin_cannot_add_member(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        with patch.object(svc, "get_user_org_role", return_value="viewer"):
            with patch.object(svc, "get_organization", return_value=_make_org()):
                from src.api.exceptions import PermissionDeniedError
                with pytest.raises(PermissionDeniedError, match="manager 或以上"):
                    svc.add_member(mock_session, user, 1, 2, "viewer")

    def test_cannot_self_demote_admin(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user(user_id=1)
        target = _make_member_mock(role="admin", user_id=1)
        target.id = 10

        with patch.object(svc, "get_user_org_role", return_value="admin"):
            with patch.object(svc, "get_organization", return_value=_make_org()):
                mock_session.query.return_value.filter.return_value.first.return_value = target

                from src.api.exceptions import PermissionDeniedError
                with pytest.raises(PermissionDeniedError, match="不允许将自己的角色降级"):
                    svc.update_member_role(mock_session, user, 1, 10, "viewer")


# ═══════════════════════════════════════════════════════════════════════════════
# 组织切换
# ═══════════════════════════════════════════════════════════════════════════════


class TestSwitchOrganization:
    """组织切换测试。"""

    def test_switch_to_valid_org(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        # org query → org exists, membership query → member with role
        mock_session.query.return_value.filter.return_value.first.side_effect = [
            _make_org(),
            _make_member_mock(role="manager"),
        ]
        result = svc.switch_organization(mock_session, user, 1)
        assert result["org_id"] == 1
        assert result["role"] == "manager"
        assert result["org_slug"] == "test-org"
        assert user.last_active_org_id == 1

    def test_switch_to_invalid_org_raises(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        mock_session.query.return_value.filter.return_value.first.return_value = None

        from src.api.exceptions import ResourceNotFoundError
        with pytest.raises(ResourceNotFoundError):
            svc.switch_organization(mock_session, user, 999)

    def test_switch_superuser_bypasses(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user(is_superuser=True)
        mock_session.query.return_value.filter.return_value.first.return_value = _make_org()

        result = svc.switch_organization(mock_session, user, 1)
        assert result["role"] == "admin"


# ═══════════════════════════════════════════════════════════════════════════════
# 邀请
# ═══════════════════════════════════════════════════════════════════════════════


class TestInvitations:
    """邀请流程测试。"""

    def test_create_invitation_success(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        with patch.object(svc, "get_user_org_role", return_value="admin"):
            with patch.object(svc, "get_organization", return_value=_make_org()):
                _setup_query_first(mock_session, None, None)  # no pending inv, no existing user

                inv = svc.create_invitation(mock_session, user, 1, "invite@example.com", "viewer")
                assert inv.token is not None
                assert len(inv.token) >= 64
                assert inv.status == "pending"

    def test_accept_invitation_success(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user(email="invite@example.com")

        inv = MagicMock(spec=InvitationModel)
        inv.id = 1
        inv.org_id = 1
        inv.email = "invite@example.com"
        inv.role = "viewer"
        inv.status = "pending"
        inv.invited_by = 2
        inv.expires_at = datetime.now(UTC) + timedelta(hours=24)

        # first: invitation token lookup → inv
        # second: existing member check → None
        mock_session.query.return_value.filter.return_value.first.side_effect = [inv, None]

        _member = svc.accept_invitation(mock_session, user, "valid_token")
        assert mock_session.commit.called


# ═══════════════════════════════════════════════════════════════════════════════
# 项目 CRUD
# ═══════════════════════════════════════════════════════════════════════════════


class TestProjects:
    """组织项目 CRUD 测试。"""

    def test_create_project_success(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        with patch.object(svc, "get_user_org_role", return_value="manager"), \
             patch.object(svc, "get_organization", return_value=_make_org()):
            # name conflict → None, slug conflict → None
            mock_session.query.return_value.filter.return_value.first.side_effect = [None, None]
            mock_session.query.return_value.filter.return_value.scalar.return_value = 0

            svc.create_project(mock_session, user, 1, "My Project", "my-project")
            assert mock_session.commit.called

    def test_viewer_cannot_create_project(self, svc: OrganizationService, mock_session: MagicMock) -> None:
        user = _make_user()
        with patch.object(svc, "get_user_org_role", return_value="viewer"):
            with patch.object(svc, "get_organization", return_value=_make_org()):
                from src.api.exceptions import PermissionDeniedError
                with pytest.raises(PermissionDeniedError, match="manager 或以上"):
                    svc.create_project(mock_session, user, 1, "Proj", "proj")


# ═══════════════════════════════════════════════════════════════════════════════
# 数据隔离
# ═══════════════════════════════════════════════════════════════════════════════


class TestDataIsolation:
    """数据隔离过滤测试。"""

    def test_superuser_bypasses_filter(self, svc: OrganizationService) -> None:
        user = _make_user(is_superuser=True)
        mock_query = MagicMock()
        result = svc.apply_org_filter(mock_query, user, ProjectModel)
        assert result == mock_query

    def test_user_with_org_adds_filter(self, svc: OrganizationService) -> None:
        user = _make_user()
        user._active_org_id = 5
        mock_query = MagicMock()
        mock_query.filter.return_value = "filtered_query"

        svc.apply_org_filter(mock_query, user, ProjectModel)
        assert mock_query.filter.called

    def test_model_without_org_id_skips(self, svc: OrganizationService) -> None:
        user = _make_user()
        user._active_org_id = 5
        mock_query = MagicMock()

        class ModelWithoutOrgId:
            pass

        _result = svc.apply_org_filter(mock_query, user, ModelWithoutOrgId)
        assert not mock_query.filter.called
