ROLE_ADMIN = 'Admin'
ROLE_EDITOR = 'Editor'
ROLE_PUBLISHER = 'Publisher'

BACKEND_ROLES = (
    ROLE_ADMIN,
    ROLE_EDITOR,
    ROLE_PUBLISHER,
)


def get_user_role_names(user):
    if not user or not user.is_authenticated:
        return set()
    return set(user.groups.values_list('name', flat=True))


def user_has_any_role(user, roles):
    user_roles = get_user_role_names(user)
    return any(role in user_roles for role in roles)
