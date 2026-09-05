from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsOwnerOrAdmin(BasePermission):
    """
    نویسنده Review یا ادمین اجازه ویرایش و حذف دارد.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        return (
            obj.user == request.user
            or request.user.is_staff
        )