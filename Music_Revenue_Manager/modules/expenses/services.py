from .models import Expense


def create_expense(*, workspace, user, **fields):
    return Expense.objects.create(workspace=workspace, created_by=user, **fields)


def update_expense(*, expense, **fields):
    for key, value in fields.items():
        setattr(expense, key, value)
    expense.save()
    return expense


def delete_expense(*, expense):
    expense.delete()