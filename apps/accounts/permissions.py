from rest_framework.permissions import BasePermission

from apps.accounts.roles import (
    BACKEND_ROLES,
    ROLE_ADMIN,
    ROLE_EDITOR,
    ROLE_PUBLISHER,
    user_has_any_role,
)


class HasBackendRole(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and user_has_any_role(request.user, BACKEND_ROLES))


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and user_has_any_role(request.user, (ROLE_ADMIN,)))


class IsEditorOrAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and user_has_any_role(request.user, (ROLE_ADMIN, ROLE_EDITOR))
        )


class IsPublisherOrAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and user_has_any_role(request.user, (ROLE_ADMIN, ROLE_PUBLISHER))
        )
