"""组织服务层 — 组织 CRUD / 成员管理 / 邀请流程 / 项目 CRUD / 组织切换。

单例模式, 通过 get_organization_service() 获取全局实例。
所有方法接受 session: Session 和 actor: UserModel 作为前两个参数。
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.core.exceptions import (
    ConflictError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ValidationError,
)
from src.core.permissions import OrgRole, get_allowed_roles, has_role
from src.data.models.invitation import InvitationModel
from src.data.models.organization import OrganizationModel
from src.data.models.organization_member import OrganizationMemberModel
from src.data.models.project import ProjectModel
from src.data.models.user import UserModel


def _load_org_config() -> dict[str, Any]:
    """从 settings.yaml 加载组织相关配置。"""
    try:
        from src.analysis.settings_loader import load_settings
        settings: dict[str, Any] = load_settings()
        org_config: dict[str, Any] = settings.get("organizations", {})
        return org_config
    except Exception:
        return {}


class OrganizationService:
    """组织业务服务 — 管理组织、成员、邀请和项目的完整生命周期。"""

    # ── 组织 CRUD ─────────────────────────────────────────────────────────

    def create_organization(
        self, session: Session, actor: UserModel,
        name: str, slug: str, description: str | None = None,
    ) -> OrganizationModel:
        """创建新组织 — 自动将创建者设为 admin 成员。

        Raises:
            ConflictError: 组织名或 slug 已存在
            PermissionDeniedError: 非 superuser 且不允许用户创建组织
            ValidationError: 超过最大组织数限制
        """
        config = _load_org_config()

        # 检查创建权限
        if not actor.is_superuser and not config.get("allow_user_creation", True):
            raise PermissionDeniedError("组织创建仅限管理员操作")

        # 检查 slug 和 name 唯一性
        if session.query(OrganizationModel).filter(
            OrganizationModel.slug == slug,
        ).first():
            raise ConflictError(f"组织标识 '{slug}' 已被使用")

        if session.query(OrganizationModel).filter(
            OrganizationModel.name == name,
        ).first():
            raise ConflictError(f"组织名称 '{name}' 已被使用")

        # 创建组织
        org = OrganizationModel(
            name=name,
            slug=slug,
            description=description,
            created_by=actor.id,
            max_members=config.get("default_max_members", 50),
            max_projects=config.get("default_max_projects", 200),
        )
        session.add(org)
        session.flush()  # 获取 org.id

        # 自动将创建者添加为 admin 成员
        member = OrganizationMemberModel(
            user_id=actor.id,
            org_id=org.id,
            role=OrgRole.ADMIN,
        )
        session.add(member)
        session.commit()
        session.refresh(org)

        return org

    def get_organization(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> OrganizationModel:
        """获取组织详情 — 验证用户有权限查看。

        superuser 可查看任何组织; 普通用户需是该组织成员。
        """
        org = session.query(OrganizationModel).filter(
            OrganizationModel.id == org_id,
        ).first()
        if org is None:
            raise ResourceNotFoundError(f"组织 #{org_id} 不存在")

        if not actor.is_superuser:
            membership = session.query(OrganizationMemberModel).filter(
                OrganizationMemberModel.org_id == org_id,
                OrganizationMemberModel.user_id == actor.id,
                OrganizationMemberModel.is_active.is_(True),
            ).first()
            if membership is None:
                raise PermissionDeniedError("无权访问该组织")

        return org
    def list_organizations(
        self, session: Session, actor: UserModel,
    ) -> list[dict[str, Any]]:
        """列出用户可访问的组织 — superuser 看到所有, 普通用户看到自己的成员关系。"""
        if actor.is_superuser:
            orgs = session.query(OrganizationModel).order_by(
                OrganizationModel.created_at.desc(),
            ).all()
            result: list[dict[str, Any]] = []
            for org in orgs:
                result.append(self._build_org_response(session, org, actor))
            return result

        # 普通用户 — 通过 membership 表查询
        memberships = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.user_id == actor.id,
            OrganizationMemberModel.is_active.is_(True),
        ).all()

        org_ids = [m.org_id for m in memberships]
        if not org_ids:
            return []

        orgs = session.query(OrganizationModel).filter(
            OrganizationModel.id.in_(org_ids),
        ).order_by(OrganizationModel.created_at.desc()).all()

        result = []
        for org in orgs:
            d = self._build_org_response(session, org, actor)
            result.append(d)
        return result

    def update_organization(
        self, session: Session, actor: UserModel, org_id: int,
        name: str | None = None,
        description: str | None = None,
        is_active: bool | None = None,
    ) -> OrganizationModel:
        """更新组织设置 — 需 admin 或 superuser 权限。

        Raises:
            PermissionDeniedError: 非 admin/superuser
            ConflictError: 新名称已被占用
        """
        org = self.get_organization(session, actor, org_id)
        self._require_admin(session, actor, org_id)

        if name is not None and name != org.name:
            existing = session.query(OrganizationModel).filter(
                OrganizationModel.name == name,
                OrganizationModel.id != org_id,
            ).first()
            if existing:
                raise ConflictError(f"组织名称 '{name}' 已被使用")
            org.name = name

        if description is not None:
            org.description = description
        if is_active is not None:
            org.is_active = is_active

        org.updated_at = datetime.now(UTC)
        session.commit()
        session.refresh(org)
        return org

    def delete_organization(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> None:
        """删除组织 — 需 admin 或 superuser 权限。级联删除成员/邀请/项目。"""
        org = self.get_organization(session, actor, org_id)
        self._require_admin(session, actor, org_id)

        session.delete(org)
        session.commit()

    # ── 成员管理 ─────────────────────────────────────────────────────────

    def list_members(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> list[dict[str, Any]]:
        """列出组织成员 — 任何成员可查看。"""
        self.get_organization(session, actor, org_id)

        members = (
            session.query(OrganizationMemberModel, UserModel)
            .join(UserModel, OrganizationMemberModel.user_id == UserModel.id)
            .filter(OrganizationMemberModel.org_id == org_id)
            .order_by(OrganizationMemberModel.joined_at.asc())
            .all()
        )

        result: list[dict[str, Any]] = []
        for member, user in members:
            invited_by_email = None
            if member.invited_by:
                inviter = session.query(UserModel).filter(
                    UserModel.id == member.invited_by,
                ).first()
                if inviter:
                    invited_by_email = inviter.email

            result.append({
                "id": member.id,
                "user_id": user.id,
                "email": user.email,
                "username": user.username,
                "role": member.role,
                "joined_at": member.joined_at,
                "invited_by_email": invited_by_email,
            })
        return result

    def add_member(
        self, session: Session, actor: UserModel,
        org_id: int, target_user_id: int | None = None,
        email: str | None = None, role: str = "viewer",
    ) -> OrganizationMemberModel:
        """添加成员到组织 — 需 admin 或 manager 权限。

        支持两种方式指定目标用户:
          - target_user_id: 通过用户 ID 查找
          - email: 通过邮箱查找 (至少提供其一)

        admin 可分配 admin/manager/viewer; manager 只能分配 viewer。

        Raises:
            PermissionDeniedError: 权限不足或角色分配越权
            ConflictError: 用户已是成员
            ResourceNotFoundError: 目标用户不存在
            ValidationError: 超过成员上限
        """
        org = self.get_organization(session, actor, org_id)

        # 检查操作者权限 (至少 manager)
        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("添加成员需要 manager 或以上权限")

        # 检查分配的角色是否在允许范围内
        allowed = get_allowed_roles(actor_role)
        if role not in allowed and role != actor_role:
            raise PermissionDeniedError(
                f"无法分配 '{role}' 角色 (最高可分配: {', '.join(allowed)})",
            )

        # 解析目标用户: 优先 user_id，其次 email
        if target_user_id is not None:
            target_user = session.query(UserModel).filter(
                UserModel.id == target_user_id,
            ).first()
        elif email:
            target_user = session.query(UserModel).filter(
                UserModel.email == email,
            ).first()
        else:
            raise ValidationError("必须提供 target_user_id 或 email")

        if target_user is None:
            identifier = f"#{target_user_id}" if target_user_id else email
            raise ResourceNotFoundError(f"用户 {identifier} 不存在")
        target_user_id = target_user.id

        # 检查是否已是成员
        existing = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.org_id == org_id,
            OrganizationMemberModel.user_id == target_user_id,
        ).first()
        if existing is not None:
            raise ConflictError("该用户已是组织成员")

        # 检查成员上限
        member_count = session.query(func.count(OrganizationMemberModel.id)).filter(
            OrganizationMemberModel.org_id == org_id,
        ).scalar()
        if member_count >= org.max_members:
            raise ValidationError(f"组织成员已达上限 ({org.max_members})")

        member = OrganizationMemberModel(
            user_id=target_user_id,
            org_id=org_id,
            role=role,
            invited_by=actor.id,
        )
        session.add(member)
        session.commit()
        session.refresh(member)
        return member

    def update_member_role(
        self, session: Session, actor: UserModel,
        org_id: int, target_member_id: int, new_role: str,
    ) -> OrganizationMemberModel:
        """更新成员角色 — 需 admin 权限。

        admin 不能自降级; 不能修改最后一位 admin 的角色。

        Raises:
            ResourceNotFoundError: 成员记录不存在
            PermissionDeniedError: 权限不足或操作被拒绝
        """
        self._require_admin(session, actor, org_id)

        member = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.id == target_member_id,
            OrganizationMemberModel.org_id == org_id,
        ).first()
        if member is None:
            raise ResourceNotFoundError("成员记录不存在")

        # 不允许将自己降级
        if member.user_id == actor.id and new_role != OrgRole.ADMIN:
            raise PermissionDeniedError("不允许将自己的角色降级")

        # 如果是降级最后一位 admin, 拒绝
        if member.role == OrgRole.ADMIN and new_role != OrgRole.ADMIN:
            admin_count = session.query(func.count(OrganizationMemberModel.id)).filter(
                OrganizationMemberModel.org_id == org_id,
                OrganizationMemberModel.role == OrgRole.ADMIN,
            ).scalar()
            if admin_count <= 1:
                raise PermissionDeniedError(
                    "无法降级最后一位 admin — 组织至少需要一个 admin",
                )

        member.role = new_role
        session.commit()
        session.refresh(member)
        return member
    def remove_member(
        self, session: Session, actor: UserModel,
        org_id: int, target_member_id: int,
    ) -> None:
        """移除组织成员 — admin 可移除任何人 (除了自己作为最后 admin)。

        非 admin 只能移除自己 (即离开组织)。

        Raises:
            PermissionDeniedError: 权限不足或无法移除最后 admin
            ResourceNotFoundError: 成员记录不存在
        """
        member = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.id == target_member_id,
            OrganizationMemberModel.org_id == org_id,
        ).first()
        if member is None:
            raise ResourceNotFoundError("成员记录不存在")

        is_self = member.user_id == actor.id
        actor_role = self.get_user_org_role(session, actor, org_id)

        # 非 admin 只能移除自己
        if not is_self and (actor_role is None or not has_role(actor_role, OrgRole.ADMIN)):
            raise PermissionDeniedError("移除其他成员需要 admin 权限")

        # 不能移除最后一位 admin
        if member.role == OrgRole.ADMIN:
            admin_count = session.query(func.count(OrganizationMemberModel.id)).filter(
                OrganizationMemberModel.org_id == org_id,
                OrganizationMemberModel.role == OrgRole.ADMIN,
            ).scalar()
            if admin_count <= 1:
                raise PermissionDeniedError(
                    "无法移除最后一位 admin — 请先转让组织所有权或删除组织",
                )

        session.delete(member)
        session.commit()

    def leave_organization(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> None:
        """离开组织 — 任何成员可操作 (最后 admin 除外)。"""
        membership = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.org_id == org_id,
            OrganizationMemberModel.user_id == actor.id,
        ).first()
        if membership is None:
            raise ResourceNotFoundError("你不是该组织的成员")

        if membership.role == OrgRole.ADMIN:
            admin_count = session.query(func.count(OrganizationMemberModel.id)).filter(
                OrganizationMemberModel.org_id == org_id,
                OrganizationMemberModel.role == OrgRole.ADMIN,
            ).scalar()
            if admin_count <= 1:
                raise PermissionDeniedError(
                    "你是组织中最后一位 admin, 无法离开 — 请先转让组织所有权或删除组织",
                )

        session.delete(membership)

        # 清除 last_active_org_id (如果指向该组织)
        if actor.last_active_org_id == org_id:
            actor.last_active_org_id = None

        session.commit()

    # ── 组织切换 ─────────────────────────────────────────────────────────

    def switch_organization(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> dict[str, Any]:
        """切换到指定组织 — 验证成员身份后返回 JWT extra_claims 字典。

        Returns:
            {"org_id": int, "role": str} 用于 JWT extra_claims
        """
        org = session.query(OrganizationModel).filter(
            OrganizationModel.id == org_id,
            OrganizationModel.is_active.is_(True),
        ).first()
        if org is None:
            raise ResourceNotFoundError(f"组织 #{org_id} 不存在或已禁用")

        if actor.is_superuser:
            role: str = OrgRole.ADMIN.value
        else:
            membership = session.query(OrganizationMemberModel).filter(
                OrganizationMemberModel.org_id == org_id,
                OrganizationMemberModel.user_id == actor.id,
                OrganizationMemberModel.is_active.is_(True),
            ).first()
            if membership is None:
                raise PermissionDeniedError("你不是该组织的成员")
            role = membership.role

        # 更新 last_active_org_id
        actor.last_active_org_id = org_id
        session.commit()

        return {
            "org_id": org_id,
            "role": role,
            "org_slug": org.slug,
            "org_name": org.name,
        }

    def get_user_org_role(
        self, session: Session, user: UserModel, org_id: int,
    ) -> str | None:
        """获取用户在指定组织的角色 — 非成员返回 None。"""
        if user.is_superuser:
            return OrgRole.ADMIN

        member = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.org_id == org_id,
            OrganizationMemberModel.user_id == user.id,
            OrganizationMemberModel.is_active.is_(True),
        ).first()
        return member.role if member else None

    def get_user_organizations(
        self, session: Session, user: UserModel,
    ) -> list[dict[str, Any]]:
        """获取用户所属的所有组织简要信息。"""
        if user.is_superuser:
            orgs = session.query(OrganizationModel).filter(
                OrganizationModel.is_active.is_(True),
            ).all()
            return [
                {"org_id": o.id, "org_name": o.name, "org_slug": o.slug, "role": "admin"}
                for o in orgs
            ]

        memberships = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.user_id == user.id,
            OrganizationMemberModel.is_active.is_(True),
        ).all()
        if not memberships:
            return []

        org_ids = [m.org_id for m in memberships]
        orgs = session.query(OrganizationModel).filter(
            OrganizationModel.id.in_(org_ids),
            OrganizationModel.is_active.is_(True),
        ).all()
        org_map = {o.id: o for o in orgs}

        result: list[dict[str, Any]] = []
        for m in memberships:
            org = org_map.get(m.org_id)
            if org:
                result.append({
                    "org_id": org.id,
                    "org_name": org.name,
                    "org_slug": org.slug,
                    "role": m.role,
                })
        return result

    # ── 邀请 ─────────────────────────────────────────────────────────────

    def create_invitation(
        self, session: Session, actor: UserModel,
        org_id: int, email: str, role: str = "viewer",
    ) -> InvitationModel:
        """创建邀请 — 需 admin 或 manager 权限。

        Raises:
            PermissionDeniedError: 权限不足或角色分配越权
            ConflictError: 已存在相同邮箱的待处理邀请
        """
        self.get_organization(session, actor, org_id)

        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("创建邀请需要 manager 或以上权限")

        # 检查分配的角色
        allowed = get_allowed_roles(actor_role)
        if role not in allowed and role != actor_role:
            raise PermissionDeniedError(
                f"无法邀请 '{role}' 角色 (最高可邀请: {', '.join(allowed)})",
            )

        # 检查是否已有 pending 邀请 (相同邮箱+组织)
        existing = session.query(InvitationModel).filter(
            InvitationModel.org_id == org_id,
            InvitationModel.email == email.lower().strip(),
            InvitationModel.status == "pending",
        ).first()
        if existing is not None:
            raise ConflictError(f"已存在发送给 {email} 的待处理邀请")

        # 检查该邮箱是否已是组织成员
        existing_user = session.query(UserModel).filter(
            UserModel.email == email.lower().strip(),
        ).first()
        if existing_user is not None:
            existing_member = session.query(OrganizationMemberModel).filter(
                OrganizationMemberModel.org_id == org_id,
                OrganizationMemberModel.user_id == existing_user.id,
            ).first()
            if existing_member is not None:
                raise ConflictError("该用户已是组织成员")

        config = _load_org_config()
        expire_hours = config.get("invitation_expire_hours", 72)

        invitation = InvitationModel(
            org_id=org_id,
            email=email.lower().strip(),
            role=role,
            token=secrets.token_urlsafe(48),
            status="pending",
            invited_by=actor.id,
            expires_at=datetime.now(UTC) + timedelta(hours=expire_hours),
        )
        session.add(invitation)
        session.commit()
        session.refresh(invitation)
        return invitation

    def accept_invitation(
        self, session: Session, actor: UserModel, token: str,
    ) -> OrganizationMemberModel:
        """接受邀请 — 通过令牌验证后创建成员关系。

        Raises:
            ResourceNotFoundError: 令牌无效
            ValidationError: 邀请已过期或已被使用
            ConflictError: 已是该组织成员
        """
        invitation = session.query(InvitationModel).filter(
            InvitationModel.token == token,
        ).first()
        if invitation is None:
            raise ResourceNotFoundError("邀请令牌无效")

        if invitation.status == "accepted":
            raise ValidationError("该邀请已被接受")
        if invitation.status == "revoked":
            raise ValidationError("该邀请已被撤销")
        now_utc = datetime.now(UTC)
        expires = invitation.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if invitation.status == "expired" or expires < now_utc:
            if invitation.status == "pending":
                invitation.status = "expired"
                session.commit()
            raise ValidationError("邀请已过期")

        # 验证邮箱匹配 (邀请邮箱必须与当前用户邮箱一致)
        if invitation.email != actor.email.lower():
            raise PermissionDeniedError("该邀请不属于当前用户")

        # 检查是否已是成员
        existing = session.query(OrganizationMemberModel).filter(
            OrganizationMemberModel.org_id == invitation.org_id,
            OrganizationMemberModel.user_id == actor.id,
        ).first()
        if existing is not None:
            raise ConflictError("你已是该组织的成员")

        # 创建成员关系
        member = OrganizationMemberModel(
            user_id=actor.id,
            org_id=invitation.org_id,
            role=invitation.role,
            invited_by=invitation.invited_by,
        )
        session.add(member)

        # 更新邀请状态
        invitation.status = "accepted"
        invitation.accepted_by = actor.id
        invitation.accepted_at = datetime.now(UTC)

        # 如果用户还没有 last_active_org_id, 自动设置为该组织
        if actor.last_active_org_id is None:
            actor.last_active_org_id = invitation.org_id

        session.commit()
        session.refresh(member)
        return member

    def list_invitations(
        self, session: Session, actor: UserModel, org_id: int,
        status: str | None = None,
    ) -> list[InvitationModel]:
        """列出组织邀请 — 需 admin 或 manager 权限。"""
        self.get_organization(session, actor, org_id)

        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("查看邀请需要 manager 或以上权限")

        query = session.query(InvitationModel).filter(
            InvitationModel.org_id == org_id,
        )
        if status:
            query = query.filter(InvitationModel.status == status)
        return query.order_by(InvitationModel.created_at.desc()).all()
    def list_pending_invitations(
        self, session: Session, actor: UserModel,
    ) -> list[InvitationModel]:
        """列出当前用户收到的待处理邀请。"""
        now_utc = datetime.now(UTC)
        return session.query(InvitationModel).filter(
            InvitationModel.email == actor.email.lower(),
            InvitationModel.status == "pending",
            InvitationModel.expires_at > now_utc,
        ).order_by(InvitationModel.created_at.desc()).all()

    def revoke_invitation(
        self, session: Session, actor: UserModel,
        org_id: int, invitation_id: int,
    ) -> None:
        """撤销邀请 — 需 admin 或 manager 权限。"""
        self.get_organization(session, actor, org_id)

        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("撤销邀请需要 manager 或以上权限")

        invitation = session.query(InvitationModel).filter(
            InvitationModel.id == invitation_id,
            InvitationModel.org_id == org_id,
        ).first()
        if invitation is None:
            raise ResourceNotFoundError("邀请记录不存在")

        if invitation.status != "pending":
            raise ValidationError(f"无法撤销状态为 '{invitation.status}' 的邀请")

        invitation.status = "revoked"
        session.commit()

    # ── 项目 CRUD (组织范围) ─────────────────────────────────────────────

    def create_project(
        self, session: Session, actor: UserModel,
        org_id: int, name: str, slug: str,
        description: str | None = None, path: str | None = None,
    ) -> ProjectModel:
        """在组织内创建项目 — 需 admin 或 manager 权限。"""
        org = self.get_organization(session, actor, org_id)

        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("创建项目需要 manager 或以上权限")

        # 检查项目名称/slug 在组织内唯一
        if session.query(ProjectModel).filter(
            ProjectModel.org_id == org_id,
            ProjectModel.name == name,
        ).first():
            raise ConflictError(f"项目名称 '{name}' 在该组织中已存在")

        if session.query(ProjectModel).filter(
            ProjectModel.org_id == org_id,
            ProjectModel.slug == slug,
        ).first():
            raise ConflictError(f"项目标识 '{slug}' 在该组织中已存在")

        # 检查项目上限
        project_count = session.query(func.count(ProjectModel.id)).filter(
            ProjectModel.org_id == org_id,
        ).scalar()
        if project_count >= org.max_projects:
            raise ValidationError(f"组织项目数已达上限 ({org.max_projects})")

        project = ProjectModel(
            org_id=org_id,
            name=name,
            slug=slug,
            description=description,
            path=path,
            created_by=actor.id,
        )
        session.add(project)
        session.commit()
        session.refresh(project)
        return project

    def list_projects(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> list[ProjectModel]:
        """列出组织内的项目 — 任何成员可查看。"""
        self.get_organization(session, actor, org_id)
        return session.query(ProjectModel).filter(
            ProjectModel.org_id == org_id,
        ).order_by(ProjectModel.created_at.desc()).all()

    def get_project(
        self, session: Session, actor: UserModel,
        org_id: int, project_id: int,
    ) -> ProjectModel:
        """获取项目详情。"""
        self.get_organization(session, actor, org_id)

        project = session.query(ProjectModel).filter(
            ProjectModel.id == project_id,
            ProjectModel.org_id == org_id,
        ).first()
        if project is None:
            raise ResourceNotFoundError(f"项目 #{project_id} 不存在")
        return project
    def update_project(
        self, session: Session, actor: UserModel,
        org_id: int, project_id: int,
        name: str | None = None,
        description: str | None = None,
        path: str | None = None,
        is_active: bool | None = None,
    ) -> ProjectModel:
        """更新项目 — 需 admin 或 manager 权限。"""
        project = self.get_project(session, actor, org_id, project_id)

        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("更新项目需要 manager 或以上权限")

        if name is not None and name != project.name:
            existing = session.query(ProjectModel).filter(
                ProjectModel.org_id == org_id,
                ProjectModel.name == name,
                ProjectModel.id != project_id,
            ).first()
            if existing:
                raise ConflictError(f"项目名称 '{name}' 已存在")
            project.name = name

        if description is not None:
            project.description = description
        if path is not None:
            project.path = path
        if is_active is not None:
            project.is_active = is_active

        project.updated_at = datetime.now(UTC)
        session.commit()
        session.refresh(project)
        return project

    def delete_project(
        self, session: Session, actor: UserModel,
        org_id: int, project_id: int,
    ) -> None:
        """删除项目 — 需 admin 或 manager 权限。"""
        project = self.get_project(session, actor, org_id, project_id)

        actor_role = self.get_user_org_role(session, actor, org_id)
        if actor_role is None or not has_role(actor_role, OrgRole.MANAGER):
            raise PermissionDeniedError("删除项目需要 manager 或以上权限")

        session.delete(project)
        session.commit()

    # ── 数据隔离 ─────────────────────────────────────────────────────────

    def apply_org_filter(
        self, query: Any, actor: UserModel, model: type,
    ) -> Any:
        """对查询应用组织数据隔离 — superuser 不限制, 其他用户按 org_id 过滤。

        要求 model 有 ``org_id`` 列。

        用法::

            query = session.query(CostSummaryModel)
            query = org_service.apply_org_filter(query, actor, CostSummaryModel)
            results = query.all()
        """
        if actor.is_superuser:
            return query

        org_id = getattr(actor, "_active_org_id", None)
        if org_id is None:
            return query

        org_id_col = getattr(model, "org_id", None)
        if org_id_col is not None:
            return query.filter(org_id_col == org_id)

        return query

    # ── 内部辅助 ─────────────────────────────────────────────────────────

    def _require_admin(
        self, session: Session, actor: UserModel, org_id: int,
    ) -> None:
        """验证 actor 是该组织的 admin (或 superuser)。"""
        if actor.is_superuser:
            return
        role = self.get_user_org_role(session, actor, org_id)
        if role is None or not has_role(role, OrgRole.ADMIN):
            raise PermissionDeniedError("此操作需要 admin 权限")

    def _build_org_response(
        self, session: Session, org: OrganizationModel, actor: UserModel,
    ) -> dict[str, Any]:
        """构建组织响应字典 (含成员/项目计数和用户角色)。"""
        member_count = session.query(func.count(OrganizationMemberModel.id)).filter(
            OrganizationMemberModel.org_id == org.id,
        ).scalar() or 0

        project_count = session.query(func.count(ProjectModel.id)).filter(
            ProjectModel.org_id == org.id,
        ).scalar() or 0

        role = self.get_user_org_role(session, actor, org.id)

        return {
            "id": org.id,
            "name": org.name,
            "slug": org.slug,
            "description": org.description,
            "is_active": org.is_active,
            "member_count": member_count,
            "project_count": project_count,
            "role": role,
            "created_at": org.created_at,
            "updated_at": org.updated_at,
        }


# ── 模块级单例 ──────────────────────────────────────────────────────────────

_org_service: OrganizationService | None = None


def get_organization_service() -> OrganizationService:
    """返回 OrganizationService 单例。"""
    global _org_service
    if _org_service is None:
        _org_service = OrganizationService()
    return _org_service
