def user_workspaces(request):
    if not request.user.is_authenticated:
        return {}
    return {
        "user_workspaces": request.user.workspace_memberships
        .select_related("workspace")
        .order_by("workspace__name")
    }