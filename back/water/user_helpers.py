def user_display_name(user):
    return (
        getattr(user, 'name', '')
        or user.get_full_name()
        or user.first_name
        or user.username
    )


def user_phone(user):
    phone = getattr(user, 'phone', '')
    if phone:
        return phone
    profile = getattr(user, 'admin_profile', None)
    if profile is not None and profile.phone:
        return profile.phone
    username = user.username or ''
    if username.isdigit() and len(username) >= 7:
        return username
    return ''